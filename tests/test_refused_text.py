"""Input no request can hold is refused as the library's own error, but for a user agent's lone
surrogate, which goes as U+FFFD: a visitor writes the agent, and a refused lookup lets it in."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import AsyncInternetData, InternetData, InternetDataError
from internetdata.middleware import AsyncCore, Core, Options

LONE = "\udcff"
OTHER = "8.8.4.4"
FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


def serve(request: httpx.Request) -> httpx.Response:
    if request.method == "POST":
        return httpx.Response(200, json={"results": {OTHER: {**FREE, "ip": OTHER}}})
    return httpx.Response(200, json={**FREE, "ip": "8.8.8.8"})


CALLS: dict[str, Any] = {
    "long agent": lambda c: c.lookup("8.8.8.8", user_agent="a" * 102400),
    "zone with no utf-8": lambda c: c.lookup("2606:4700:4700::1111%" + LONE),
    "long zone": lambda c: c.lookup("2606:4700:4700::1111%" + "a" * 102400),
    "domain with no utf-8": lambda c: c.lookup_domain("a" + LONE),
    "long database id": lambda c: c.database.metadata("a" * 102400),
    "token with no utf-8": lambda c: c.oauth.exchange_refresh_token("client", "x" + LONE),
}


@pytest.mark.parametrize("name", CALLS)
def test_text_no_request_can_hold_is_a_bad_request(make_client: ClientFactory, name: str) -> None:
    client = make_client(transport=httpx.MockTransport(serve), retries=0)

    with pytest.raises(InternetDataError) as refused:
        CALLS[name](client)

    assert refused.value.kind == "bad_request"


def test_a_batch_entry_with_no_utf8_fails_alone(make_client: ClientFactory) -> None:
    client = make_client(transport=httpx.MockTransport(serve), retries=0)

    entries = client.lookup_batch([OTHER, LONE])

    assert not isinstance(entries[OTHER], InternetDataError), entries[OTHER]
    refused = entries[LONE]
    assert isinstance(refused, InternetDataError) and refused.kind == "bad_request"


# A surrogate on its own, at each end of the range, and two that would make a pair in UTF-16.
AGENT = "Googlebot \ud800\udfff \ud83d\ude00 \udcff"
SENT = "Googlebot \ufffd\ufffd \ufffd\ufffd \ufffd"


def recording(sent: list[str]) -> httpx.MockTransport:
    def record(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            sent.extend(json.loads(request.content)["user_agents"].values())
        else:
            sent.append(request.url.params["user_agent"])
        return serve(request)

    return httpx.MockTransport(record)


@pytest.mark.parametrize("call", ["lookup", "my_ip", "lookup_batch"])
def test_a_lone_surrogate_in_a_user_agent_is_sent_as_u_fffd(
    make_client: ClientFactory, call: str
) -> None:
    sent: list[str] = []
    client = make_client(transport=recording(sent), retries=0)

    if call == "lookup":
        client.lookup("8.8.8.8", user_agent=AGENT)
    elif call == "my_ip":
        client.my_ip(user_agent=AGENT)
    else:
        entry = client.lookup_batch([OTHER], user_agents={OTHER: AGENT})[OTHER]
        assert not isinstance(entry, InternetDataError), entry

    assert sent == [SENT]


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_the_middleware_looks_up_an_agent_with_a_lone_surrogate(flavor: str) -> None:
    sent: list[str] = []
    kind = InternetData if flavor == "sync" else AsyncInternetData
    client: Any = kind("k_1", transport=recording(sent), retries=0)
    options: Options[None] = Options(client=client, allow_bots=True)
    built: Any = (Core if flavor == "sync" else AsyncCore)(
        options, lambda _: "8.8.8.8", lambda _: AGENT
    )

    found = built.evaluate(None) if flavor == "sync" else asyncio.run(built.evaluate(None))

    assert found is not None and found.error is None
    assert sent == [SENT]
