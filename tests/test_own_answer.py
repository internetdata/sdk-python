"""Each call gets an answer whose `raw` is its own: the cache, and a request calls share, hold
one answer for all of them, so one caller's edit reached the next."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import AsyncInternetData, CappedAnswerError, Result

IP = "45.83.91.1"
FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]
BODY = {**FREE, "ip": IP}


def answering(body: dict[str, Any]) -> httpx.MockTransport:
    def serve(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/batch":
            return httpx.Response(200, json={"results": {IP: body}})
        return httpx.Response(200, json=body)

    return httpx.MockTransport(serve)


def spoil(result: Result) -> None:
    result.raw["asn"]["name"] = "edited"
    result.raw["added"] = True


def test_an_edit_to_raw_reaches_no_later_call(make_client: ClientFactory) -> None:
    client = make_client(transport=answering(BODY))

    for first in (
        lambda: client.lookup(IP),
        lambda: client.lookup_batch([IP])[IP],
        lambda: client.lookup(IP),
    ):
        answer = first()
        assert isinstance(answer, Result) and answer.raw == BODY
        spoil(answer)


def test_an_edit_to_raw_reaches_no_call_that_shared_the_request() -> None:
    async def main() -> list[Result]:
        async with AsyncInternetData("k_1", transport=answering(BODY)) as client:
            return list(await asyncio.gather(client.lookup(IP), client.lookup(IP)))

    first, second = asyncio.run(main())
    spoil(first)

    assert second.raw == BODY


def test_a_capped_answer_is_each_calls_own_too(make_client: ClientFactory) -> None:
    capped = {**BODY, "cap_reached": True}
    client = make_client(transport=answering(capped))

    for _ in range(2):
        with pytest.raises(CappedAnswerError) as raised:
            client.lookup(IP)
        assert raised.value.result is not None and raised.value.result.raw == capped
        spoil(raised.value.result)
        entry = client.lookup_batch([IP])[IP]
        assert isinstance(entry, CappedAnswerError) and entry.result is not None
        assert entry.result.raw == capped
        spoil(entry.result)
