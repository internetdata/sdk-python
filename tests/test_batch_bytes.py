"""A batch's requests stay within the body the API reads, so an over-long line fails alone."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import InternetDataError

# The longest body POST /batch reads: a longer one is refused whole.
LIMIT = 524_288
FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


class Api:
    """`POST /batch`, refusing a body past `LIMIT` with a 413, and every line that is no
    address by its entry. `bodies` is each request's length in bytes."""

    def __init__(self) -> None:
        self.bodies: list[int] = []
        self.transport = httpx.MockTransport(self)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.bodies.append(len(request.content))
        if len(request.content) > LIMIT:
            return httpx.Response(413, json={"error": "request body too large"})
        results: dict[str, Any] = {}
        errors: dict[str, Any] = {}
        for ip in json.loads(request.content)["ips"]:
            if ip.startswith("9."):
                results[ip] = {**FREE, "ip": ip}
            else:
                errors[ip] = {"status": 400, "error": "not an IP address"}
        return httpx.Response(200, json={"results": results, "errors": errors})


def good(count: int) -> list[str]:
    return [f"9.9.{i // 250}.{i % 250 + 1}" for i in range(count)]


def answered(entries: dict[str, Any], ips: list[str]) -> int:
    return sum(not isinstance(entries[ip], InternetDataError) for ip in ips)


def test_long_junk_lines_never_fail_the_addresses_sent_with_them(
    make_client: ClientFactory,
) -> None:
    api = Api()
    client = make_client(transport=api.transport, retries=0)
    ips = good(940)
    junk = [f"{i:04d}".ljust(9000, "x") for i in range(60)]
    asked = [*ips[:500], *junk, *ips[500:]]

    entries = client.lookup_batch(asked)

    assert list(entries) == asked
    assert answered(entries, ips) == 940
    assert {entries[line].kind for line in junk} == {"bad_request"}
    assert {entries[line].status for line in junk} == {400}
    assert max(api.bodies) <= LIMIT


def test_a_line_too_long_for_any_request_is_sent_alone(make_client: ClientFactory) -> None:
    api = Api()
    client = make_client(transport=api.transport, retries=0)
    line = "x" * 600_000

    entries = client.lookup_batch(["9.9.9.9", line, "9.9.9.10"])

    assert answered(entries, ["9.9.9.9", "9.9.9.10"]) == 2
    error = entries[line]
    assert isinstance(error, InternetDataError)
    assert (error.kind, error.status) == ("bad_request", 413)
    assert sorted(size > LIMIT for size in api.bodies)[-2:] == [False, True]


@pytest.mark.parametrize(
    "agent",
    ["a" * 1000, '"\\' * 500, "\u00e9\u4e2d" * 500, "\x01" * 1000],
    ids=["ascii", "escaped", "not ascii", "control"],
)
def test_user_agents_and_their_escaping_count_toward_a_request(
    make_client: ClientFactory, agent: str
) -> None:
    api = Api()
    client = make_client(transport=api.transport, retries=0)
    ips = good(1000)

    entries = client.lookup_batch(ips, user_agents=dict.fromkeys(ips, agent))

    assert answered(entries, ips) == 1000
    assert len(api.bodies) > 1
    assert max(api.bodies) <= LIMIT


def test_short_addresses_still_go_a_thousand_at_a_time(make_client: ClientFactory) -> None:
    api = Api()
    client = make_client(transport=api.transport, retries=0)

    entries = client.lookup_batch(good(2500), concurrency=1)

    assert len(entries) == 2500
    assert len(api.bodies) == 3
