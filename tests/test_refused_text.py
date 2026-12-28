"""Input no request can hold is refused as the library's own error."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import InternetDataError

LONE = "\udcff"
OTHER = "8.8.4.4"
FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


def serve(request: httpx.Request) -> httpx.Response:
    if request.method == "POST":
        return httpx.Response(200, json={"results": {OTHER: {**FREE, "ip": OTHER}}})
    return httpx.Response(200, json={**FREE, "ip": "8.8.8.8"})


CALLS: dict[str, Any] = {
    "agent with no utf-8": lambda c: c.lookup("8.8.8.8", user_agent="x" + LONE),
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


@pytest.mark.parametrize("entry", ["address", "agent"])
def test_a_batch_entry_with_no_utf8_fails_alone(make_client: ClientFactory, entry: str) -> None:
    client = make_client(transport=httpx.MockTransport(serve), retries=0)
    bad = LONE if entry == "address" else "1.1.1.1"

    entries = client.lookup_batch(
        [OTHER, bad], user_agents={bad: "x" + LONE} if entry == "agent" else None
    )

    assert not isinstance(entries[OTHER], InternetDataError), entries[OTHER]
    refused = entries[bad]
    assert isinstance(refused, InternetDataError) and refused.kind == "bad_request"
