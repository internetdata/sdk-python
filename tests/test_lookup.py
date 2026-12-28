"""The lookups' Python surface, as distinct from the shared conformance corpus: the bogon
short-circuit, the batch's concurrency, the per-call options, the self-endpoints, and what
each lookup makes of an answer it cannot read."""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import datetime
import importlib
import json
import math
import re
import typing
import uuid
from collections.abc import Callable
from typing import Any, get_args
from urllib.parse import unquote

import attrs
import httpx
import pytest
from helpers import (
    API,
    API_KEY,
    LEFT_OUT_FLAGS,
    LEFT_OUT_OBJECTS,
    LIST_PATH,
    LOOKUP_OPERATIONS,
    TESTDATA,
    ClientFactory,
    LocalServer,
    Lookups,
    LoopBound,
    Meter,
    Stub,
    answer,
    answered_schemas,
    pinned_spec,
    settle,
)

import internetdata
from internetdata import (
    AsnResult,
    AsyncInternetData,
    CappedAnswerError,
    DomainIpRange,
    DomainIpRanges,
    DomainIpRangesDomain,
    DomainResult,
    Entitlement,
    EntitlementPlanTier,
    InternetData,
    InternetDataError,
    Result,
    _core,
    is_bogon,
)
from internetdata._generated.models.entitlement_plan_tier import (
    EntitlementPlanTier as WireEntitlementPlanTier,
)
from internetdata.bogon import bogon_result
from internetdata.models import (
    AbuseContact,
    Asn,
    Company,
    IspproxyDetail,
    PlaceDetail,
    _wire_required,
    to_result,
)

# Enough addresses for seven chunks of the batch endpoint's 1000, so a concurrency bound
# has something to bound: one request per chunk, and only the chunks overlap.
ADDRESSES = [f"9.{1 + n // 65536}.{n // 256 % 256}.{n % 256}" for n in range(6001)]

PAID: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == "paid-services")["body"]
EVERY_DETAIL: dict[str, Any] = next(
    c for c in TESTDATA["lookup"] if c["name"] == "paid-every-detail"
)["body"]
ASN: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == "asn-paid-answer")["body"]
DOMAIN: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == "domain-paid-answer")[
    "body"
]

ENTITLEMENT: dict[str, Any] = {
    "org_id": "85bb51e4-2eb6-4a31-8e4d-02ba8b98fe61",
    "apikey": {
        "id": "0ab424cc-7619-4dad-b027-afacdc2cedb0",
        "expires": None,
        "allowed_cidrs": [],
    },
    "plan": {"key": "max", "name": "Max", "tier": "max"},
    "usage": {
        "requests": 580,
        "quota": 5000000,
        "hard_limit": None,
        "window_start": "2026-09-04T07:00:00Z",
        "window_end": "2026-10-04T07:00:00Z",
    },
}

# Each lookup, the path it asks, and the call.
CALLS: dict[str, tuple[str, Callable[..., Any]]] = {
    "lookup": ("/8.8.8.8", lambda client, **kw: client.lookup("8.8.8.8", **kw)),
    "lookup_asn": ("/asn/9009", lambda client, **kw: client.lookup_asn(9009, **kw)),
    "lookup_domain": (
        "/domain/example.com",
        lambda client, **kw: client.lookup_domain("example.com", **kw),
    ),
    "my_ip": ("/myip", lambda client, **kw: client.my_ip(**kw)),
    "my_entitlement": ("/api/v1/entitlement", lambda client, **kw: client.my_entitlement(**kw)),
}


def test_is_bogon_is_on_the_client_and_agrees_with_the_standalone_export(
    make_client: ClientFactory,
) -> None:
    client = make_client()
    for case in TESTDATA["isBogon"]:
        assert client.is_bogon(case["ip"]) is case["expect"], f"{case['ip']} ({case['why']})"
        assert client.is_bogon(case["ip"]) is is_bogon(case["ip"]), (
            f"{case['ip']}: client and export disagree"
        )


def test_a_bogon_lookup_issues_zero_http_requests(make_client: ClientFactory) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport)
    for ip in ("10.0.0.1", "127.0.0.1", "::1", "fe80::1", "192.168.1.1"):
        assert client.lookup(ip).is_bogon is True
    assert stub.calls == []


# The answer's address and the batch's key are the text as passed, zone included: a mapped one
# keeps its mapped spelling too, and a zone `ipaddress` refuses (`%a%b`, `%a/b`) is cut like any.
ZONED_BOGONS = ["fe80::1%eth0", "::1%lo", "::ffff:10.0.0.1%eth0", "fe80::1%a%b", "fd00::7%a/b"]


def test_a_zoned_bogon_sends_no_request_and_keeps_its_text(make_client: ClientFactory) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport)

    for ip in ZONED_BOGONS:
        answer = client.lookup(ip)
        assert (answer.ip, answer.is_bogon) == (ip, True), ip
    batch = client.lookup_batch(ZONED_BOGONS)

    assert [(key, answer.ip, answer.is_bogon) for key, answer in batch.items()] == [
        (ip, ip, True) for ip in ZONED_BOGONS
    ]
    assert stub.calls == []


@pytest.mark.parametrize("ip", ["2606:4700:4700::1111%eth0", "2606:4700:4700::1111%a/../b"])
def test_a_zoned_public_address_is_sent_as_passed_in_one_path_segment(
    make_client: ClientFactory, ip: str
) -> None:
    asked: list[bytes] = []

    def refuse(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.raw_path)
        return httpx.Response(400, json={"error": "not a valid IP address"})

    client = make_client(transport=httpx.MockTransport(refuse))

    with pytest.raises(InternetDataError) as caught:
        client.lookup(ip)

    assert (caught.value.status, caught.value.kind) == (400, "bad_request")
    assert [(path.count(b"/"), unquote(path.decode()[1:])) for path in asked] == [(1, ip)]


# The API answers an AS or a domain at the lookup's own path, with an answer a lookup cannot
# read, so sending one ended as three retried server errors.
@pytest.mark.parametrize(
    "target",
    [
        "AS9009",
        "as9009",
        "9009",
        "example.com",
        "notanip",
        "",
        " 8.8.8.8",
        "10.0.0.1%eth0",
        "fe80::1%",
        "example.com%eth0",
        9009,
        None,
    ],
)
def test_a_lookup_of_anything_but_an_address_is_refused_before_it_is_sent(
    make_client: ClientFactory, target: Any
) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        client.lookup(target)

    assert (caught.value.kind, caught.value.retryable) == ("bad_request", False)
    assert "lookup_asn" in str(caught.value) and "lookup_domain" in str(caught.value)
    assert stub.calls == []


def test_a_batch_sends_what_it_is_given_and_the_api_answers_for_it(
    make_client: ClientFactory,
) -> None:
    stub = Lookups({"1.1.1.1": {"body": answer("1.1.1.1")}})
    client = make_client(transport=stub.transport)

    got = client.lookup_batch(["1.1.1.1", "AS9009"])

    refused = got["AS9009"]
    assert isinstance(refused, InternetDataError) and refused.kind == "bad_request"
    assert isinstance(got["1.1.1.1"], Result)
    assert len(stub.calls) == 1


class Origin(LocalServer):
    """Answers every lookup from a real socket, so the base URL the client was built with is
    the only place a request can be answered."""

    def answer(self, conn: Any, path: str) -> None:
        bodies: dict[str, Any] = {
            "/1.1.1.1": answer("1.1.1.1"),
            "/asn/9009": ASN,
            "/domain/example.com": DOMAIN,
            "/myip": answer("146.70.116.130"),
            "/api/v1/entitlement": ENTITLEMENT,
            "/batch": {"results": {"1.1.1.1": answer("1.1.1.1")}, "errors": {}},
        }
        body = json.dumps(bodies[path]).encode()
        conn.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
            + body
        )


# The spec gives each lookup path a server of its own; a client honoring it would send every
# lookup to production whatever base URL it was built with.
def test_every_lookup_goes_to_the_clients_base_url(make_client: ClientFactory) -> None:
    with Origin() as server:
        client = make_client(base_url=server.url, cache=False, retries=0)
        client.lookup("1.1.1.1")
        client.lookup_asn(9009)
        client.lookup_domain("example.com")
        client.my_ip()
        client.my_entitlement()
        batch = client.lookup_batch(["1.1.1.1"])

    assert isinstance(batch["1.1.1.1"], Result)
    assert server.paths == [
        "/1.1.1.1",
        "/asn/9009",
        "/domain/example.com",
        "/myip",
        "/api/v1/entitlement",
        "/batch",
    ]


def test_a_served_answer_is_read_member_by_member(make_client: ClientFactory) -> None:
    stub = Lookups({"1.1.1.1": {"body": PAID}})
    client = make_client(transport=stub.transport)

    result = client.lookup("1.1.1.1")

    assert result.is_bogon is False
    assert result.hostname == "one.one.one.one"
    assert result.web is not None and result.web[0].port == PAID["web"][0]["port"]
    assert result.location.latitude == PAID["location"]["latitude"]
    assert result.flagged("is_dns_resolver") is True
    assert result.flagged("is_vpn") is False


def test_batch_concurrency_is_configurable_per_call(make_client: ClientFactory) -> None:
    meter = Meter(make_client.kind)
    client = make_client(transport=meter.transport, cache=False)

    client.lookup_batch(ADDRESSES, concurrency=3)

    assert meter.calls == 7, "one request per chunk of 1000"
    assert meter.peak <= 3, f"peak in flight was {meter.peak}, expected at most 3"
    assert meter.peak > 1, "requests should still overlap"


def test_a_per_call_concurrency_overrides_the_client_default(make_client: ClientFactory) -> None:
    meter = Meter(make_client.kind)
    # Instance default of 2, raised to 6 for this one batch.
    client = make_client(transport=meter.transport, cache=False, concurrency=2)

    client.lookup_batch(ADDRESSES, concurrency=6)

    assert meter.peak > 2, f"override ignored: peak was {meter.peak}, expected above 2"
    assert meter.peak <= 6, f"peak in flight was {meter.peak}, expected at most 6"


def test_without_an_override_the_client_concurrency_still_applies(
    make_client: ClientFactory,
) -> None:
    meter = Meter(make_client.kind)
    client = make_client(transport=meter.transport, cache=False, concurrency=2)

    client.lookup_batch(ADDRESSES)

    assert meter.peak <= 2, f"peak in flight was {meter.peak}, expected at most 2"


@pytest.mark.parametrize(
    "concurrency", [0, -1, 0.5, 1.5, 2.0, float("nan"), math.inf, "2", "", "x", True, [2], object()]
)
def test_a_per_call_concurrency_below_one_is_refused_before_any_request(
    make_client: ClientFactory, concurrency: Any
) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport, cache=False)
    bound = LoopBound()

    outcome = settle(
        lambda: client.lookup_batch(["45.83.91.1", "10.0.0.1"], concurrency=concurrency),
        bound,
        within=5.0,
    )

    assert isinstance(outcome, InternetDataError), f"{concurrency}: settled with {outcome!r}"
    assert outcome.kind == "bad_request"
    assert outcome.retryable is False
    assert "concurrency" in str(outcome)
    assert stub.calls == []


@pytest.mark.parametrize("client", [InternetData, AsyncInternetData])
@pytest.mark.parametrize(
    "concurrency",
    [0, -1, 1.5, 2.0, float("nan"), math.inf, "2", "", "x", None, True, [2], object()],
)
def test_a_concurrency_that_is_not_a_whole_number_from_1_is_refused_when_the_client_is_built(
    client: type[InternetData | AsyncInternetData], concurrency: Any
) -> None:
    with pytest.raises(ValueError, match="concurrency"):
        client(concurrency=concurrency)


@pytest.mark.parametrize("concurrency", [1, 2, 2**63])
def test_a_whole_concurrency_from_1_is_taken_when_the_client_is_built(concurrency: int) -> None:
    InternetData(concurrency=concurrency).close()
    asyncio.run(AsyncInternetData(concurrency=concurrency).aclose())


PER_CALL_RETRIES: dict[str, Callable[..., Any]] = {
    "lookup": lambda c, **o: c.lookup("9.9.9.9", **o),
    "a bogon": lambda c, **o: c.lookup("10.0.0.1", **o),
    "a cached address": lambda c, **o: c.lookup("1.1.1.1", **o),
    "lookup_asn": lambda c, **o: c.lookup_asn(9009, **o),
    "lookup_domain": lambda c, **o: c.lookup_domain("example.com", **o),
    "my_ip": lambda c, **o: c.my_ip(**o),
    "my_entitlement": lambda c, **o: c.my_entitlement(**o),
    "lookup_batch": lambda c, **o: c.lookup_batch(["9.9.9.9"], **o),
    "a batch of a bogon and a cached address": lambda c, **o: c.lookup_batch(
        ["10.0.0.1", "1.1.1.1"], **o
    ),
}


@pytest.mark.parametrize("retries", [-1, 1.5, float("nan"), "2", True])
@pytest.mark.parametrize("call", PER_CALL_RETRIES)
def test_a_per_call_retry_count_that_is_not_a_whole_number_from_0_is_refused_before_anything_answers(
    make_client: ClientFactory, call: str, retries: Any
) -> None:
    stub = Lookups({"1.1.1.1": {"body": answer("1.1.1.1")}})
    client = make_client(transport=stub.transport)
    client.lookup("1.1.1.1")
    sent = len(stub.calls)

    with pytest.raises(ValueError, match="retries"):
        PER_CALL_RETRIES[call](client, retries=retries)

    assert len(stub.calls) == sent


@pytest.mark.parametrize("on", ["client", "call"])
def test_infinite_retries_retry_a_failing_call_until_it_succeeds(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, on: str
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    sent: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        if len(sent) <= 8:
            return httpx.Response(503, json={"error": "unavailable"})
        return httpx.Response(200, json=answer("9.9.9.9"))

    client = make_client(
        transport=httpx.MockTransport(serve),
        cache=False,
        retries=math.inf if on == "client" else 0,
    )

    result = client.lookup("9.9.9.9", **({} if on == "client" else {"retries": math.inf}))

    assert result.ip == "9.9.9.9"
    assert len(sent) == 9


@pytest.mark.parametrize("call", CALLS)
def test_retries_are_configurable_per_call(make_client: ClientFactory, call: str) -> None:
    path, send = CALLS[call]
    stub = Stub({path: {"status": 500, "body": {"error": "lookup failed"}}})
    client = make_client(transport=stub.transport, cache=False, retries=0)

    with pytest.raises(InternetDataError):
        send(client, retries=2)

    # 1 initial attempt plus 2 retries, rather than the instance's 0.
    assert len(stub.requests) == 3


@pytest.mark.parametrize("timeout", [-1, 1e300])
@pytest.mark.parametrize("ip", ["10.0.0.1", "1.1.1.1"])
def test_a_per_call_timeout_is_refused_even_when_the_answer_needs_no_request(
    make_client: ClientFactory, ip: str, timeout: float
) -> None:
    """A bogon, and an address already cached."""
    stub = Lookups({"1.1.1.1": {"body": answer("1.1.1.1")}})
    client = make_client(transport=stub.transport)
    client.lookup("1.1.1.1")

    with pytest.raises(ValueError, match="timeout"):
        client.lookup(ip, timeout=timeout)
    with pytest.raises(ValueError, match="timeout"):
        client.lookup_batch([ip], timeout=timeout)

    assert len(stub.calls) == 1


def test_a_result_cannot_be_mutated(make_client: ClientFactory) -> None:
    stub = Lookups({"1.1.1.1": {"body": answer("1.1.1.1")}})
    client = make_client(transport=stub.transport)

    result = client.lookup("1.1.1.1")

    # The cache hands the same object to every later caller of this address.
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.is_vpn = True  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.location.city = "Vienna"  # type: ignore[misc]


def test_an_empty_batch_makes_no_request(make_client: ClientFactory) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport)

    assert client.lookup_batch([]) == {}
    assert stub.calls == []


def test_a_transport_failure_surfaces_as_a_network_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with (
        InternetData(transport=httpx.MockTransport(refuse), retries=0) as client,
        pytest.raises(InternetDataError) as caught,
    ):
        client.lookup("9.9.9.9")

    assert caught.value.kind == "network"
    assert caught.value.retryable is True


def test_a_200_missing_a_required_key_is_a_typed_error_not_a_traceback(
    make_client: ClientFactory,
) -> None:
    """A healthy-looking 200 whose body omits a required member: a KeyError out of the
    model layer would escape a caller writing `except InternetDataError`."""
    body = {key: value for key, value in answer("1.1.1.1").items() if key != "location"}
    stub = Lookups({"1.1.1.1": {"status": 200, "body": body}})
    client = make_client(transport=stub.transport, cache=False, retries=0)

    with pytest.raises(InternetDataError) as caught:
        client.lookup("1.1.1.1")

    assert caught.value.kind == "server_error"
    assert caught.value.status == 200
    assert "location" in str(caught.value)


def test_my_ip_reads_the_calling_address(make_client: ClientFactory) -> None:
    stub = Stub({"/myip": {"body": answer("146.70.116.130")}})
    client = make_client(transport=stub.transport)

    result = client.my_ip()

    assert result.ip == "146.70.116.130"
    assert result.is_vpn is None, "not in the free plan's answer"


def test_my_ip_with_a_capped_answer_raises_it_and_is_still_not_cached(
    make_client: ClientFactory,
) -> None:
    body = answer("8.8.8.8", cap_reached=True)
    stub = Stub({"/myip": {"body": body}})
    client = make_client(transport=stub.transport, retries=2)

    for _ in range(2):
        with pytest.raises(CappedAnswerError) as caught:
            client.my_ip()
        assert caught.value.result.ip == "8.8.8.8" and caught.value.result.cap_reached is True

    assert len(stub.requests) == 2, "my_ip asks every time, capped or not"


@pytest.mark.parametrize("cache", [True, False])
def test_a_capped_answer_is_the_sdks_quota_exceeded_with_a_fixed_message_and_no_option_turns_it_off(
    make_client: ClientFactory, cache: bool
) -> None:
    stub = Stub({"/8.8.8.8": {"body": answer("8.8.8.8", cap_reached=True)}})
    client = make_client(transport=stub.transport, cache=cache, retries=3, timeout=5)

    with pytest.raises(InternetDataError) as caught:
        client.lookup("8.8.8.8", retries=3, timeout=5)

    err = caught.value
    assert isinstance(err, CappedAnswerError)
    assert (err.kind, err.retryable, err.status) == ("quota_exceeded", False, 200)
    assert err.message == "this organization's quota is used up; this answer has the basics"
    assert len(stub.requests) == 1, "never retried"


@pytest.mark.parametrize("cap_reached", [False, None])
def test_an_answer_with_every_field_or_without_a_key_returns(
    make_client: ClientFactory, cap_reached: bool | None
) -> None:
    members = {} if cap_reached is None else {"cap_reached": cap_reached}
    client = make_client(
        transport=Stub({"/8.8.8.8": {"body": answer("8.8.8.8", **members)}}).transport
    )

    assert client.lookup("8.8.8.8").cap_reached is cap_reached


def test_a_bogon_never_raises(make_client: ClientFactory) -> None:
    client = make_client(transport=Stub({}).transport)

    assert client.lookup("10.0.0.1").is_bogon is True
    assert client.lookup_batch(["10.0.0.1"])["10.0.0.1"].is_bogon is True


def test_my_ip_is_not_cached(make_client: ClientFactory) -> None:
    """The cache is keyed by address, and which address this is IS the question - a
    machine that moves between networks would otherwise be told where it used to be."""
    stub = Stub({"/myip": {"body": answer("146.70.116.130")}})
    client = make_client(transport=stub.transport)

    client.my_ip()
    client.my_ip()

    assert len(stub.requests) == 2


def test_my_entitlement_reports_the_plan_and_the_usage(make_client: ClientFactory) -> None:
    stub = Stub({"/api/v1/entitlement": {"body": ENTITLEMENT}})
    client = make_client(transport=stub.transport)

    ent = client.my_entitlement()

    assert isinstance(ent, Entitlement)
    assert ent.org_id == uuid.UUID(ENTITLEMENT["org_id"])
    assert ent.apikey.id == uuid.UUID(ENTITLEMENT["apikey"]["id"])
    assert ent.plan.key == "max"
    assert ent.plan.tier == "max"
    assert ent.usage.requests == 580
    assert ent.usage.quota == 5000000
    # Null means NEVER stop, which is not the same as a limit of zero.
    assert ent.usage.hard_limit is None
    assert ent.usage.window_start == datetime.datetime(2026, 9, 4, 7, tzinfo=datetime.UTC)
    assert ent.apikey.expires is None
    assert ent.apikey.allowed_cidrs == ()


def test_my_entitlement_is_not_cached(make_client: ClientFactory) -> None:
    """The whole point is what has been spent, so a cached answer is a wrong one within
    seconds of the next request."""
    stub = Stub({"/api/v1/entitlement": {"body": ENTITLEMENT}})
    client = make_client(transport=stub.transport)

    client.my_entitlement()
    client.my_entitlement()

    assert len(stub.requests) == 2


def test_my_entitlement_surfaces_an_unauthorized_key(make_client: ClientFactory) -> None:
    """Unlike a lookup there is no useful unauthenticated answer, so this is an error
    rather than a partial result."""
    stub = Stub({"/api/v1/entitlement": {"status": 401, "body": {"error": "invalid API key"}}})
    client = make_client(transport=stub.transport, retries=0)

    with pytest.raises(InternetDataError) as caught:
        client.my_entitlement()

    assert (caught.value.kind, str(caught.value)) == ("unauthorized", "invalid API key")


@pytest.mark.parametrize("call", ["lookup_asn", "lookup_domain"])
def test_an_as_or_a_domain_is_not_cached(make_client: ClientFactory, call: str) -> None:
    path, send = CALLS[call]
    stub = Stub({path: {"body": ASN if call == "lookup_asn" else DOMAIN}})
    client = make_client(transport=stub.transport)

    first = send(client)
    send(client)

    assert isinstance(first, AsnResult if call == "lookup_asn" else DomainResult)
    assert len(stub.requests) == 2


@pytest.mark.parametrize(
    ("asn", "path"),
    [(9009, "/asn/9009"), (4294967295, "/asn/4294967295"), ("AS9009", "/asn/AS9009")],
)
def test_an_as_number_is_sent_as_given(make_client: ClientFactory, asn: Any, path: str) -> None:
    stub = Stub({path: {"body": ASN}})
    client = make_client(transport=stub.transport)

    client.lookup_asn(asn)

    assert [request.url.raw_path.decode() for request in stub.requests] == [path]


@pytest.mark.parametrize(
    ("domain", "path"),
    [
        ("example.com", "/domain/example.com"),
        ("Example.COM", "/domain/Example.COM"),
        ("a/b?c#d", "/domain/a%2Fb%3Fc%23d"),
        ("bücher.example", "/domain/b%C3%BCcher.example"),
    ],
)
def test_a_domain_is_sent_as_given_path_escaped(
    make_client: ClientFactory, domain: str, path: str
) -> None:
    stub = Lookups({})
    client = make_client(transport=stub.transport, retries=0)

    with pytest.raises(InternetDataError):
        client.lookup_domain(domain)

    assert stub.calls == [f"GET {API}{path}"]


def test_a_lookup_carries_the_key_and_a_keyless_one_none(make_client: ClientFactory) -> None:
    seen: list[str | None] = []

    def serve(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json=answer("1.1.1.1"))

    make_client(transport=httpx.MockTransport(serve)).lookup("1.1.1.1")
    make_client(transport=httpx.MockTransport(serve), api_key=None).lookup("1.1.1.1")

    assert seen == [f"Bearer {API_KEY}", None]


def test_every_request_names_this_library_in_its_user_agent(
    make_client: ClientFactory, tmp_path: Any
) -> None:
    agents: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        agents.append(request.headers["user-agent"])
        if request.url.path == "/api/v2/database/download":
            return httpx.Response(302, headers={"location": "https://storage.example/blob"})
        if request.url.host == "storage.example":
            return httpx.Response(200, content=b"x")
        if request.url.path == LIST_PATH:
            return httpx.Response(200, json={"databases": []})
        if request.url.path == "/batch":
            return httpx.Response(200, json={"results": {"1.1.1.1": answer("1.1.1.1")}})
        if request.url.path.startswith("/.well-known/"):
            return httpx.Response(200, json={"issuer": "i", "authorization_endpoint": "a"})
        return httpx.Response(200, json=answer("8.8.8.8"))

    client = make_client(transport=httpx.MockTransport(serve), cache=False, retries=0)
    client.lookup("8.8.8.8")
    client.lookup_batch(["1.1.1.1"])
    client.database.list()
    client.database.download_bytes("bogon_ip_v1", "csvgz")
    with pytest.raises(InternetDataError):
        client.oauth.metadata()

    assert agents == [f"internetdata-python/{internetdata.__version__}"] * 6


MALFORMED: dict[str, tuple[str, dict[str, Any]]] = {
    "an optional member null": (
        "lookup",
        answer("8.8.8.8", is_vpn=None),
    ),
    "a paid member of location null": (
        "lookup",
        answer("8.8.8.8", location={**answer("x")["location"], "city": None}),
    ),
    "a detail's member null": (
        "lookup",
        {**PAID, "ip": "8.8.8.8", "hosting": {**PAID["hosting"], "provider": None}},
    ),
    "a range's domain null": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "ranges": [{**DOMAIN["ip_ranges"]["ranges"][0], "domain": None}],
            },
        },
    ),
    "a domain's ip_ranges domains null": (
        "lookup_domain",
        {**DOMAIN, "ip_ranges": {**DOMAIN["ip_ranges"], "domains": None}},
    ),
    "ip null": ("lookup", answer("8.8.8.8", ip=None)),
    "ip empty": ("lookup", answer("8.8.8.8", ip="")),
    "is_bogon a string": ("lookup", answer("8.8.8.8", is_bogon="false")),
    "is_tor null": ("lookup", answer("8.8.8.8", is_tor=None)),
    "is_vpn a number": ("lookup", answer("8.8.8.8", is_vpn=1)),
    "cap_reached a string": ("lookup", answer("8.8.8.8", cap_reached="true")),
    "tor null": ("lookup", answer("8.8.8.8", tor=None)),
    "bot a list": ("lookup", answer("8.8.8.8", is_bot=False, bot=[])),
    "a bot's agents a string": ("lookup", answer("8.8.8.8", is_bot=True, bot={"agents": "x"})),
    "the asn's country null": (
        "lookup",
        answer("8.8.8.8", asn={**answer("x")["asn"], "country": None}),
    ),
    "tor a list": ("lookup", answer("8.8.8.8", tor=[])),
    "a proxy's hits a numeric string": (
        "lookup",
        {
            **PAID,
            "ip": "8.8.8.8",
            "dcproxy": {
                "provider": "p",
                "provider_name": "P",
                "first_seen": "2026-11-01",
                "last_seen": "2026-11-02",
                "hits": "3",
                "hits_days_pct": 5,
                "providers_num": 1,
            },
        },
    ),
    "a proxy's match a number": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "resproxy": {**EVERY_DETAIL["resproxy"], "match": 1}},
    ),
    "a proxy's match null": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "mobproxy": {**EVERY_DETAIL["mobproxy"], "match": None}},
    ),
    "ispproxy null": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "ispproxy": None}),
    "ispproxy a list": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "ispproxy": []}),
    "ispproxy a string": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "ispproxy": "x"}),
    "an ISP proxy's confidence a number": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "ispproxy": {**EVERY_DETAIL["ispproxy"], "confidence": 1},
        },
    ),
    "an ISP proxy's provider a number": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "ispproxy": {**EVERY_DETAIL["ispproxy"], "provider": 1},
        },
    ),
    "place null": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "place": None}),
    "place a list": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "place": []}),
    "place a string": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "place": "x"}),
    "is_place null": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "is_place": None}),
    "is_place a string": ("lookup", {**EVERY_DETAIL, "ip": "8.8.8.8", "is_place": "true"}),
    "a place's category a number": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "place": {**EVERY_DETAIL["place"], "category": 1}},
    ),
    "a place's latitude a string": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "place": {**EVERY_DETAIL["place"], "latitude": "x"}},
    ),
    "a place's longitude a numeric string": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "place": {**EVERY_DETAIL["place"], "longitude": "1.5"}},
    ),
    "a place's latitude a bool": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8", "place": {**EVERY_DETAIL["place"], "latitude": True}},
    ),
    "web an object": ("lookup", {**PAID, "ip": "8.8.8.8", "web": {}}),
    "a web row empty": ("lookup", {**PAID, "ip": "8.8.8.8", "web": [{}]}),
    "a bittorrent client a number": (
        "lookup",
        {**PAID, "ip": "8.8.8.8", "bittorrent": {**PAID["bittorrent"], "clients": [1]}},
    ),
    "location.country null": (
        "lookup",
        answer("8.8.8.8", location={**answer("x")["location"], "country": None}),
    ),
    "location.city a number": (
        "lookup",
        answer("8.8.8.8", location={**answer("x")["location"], "city": 1}),
    ),
    "location.latitude a string": (
        "lookup",
        answer("8.8.8.8", location={**answer("x")["location"], "latitude": "48.2"}),
    ),
    "asn.asn a numeric string": (
        "lookup",
        answer("8.8.8.8", asn={**answer("x")["asn"], "asn": "9009"}),
    ),
    "asn.asn a bool": ("lookup", answer("8.8.8.8", asn={**answer("x")["asn"], "asn": True})),
    "abuse.validated a string": (
        "lookup",
        answer("8.8.8.8", abuse={**PAID["abuse"], "validated": "yes"}),
    ),
    "hosted_domains.total a string": ("lookup", answer("8.8.8.8", hosted_domains={"total": "4"})),
    "reverse_ip.total a string": ("lookup", answer("8.8.8.8", reverse_ip={"total": "4"})),
    "reverse_ip without total": ("lookup", answer("8.8.8.8", reverse_ip={"domains": []})),
    "reverse_ip.domains holding a number": (
        "lookup",
        answer("8.8.8.8", reverse_ip={"total": 1, "domains": [1]}),
    ),
    "reverse_ip an array": ("lookup", answer("8.8.8.8", reverse_ip=[])),
    "my_ip's ip null": ("my_ip", answer("8.8.8.8", ip=None)),
    "an AS's asn a string": ("lookup_asn", {**ASN, "asn": "9009"}),
    "an AS's prefix row missing a member": (
        "lookup_asn",
        {**ASN, "prefixes": [{"prefix": "146.70.0.0/16"}]},
    ),
    "an AS's whois value a number": ("lookup_asn", {**ASN, "whois": {"as_name": 1}}),
    "an AS's other origins of strings": (
        "lookup_asn",
        {**ASN, "prefixes": [{**ASN["prefixes"][0], "other_origins": ["174"]}]},
    ),
    "a domain's has_a a string": ("lookup_domain", {**DOMAIN, "has_a": "true"}),
    "a domain's cap_reached a string": ("lookup_domain", {**DOMAIN, "cap_reached": "false"}),
    "a domain's dns missing a type": (
        "lookup_domain",
        {**DOMAIN, "dns": {k: v for k, v in DOMAIN["dns"].items() if k != "mx"}},
    ),
    "a domain's hosting entry without its asn": (
        "lookup_domain",
        {**DOMAIN, "hosting": [{"ip": "192.0.2.10"}]},
    ),
    "a domain's hosting asn a string": (
        "lookup_domain",
        {**DOMAIN, "hosting": [{"ip": "192.0.2.10", "asn": "64496"}]},
    ),
    "a domain's hosting holding null": ("lookup_domain", {**DOMAIN, "hosting": [None]}),
    "a domain's cohosted_domains total a string": (
        "lookup_domain",
        {**DOMAIN, "cohosted_domains": {**DOMAIN["cohosted_domains"], "total": "3"}},
    ),
    "a domain's cohosted_domains list null": (
        "lookup_domain",
        {**DOMAIN, "cohosted_domains": {**DOMAIN["cohosted_domains"], "domains": None}},
    ),
    "a domain's reverse_ip total a string": (
        "lookup_domain",
        {**DOMAIN, "reverse_ip": {**DOMAIN["reverse_ip"], "total": "3"}},
    ),
    "a domain's reverse_ip without its ip": (
        "lookup_domain",
        {**DOMAIN, "reverse_ip": {"total": 3, "domains": []}},
    ),
    "a domain's reverse_ip list null": (
        "lookup_domain",
        {**DOMAIN, "reverse_ip": {**DOMAIN["reverse_ip"], "domains": None}},
    ),
    "a domain's reverse_ns without domains": (
        "lookup_domain",
        {**DOMAIN, "reverse_ns": {"total": 0}},
    ),
    "a domain's reverse_ns total a string": (
        "lookup_domain",
        {**DOMAIN, "reverse_ns": {**DOMAIN["reverse_ns"], "total": "0"}},
    ),
    "a domain's reverse_mx without total": (
        "lookup_domain",
        {**DOMAIN, "reverse_mx": {"domains": []}},
    ),
    "a domain's reverse_mx holding a number": (
        "lookup_domain",
        {**DOMAIN, "reverse_mx": {"total": 1, "domains": [1]}},
    ),
    "a domain's company name a number": (
        "lookup_domain",
        {**DOMAIN, "company": {**DOMAIN["company"], "name": 1}},
    ),
    "a domain's company without its country": (
        "lookup_domain",
        {**DOMAIN, "company": {k: v for k, v in DOMAIN["company"].items() if k != "country"}},
    ),
    "a domain's ip_ranges domains a string": (
        "lookup_domain",
        {**DOMAIN, "ip_ranges": {**DOMAIN["ip_ranges"], "domains": "example.com"}},
    ),
    "a domain's ip_ranges domains an object": (
        "lookup_domain",
        {**DOMAIN, "ip_ranges": {**DOMAIN["ip_ranges"], "domains": {}}},
    ),
    "a domain's ip_ranges domains holding null": (
        "lookup_domain",
        {**DOMAIN, "ip_ranges": {**DOMAIN["ip_ranges"], "domains": [None]}},
    ),
    "a domain's ip_ranges domains entry without domain": (
        "lookup_domain",
        {**DOMAIN, "ip_ranges": {**DOMAIN["ip_ranges"], "domains": [{"total": 1, "ipv4": 256}]}},
    ),
    "a domain's ip_ranges domains entry without total": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "domains": [{"domain": "example.com", "ipv4": 256}],
            },
        },
    ),
    "a domain's ip_ranges domains entry without ipv4": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "domains": [{"domain": "example.com", "total": 1}],
            },
        },
    ),
    "a domain's ip_ranges domains entry total a string": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "domains": [{"domain": "example.com", "total": "x", "ipv4": 256}],
            },
        },
    ),
    "a domain's ip_ranges domains entry ipv4 a fraction": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "domains": [{"domain": "example.com", "total": 1, "ipv4": 1.5}],
            },
        },
    ),
    "a domain's ip_ranges domains entry domain a number": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "domains": [{"domain": 5, "total": 1, "ipv4": 256}],
            },
        },
    ),
    "a domain's ip_ranges range domain a number": (
        "lookup_domain",
        {
            **DOMAIN,
            "ip_ranges": {
                **DOMAIN["ip_ranges"],
                "ranges": [{**DOMAIN["ip_ranges"]["ranges"][0], "domain": 5}],
            },
        },
    ),
    "a domain's web without links": (
        "lookup_domain",
        {**DOMAIN, "web": {k: v for k, v in DOMAIN["web"].items() if k != "links"}},
    ),
    "a domain's web last_seen a number": (
        "lookup_domain",
        {**DOMAIN, "web": {**DOMAIN["web"], "last_seen": 20261118}},
    ),
    "a domain's redirects holding a number": (
        "lookup_domain",
        {**DOMAIN, "redirects": {"total": 1, "domains": [1]}},
    ),
    "a domain's backlinks without total": (
        "lookup_domain",
        {**DOMAIN, "backlinks": {"domains": []}},
    ),
    "the entitlement's quota a numeric string": (
        "my_entitlement",
        {**ENTITLEMENT, "usage": {**ENTITLEMENT["usage"], "quota": "5000000"}},
    ),
    "the entitlement's tier a number": (
        "my_entitlement",
        {**ENTITLEMENT, "plan": {"key": "max", "name": "Max", "tier": 1}},
    ),
    "the entitlement's plan name a number": (
        "my_entitlement",
        {**ENTITLEMENT, "plan": {"key": "max", "name": 1, "tier": "max"}},
    ),
    "the entitlement's plan name missing": (
        "my_entitlement",
        {**ENTITLEMENT, "plan": {"key": "max", "tier": "max"}},
    ),
    "the AS rank a numeric string": ("lookup_asn", {**ASN, "rank": "341"}),
    "the AS tier1 a string": ("lookup_asn", {**ASN, "tier1": "false"}),
    "the AS cap_reached a number": ("lookup_asn", {**ASN, "cap_reached": 1}),
    "the AS upstreams holding a string": ("lookup_asn", {**ASN, "upstreams": ["174"]}),
    "the AS downstreams holding null": ("lookup_asn", {**ASN, "downstreams": [None]}),
    "the AS hosted_domains without total": (
        "lookup_asn",
        {**ASN, "hosted_domains": {"domains": []}},
    ),
    "the AS reverse_asn without total": (
        "lookup_asn",
        {**ASN, "reverse_asn": {"domains": []}},
    ),
    "the AS reverse_asn total a string": (
        "lookup_asn",
        {**ASN, "reverse_asn": {**ASN["reverse_asn"], "total": "51759"}},
    ),
    "the entitlement's tier as a number": (
        "my_entitlement",
        {**ENTITLEMENT, "plan": {"key": "max", "name": "Max", "tier": 3}},
    ),
    "the entitlement's org_id not a UUID": ("my_entitlement", {**ENTITLEMENT, "org_id": "x"}),
    # A UUID of another type was a raw AttributeError out of the generated decoder, sent once
    # (through 3.4.0).
    **{
        f"the entitlement's org_id {kind}": ("my_entitlement", {**ENTITLEMENT, "org_id": value})
        for kind, value in (("a number", 5), ("a bool", True), ("a list", []), ("an object", {}))
    },
    "the entitlement's key ID a number": (
        "my_entitlement",
        {**ENTITLEMENT, "apikey": {**ENTITLEMENT["apikey"], "id": 5}},
    ),
    "the entitlement's key ID a list": (
        "my_entitlement",
        {**ENTITLEMENT, "apikey": {**ENTITLEMENT["apikey"], "id": ["a"]}},
    ),
    "the entitlement's window_start not RFC 3339": (
        "my_entitlement",
        {**ENTITLEMENT, "usage": {**ENTITLEMENT["usage"], "window_start": "2026-09-04"}},
    ),
    "the entitlement's hard_limit missing": (
        "my_entitlement",
        {
            **ENTITLEMENT,
            "usage": {k: v for k, v in ENTITLEMENT["usage"].items() if k != "hard_limit"},
        },
    ),
}


# The flags the free plan's answer leaves out, as a paid one's carries them: a present one of
# the wrong type is still the server's failure, whatever it is, a null included (the spec allows
# none).
MALFORMED.update(
    {
        f"{flag} {kind}": ("lookup", answer("8.8.8.8", **{flag: value}))
        for flag in LEFT_OUT_FLAGS
        for kind, value in (("null", None), ("a string", "false"), ("a number", 1))
    }
)


# The AS's `type` is the ninth, a `str` that the free plan's answer leaves out: one present of
# another type is the server's failure too, a null included.
MALFORMED.update(
    {
        f"the asn's type {kind}": (
            "lookup",
            answer("8.8.8.8", asn={**answer("x")["asn"], "type": value}),
        )
        for kind, value in (("null", None), ("a number", 1), ("a bool", False), ("a list", []))
    }
)


# `company` and `abuse` are objects the free plan's answer leaves out: one present is read whole,
# so a null, another type and an object without a member of its own that the spec requires are
# the server's failure.
MALFORMED.update(
    {
        f"{name} {kind}": ("lookup", answer("8.8.8.8", **{name: value}))
        for name in LEFT_OUT_OBJECTS
        for kind, value in (("null", None), ("a string", "x"), ("a list", []), ("a number", 1))
    }
)
MALFORMED.update(
    {
        f"{name} without its {member}": (
            "lookup",
            answer("8.8.8.8", **{name: {k: v for k, v in PAID[name].items() if k != member}}),
        )
        for name, member in (("company", "name"), ("company", "domain"), ("abuse", "email"))
    }
)
MALFORMED.update(
    {
        f"{name}.{member} {kind}": (
            "lookup",
            answer("8.8.8.8", **{name: {**PAID[name], member: v}}),
        )
        for name, member in (("company", "name"), ("company", "domain"), ("abuse", "email"))
        for kind, v in (("null", None), ("a number", 1))
    }
)


# Members the spec requires that keep a default, so a type built by hand without them still
# builds. A batch entry skips the generated decoder, so `to_result` alone must refuse them.
REQUIRED_WITH_A_DEFAULT: dict[str, dict[str, Any]] = {
    "the asn's country absent": answer(
        "8.8.8.8", asn={k: v for k, v in answer("x")["asn"].items() if k != "country"}
    ),
    "the asn's rpki_status absent": answer(
        "8.8.8.8", asn={k: v for k, v in answer("x")["asn"].items() if k != "rpki_status"}
    ),
    "the asn's rpki_status null": answer(
        "8.8.8.8", asn={**answer("x")["asn"], "rpki_status": None}
    ),
}


@pytest.mark.parametrize(
    "body", list(REQUIRED_WITH_A_DEFAULT.values()), ids=list(REQUIRED_WITH_A_DEFAULT)
)
def test_an_answer_without_a_required_member_that_has_a_default_is_refused(
    body: dict[str, Any],
) -> None:
    with pytest.raises((KeyError, ValueError)):
        to_result(body)


def _read_both_ways(make_client: ClientFactory, body: dict[str, Any]) -> list[Result]:
    """One served body, read by a lookup and by a batch entry."""
    stub = Lookups({body["ip"]: {"body": body}})
    client = make_client(transport=stub.transport, cache=False)
    found = [client.lookup(body["ip"]), client.lookup_batch([body["ip"]])[body["ip"]]]
    assert all(isinstance(result, Result) for result in found)
    return found


@pytest.mark.parametrize("flag", LEFT_OUT_FLAGS)
def test_an_answer_without_a_flag_it_may_leave_out_reads_it_absent_in_a_lookup_and_a_batch(
    make_client: ClientFactory, flag: str
) -> None:
    body = answer("8.8.8.8")
    assert flag not in body, "the free plan's answer leaves them out"

    for result in _read_both_ways(make_client, body):
        assert getattr(result, flag) is None, "absent, never false"
        assert flag not in result.raw
        assert result.flagged(flag) is False  # type: ignore[arg-type]


@pytest.mark.parametrize("flag", LEFT_OUT_FLAGS)
@pytest.mark.parametrize("served", [True, False])
def test_a_flag_an_answer_carries_reads_as_served(flag: str, served: bool) -> None:
    result = to_result(answer("8.8.8.8", **{flag: served}))
    assert getattr(result, flag) is served
    assert result.raw[flag] is served


@pytest.mark.parametrize("flag", LEFT_OUT_FLAGS)
@pytest.mark.parametrize("value", [None, "false", 0, 1, [], {}])
def test_a_flag_that_is_no_bool_is_refused_in_a_batch_entry_too(flag: str, value: Any) -> None:
    with pytest.raises(ValueError):
        to_result(answer("8.8.8.8", **{flag: value}))


def test_an_answer_without_the_asns_type_reads_it_absent_in_a_lookup_and_a_batch(
    make_client: ClientFactory,
) -> None:
    body = answer("8.8.8.8")
    assert "type" not in body["asn"], "the free plan's asn carries no type"

    for result in _read_both_ways(make_client, body):
        assert result.asn is not None
        assert result.asn.type is None, "absent, never an empty string"
        assert "type" not in result.raw["asn"]
        assert result.asn.name == body["asn"]["name"], "the rest of the asn reads as served"


@pytest.mark.parametrize("served", ["hosting", "isp", "business", ""])
def test_an_asn_type_an_answer_carries_reads_as_served(served: str) -> None:
    result = to_result(answer("8.8.8.8", asn={**answer("x")["asn"], "type": served}))
    assert result.asn is not None
    assert result.asn.type == served
    assert result.raw["asn"]["type"] == served


@pytest.mark.parametrize("value", [None, 0, 1, False, [], {}])
def test_an_asn_type_that_is_no_string_is_refused_in_a_batch_entry_too(value: Any) -> None:
    with pytest.raises(ValueError):
        to_result(answer("8.8.8.8", asn={**answer("x")["asn"], "type": value}))


def test_an_answer_without_company_and_abuse_reads_each_absent_in_a_lookup_and_a_batch(
    make_client: ClientFactory,
) -> None:
    body = answer("8.8.8.8")
    assert not {"company", "abuse"} & body.keys(), "the free plan's answer carries neither"

    for result in _read_both_ways(make_client, body):
        assert result.company is None, "absent, never an empty object"
        assert result.abuse is None
        assert not {"company", "abuse"} & result.raw.keys()
        assert result.hostname == body["hostname"], "the rest of the answer reads as served"


@pytest.mark.parametrize("name", LEFT_OUT_OBJECTS)
def test_a_company_and_an_abuse_an_answer_carries_read_as_served(name: str) -> None:
    result = to_result(answer("8.8.8.8", **{name: PAID[name]}))
    assert result.raw[name] == PAID[name]
    for member, value in PAID[name].items():
        assert getattr(getattr(result, name), member) == value


@pytest.mark.parametrize("name", LEFT_OUT_OBJECTS)
def test_a_company_and_an_abuse_served_empty_are_refused_for_the_members_they_must_carry(
    name: str,
) -> None:
    """Present, an object is read whole: `{}` lacks `name` and `domain`, `email`."""
    with pytest.raises(KeyError):
        to_result(answer("8.8.8.8", **{name: {}}))


def test_every_member_an_answer_may_leave_out_is_optional_and_a_null_is_refused() -> None:
    """Each of these reads None when absent: typed optional with a default of None, so a type built
    by hand names none of them, and a present null is still refused."""
    hints = typing.get_type_hints(Result)
    members = {f.name: f for f in dataclasses.fields(Result)}
    for flag in LEFT_OUT_FLAGS:
        assert hints[flag] == bool | None, flag
    assert hints["company"] == Company | None
    assert hints["abuse"] == AbuseContact | None
    assert hints["ispproxy"] == IspproxyDetail | None
    assert hints["place"] == PlaceDetail | None
    for name in (*LEFT_OUT_FLAGS, *LEFT_OUT_OBJECTS, "ispproxy", "place"):
        assert members[name].default is None, name
        assert not members[name].metadata.get("nullable"), name
        assert not _wire_required(members[name]), name
    asn = {f.name: f for f in dataclasses.fields(Asn)}["type"]
    assert typing.get_type_hints(Asn)["type"] == str | None
    assert asn.default is None and not asn.metadata.get("nullable")
    assert not _wire_required(asn)
    assert Asn(asn=0, name="", domain="", prefix="").type is None


def test_a_bogon_carries_every_member_an_answer_may_leave_out() -> None:
    """The bogon is the widest shape, so none of these reads absent there."""
    bogon = bogon_result("10.0.0.1")
    for flag in LEFT_OUT_FLAGS:
        assert getattr(bogon, flag) is False, flag
    assert bogon.company == Company(name="", domain="", type="", country="")
    assert bogon.abuse is not None and bogon.abuse.email == ""
    assert bogon.asn.type == ""
    assert bogon.ispproxy == IspproxyDetail()
    assert bogon.place == PlaceDetail()


def test_a_result_and_an_asn_built_by_hand_need_none_of_the_members_added_since_2_17() -> None:
    """`is_bot`, `bot`, `user_agent`, `is_ispproxy`, `ispproxy`, `is_place` and `place` are new, and
    the AS's `country` and `rpki_status` became required in the spec: building either type by hand
    without them still builds."""
    asn = Asn(asn=0, name="", domain="", type="", prefix="")
    assert (asn.country, asn.rpki_status) == (None, None)
    bogon = bogon_result("10.0.0.1")
    added = {"is_bot", "bot", "user_agent", "is_ispproxy", "ispproxy", "is_place", "place"}
    kept = {
        f.name: getattr(bogon, f.name) for f in dataclasses.fields(Result) if f.name not in added
    }
    built = Result(**kept)
    assert (built.is_bot, built.bot, built.user_agent) == (None, None, None)
    assert (built.is_ispproxy, built.ispproxy) == (None, None)
    assert (built.is_place, built.place) == (None, None)


@pytest.mark.parametrize("case", list(MALFORMED.values()), ids=list(MALFORMED))
def test_a_member_sent_as_null_or_the_wrong_type_is_the_servers_failure(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, case: tuple[str, dict[str, Any]]
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    name, body = case
    path, send = CALLS[name]
    stub = Stub({path: {"body": body}})
    client = make_client(transport=stub.transport, cache=False, retries=2)

    with pytest.raises(InternetDataError) as caught:
        send(client)

    assert (caught.value.kind, caught.value.status) == ("server_error", 200), repr(caught.value)
    assert len(stub.requests) == 3


# Each of these is the spec's own: an optional member sent as null is absent, a detail
# object is `{}` under a false flag, and JSON does not tell 48 from 48.0.
READABLE: dict[str, tuple[str, dict[str, Any], Callable[[Any], bool]]] = {
    "a whole latitude": (
        "lookup",
        answer("8.8.8.8", location={**answer("x")["location"], "latitude": 48}),
        lambda result: result.location.latitude == 48.0,
    ),
    "an empty detail": (
        "lookup",
        answer("8.8.8.8", is_vpn=False, vpn={}),
        lambda result: result.vpn is not None and result.vpn.provider is None,
    ),
    # The spec requires no member of a detail object, so neither does the client.
    "a detail with some members": (
        "lookup",
        answer("8.8.8.8", is_vpn=True, vpn={"provider": "x"}),
        lambda result: result.vpn.provider == "x" and result.vpn.confidence is None,
    ),
    "a member this spec predates": (
        "lookup",
        answer("8.8.8.8", is_new=True),
        lambda result: result.raw["is_new"] is True,
    ),
    "an ISP proxy served in full": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8"},
        lambda result: (
            result.is_ispproxy is True
            and result.ispproxy
            == IspproxyDetail(
                provider="proxyco",
                provider_name="ProxyCo",
                first_seen="2026-09-05",
                last_seen="2026-11-20",
                confidence="medium",
            )
        ),
    ),
    "an ISP proxy's confidence the API adds later": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "ispproxy": {**EVERY_DETAIL["ispproxy"], "confidence": "certain"},
        },
        lambda result: result.ispproxy.confidence == "certain",
    ),
    "an empty ISP proxy under a false flag": (
        "lookup",
        {**PAID, "ip": "8.8.8.8", "is_ispproxy": False, "ispproxy": {}},
        lambda result: result.is_ispproxy is False and result.ispproxy == IspproxyDetail(),
    ),
    "a place served in full": (
        "lookup",
        {**EVERY_DETAIL, "ip": "8.8.8.8"},
        lambda result: (
            result.is_place is True
            and result.place
            == PlaceDetail(
                category="airport",
                name="London Heathrow Airport",
                brand="Heathrow Airport Holdings",
                latitude=51.472,
                longitude=-0.46145,
                city="London",
                country="GB",
                iata="LHR",
                confidence="medium",
                coord_precision="place",
                region="England",
            )
        ),
    ),
    "a place with a null point": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "place": {**EVERY_DETAIL["place"], "latitude": None, "longitude": None},
        },
        lambda result: (
            result.place.latitude is None
            and result.place.longitude is None
            and result.place.category == "airport"
            and result.raw["place"]["latitude"] is None
        ),
    ),
    "a place with no point": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "place": {
                key: value
                for key, value in EVERY_DETAIL["place"].items()
                if key not in ("latitude", "longitude")
            },
        },
        lambda result: result.place.latitude is None and result.place.longitude is None,
    ),
    "a place at the equator and the meridian": (
        "lookup",
        {
            **EVERY_DETAIL,
            "ip": "8.8.8.8",
            "place": {**EVERY_DETAIL["place"], "latitude": 0, "longitude": 0.0},
        },
        lambda result: (
            result.place.latitude == 0.0
            and result.place.longitude == 0.0
            and isinstance(result.place.latitude, float)
        ),
    ),
    "an empty place under a false flag": (
        "lookup",
        {**PAID, "ip": "8.8.8.8", "is_place": False, "place": {}},
        lambda result: result.is_place is False and result.place == PlaceDetail(),
    ),
    "an expiring key": (
        "my_entitlement",
        {**ENTITLEMENT, "apikey": {**ENTITLEMENT["apikey"], "expires": "2027-01-01t00:00:00z"}},
        lambda ent: ent.apikey.expires == datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC),
    ),
    "a usage window in lowercase": (
        "my_entitlement",
        {
            **ENTITLEMENT,
            "usage": {
                **ENTITLEMENT["usage"],
                "window_start": "2026-09-04t07:00:00z",
                "window_end": "2026-10-04t07:00:00z",
            },
        },
        lambda ent: (
            ent.usage.window_start == datetime.datetime(2026, 9, 4, 7, tzinfo=datetime.UTC)
            and ent.usage.window_end == datetime.datetime(2026, 10, 4, 7, tzinfo=datetime.UTC)
        ),
    ),
}


@pytest.mark.parametrize("case", list(READABLE.values()), ids=list(READABLE))
def test_what_the_spec_allows_reads_as_an_answer(
    make_client: ClientFactory, case: tuple[str, dict[str, Any], Callable[[Any], bool]]
) -> None:
    name, body, holds = case
    path, send = CALLS[name]
    client = make_client(transport=Stub({path: {"body": body}}).transport)

    assert holds(send(client))


ENTRIES: dict[str, Any] = {
    "null": None,
    "a string": "x",
    "a list": [],
    "an empty object": {},
    "ip null": answer("8.8.8.8", ip=None),
    "is_tor a string": answer("8.8.8.8", is_tor="yes"),
}


@pytest.mark.parametrize("entry", list(ENTRIES.values()), ids=list(ENTRIES))
def test_a_batch_entry_it_cannot_read_is_that_addresss_error_alone(
    make_client: ClientFactory, entry: Any
) -> None:
    body = {"results": {"8.8.8.8": entry, "1.1.1.1": answer("1.1.1.1")}}
    stub = Stub({"/batch": {"raw": json.dumps(body).encode()}})
    client = make_client(transport=stub.transport, cache=False, retries=2)

    answers = client.lookup_batch(["8.8.8.8", "1.1.1.1"])

    failed = answers["8.8.8.8"]
    assert isinstance(failed, InternetDataError), repr(failed)
    assert (failed.kind, failed.status) == ("server_error", 200)
    assert isinstance(answers["1.1.1.1"], Result)
    assert stub.paths() == ["/batch"]


@pytest.mark.parametrize(
    "body",
    ["<html>502</html>", "", "null", "[]", "{}", '{"results": null}', '{"results": []}'],
    ids=["HTML", "empty", "null", "a list", "neither map", "results null", "results a list"],
)
def test_a_batch_answer_holding_neither_map_fails_its_chunk_retried(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    stub = Stub({"/batch": {"raw": body.encode()}})
    client = make_client(transport=stub.transport, cache=False, retries=2)

    answers = client.lookup_batch(["8.8.8.8", "1.1.1.1"])

    for ip in ("8.8.8.8", "1.1.1.1"):
        failed = answers[ip]
        assert isinstance(failed, InternetDataError), f"{ip}: {failed!r}"
        assert (failed.kind, failed.status) == ("server_error", 200), repr(failed)
    assert stub.paths() == ["/batch"] * 3


def test_a_batch_entry_missing_from_the_answer_is_reported_not_lost(
    make_client: ClientFactory,
) -> None:
    stub = Stub({"/batch": {"body": {"results": {"1.1.1.1": answer("1.1.1.1")}, "errors": {}}}})
    client = make_client(transport=stub.transport, cache=False)

    answers = client.lookup_batch(["8.8.8.8", "1.1.1.1"])

    missing = answers["8.8.8.8"]
    assert isinstance(missing, InternetDataError) and missing.kind == "server_error"
    assert isinstance(answers["1.1.1.1"], Result)


# Each hand-written lookup type beside the generated model of the same spec schema.
LOOKUP_MODELS = {
    "Result": "lookup_response.LookupResponse",
    "PlaceDetail": "place_detail.PlaceDetail",
    "AsnHostedDomains": "asn_hosted_domains.AsnHostedDomains",
    "ClassDetail": "class_detail.ClassDetail",
    "ProxyDetail": "proxy_detail.ProxyDetail",
    "PubproxyDetail": "pubproxy_detail.PubproxyDetail",
    "CarrierDetail": "carrier_detail.CarrierDetail",
    "SatelliteDetail": "satellite_detail.SatelliteDetail",
    "SshDetail": "ssh_detail.SshDetail",
    "SmtpDetail": "smtp_detail.SmtpDetail",
    "WebDetail": "web_detail.WebDetail",
    "DnsResolverDetail": "dns_resolver_detail.DnsResolverDetail",
    "BitTorrentDetail": "bit_torrent_detail.BitTorrentDetail",
    "BotDetail": "bot_detail.BotDetail",
    "IspproxyDetail": "ispproxy_detail.IspproxyDetail",
    "UserAgentVerdict": "user_agent_verdict.UserAgentVerdict",
    "Location": "location.Location",
    "Asn": "asn.Asn",
    "Company": "company.Company",
    "AbuseContact": "abuse_contact.AbuseContact",
    "Whois": "whois.Whois",
    "Rwhois": "rwhois.Rwhois",
    "ReverseIp": "reverse_ip.ReverseIp",
    "HostedDomains": "hosted_domains.HostedDomains",
    "ReverseAsn": "reverse_asn.ReverseAsn",
    "AsnResult": "asn_lookup_response.AsnLookupResponse",
    "AsnPrefix": "asn_prefix.AsnPrefix",
    "DomainResult": "domain_lookup_response.DomainLookupResponse",
    "DomainDns": "domain_dns.DomainDns",
    "DnsAddressRecord": "dns_address_record.DnsAddressRecord",
    "DnsMxRecord": "dns_mx_record.DnsMxRecord",
    "DnsNsRecord": "dns_ns_record.DnsNsRecord",
    "DnsCnameRecord": "dns_cname_record.DnsCnameRecord",
    "DomainIpRanges": "domain_ip_ranges.DomainIpRanges",
    "DomainIpRange": "domain_ip_range.DomainIpRange",
    "DomainIpRangesDomain": "domain_ip_ranges_domain.DomainIpRangesDomain",
    "DisposableDetail": "disposable_detail.DisposableDetail",
    "DomainHost": "domain_host.DomainHost",
    "DomainReverseIp": "domain_reverse_ip.DomainReverseIp",
    "CohostedDomains": "cohosted_domains.CohostedDomains",
    "DomainReverseNs": "domain_reverse_ns.DomainReverseNs",
    "DomainReverseMx": "domain_reverse_mx.DomainReverseMx",
    "DomainCompany": "domain_company.DomainCompany",
    "DomainWeb": "domain_web.DomainWeb",
    "DomainWebLinks": "domain_web_links.DomainWebLinks",
    "DomainRedirects": "domain_redirects.DomainRedirects",
    "DomainBacklinks": "domain_backlinks.DomainBacklinks",
    "Entitlement": "entitlement.Entitlement",
    "EntitlementApikey": "entitlement_apikey.EntitlementApikey",
    "EntitlementPlan": "entitlement_plan.EntitlementPlan",
    "EntitlementUsage": "entitlement_usage.EntitlementUsage",
}


# A batch's envelope and its entries' errors are read by `_core.batch_answers`, into no type.
READ_WITHOUT_A_TYPE = {"BatchLookupResponse", "BatchLookupError"}


def test_every_schema_a_lookup_answer_reaches_has_its_lookup_model() -> None:
    """The list the pins below run over, held to the spec's `$ref`s: a schema a re-pin adds is
    checked by nothing until it has its row."""
    typed = {model.split(".")[1] for model in LOOKUP_MODELS.values()}
    reached = answered_schemas(pinned_spec(), LOOKUP_OPERATIONS)
    assert reached - typed - READ_WITHOUT_A_TYPE == set()


@pytest.mark.parametrize("name", LOOKUP_MODELS)
def test_every_member_the_pinned_spec_serves_is_on_the_lookup_model(name: str) -> None:
    """The staleness pin on the hand-written lookup types, as on the database ones: a member
    a re-pin adds reaches the generated model and `raw`, and this turns red until the typed
    one has it. A member with no default is one the spec requires, which is what `_record`
    reads it as."""
    module, cls = LOOKUP_MODELS[name].split(".")
    wire = getattr(importlib.import_module(f"internetdata._generated.models.{module}"), cls)
    ours = getattr(internetdata, name)
    served = {f.name.rstrip("_"): f for f in attrs.fields(wire)}
    served.pop("additional_properties")
    modeled = {f.name: f for f in dataclasses.fields(ours)}
    modeled.pop("raw", None)

    assert set(served) == set(modeled), f"{name} and the spec disagree on its members"
    required = {key for key, f in served.items() if f.default is attrs.NOTHING}
    assert required == {key for key, f in modeled.items() if _wire_required(f)}, (
        f"{name}: what the spec requires is not what the model requires"
    )


def test_the_tier_vocabulary_is_the_pinned_specs() -> None:
    assert sorted(get_args(EntitlementPlanTier)) == sorted(m.value for m in WireEntitlementPlanTier)


def test_no_lookup_type_carries_a_mutable_list() -> None:
    """Frozen is not enough where a member is a list: the cache hands the same answer to
    every later caller of its address."""
    for name in LOOKUP_MODELS:
        for member in dataclasses.fields(getattr(internetdata, name)):
            assert not re.search(r"\blist\[", str(member.type)), f"{name}.{member.name}"


# The seen days spec 2026.11.23 gives `format: date`. Each comes back as the string served,
# and only an RFC 3339 full-date on a day its month has reads: anything else is the server's
# failure, as a member of the wrong type is.
NOT_A_DAY = [
    "x",
    "",
    "tomorrow",
    "2026-02-30",
    "2026-13-01",
    "2026-11-5",
    " 2026-11-05",
    "2026-11-05\n",
    "2026-11-05T00:00:00Z",
    "20261105",
    "2026-W45-4",
    "2026-11-0٥",
]


def _with_day(day: str) -> dict[str, tuple[str, dict[str, Any]]]:
    return {
        "hosting.last_seen": (
            "lookup",
            {**PAID, "ip": "8.8.8.8", "hosting": {**PAID["hosting"], "last_seen": day}},
        ),
        "web[0].first_seen": (
            "lookup",
            {**PAID, "ip": "8.8.8.8", "web": [{**PAID["web"][0], "first_seen": day}]},
        ),
        "bittorrent.last_seen": (
            "lookup",
            {**PAID, "ip": "8.8.8.8", "bittorrent": {**PAID["bittorrent"], "last_seen": day}},
        ),
        "ispproxy.first_seen": (
            "lookup",
            {
                **EVERY_DETAIL,
                "ip": "8.8.8.8",
                "ispproxy": {**EVERY_DETAIL["ispproxy"], "first_seen": day},
            },
        ),
        "ispproxy.last_seen": (
            "lookup",
            {
                **EVERY_DETAIL,
                "ip": "8.8.8.8",
                "ispproxy": {**EVERY_DETAIL["ispproxy"], "last_seen": day},
            },
        ),
        "prefixes[0].first_seen": (
            "lookup_asn",
            {**ASN, "prefixes": [{**ASN["prefixes"][0], "first_seen": day}]},
        ),
        "dns.mx[0].last_seen": (
            "lookup_domain",
            {
                **DOMAIN,
                "dns": {**DOMAIN["dns"], "mx": [{**DOMAIN["dns"]["mx"][0], "last_seen": day}]},
            },
        ),
    }


SEEN_DAY_MEMBERS = list(_with_day("2026-11-05"))


@pytest.mark.parametrize("day", NOT_A_DAY)
@pytest.mark.parametrize("where", SEEN_DAY_MEMBERS)
def test_a_seen_day_that_is_no_full_date_is_the_servers_failure(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, where: str, day: str
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    name, body = _with_day(day)[where]
    path, send = CALLS[name]
    stub = Stub({path: {"body": body}})
    client = make_client(transport=stub.transport, cache=False, retries=2)

    with pytest.raises(InternetDataError) as caught:
        send(client)

    assert (caught.value.kind, caught.value.status) == ("server_error", 200), repr(caught.value)
    assert len(stub.requests) == 3


@pytest.mark.parametrize("where", SEEN_DAY_MEMBERS)
def test_a_seen_day_comes_back_as_the_string_served(make_client: ClientFactory, where: str) -> None:
    name, body = _with_day("2024-02-29")[where]
    path, send = CALLS[name]
    client = make_client(transport=Stub({path: {"body": body}}).transport)

    result = send(client)

    assert "2024-02-29" in repr(result)
    assert "datetime.date" not in repr(result)


def test_a_batch_entry_with_a_seen_day_that_is_no_full_date_is_that_addresss_error_alone(
    make_client: ClientFactory,
) -> None:
    bad = {**PAID, "ip": "8.8.8.8", "hosting": {**PAID["hosting"], "last_seen": "2026-11-5"}}
    body = {"results": {"8.8.8.8": bad, "1.1.1.1": answer("1.1.1.1")}}
    stub = Stub({"/batch": {"raw": json.dumps(body).encode()}})
    client = make_client(transport=stub.transport, cache=False, retries=2)

    answers = client.lookup_batch(["8.8.8.8", "1.1.1.1"])

    failed = answers["8.8.8.8"]
    assert isinstance(failed, InternetDataError), repr(failed)
    assert (failed.kind, failed.status) == ("server_error", 200)
    assert isinstance(answers["1.1.1.1"], Result)


def test_the_domains_an_organizations_ranges_are_listed_under_read_back(
    make_client: ClientFactory,
) -> None:
    listed: dict[str, Any] = {
        "domain": "example.com",
        "redirects_to": "",
        "total": 3,
        "ipv4": 768,
        "domains": [
            {"domain": "example.com", "total": 2, "ipv4": 512},
            {"domain": "example.org", "total": 1, "ipv4": 256},
        ],
        "ranges": [
            {
                "range": "192.0.2.0/24",
                "name": "EXAMPLE-NET",
                "country": "US",
                "domain": "example.com",
            },
            {"range": "198.51.100.0/24", "name": "EXAMPLE-TWO", "country": "US"},
            {
                "range": "203.0.113.0/24",
                "name": "EXAMPLE-THREE",
                "country": "GB",
                "domain": "example.org",
            },
        ],
    }
    path, send = CALLS["lookup_domain"]
    client = make_client(
        transport=Stub({path: {"body": {**DOMAIN, "ip_ranges": listed}}}).transport
    )

    ranges = send(client).ip_ranges

    assert ranges is not None
    assert (ranges.domain, ranges.total, ranges.ipv4) == ("example.com", 3, 768)
    assert ranges.domains == (
        DomainIpRangesDomain(domain="example.com", total=2, ipv4=512),
        DomainIpRangesDomain(domain="example.org", total=1, ipv4=256),
    )
    assert [r.domain for r in ranges.ranges] == ["example.com", None, "example.org"]
    assert [r.range for r in ranges.ranges] == [r["range"] for r in listed["ranges"]]


def test_the_domains_an_organizations_ranges_are_listed_under_read_absent_when_left_out(
    make_client: ClientFactory,
) -> None:
    left_out = copy.deepcopy(DOMAIN)
    del left_out["ip_ranges"]["domains"]
    for listed in left_out["ip_ranges"]["ranges"]:
        del listed["domain"]
    path, send = CALLS["lookup_domain"]
    client = make_client(transport=Stub({path: {"body": left_out}}).transport)

    ranges = send(client).ip_ranges

    assert ranges is not None
    assert ranges.domains is None, "absent, never an empty tuple"
    assert [r.domain for r in ranges.ranges] == [None, None], "absent, never an empty string"


def test_ip_ranges_built_by_hand_need_neither_domains_nor_a_range_domain() -> None:
    """`domains` and a range's `domain` came in a minor: building either type without them
    still builds."""
    one = DomainIpRange(range="192.0.2.0/24", name="EXAMPLE-NET", country="US")
    listed = DomainIpRanges(domain="example.com", redirects_to="", total=1, ipv4=256, ranges=(one,))
    assert (one.domain, listed.domains) == (None, None)


def test_the_domains_web_last_seen_may_be_empty(make_client: ClientFactory) -> None:
    """It stays a plain string in the spec: empty when the crawl holds no page."""
    body = {**DOMAIN, "web": {**DOMAIN["web"], "last_seen": ""}}
    path, send = CALLS["lookup_domain"]
    client = make_client(transport=Stub({path: {"body": body}}).transport)

    assert send(client).web.last_seen == ""


@pytest.mark.parametrize("name", LOOKUP_MODELS)
def test_every_day_the_pinned_spec_types_as_a_date_is_checked_as_one(name: str) -> None:
    """The staleness pin on the seen days: a `format: date` member a re-pin adds to a lookup
    type turns this red until the model checks its form."""
    schema = pinned_spec()["components"]["schemas"][LOOKUP_MODELS[name].split(".")[1]]
    dated = {
        member
        for member, prop in schema.get("properties", {}).items()
        if prop.get("format") == "date"
    }
    checked = {
        f.name for f in dataclasses.fields(getattr(internetdata, name)) if f.metadata.get("day")
    }
    assert checked == dated, f"{name}: the days the spec types are not the days the model checks"


@pytest.mark.parametrize("name", LOOKUP_MODELS)
def test_every_null_the_pinned_spec_allows_is_the_one_the_model_reads(name: str) -> None:
    """A null is refused but where the spec types the member nullable, so a re-pin that changes
    which those are turns this red until the model says the same."""
    schema = pinned_spec()["components"]["schemas"][LOOKUP_MODELS[name].split(".")[1]]
    allowed = {
        member for member, prop in schema.get("properties", {}).items() if prop.get("nullable")
    }
    read = {
        f.name
        for f in dataclasses.fields(getattr(internetdata, name))
        if f.metadata.get("nullable")
    }
    assert read == allowed, f"{name}: the nulls the spec allows are not the nulls the model reads"
