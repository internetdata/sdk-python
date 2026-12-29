"""The middleware half of the shared conformance corpus, plus the Python-specific
parts of it.

The corpus is language-neutral JSON and this SDK's `Result` already uses the wire's
own names, so a condition needs no translation here at all, a path such as
``location.city`` included.
"""

from __future__ import annotations

import asyncio
import dataclasses
import decimal
import fractions
import http.server
import json
import logging
import math
import re
import threading
import time
from collections.abc import Callable
from typing import Any, Self
from urllib.parse import unquote

import httpx
import pytest
from helpers import LEFT_OUT_FLAGS, TESTDATA, Lookups, SlowBody

from internetdata import AsyncInternetData, CappedAnswerError, InternetData, InternetDataError
from internetdata.middleware import (
    AsyncCore,
    Core,
    Guard,
    Lookup,
    Options,
    RequestView,
    Selectors,
    bind_selectors,
    matches,
    missing_members,
)
from internetdata.models import Result, to_result

MIDDLEWARE = TESTDATA["middleware"]
# Served answers from the lookup corpus: the free plan's, and a paid plan's.
ANSWERS: dict[str, dict[str, Any]] = {case["name"]: case["body"] for case in TESTDATA["lookup"]}
FREE = ANSWERS["free-answer"]
PAID = ANSWERS["paid-full-shape"]
PUBLIC_IP = PAID["ip"]


def _result_for(case: dict[str, Any]) -> Result:
    if "bogon" in case:
        # Answered locally, so this needs no transport and pins the synthesized shape
        # rather than a fixture's idea of it.
        return InternetData().lookup(case["bogon"])
    return to_result(case["body"])


@pytest.mark.parametrize("case", MIDDLEWARE["conditions"], ids=lambda c: c["name"])
def test_corpus_conditions(case: dict[str, Any]) -> None:
    result = _result_for(case)
    assert matches(case["condition"], result) is case["expect"]["blocked"], case["why"]
    assert sorted(missing_members(case["condition"], result)) == sorted(
        case["expect"]["missing"]
    ), case["why"]


@pytest.mark.parametrize("case", MIDDLEWARE["invalidConditions"], ids=lambda c: c["name"])
def test_corpus_refuses_a_condition_that_constrains_nothing(case: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="constrains nothing"):
        Core(Options(block_condition=case["condition"]), lambda _: PUBLIC_IP)


@pytest.mark.parametrize("condition", [[], ()], ids=["a list", "a tuple"])
def test_an_empty_list_of_conditions_is_refused_where_the_middleware_is_built(
    condition: Any,
) -> None:
    """`[]` built and blocked nothing, while `[[]]`, `{}` and `[{}]` were refused (through
    3.4.0); `()` is refused too. `None`, no condition, stays valid."""
    builds: list[Callable[[], object]] = [
        lambda: Core(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: AsyncCore(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: Guard(condition),
    ]
    for build in builds:
        with pytest.raises(ValueError, match="blocks nothing") as caught:
            build()
        assert "block_condition" in str(caught.value) and "None" in str(caught.value)
        assert "block every request" not in str(caught.value)

    assert Core(Options(block_condition=None), lambda _: PUBLIC_IP).blocking is False


@pytest.mark.parametrize(
    "condition",
    ["is_vpn", ["is_vpn"], [{"is_vpn": True}, "is_tor"], ({"is_vpn": True}, 1), 7],
    ids=["a str", "a list of str", "a list with a str", "a tuple with an int", "an int"],
)
def test_a_condition_that_is_no_mapping_is_refused_where_the_middleware_is_built(
    condition: Any,
) -> None:
    """Each built, and then raised AttributeError on every request it judged (through 3.4.0)."""
    builds: list[Callable[[], object]] = [
        lambda: Core(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: AsyncCore(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: Guard(condition),
    ]
    for build in builds:
        with pytest.raises(TypeError, match="mapping of members"):
            build()


def _bounded(limit: Any, side: str = "gte") -> dict[str, Any]:
    return {"asn": {"asn": {side: limit}}}


# A condition, and what its refusal says.
UNUSABLE_TERMS: dict[str, tuple[Any, str]] = {
    **{
        f"{side} NaN": (_bounded(math.nan, side), f"asn.asn.{side} must be a number, not NaN")
        for side in ("gte", "gt", "lte", "lt")
    },
    "a Decimal NaN limit": (_bounded(decimal.Decimal("NaN")), "gte must be a number, not NaN"),
    "a NaN beside a number": (
        {"asn": {"asn": {"gte": 1, "lt": math.nan}}},
        "asn.asn.lt must be a number, not NaN",
    ),
    "a numeral limit": (_bounded("5"), "asn.asn.gte must be a number, not str"),
    "a list limit": (_bounded([1], "lte"), "asn.asn.lte must be a number, not list"),
    "a dict limit": (_bounded({}), "asn.asn.gte must be a number, not dict"),
    "a bool limit": (_bounded(True, "gt"), "asn.asn.gt must be a number, not bool"),
    "an object limit": (_bounded(object(), "lt"), "asn.asn.lt must be a number, not object"),
    "a NaN limit among any-of bounds": (
        {"asn": {"asn": [{"lt": 5}, {"gte": math.nan}]}},
        "asn.asn.gte must be a number, not NaN",
    ),
    "a NaN limit in the second of a list of conditions": (
        [{"is_vpn": True}, _bounded(math.nan)],
        "asn.asn.gte must be a number, not NaN",
    ),
    "a NaN term": ({"asn": {"asn": math.nan}}, "asn.asn is NaN"),
    "a NaN term among any-of": ({"asn": {"asn": [3, math.nan]}}, "asn.asn is NaN"),
}


@pytest.mark.parametrize("condition,refusal", UNUSABLE_TERMS.values(), ids=list(UNUSABLE_TERMS))
def test_a_term_no_answer_can_be_compared_with_is_refused_where_the_middleware_is_built(
    condition: Any, refusal: str
) -> None:
    builds: list[Callable[[], object]] = [
        lambda: Core(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: AsyncCore(Options(block_condition=condition), lambda _: PUBLIC_IP),
        lambda: Guard(condition),
    ]
    for build in builds:
        with pytest.raises(ValueError, match=re.escape(refusal)):
            build()


def test_a_bound_with_real_limits_still_builds_and_blocks_by_the_answer() -> None:
    body = PAID
    assert body["asn"]["asn"] == 9009

    def blocked(want: Any) -> bool:
        core = _core(client=_serving(body), block_condition={"asn": {"asn": want}})
        lookup = core.evaluate(Req())
        assert lookup is not None and lookup.result is not None
        return lookup.blocked

    for held in (
        {"gte": 9009},
        {"gte": 1.5, "lt": 10000},
        {"gte": None, "lte": 9009},
        {"lt": math.inf},
        {"gte": decimal.Decimal(9009)},
        {"gte": fractions.Fraction(9009)},
    ):
        assert blocked(held) is True, held
    for failed in (
        {"gt": 9009},
        {"gte": None, "lt": 9009},
        {"gte": math.inf},
        [{"gte": 9010}, {"gt": None, "lt": 9009}],
    ):
        assert blocked(failed) is False, failed


@pytest.mark.parametrize(
    "unset", [{"asn": {"gte": None}}, {"type": None}, None], ids=["a bound", "a member", "None"]
)
def test_an_any_of_entry_with_no_term_matches_nothing(unset: Any) -> None:
    other: Any = {"type": "isp"} if isinstance(unset, dict) else "isp"
    want = [unset, other]
    condition = {"asn": want} if isinstance(unset, dict) else {"asn": {"type": want}}
    assert PAID["asn"]["type"] != "isp"
    lookup = _core(client=_serving(PAID), block_condition=condition).evaluate(Req())
    assert lookup is not None and lookup.blocked is False


def test_a_bound_with_no_limit_is_no_term() -> None:
    unset = {"gte": None, "lt": None}
    with pytest.raises(ValueError, match="constrains nothing"):
        _core(block_condition={"asn": {"asn": unset}})
    # Beside another term it is ignored, so a condition built from optional settings builds.
    core = _core(client=_serving(PAID), block_condition={"is_vpn": True, "asn": {"asn": unset}})
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.blocked is (PAID["is_vpn"] is True)


class Req:
    """The least a framework can offer, so the core is exercised without one."""

    def __init__(self, headers: dict[str, str] | None = None, ip: str = PUBLIC_IP) -> None:
        self.headers = {name.lower(): value for name, value in (headers or {}).items()}
        self.ip = ip


SELECTORS: Selectors[Req] = bind_selectors(
    lambda request: RequestView(
        header=lambda name: request.headers.get(name.lower()),
        framework_ip=lambda: request.ip,
    )
)


def _core(**options: Any) -> Core[Req]:
    return Core(Options(**options), SELECTORS.default)


def _serving(body: dict[str, Any], *, status: int = 200) -> InternetData:
    stub = Lookups({body.get("ip", PUBLIC_IP): {"body": body, "status": status}})
    return InternetData(cache=False, retries=0, transport=stub.transport)


def test_a_tuple_of_conditions_reads_as_any_of_like_a_list() -> None:
    """A tuple built and then raised AttributeError on every request it judged (through
    3.4.0)."""
    for served, blocked in ((True, True), (False, False)):
        core = _core(
            client=_serving({**PAID, "ip": PUBLIC_IP, "is_vpn": served}),
            block_condition=({"is_tor": True}, {"is_vpn": True}),
        )
        lookup = core.evaluate(Req())
        assert lookup is not None and lookup.blocked is blocked, served
        assert lookup.result is not None and lookup.result.is_vpn is served


def test_enriches_without_blocking_when_no_condition_is_configured() -> None:
    core = _core(client=_serving(FREE))
    lookup = core.evaluate(Req())
    assert lookup is not None
    assert lookup.blocked is False
    assert lookup.result is not None
    assert lookup.result.location.country == "AT"
    assert lookup.result.asn.asn == 9009
    assert lookup.result.is_vpn is None, "The free plan leaves is_vpn out, and absent is not false"
    assert lookup.ip == PUBLIC_IP


def test_a_country_condition_blocks_without_a_key_and_another_country_passes() -> None:
    blocking = _core(client=_serving(FREE), block_condition={"location": {"country": ["DE", "AT"]}})
    lookup = blocking.evaluate(Req())
    assert lookup is not None and lookup.blocked is True

    passing = _core(client=_serving(FREE), block_condition={"location": {"country": "DE"}})
    lookup = passing.evaluate(Req())
    assert lookup is not None and lookup.blocked is False


def test_a_network_type_condition_blocks_on_a_paid_answer_alone() -> None:
    """The AS's `type` is a paid answer's: the free plan's carries none, so the same condition
    never matches there, and the warning (below) names it."""
    condition = {"asn": {"type": "hosting"}}
    lookup = _core(client=_serving(PAID), block_condition=condition).evaluate(Req())
    assert lookup is not None and lookup.blocked is True

    lookup = _core(client=_serving(FREE), block_condition=condition).evaluate(Req())
    assert lookup is not None and lookup.blocked is False

    servers = _core(client=_serving(PAID), block_condition=[{"is_hosting": True}, {"is_cdn": True}])
    lookup = servers.evaluate(Req())
    assert lookup is not None and lookup.blocked is True


def test_a_bot_condition_blocks_a_bot_and_passes_an_address_that_is_none() -> None:
    """`is_bot` and `bot` are a paid answer's, so either can be a condition: a verified
    crawler blocks, a free answer, which carries neither, passes."""
    bot = ANSWERS["paid-bot"]
    blocking = _core(client=_serving(bot), block_condition={"is_bot": True})
    lookup = blocking.evaluate(Req(ip=bot["ip"]))
    assert lookup is not None and lookup.blocked is True
    assert lookup.result is not None and lookup.result.bot is not None
    assert lookup.result.bot.verified is True

    by_operator = _core(
        client=_serving(bot), block_condition={"bot": {"provider": "google", "verified": True}}
    )
    lookup = by_operator.evaluate(Req(ip=bot["ip"]))
    assert lookup is not None and lookup.blocked is True

    passing = _core(client=_serving(FREE), block_condition={"is_bot": True})
    lookup = passing.evaluate(Req())
    assert lookup is not None and lookup.blocked is False


def test_an_isp_proxy_condition_blocks_a_served_true_and_is_a_plan_gap_on_a_free_answer() -> None:
    """`is_ispproxy` and `ispproxy` are a paid answer's, as `is_dcproxy` is: a served true
    blocks, a served false passes, and the free answer, which carries neither, passes with the
    plan gap named once."""
    isp = ANSWERS["paid-every-detail"]
    blocking = _core(client=_serving(isp), block_condition={"is_ispproxy": True})
    lookup = blocking.evaluate(Req(ip=isp["ip"]))
    assert lookup is not None and lookup.blocked is True
    assert lookup.result is not None and lookup.result.is_ispproxy is True

    by_confidence = _core(
        client=_serving(isp), block_condition={"ispproxy": {"confidence": ["high", "medium"]}}
    )
    lookup = by_confidence.evaluate(Req(ip=isp["ip"]))
    assert lookup is not None and lookup.blocked is True

    served_false = _core(client=_serving(PAID), block_condition={"is_ispproxy": True})
    lookup = served_false.evaluate(Req())
    assert lookup is not None and lookup.blocked is False

    warnings: list[str] = []
    free = _core(
        client=_serving(FREE), block_condition={"is_ispproxy": True}, on_warn=warnings.append
    )
    lookup = free.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert lookup.result is not None and lookup.result.is_ispproxy is None
    assert [message.split(",")[0] for message in warnings] == ["block_condition names is_ispproxy"]

    by_object: list[str] = []
    gap = _core(
        client=_serving(FREE),
        block_condition={"ispproxy": {"confidence": "high"}},
        on_warn=by_object.append,
    )
    lookup = gap.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert [message.split(",")[0] for message in by_object] == ["block_condition names ispproxy"]


def test_a_proxy_match_condition_blocks_how_the_address_matched() -> None:
    """A condition tells a residential or mobile proxy seen at this address from one seen
    elsewhere in its IPv6 /64."""
    served = ANSWERS["paid-every-detail"]
    for condition, blocked in (
        ({"resproxy": {"match": "address"}}, True),
        ({"resproxy": {"match": "block"}}, False),
        ({"mobproxy": {"match": "block"}}, True),
    ):
        core = _core(client=_serving(served), block_condition=condition)
        lookup = core.evaluate(Req(ip=served["ip"]))
        assert lookup is not None and lookup.blocked is blocked, condition


def test_a_place_condition_blocks_a_served_place_and_is_a_plan_gap_on_a_free_answer() -> None:
    """`is_place` and `place` are a paid answer's: a served true blocks, a served false passes,
    and the free answer, which carries neither, passes with the plan gap named."""
    served = ANSWERS["paid-every-detail"]
    for condition in (
        {"is_place": True},
        {"place": {"category": "airport"}},
        {"place": {"category": ["hotel", "AIRPORT"], "iata": "lhr"}},
        {"place": {"latitude": {"gte": 51}}},
        {"place": {"region": "england", "coord_precision": "place"}},
    ):
        blocking = _core(client=_serving(served), block_condition=condition)
        lookup = blocking.evaluate(Req(ip=served["ip"]))
        assert lookup is not None and lookup.blocked is True, condition
        assert lookup.result is not None and lookup.result.is_place is True

    none = _core(
        client=_serving(PAID), block_condition=[{"is_place": True}, {"place": {"iata": "LHR"}}]
    )
    lookup = none.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert lookup.result is not None and lookup.result.is_place is False

    warnings: list[str] = []
    free = _core(client=_serving(FREE), block_condition={"is_place": True}, on_warn=warnings.append)
    lookup = free.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert lookup.result is not None and lookup.result.is_place is None
    assert [message.split(",")[0] for message in warnings] == ["block_condition names is_place"]

    by_object: list[str] = []
    gap = _core(
        client=_serving(FREE),
        block_condition={"place": {"category": "airport"}},
        on_warn=by_object.append,
    )
    lookup = gap.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert [message.split(",")[0] for message in by_object] == ["block_condition names place"]


def test_a_place_without_a_point_blocks_on_its_category_and_never_reads_a_point_of_zero() -> None:
    """A null point is None, so a bound on it never holds, not even `lte` 0, and the place's
    other members still match."""
    served = {
        **ANSWERS["paid-every-detail"],
        "place": {**ANSWERS["paid-every-detail"]["place"], "latitude": None, "longitude": None},
    }
    result = to_result(served)
    assert matches({"place": {"category": "airport"}}, result) is True
    assert matches({"is_place": True}, result) is True
    for bound in ({"lte": 0}, {"gte": 0}, {"gt": -1}, {"lt": 1}):
        assert matches({"place": {"latitude": bound}}, result) is False, bound
    assert missing_members({"place": {"category": "airport"}}, result) == []
    assert missing_members({"place": {"latitude": {"gte": 0}}}, result) == ["place.latitude"]


def test_skip_claims_the_request() -> None:
    core = _core(client=_serving(FREE), skip=lambda _: True)
    assert core.evaluate(Req()) is None


def test_fails_open_on_a_lookup_error_and_closed_only_when_asked() -> None:
    failing = _serving({"ip": PUBLIC_IP, "error": "boom"}, status=500)
    opened = _core(client=failing, block_condition={"is_vpn": True})
    lookup = opened.evaluate(Req())
    assert lookup is not None
    assert lookup.blocked is False
    assert isinstance(lookup.error, InternetDataError)
    assert lookup.result is None

    closed = _core(client=failing, block_condition={"is_vpn": True}, fail_closed=True)
    shut = closed.evaluate(Req())
    assert shut is not None and shut.blocked is True


CAPPED = MIDDLEWARE["capped"]
CAPPED_BODY: dict[str, Any] = CAPPED["body"]
CAPPED_EXPECT: dict[str, Any] = CAPPED["expect"]
CAPPED_LEVEL = getattr(logging, CAPPED_EXPECT["log"]["level"].upper())
CAPPED_INTERVAL: float = CAPPED_EXPECT["log"]["atMostPerSeconds"]


class Clock:
    """A timer the test moves."""

    def __init__(self) -> None:
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now


def _capped_core(clock: Clock | None = None, **options: Any) -> Core[Req]:
    client = _serving(CAPPED_BODY)
    return Core(
        Options(client=client, block_condition={"is_vpn": True}, **options),
        SELECTORS.default,
        timer=clock or Clock(),
    )


def _capped_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.levelno >= CAPPED_LEVEL]


def test_a_capped_lookup_is_a_failed_one_that_fails_open_with_nothing_attached() -> None:
    assert CAPPED_EXPECT["attached"] is False and CAPPED_EXPECT["failOpen"] == "next"
    lookup = _capped_core().evaluate(Req(ip=CAPPED_BODY["ip"]))

    assert lookup is not None
    assert lookup.blocked is False, "the request goes on"
    assert lookup.result is None, "nothing is attached"
    assert isinstance(lookup.error, CappedAnswerError)
    assert (lookup.error.kind, lookup.error.retryable) == ("quota_exceeded", False)
    assert lookup.error.result.cap_reached is True, "the basics are the error's"


def test_a_capped_lookup_is_refused_by_a_middleware_that_fails_closed() -> None:
    assert CAPPED_EXPECT["failClosed"] == "refuse"
    lookup = _capped_core(fail_closed=True).evaluate(Req(ip=CAPPED_BODY["ip"]))

    assert lookup is not None and lookup.blocked is True
    assert lookup.result is None and isinstance(lookup.error, CappedAnswerError)


def test_a_capped_lookup_is_never_retried_by_the_middleware() -> None:
    stub = Lookups({CAPPED_BODY["ip"]: {"body": CAPPED_BODY}})
    client = InternetData(cache=False, retries=5, transport=stub.transport)
    core: Core[Req] = Core(Options(client=client, retries=5), SELECTORS.default)

    lookup = core.evaluate(Req(ip=CAPPED_BODY["ip"]))

    assert lookup is not None and isinstance(lookup.error, CappedAnswerError)
    assert len(stub.calls) == 1


def test_a_capped_lookup_logs_an_error_naming_quota_exceeded_once_a_minute(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = Clock()
    core = _capped_core(clock)
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        for _ in range(25):
            core.evaluate(Req(ip=CAPPED_BODY["ip"]))
        found = _capped_records(caplog)
        assert len(found) == 1, "however many requests fail open"
        assert found[0].levelno == CAPPED_LEVEL
        assert CAPPED_EXPECT["log"]["names"] in found[0].getMessage()

        clock.now += CAPPED_INTERVAL - 0.01
        core.evaluate(Req(ip=CAPPED_BODY["ip"]))
        assert len(_capped_records(caplog)) == 1, "still inside the minute"

        clock.now += 0.02
        core.evaluate(Req(ip=CAPPED_BODY["ip"]))
        core.evaluate(Req(ip=CAPPED_BODY["ip"]))
        assert len(_capped_records(caplog)) == 2, "a minute on, once more"


def test_each_middleware_logs_a_capped_lookup_on_its_own_clock(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first, second = _capped_core(), _capped_core()
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        first.evaluate(Req(ip=CAPPED_BODY["ip"]))
        second.evaluate(Req(ip=CAPPED_BODY["ip"]))
        first.evaluate(Req(ip=CAPPED_BODY["ip"]))
    assert len(_capped_records(caplog)) == 2


def test_a_capped_lookup_logs_through_the_async_core_too(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def evaluate() -> list[Lookup | None]:
        stub = Lookups({CAPPED_BODY["ip"]: {"body": CAPPED_BODY}})
        async with AsyncInternetData(cache=False, retries=0, transport=stub.transport) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, block_condition={"is_vpn": True}), SELECTORS.default
            )
            return [await core.evaluate(Req(ip=CAPPED_BODY["ip"])) for _ in range(3)]

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        found = asyncio.run(evaluate())

    assert all(
        lookup is not None and lookup.blocked is False and lookup.result is None for lookup in found
    )
    assert len(_capped_records(caplog)) == 1
    assert CAPPED_EXPECT["log"]["names"] in _capped_records(caplog)[0].getMessage()


def test_a_lookup_that_fails_for_another_reason_logs_no_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    core = _core(client=_serving({"ip": PUBLIC_IP, "error": "boom"}, status=500))
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        lookup = core.evaluate(Req())
    assert lookup is not None and isinstance(lookup.error, InternetDataError)
    assert not isinstance(lookup.error, CappedAnswerError)
    assert _capped_records(caplog) == []


SPENT = MIDDLEWARE["quotaSpent"]
SPENT_EXPECT: dict[str, Any] = SPENT["expect"]
SPENT_INTERVAL: float = SPENT_EXPECT["log"]["atMostPerSeconds"]


def _spent_route(ip: str = PUBLIC_IP) -> dict[str, dict[str, Any]]:
    return {ip: {"body": SPENT["body"], "status": SPENT["status"], "headers": SPENT["headers"]}}


def _spent_core(clock: Clock | None = None, **options: Any) -> Core[Req]:
    stub = Lookups(_spent_route())
    client = InternetData(cache=False, retries=0, transport=stub.transport)
    return Core(
        Options(client=client, block_condition=SPENT["condition"], **options),
        SELECTORS.default,
        timer=clock or Clock(),
    )


def test_a_spent_quota_is_a_failed_lookup_that_fails_open_with_nothing_attached() -> None:
    assert SPENT_EXPECT["failOpen"] == {"passes": True, "attached": False}
    warnings: list[str] = []
    lookup = _spent_core(on_warn=warnings.append).evaluate(Req())

    assert lookup is not None
    assert lookup.blocked is (not SPENT_EXPECT["failOpen"]["passes"])
    assert lookup.result is None, "nothing is attached"
    assert isinstance(lookup.error, InternetDataError)
    assert not isinstance(lookup.error, CappedAnswerError), "a 429 carries no answer"
    assert (lookup.error.kind, lookup.error.status) == ("quota_exceeded", 429)
    assert lookup.error.retry_after_seconds is None
    assert warnings == [], "the condition is never evaluated, so no plan gap is named"


def test_a_spent_quota_is_refused_by_a_middleware_that_fails_closed() -> None:
    assert SPENT_EXPECT["failClosed"]["passes"] is False
    lookup = _spent_core(fail_closed=True).evaluate(Req())

    assert lookup is not None and lookup.blocked is True
    assert lookup.result is None


def test_a_spent_quota_logs_an_error_naming_quota_exceeded_once_a_minute(
    caplog: pytest.LogCaptureFixture,
) -> None:
    level = getattr(logging, SPENT_EXPECT["log"]["level"].upper())
    clock = Clock()
    core = _spent_core(clock)

    def found() -> list[logging.LogRecord]:
        return [record for record in caplog.records if record.levelno >= level]

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        for _ in range(25):
            core.evaluate(Req())
        assert len(found()) == 1, "however many requests fail open"
        assert found()[0].levelno == level
        assert SPENT_EXPECT["log"]["names"] in found()[0].getMessage()

        clock.now += SPENT_INTERVAL - 0.01
        core.evaluate(Req())
        assert len(found()) == 1, "still inside the minute"

        clock.now += 0.02
        core.evaluate(Req())
        core.evaluate(Req())
        assert len(found()) == 2, "a minute on, once more"
    assert len(caplog.records) == 2, "no other line"


def test_a_spent_quota_and_a_capped_answer_share_the_one_line_a_minute(
    caplog: pytest.LogCaptureFixture,
) -> None:
    other = "45.83.91.2"
    stub = Lookups({CAPPED_BODY["ip"]: {"body": CAPPED_BODY}, **_spent_route(other)})
    client = InternetData(cache=False, retries=0, transport=stub.transport)
    clock = Clock()
    core: Core[Req] = Core(
        Options(client=client, block_condition={"is_vpn": True}), SELECTORS.default, timer=clock
    )

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        capped = core.evaluate(Req(ip=CAPPED_BODY["ip"]))
        spent = core.evaluate(Req(ip=other))
        assert len(caplog.records) == 1, "one middleware, one line, whichever way it failed"
        clock.now += SPENT_INTERVAL
        core.evaluate(Req(ip=other))

    assert capped is not None and isinstance(capped.error, CappedAnswerError)
    assert spent is not None and isinstance(spent.error, InternetDataError)
    assert spent.error.kind == "quota_exceeded"
    assert len(caplog.records) == 2


def test_each_middleware_logs_a_spent_quota_on_its_own_clock(
    caplog: pytest.LogCaptureFixture,
) -> None:
    first, second = _spent_core(), _spent_core()
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        first.evaluate(Req())
        second.evaluate(Req())
        first.evaluate(Req())
    assert len(caplog.records) == 2


@pytest.mark.parametrize("fail_closed", [False, True])
def test_a_spent_quota_logs_through_the_async_core_too(
    caplog: pytest.LogCaptureFixture, fail_closed: bool
) -> None:
    async def evaluate() -> list[Lookup | None]:
        stub = Lookups(_spent_route())
        async with AsyncInternetData(cache=False, retries=0, transport=stub.transport) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, block_condition=SPENT["condition"], fail_closed=fail_closed),
                SELECTORS.default,
            )
            return [await core.evaluate(Req()) for _ in range(3)]

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        found = asyncio.run(evaluate())

    assert all(
        lookup is not None and lookup.blocked is fail_closed and lookup.result is None
        for lookup in found
    )
    assert [record.levelname for record in caplog.records] == ["ERROR"], "three requests, one line"
    assert SPENT_EXPECT["log"]["names"] in caplog.records[0].getMessage()


FAILED = MIDDLEWARE["failedLookups"]
FAILED_EXPECT: dict[str, Any] = FAILED["expect"]


def _failing_client(case: dict[str, Any], *, asynchronous: bool = False) -> Any:
    stub = Lookups(
        {PUBLIC_IP: {"body": case["body"], "status": case["status"], "headers": case["headers"]}}
    )
    kind = AsyncInternetData if asynchronous else InternetData
    return kind(cache=False, retries=0, transport=stub.transport)


def _evaluate_many(
    flavor: str, case: dict[str, Any], clock: Clock, warnings: list[str], fail_closed: bool
) -> Callable[[int], list[Lookup | None]]:
    """Requests through one middleware of `flavor`, however many at a time."""
    options: Options[Req] = Options(
        block_condition=FAILED["condition"], fail_closed=fail_closed, on_warn=warnings.append
    )
    options.client = _failing_client(case, asynchronous=flavor == "async")
    if flavor == "sync":
        core = Core(options, SELECTORS.default, timer=clock)
        return lambda count: [core.evaluate(Req()) for _ in range(count)]

    runner = asyncio.Runner()
    awaited = AsyncCore(options, SELECTORS.default, timer=clock)

    async def evaluate(count: int) -> list[Lookup | None]:
        return [await awaited.evaluate(Req()) for _ in range(count)]

    return lambda count: runner.run(evaluate(count))


@pytest.mark.parametrize("flavor", ["sync", "async"])
@pytest.mark.parametrize("fail_closed", [False, True], ids=["fail-open", "fail-closed"])
@pytest.mark.parametrize("case", FAILED["cases"], ids=lambda c: c["name"])
def test_corpus_a_failed_lookup_is_said_at_most_once_a_minute(
    caplog: pytest.LogCaptureFixture, case: dict[str, Any], fail_closed: bool, flavor: str
) -> None:
    clock, warnings = Clock(), list[str]()
    evaluate = _evaluate_many(flavor, case, clock, warnings, fail_closed)
    log = case["log"]

    def said() -> list[str]:
        if log is not None and log["level"] == "warn":
            assert caplog.records == [], "a warning goes to on_warn alone"
            return warnings
        assert warnings == [], "nothing for on_warn"
        assert all(record.levelno == logging.ERROR for record in caplog.records)
        return [record.getMessage() for record in caplog.records]

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        found = evaluate(25)
        expect = FAILED_EXPECT["failClosed" if fail_closed else "failOpen"]
        assert all(
            lookup is not None
            and lookup.blocked is (not expect["passes"])
            and lookup.result is None
            for lookup in found
        )
        if log is None:
            assert said() == [] and warnings == []
            return
        [line] = said()
        assert log["names"] in line
        outcome = "refused" if fail_closed else "let through"
        assert outcome in line
        assert PUBLIC_IP not in line
        assert all(text not in line for text in case["body"].values())

        clock.now += log["atMostPerSeconds"] - 0.01
        evaluate(1)
        assert len(said()) == 1, "still inside the minute"
        clock.now += 0.02
        evaluate(2)
        assert len(said()) == 2, "a minute on, once more"


def test_a_failed_lookup_says_exactly_this(caplog: pytest.LogCaptureFixture) -> None:
    cases = {case["name"]: case for case in FAILED["cases"]}
    warnings: list[str] = []
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        for name in ("unknown-key", "server-fault"):
            _evaluate_many("sync", cases[name], Clock(), warnings, False)(1)

    refused = (
        "internetdata: a lookup raised unauthorized: the API refused this API key, so requests "
        "are not being checked. This one was let through, with nothing attached. Set a key that "
        "works (logged at most once a minute)."
    )
    unchecked = (
        "a lookup raised server_error, so this request was let through without being checked "
        "(logged at most once a minute)."
    )
    assert [record.getMessage() for record in caplog.records] == [refused]
    assert warnings == [unchecked]


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_404_says_to_check_the_base_url_and_never_holds_it(
    caplog: pytest.LogCaptureFixture, flavor: str
) -> None:
    def serve(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "no route here"})

    kind: Any = InternetData if flavor == "sync" else AsyncInternetData
    options: Options[Req] = Options(block_condition={"is_vpn": True})
    options.client = kind(
        base_url="https://someone:hunter2@wrong.example/base",
        transport=httpx.MockTransport(serve),
        retries=0,
    )
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        if flavor == "sync":
            Core(options, SELECTORS.default).evaluate(Req())
        else:
            asyncio.run(AsyncCore(options, SELECTORS.default).evaluate(Req()))

    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert record.getMessage() == (
        "internetdata: a lookup raised bad_request: it was answered with a 404, which the API "
        "never sends for an address, so requests are not being checked. This one was let "
        "through, with nothing attached. Check the base URL (logged at most once a minute)."
    )


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_404_to_a_zoned_address_logs_nothing(
    caplog: pytest.LogCaptureFixture, flavor: str
) -> None:
    def serve(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "no route here"})

    kind: Any = InternetData if flavor == "sync" else AsyncInternetData
    address = ["2606:4700:4700::1111%x/y"]
    options: Options[Req] = Options(ip_selector=lambda _: address[0])
    options.client = kind(transport=httpx.MockTransport(serve), retries=0)
    core: Any = (Core if flavor == "sync" else AsyncCore)(options, SELECTORS.default)

    def evaluate() -> Any:
        found = core.evaluate(Req())
        return found if flavor == "sync" else asyncio.run(found)

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        zoned = evaluate()
        assert caplog.records == []
        address[0] = "2606:4700:4700::1111"
        evaluate()

    assert zoned.blocked is False and zoned.error.status == 404
    [record] = caplog.records
    assert record.levelno == logging.ERROR and "404" in record.getMessage()


@pytest.mark.parametrize("status", [400, 402, 405, 414, 422])
def test_no_other_bad_request_is_logged(caplog: pytest.LogCaptureFixture, status: int) -> None:
    warnings: list[str] = []
    failing = _serving({"error": "no"}, status=status)
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        lookup = _core(client=failing, on_warn=warnings.append).evaluate(Req())

    assert lookup is not None and lookup.blocked is False
    assert caplog.records == [] and warnings == []


def test_a_lookup_that_never_reaches_the_api_is_warned_of() -> None:
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    warnings: list[str] = []
    client = InternetData(cache=False, retries=0, transport=httpx.MockTransport(down))
    lookup = _core(client=client, on_warn=warnings.append).evaluate(Req())

    assert lookup is not None and lookup.blocked is False
    [line] = warnings
    assert line.startswith("a lookup raised network,")


def test_each_kind_of_failure_has_a_clock_of_its_own(caplog: pytest.LogCaptureFixture) -> None:
    statuses = {"45.83.91.1": 429, "45.83.91.2": 401, "45.83.91.3": 503}
    stub = Lookups(
        {ip: {"body": {"error": "no"}, "status": status} for ip, status in statuses.items()}
    )
    client = InternetData(cache=False, retries=0, transport=stub.transport)
    warnings: list[str] = []
    core = _core(client=client, on_warn=warnings.append)

    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        for ip in [*statuses, *statuses]:
            core.evaluate(Req(ip=ip))

    assert len(caplog.records) == 2 and len(warnings) == 1
    assert "quota_exceeded" in caplog.records[0].getMessage()
    assert "unauthorized" in caplog.records[1].getMessage()


def test_an_on_warn_that_raises_never_fails_a_failed_lookup(
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken(_: str) -> None:
        raise RuntimeError("sink down")

    failing = _serving({"ip": PUBLIC_IP, "error": "boom"}, status=503)
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        lookup = _core(client=failing, on_warn=broken).evaluate(Req())

    assert lookup is not None and lookup.blocked is False
    assert "a lookup raised server_error" in caplog.records[0].getMessage()


NO_KEY = MIDDLEWARE["noKey"]


@pytest.mark.parametrize("kind", [Core, AsyncCore])
@pytest.mark.parametrize("key", NO_KEY["keys"], ids=["none", "empty", "blank"])
def test_corpus_a_middleware_built_with_no_key_warns_once(kind: Any, key: str | None) -> None:
    warnings: list[str] = []
    core = kind(Options(api_key=key, on_warn=warnings.append), SELECTORS.default)
    assert len(warnings) == NO_KEY["warnings"]
    assert NO_KEY["names"] in warnings[0]
    assert warnings[0] == (
        "no API key is set, so addresses are looked up on the small quota this server's own "
        "address has, with the basic fields alone. Pass api_key, or a client of your own: "
        "https://app.internetdata.io"
    )
    assert core.blocking is False


def test_a_key_or_a_client_of_the_callers_warns_of_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    warnings: list[str] = []
    with caplog.at_level(logging.DEBUG, logger="internetdata"):
        Core(Options(api_key="k_1", on_warn=warnings.append), SELECTORS.default)
        Core(Options(client=InternetData(), on_warn=warnings.append), SELECTORS.default)
        AsyncCore(Options(client=AsyncInternetData(), on_warn=warnings.append), SELECTORS.default)
    assert warnings == [] and caplog.records == []


LONG_AGENT = MIDDLEWARE["longAgent"]


@pytest.mark.parametrize("flavor", ["sync", "async"])
@pytest.mark.parametrize("agent", LONG_AGENT["agents"], ids=["ascii", "multibyte"])
def test_corpus_a_long_agent_is_cut_and_still_refused(agent: dict[str, Any], flavor: str) -> None:
    sent: list[str] = []
    body = {**PAID, "ip": LONG_AGENT["ip"], "is_vpn": True}

    def serve(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.params["user_agent"])
        return httpx.Response(200, json=body)

    header = agent["prefix"] + agent["repeat"] * agent["times"]
    request = Req({"user-agent": header}, ip=LONG_AGENT["ip"])
    options: Options[Req] = Options(block_condition=LONG_AGENT["condition"], allow_bots=True)
    transport = httpx.MockTransport(serve)

    def agent_of(seen: Req) -> str | None:
        return seen.headers.get("user-agent")

    if flavor == "sync":
        options.client = InternetData(transport=transport)
        lookup = Core(options, SELECTORS.default, agent_of).evaluate(request)
    else:
        options.client = AsyncInternetData(transport=transport)
        lookup = asyncio.run(AsyncCore(options, SELECTORS.default, agent_of).evaluate(request))

    assert lookup is not None and lookup.blocked is LONG_AGENT["expect"]["blocked"]
    assert len(sent) == LONG_AGENT["expect"]["requests"]
    assert sent[0].encode() == header.encode()[: agent["sentBytes"]]


def test_a_guard_passes_a_spent_quota_unless_it_fails_closed() -> None:
    lookup = _spent_core().evaluate(Req())
    assert lookup is not None
    assert Guard({"is_vpn": True}).blocks(lookup) is False
    assert Guard({"is_vpn": True}, fail_closed=True).blocks(lookup) is True


def test_a_guard_passes_a_capped_lookup_unless_it_fails_closed() -> None:
    lookup = _capped_core().evaluate(Req(ip=CAPPED_BODY["ip"]))
    assert lookup is not None
    assert Guard({"is_vpn": True}).blocks(lookup) is False
    assert Guard({"is_vpn": True}, fail_closed=True).blocks(lookup) is True


def test_a_private_client_address_warns_once_and_never_reaches_the_network() -> None:
    warnings: list[str] = []
    core = _core(
        client=_serving({**PAID, "ip": "10.0.0.7"}),
        block_condition={"is_vpn": True},
        on_warn=warnings.append,
    )
    for _ in range(2):
        lookup = core.evaluate(Req(ip="10.0.0.7"))
        assert lookup is not None
        assert lookup.blocked is False
        assert lookup.result is not None and lookup.result.is_bogon is True
    assert len(warnings) == 1, "a per-request warning is an outage of its own"
    assert "not a public address" in warnings[0]


def test_non_public_client_addresses_are_warned_of_once_however_many_there_are() -> None:
    """The warning was remembered by its whole text, which names the address, so a visitor
    writing a new private address into a trusted header on each request cost a log line and a
    remembered entry every time."""
    case = MIDDLEWARE["bogonWarning"]
    stub = Lookups({PUBLIC_IP: {"body": {**FREE, "ip": PUBLIC_IP}}})
    warnings: list[str] = []
    core: Core[Req] = Core(
        Options(
            client=InternetData(transport=stub.transport),
            block_condition={"is_hosting": True},
            on_warn=warnings.append,
        ),
        SELECTORS.header("X-Client-IP"),
    )

    for ip in case["ips"]:
        lookup = core.evaluate(Req({"X-Client-IP": ip}))
        assert lookup is not None and lookup.result is not None, ip
        assert (lookup.ip, lookup.result.is_bogon) == (ip, True)
    for n in range(20_000):
        core.evaluate(Req({"X-Client-IP": f"10.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}"}))
    assert len(warnings) == case["warnings"], warnings[:3]
    assert case["ips"][0] in warnings[0] and "not a public address" in warnings[0]
    assert len(core._warned) == 1
    assert stub.calls == []

    # A warning of another kind is not the one already said.
    assert core.evaluate(Req({"X-Client-IP": PUBLIC_IP})) is not None
    assert len(warnings) == case["warnings"] + 1
    assert "is_hosting" in warnings[-1]


# A zone is any text at all after the %, so a visitor writing the header the selector reads could
# put their own words, escape codes included, in a log line.
def test_the_non_public_warning_names_the_address_without_its_zone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    case = MIDDLEWARE["bogonWarning"]["zoned"]
    core: Core[Req] = Core(
        Options(client=InternetData(transport=Lookups({}).transport)),
        SELECTORS.header("X-Client-IP"),
    )

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        lookup = core.evaluate(Req({"X-Client-IP": case["ip"]}))

    assert lookup is not None and lookup.result is not None and lookup.result.is_bogon
    assert lookup.ip == case["ip"], "the request keeps the text"
    [line] = [record.getMessage() for record in caplog.records]
    assert f"as {case['names']}, which is not a public address" in line
    assert "%" not in line and "\x1b" not in line and "forged" not in line


def test_the_spent_quota_log_names_a_zoned_address_without_its_zone(
    caplog: pytest.LogCaptureFixture,
) -> None:
    zoned = "2606:4700:4700::1111%\x1b[2J forged log text"
    spent = httpx.MockTransport(lambda _: httpx.Response(429, json={"error": "spent"}))
    core: Core[Req] = Core(
        Options(client=InternetData(transport=spent)), SELECTORS.header("X-Client-IP")
    )

    with caplog.at_level(logging.ERROR, logger="internetdata"):
        lookup = core.evaluate(Req({"X-Client-IP": zoned}))

    assert lookup is not None and isinstance(lookup.error, InternetDataError)
    assert lookup.error.kind == "quota_exceeded"
    [line] = [record.getMessage() for record in caplog.records]
    assert "the lookup for 2606:4700:4700::1111 failed" in line
    assert "%" not in line and "\x1b" not in line and "forged" not in line


def test_a_missing_member_warns_once_or_raises_on_request() -> None:
    free = _serving(FREE)
    warnings: list[str] = []
    warned = _core(client=free, block_condition={"is_hosting": True}, on_warn=warnings.append)
    assert warned.evaluate(Req()) is not None
    warned.evaluate(Req())
    assert len(warnings) == 1
    assert "is_hosting" in warnings[0]

    strict = _core(client=free, block_condition={"is_hosting": True}, on_missing_field="raise")
    with pytest.raises(ValueError, match="does not include"):
        strict.evaluate(Req())

    def fail(_: str) -> None:
        raise AssertionError("ignore must not warn")

    quiet = _core(
        client=free,
        block_condition={"is_hosting": True},
        on_missing_field="ignore",
        on_warn=fail,
    )
    assert quiet.evaluate(Req()) is not None


@pytest.mark.parametrize("flag", LEFT_OUT_FLAGS)
def test_a_flag_the_served_answer_lacks_is_a_plan_gap(flag: str) -> None:
    """The flag reads absent, which is what the report names."""
    warnings: list[str] = []
    core = _core(client=_serving(FREE), block_condition={flag: True}, on_warn=warnings.append)
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert lookup.result is not None and getattr(lookup.result, flag) is None
    assert len(warnings) == 1
    assert warnings[0].startswith(f"block_condition names {flag},")

    paid = _core(client=_serving(PAID), block_condition={flag: True}, on_warn=warnings.append)
    answered = paid.evaluate(Req())
    assert answered is not None and answered.error is None
    assert len(warnings) == 1, "a paid answer carries the flag, so nothing is missing"


def test_a_bogon_and_a_result_built_by_hand_carry_every_flag() -> None:
    condition = {flag: True for flag in LEFT_OUT_FLAGS}
    assert missing_members(condition, InternetData().lookup("10.0.0.1")) == []
    assert missing_members(condition, dataclasses.replace(to_result(PAID), raw={})) == []
    assert missing_members(condition, to_result(FREE)) == list(LEFT_OUT_FLAGS)


def test_an_asn_type_the_served_answer_lacks_is_a_plan_gap_by_its_path() -> None:
    """The type reads absent on the free plan's answer, which the report names by its path."""
    warnings: list[str] = []
    condition = {"asn": {"type": "hosting"}}
    core = _core(client=_serving(FREE), block_condition=condition, on_warn=warnings.append)
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert lookup.result is not None and lookup.result.asn is not None
    assert lookup.result.asn.type is None
    assert len(warnings) == 1
    assert warnings[0].startswith("block_condition names asn.type,")

    paid = _core(client=_serving(PAID), block_condition=condition, on_warn=warnings.append)
    answered = paid.evaluate(Req())
    assert answered is not None and answered.error is None
    assert len(warnings) == 1, "a paid answer carries the type, so nothing is missing"


def test_an_asn_type_is_carried_by_a_bogon_and_a_result_built_by_hand() -> None:
    condition = {"asn": {"type": "hosting"}}
    assert missing_members(condition, InternetData().lookup("10.0.0.1")) == []
    assert missing_members(condition, dataclasses.replace(to_result(PAID), raw={})) == []
    assert missing_members(condition, to_result(PAID)) == []
    assert missing_members(condition, to_result(FREE)) == ["asn.type"]


def test_an_asn_type_the_answer_lacks_is_a_plan_gap_in_the_async_core_and_a_guard() -> None:
    async def evaluate() -> tuple[Lookup | None, list[str]]:
        warnings: list[str] = []
        stub = Lookups({PUBLIC_IP: {"body": FREE}})
        async with AsyncInternetData(cache=False, retries=0, transport=stub.transport) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(
                    client=client,
                    block_condition={"asn": {"type": "hosting"}},
                    on_warn=warnings.append,
                ),
                SELECTORS.default,
            )
            return await core.evaluate(Req()), warnings

    lookup, warnings = asyncio.run(evaluate())
    assert lookup is not None and lookup.blocked is False
    assert [message.split(",")[0] for message in warnings] == ["block_condition names asn.type"]

    guarded: list[str] = []
    guard = Guard({"asn": {"type": "hosting"}}, on_warn=guarded.append)
    assert lookup.result is not None
    assert guard.blocks(Lookup(blocked=False, ip=PUBLIC_IP, result=lookup.result)) is False
    assert [message.split(",")[0] for message in guarded] == ["block condition names asn.type"]


@pytest.mark.parametrize("flag", LEFT_OUT_FLAGS)
def test_a_flag_the_served_answer_lacks_is_a_plan_gap_in_the_async_core_too(flag: str) -> None:
    async def evaluate() -> tuple[Lookup | None, list[str]]:
        warnings: list[str] = []
        stub = Lookups({PUBLIC_IP: {"body": FREE}})
        async with AsyncInternetData(cache=False, retries=0, transport=stub.transport) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, block_condition={flag: True}, on_warn=warnings.append),
                SELECTORS.default,
            )
            return await core.evaluate(Req()), warnings

    lookup, warnings = asyncio.run(evaluate())
    assert lookup is not None and lookup.blocked is False
    assert [message.split(",")[0] for message in warnings] == [f"block_condition names {flag}"]


LEFT_OUT_OBJECT_CONDITIONS = [
    ("company", {"company": {"name": "M247 LTD Vienna Infrastructure"}}),
    ("company", {"company": {"type": "hosting"}}),
    ("abuse", {"abuse": {"email": "abuse@m247.ro"}}),
    ("abuse", {"abuse": {"validated": True}}),
]


@pytest.mark.parametrize(("name", "condition"), LEFT_OUT_OBJECT_CONDITIONS)
def test_a_company_or_abuse_the_served_answer_lacks_is_reported_by_the_objects_name(
    name: str, condition: dict[str, Any]
) -> None:
    """The object reads absent, so the object's own name is missing, once, and the term never
    matches nor throws."""
    assert name not in FREE, "the free plan's answer carries neither"
    warnings: list[str] = []
    core = _core(client=_serving(FREE), block_condition=condition, on_warn=warnings.append)
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.blocked is False and lookup.error is None
    assert lookup.result is not None and name not in lookup.result.raw
    assert [message.split(",")[0] for message in warnings] == [f"block_condition names {name}"]
    assert missing_members(condition, lookup.result) == [name]
    assert matches(condition, lookup.result) is False


@pytest.mark.parametrize(("name", "condition"), LEFT_OUT_OBJECT_CONDITIONS)
def test_a_company_or_abuse_a_paid_answer_carries_is_no_plan_gap(
    name: str, condition: dict[str, Any]
) -> None:
    warnings: list[str] = []
    core = _core(client=_serving(PAID), block_condition=condition, on_warn=warnings.append)
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.error is None
    assert warnings == []
    assert missing_members(condition, to_result(PAID)) == []


def test_a_bogon_and_a_result_built_by_hand_carry_company_and_abuse() -> None:
    condition = {"company": {"type": "hosting"}, "abuse": {"phone": "1"}}
    assert missing_members(condition, InternetData().lookup("10.0.0.1")) == []
    assert missing_members(condition, dataclasses.replace(to_result(PAID), raw={})) == []
    assert missing_members(condition, to_result(FREE)) == ["company", "abuse"]


def test_a_company_the_answer_lacks_is_a_plan_gap_in_a_guard_too() -> None:
    guarded: list[str] = []
    guard = Guard({"company": {"type": "hosting"}}, on_warn=guarded.append)
    found = Lookup(blocked=False, ip=PUBLIC_IP, result=to_result(FREE))
    assert guard.blocks(found) is False
    assert [message.split(",")[0] for message in guarded] == ["block condition names company"]


def test_a_paid_member_inside_a_shared_object_is_reported_by_its_path() -> None:
    warnings: list[str] = []
    core = _core(
        client=_serving(FREE),
        block_condition={"location": {"city": "Vienna"}},
        on_warn=warnings.append,
    )
    lookup = core.evaluate(Req())
    assert lookup is not None and lookup.blocked is False
    assert len(warnings) == 1
    assert warnings[0].startswith("block_condition names location.city,")


def test_selectors_read_what_they_say_they_read() -> None:
    request = Req({"X-Forwarded-For": "203.0.113.9, 70.41.3.18, 150.172.238.178"}, ip="10.0.0.1")
    assert SELECTORS.default(request) == "10.0.0.1"
    assert SELECTORS.xff()(request) == "203.0.113.9"
    assert SELECTORS.xff(1)(request) == "150.172.238.178"
    assert SELECTORS.xff(2)(request) == "70.41.3.18"
    assert SELECTORS.header("CF-Connecting-IP")(request) == "10.0.0.1"

    cloudflared = Req({"CF-Connecting-IP": "198.51.100.4"}, ip="10.0.0.1")
    assert SELECTORS.header("CF-Connecting-IP")(cloudflared) == "198.51.100.4"
    assert SELECTORS.xff()(Req({}, ip="10.0.0.1")) == "10.0.0.1"


def test_an_unresolvable_address_warns_and_does_not_block() -> None:
    warnings: list[str] = []
    core: Core[Req] = Core(
        Options(api_key="k_1", block_condition={"is_vpn": True}, on_warn=warnings.append),
        lambda _: None,
    )
    lookup = core.evaluate(Req())
    assert lookup is not None
    assert lookup.blocked is False
    assert isinstance(lookup.error, InternetDataError)
    assert "could not resolve a client address" in warnings[0]


def test_an_injected_client_is_used_rather_than_a_second_one_built() -> None:
    shared = InternetData(transport=Lookups({PUBLIC_IP: {"body": FREE}}).transport)
    core = _core(client=shared)
    assert core.evaluate(Req()) is not None
    # The second call must come from the shared cache, which is only observable
    # because it is the SAME client the caller still holds.
    assert shared.lookup(PUBLIC_IP).location.country == "AT"


class _KeyServer:
    """A local API that answers every lookup and records the Authorization each one carried."""

    def __init__(self) -> None:
        self.authorizations: list[str | None] = []
        recorded = self.authorizations

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                recorded.append(self.headers.get("Authorization"))
                body = json.dumps(FREE).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_: Any) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self) -> Self:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_core_built_from_a_key_sends_that_key(flavor: str) -> None:
    """Every other middleware test hands the core a client, so a core that built its own
    without the key it was given passed them all."""
    with _KeyServer() as server:
        options: Options[Req] = Options(api_key="k_middleware", base_url=server.url)
        if flavor == "sync":
            lookup = Core(options, SELECTORS.default).evaluate(Req())
        else:

            async def evaluate() -> Lookup | None:
                return await AsyncCore(options, SELECTORS.default).evaluate(Req())

            lookup = asyncio.run(evaluate())

    assert lookup is not None and lookup.error is None, lookup
    assert lookup.result is not None and lookup.result.location.country == "AT"
    assert server.authorizations == ["Bearer k_middleware"]


def test_the_timeout_bounds_a_lookup_through_a_client_passed_in() -> None:
    with (
        SlowBody(None) as stall,
        InternetData(base_url=stall.url, timeout=5.0, retries=0) as client,
    ):
        core = _core(client=client, timeout=0.2)
        started = time.monotonic()
        lookup = core.evaluate(Req())
        elapsed = time.monotonic() - started

    assert lookup is not None and lookup.blocked is False
    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "network"
    assert elapsed < 2.5, f"the lookup held the request for {elapsed:.2f}s"


def test_the_timeout_bounds_a_lookup_through_an_async_client_passed_in() -> None:
    async def evaluate(url: str) -> Lookup | None:
        async with AsyncInternetData(base_url=url, timeout=5.0, retries=0) as client:
            core: AsyncCore[Req] = AsyncCore(Options(client=client, timeout=0.2), SELECTORS.default)
            return await core.evaluate(Req())

    with SlowBody(None) as stall:
        started = time.monotonic()
        lookup = asyncio.run(evaluate(stall.url))
        elapsed = time.monotonic() - started

    assert lookup is not None and lookup.blocked is False
    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "network"
    assert elapsed < 2.5, f"the lookup held the request for {elapsed:.2f}s"


def _through_a_client(flavor: str, client: dict[str, Any], **options: Any) -> Lookup:
    """One request through a middleware handed a client built from `client`."""

    async def evaluate() -> Lookup | None:
        async with AsyncInternetData(**client) as built:
            core: AsyncCore[Req] = AsyncCore(Options(client=built, **options), SELECTORS.default)
            return await core.evaluate(Req())

    if flavor == "sync":
        with InternetData(**client) as built:
            lookup = _core(client=built, **options).evaluate(Req())
    else:
        lookup = asyncio.run(evaluate())
    assert lookup is not None
    return lookup


# None is unset, so it is the middleware's default. Handed to the lookup it was the client's own.
@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_timeout_of_none_is_the_middlewares_never_the_clients(flavor: str) -> None:
    with SlowBody(None) as stall:
        client = {"base_url": stall.url, "timeout": 4.0, "retries": 0}
        lookup = _through_a_client(flavor, client, timeout=None)

    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "network"
    assert "within 2.5 seconds" in str(lookup.error)


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_retries_of_none_are_the_middlewares_never_the_clients(flavor: str) -> None:
    sent: list[httpx.Request] = []

    def down(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(503, json={"error": "down"})

    client = {"transport": httpx.MockTransport(down), "retries": 2}
    lookup = _through_a_client(flavor, client, retries=None)

    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "server_error"
    assert len(sent) == 1


def test_an_async_client_is_refused_by_the_sync_core() -> None:
    with pytest.raises(TypeError, match="use AsyncCore"):
        Core(Options(client=AsyncInternetData()), SELECTORS.default)


def test_a_sync_client_is_refused_by_the_async_core() -> None:
    with pytest.raises(TypeError, match="use Core"):
        AsyncCore(Options(client=InternetData()), SELECTORS.default)


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), "30", True])
def test_a_timeout_no_lookup_can_meet_is_refused_when_the_middleware_is_built(
    timeout: Any,
) -> None:
    """Otherwise every lookup fails, and the middleware fails open on every request."""
    with pytest.raises(ValueError, match="timeout"):
        Core(Options(timeout=timeout), SELECTORS.default)
    with pytest.raises(ValueError, match="timeout"):
        AsyncCore(Options(timeout=timeout), SELECTORS.default)


@pytest.mark.parametrize("retries", [-1, 1.5, float("nan"), float("-inf"), "2", True])
def test_a_retry_count_no_lookup_can_use_is_refused_when_the_middleware_is_built(
    retries: Any,
) -> None:
    """Otherwise every lookup raises it, and the middleware fails open on every request, or
    refuses every visitor under `fail_closed` (through 3.4.0)."""
    with pytest.raises(ValueError, match="retries"):
        Core(Options(retries=retries), SELECTORS.default)
    with pytest.raises(ValueError, match="retries"):
        AsyncCore(Options(retries=retries), SELECTORS.default)
    with pytest.raises(ValueError, match="retries"):
        Core(Options(client=InternetData(), retries=retries, fail_closed=True), SELECTORS.default)
    with pytest.raises(ValueError, match="retries"):
        AsyncCore(Options(client=AsyncInternetData(), retries=retries), SELECTORS.default)


@pytest.mark.parametrize("retries", [0, 2, 2.0, math.inf])
def test_a_whole_retry_count_or_infinity_builds_the_middleware(retries: float) -> None:
    Core(Options(retries=retries), SELECTORS.default)
    AsyncCore(Options(retries=retries), SELECTORS.default)


# A per-view check judges the answer the middleware attached, so it must reach the
# same verdict and the same plan-gap warning as the middleware's own condition, without
# a request of its own.
@pytest.mark.parametrize("case", MIDDLEWARE["conditions"], ids=lambda c: c["name"])
def test_corpus_conditions_through_a_guard(case: dict[str, Any]) -> None:
    warnings: list[str] = []
    guard = Guard(case["condition"], on_warn=warnings.append)
    found = Lookup(blocked=False, ip=PUBLIC_IP, result=_result_for(case))
    assert guard.blocks(found) is case["expect"]["blocked"], case["why"]
    assert len(warnings) == (1 if case["expect"]["missing"] else 0), case["why"]
    for member in case["expect"]["missing"]:
        assert member in warnings[0], case["why"]


@pytest.mark.parametrize("case", MIDDLEWARE["invalidConditions"], ids=lambda c: c["name"])
def test_a_guard_refuses_a_condition_that_constrains_nothing(case: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="constrains nothing"):
        Guard(case["condition"])


def test_a_guard_needs_a_condition() -> None:
    with pytest.raises(ValueError, match="needs a condition"):
        Guard(None)  # type: ignore[arg-type]


def test_a_guard_passes_a_failed_lookup_unless_it_fails_closed() -> None:
    failed = Lookup(blocked=False, ip=PUBLIC_IP, error=InternetDataError("network", "down"))
    assert Guard({"is_vpn": True}).blocks(failed) is False
    assert Guard({"is_vpn": True}, fail_closed=True).blocks(failed) is True


def test_a_guard_warns_once_by_its_name_or_raises() -> None:
    found = Lookup(blocked=False, ip=PUBLIC_IP, result=to_result(FREE))
    warnings: list[str] = []
    guard = Guard({"is_hosting": True}, on_warn=warnings.append, name="block_if on checkout")
    assert guard.blocks(found) is False
    assert guard.blocks(found) is False
    assert len(warnings) == 1
    assert warnings[0].startswith("block_if on checkout names is_hosting")

    with pytest.raises(ValueError, match="does not include"):
        Guard({"is_hosting": True}, on_missing_field="raise").blocks(found)

    def fail(_: str) -> None:
        raise AssertionError("ignore must not warn")

    quiet = Guard({"is_hosting": True}, on_missing_field="ignore", on_warn=fail)
    assert quiet.blocks(found) is False


def test_a_guard_warns_through_the_logger_by_default(caplog: pytest.LogCaptureFixture) -> None:
    found = Lookup(blocked=False, ip=PUBLIC_IP, result=to_result(FREE))
    with caplog.at_level("WARNING", logger="internetdata"):
        Guard({"is_hosting": True}).blocks(found)
    assert ["block condition names is_hosting" in r.message for r in caplog.records] == [True]


PORTED = MIDDLEWARE["forwardedPort"]

# The ways an address reaches a core: a header selector, the X-Forwarded-For one, the
# framework's own accessor and a caller's own function.
PORTED_SELECTORS: dict[str, tuple[Any, Callable[[str], Any]]] = {
    "header": (SELECTORS.header("X-Client-IP"), lambda ip: Req({"X-Client-IP": ip})),
    "xff": (SELECTORS.xff(), lambda ip: Req({"X-Forwarded-For": f"{ip}, 9.9.9.9"})),
    "default": (None, lambda ip: Req(ip=ip)),
    "own": (lambda request: request.headers.get("x-own"), lambda ip: Req({"X-Own": ip})),
}


def _evaluate_ported(
    flavor: str, selector: Any, request: Any, routes: dict[str, dict[str, Any]], **options: Any
) -> tuple[Lookup, list[str]]:
    stub = Lookups(routes)
    asynchronous = flavor == "async"
    kind = AsyncInternetData if asynchronous else InternetData
    client = kind(cache=False, retries=0, transport=stub.transport)
    core_kind: Any = AsyncCore if asynchronous else Core
    built = core_kind(Options(client=client, ip_selector=selector, **options), SELECTORS.default)
    found = built.evaluate(request)
    if asynchronous:
        found = asyncio.run(found)
    assert found is not None
    return found, stub.calls


@pytest.mark.parametrize("flavor", ["sync", "async"])
@pytest.mark.parametrize("name", list(PORTED_SELECTORS))
@pytest.mark.parametrize("case", PORTED["cases"], ids=lambda c: c["name"])
def test_an_address_a_proxy_wrote_with_its_port_is_looked_up_without_it(
    flavor: str, name: str, case: dict[str, str]
) -> None:
    selector, request = PORTED_SELECTORS[name]
    routes = {case["asked"]: {"body": {**PAID, "ip": case["asked"], "is_vpn": True}}}

    lookup, calls = _evaluate_ported(
        flavor, selector, request(case["address"]), routes, block_condition=PORTED["condition"]
    )

    assert len(calls) == PORTED["expect"]["requests"], calls
    assert unquote(calls[0]).endswith(f"/{case['asked']}"), calls
    assert lookup.ip == case["asked"]
    assert lookup.blocked is PORTED["expect"]["blocked"], lookup.error


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_private_address_with_its_port_is_warned_of_and_never_sent(flavor: str) -> None:
    private = PORTED["private"]
    warnings: list[str] = []

    lookup, calls = _evaluate_ported(
        flavor,
        SELECTORS.header("X-Client-IP"),
        Req({"X-Client-IP": private["address"]}),
        {},
        on_warn=warnings.append,
    )

    assert len(calls) == private["requests"]
    assert lookup.ip == private["names"] and lookup.result is not None and lookup.result.is_bogon
    assert len(warnings) == private["warnings"], warnings
    assert f"as {private['names']}, which is not a public address" in warnings[0]


@pytest.mark.parametrize(
    "text",
    [
        "45.83.91.1:",
        "45.83.91.1:123456",
        "45.83.91.1:port",
        "45.83.91.1:١",
        "example.com:443",
        "[2001:4860:4860::8888]443",
        "[2001:4860:4860::8888]:",
        "[2001:4860:4860::8888",
        "[45.83.91.1]:443",
        "::1:443",
        "[2001:4860:4860::8888%" + "z" * 200 + "]:443",
    ],
)
def test_anything_else_a_selector_answers_is_read_as_it_stands(text: str) -> None:
    lookup, _ = _evaluate_ported(
        "sync", SELECTORS.header("X-Client-IP"), Req({"X-Client-IP": text}), {}
    )

    assert lookup.ip == text


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
def test_the_clients_own_lookup_still_refuses_an_address_with_its_port(
    kind: type[InternetData | AsyncInternetData],
) -> None:
    client = kind(transport=Lookups({}).transport)
    for case in PORTED["cases"]:
        if case["name"] == "bare-ipv6-is-read-whole":
            continue
        with pytest.raises(InternetDataError) as refused:
            if isinstance(client, InternetData):
                client.lookup(case["address"])
            else:
                asyncio.run(client.lookup(case["address"]))
        assert refused.value.kind == "bad_request"
