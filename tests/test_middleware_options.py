"""What the middleware does with an option it cannot use, and with a callback that fails.

Through 3.4.2 a `skip` or an `ip_selector` that was no function built the middleware and then
raised `TypeError` out of every request, an `on_warn` that raised did the same out of the request
that warned, and a selector answering something that is no string raised `AttributeError` out of
the request (measured 2026-12-13). A request must never fail because the middleware could not
judge it: what cannot be called is refused where the middleware is built, and the rest is the
failed lookup the middleware already lets through, or refuses under `fail_closed`.
"""

from __future__ import annotations

import asyncio
import functools
import ipaddress
import logging
from typing import Any

import pytest
from helpers import TESTDATA, Lookups

from internetdata import AsyncInternetData, InternetData, InternetDataError
from internetdata.middleware import AsyncCore, Core, Guard, Lookup, Options
from internetdata.models import to_result

FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]
PUBLIC_IP = "9.9.9.9"

NOT_CALLABLE: dict[str, Any] = {
    "a string": "x-forwarded-for",
    "an int": 5,
    "True": True,
    "False": False,
    "zero": 0,
    "an empty string": "",
    "a list": [],
    "a dict": {"skip": True},
}

# What a selector can answer that is no address text.
NOT_TEXT: dict[str, Any] = {
    "an int": 134744072,
    "True": True,
    "bytes": b"8.8.8.8",
    "a list": ["8.8.8.8"],
    "an ipaddress interface": ipaddress.ip_interface("8.8.8.8/24"),
}


class Req:
    """The least a framework can offer, so the core is exercised without one."""

    def __init__(self, ip: str | None = PUBLIC_IP) -> None:
        self.ip = ip


def default_selector(request: Req) -> str | None:
    return request.ip


@pytest.mark.parametrize("name", ["skip", "ip_selector"])
@pytest.mark.parametrize("value", list(NOT_CALLABLE.values()), ids=list(NOT_CALLABLE))
def test_a_skip_or_a_selector_that_cannot_be_called_is_refused_where_it_is_built(
    name: str, value: Any
) -> None:
    options: Options[Req] = Options(**{name: value})
    for core in (Core, AsyncCore):
        with pytest.raises(TypeError, match=f"{name} must be callable"):
            core(options, default_selector)


@pytest.mark.parametrize("name", ["skip", "ip_selector"])
def test_a_function_or_nothing_builds(name: str) -> None:
    for core in (Core, AsyncCore):
        for value in (None, lambda _request: None):
            built: dict[str, Any] = {name: value}
            core(Options(**built), default_selector)


async def a_coroutine(*_: object) -> bool:
    return False


class AsyncCall:
    async def __call__(self, request: object) -> bool:
        return False


@pytest.mark.parametrize("cls", [Core, AsyncCore])
@pytest.mark.parametrize(
    "value",
    [a_coroutine, functools.partial(a_coroutine, 1), AsyncCall()],
    ids=["function", "partial", "object"],
)
@pytest.mark.parametrize("name", ["skip", "ip_selector"])
def test_an_async_option_the_core_would_never_await_is_refused(
    cls: type[Core[Req] | AsyncCore[Req]], name: str, value: Any
) -> None:
    with pytest.raises(TypeError, match=f"{name} must not be async"):
        cls(Options(api_key="k_1", **{name: value}), default_selector)


@pytest.mark.parametrize("cls", [Core, AsyncCore])
def test_a_skip_that_answers_a_coroutine_skips_nobody(
    cls: type[Core[Req] | AsyncCore[Req]],
) -> None:
    warnings: list[str] = []
    wrapped: Any = lambda request: a_coroutine(request)
    core = cls(Options(api_key="k_1", skip=wrapped, on_warn=warnings.append), lambda _: None)

    found: Any = core.evaluate(Req())
    if isinstance(core, AsyncCore):
        found = asyncio.run(found)

    assert found is not None
    assert "skip answered an awaitable" in warnings[0]


def explode(_message: str) -> None:
    raise RuntimeError("the warning sink is down")


@pytest.mark.parametrize("fail_closed", [False, True])
def test_an_on_warn_that_raises_does_not_fail_the_request(
    fail_closed: bool, caplog: pytest.LogCaptureFixture
) -> None:
    core: Core[Req] = Core(
        Options(on_warn=explode, fail_closed=fail_closed, block_condition={"is_vpn": True}),
        lambda _: None,
    )

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        lookup = core.evaluate(Req())

    assert lookup is not None
    assert lookup.blocked is fail_closed
    assert isinstance(lookup.error, InternetDataError)
    assert "could not resolve a client address" in caplog.text, "the warning is not lost"
    assert "the warning sink is down" in caplog.text, "nor is the sink's failure"


def test_an_on_warn_that_raises_does_not_fail_the_async_request() -> None:
    async def evaluate() -> Lookup | None:
        core: AsyncCore[Req] = AsyncCore(Options(on_warn=explode), lambda _: None)
        return await core.evaluate(Req())

    lookup = asyncio.run(evaluate())

    assert lookup is not None and lookup.blocked is False


def test_an_on_warn_that_raises_does_not_fail_a_plan_gap_report_or_a_guard() -> None:
    stub = Lookups({PUBLIC_IP: {"body": {**FREE, "ip": PUBLIC_IP}}})
    client = InternetData(cache=False, retries=0, transport=stub.transport)
    core: Core[Req] = Core(
        Options(client=client, block_condition={"asn": {"type": "hosting"}}, on_warn=explode),
        default_selector,
    )

    lookup = core.evaluate(Req())

    assert lookup is not None and lookup.blocked is False and lookup.error is None
    guard = Guard({"asn": {"type": "hosting"}}, on_warn=explode)
    assert guard.blocks(Lookup(blocked=False, ip=PUBLIC_IP, result=to_result(FREE))) is False


@pytest.mark.parametrize("fail_closed", [False, True])
@pytest.mark.parametrize("found", list(NOT_TEXT.values()), ids=list(NOT_TEXT))
def test_a_selector_answering_no_text_is_no_address(found: Any, fail_closed: bool) -> None:
    """It raised `AttributeError` out of the request, as `.strip()` is a string's (through
    3.4.2): it is the unresolved address the middleware already reports."""
    warnings: list[str] = []
    stub = Lookups({})
    client = InternetData(cache=False, retries=0, transport=stub.transport)
    core: Core[Req] = Core(
        Options(
            client=client,
            ip_selector=lambda _: found,
            fail_closed=fail_closed,
            on_warn=warnings.append,
        ),
        default_selector,
    )

    lookup = core.evaluate(Req())

    assert lookup is not None
    assert lookup.blocked is fail_closed
    assert lookup.ip is None and lookup.result is None
    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "bad_request"
    assert len(warnings) == 1 and "could not resolve a client address" in warnings[0]
    assert stub.calls == [], "nothing was looked up"


def test_the_async_core_reads_a_selector_answering_no_text_as_no_address() -> None:
    async def evaluate() -> Lookup | None:
        stub = Lookups({})
        async with AsyncInternetData(cache=False, retries=0, transport=stub.transport) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, ip_selector=lambda _: 5, fail_closed=True),  # type: ignore[arg-type,return-value]
                default_selector,
            )
            lookup = await core.evaluate(Req())
            assert stub.calls == []
            return lookup

    lookup = asyncio.run(evaluate())

    assert lookup is not None and lookup.blocked is True
    assert isinstance(lookup.error, InternetDataError) and lookup.error.kind == "bad_request"


@pytest.mark.parametrize("cls", [Core, AsyncCore])
@pytest.mark.parametrize("address", [PUBLIC_IP, "2001:4860:4860::8888"], ids=["ipv4", "ipv6"])
def test_a_selector_may_answer_an_ipaddress_address(
    cls: type[Core[Req] | AsyncCore[Req]], address: str
) -> None:
    stub = Lookups({address: {"body": {**FREE, "ip": address, "is_vpn": True}}})
    client = (InternetData if cls is Core else AsyncInternetData)(
        cache=False, retries=0, transport=stub.transport
    )
    selector: Any = lambda request: ipaddress.ip_address(request.ip)
    core = cls(
        Options(client=client, ip_selector=selector, block_condition={"is_vpn": True}),
        default_selector,
    )

    found: Any = core.evaluate(Req(address))
    if isinstance(core, AsyncCore):
        found = asyncio.run(found)

    assert found is not None and found.blocked is True
    assert found.ip == address and found.error is None


def _lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == "internetdata"]


@pytest.mark.parametrize("wrapped", [False, True], ids=["async def", "a lambda around one"])
def test_an_async_on_warn_loses_no_line_on_the_sync_core(
    wrapped: bool, caplog: pytest.LogCaptureFixture
) -> None:
    async def sink(message: str) -> None:
        pass

    on_warn: Any = (lambda message: sink(message)) if wrapped else sink
    core: Core[Req] = Core(Options(on_warn=on_warn), lambda request: request.ip)

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        core.evaluate(Req(None))
        core.evaluate(Req("10.0.0.1"))

    lines = _lines(caplog)
    assert any("no API key" not in line and "could not resolve" in line for line in lines), lines
    assert any("as 10.0.0.1, which is not a public address" in line for line in lines), lines
    assert sum("on_warn must be a plain function" in line for line in lines) == 1, lines


def test_the_async_core_awaits_an_async_on_warn(caplog: pytest.LogCaptureFixture) -> None:
    said: list[str] = []

    async def sink(message: str) -> None:
        await asyncio.sleep(0)
        said.append(message)

    async def main() -> None:
        stub = Lookups({PUBLIC_IP: {"status": 500, "body": {"error": "down"}}})
        async with AsyncInternetData(
            "k_1", cache=False, retries=0, transport=stub.transport
        ) as client:
            on_warn: Any = sink
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, on_warn=on_warn), default_selector
            )
            await core.evaluate(Req(None))
            assert len(said) == 1 and "could not resolve" in said[0], said
            await core.evaluate(Req(PUBLIC_IP))
            assert len(said) == 2 and "a lookup raised server_error" in said[1], said

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        asyncio.run(main())

    assert _lines(caplog) == []


def test_the_async_core_logs_what_it_says_while_it_is_built(
    caplog: pytest.LogCaptureFixture,
) -> None:
    said: list[str] = []

    async def sink(message: str) -> None:
        said.append(message)

    on_warn: Any = sink
    with caplog.at_level(logging.WARNING, logger="internetdata"):
        AsyncCore(Options(on_warn=on_warn), default_selector)

    lines = _lines(caplog)
    assert "no API key is set" in lines[0] and "on_warn must be a plain function" in lines[1]
    assert len(lines) == 2 and said == []


def test_an_async_on_warn_that_raises_does_not_fail_the_request(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def sink(message: str) -> None:
        raise RuntimeError("the warning sink is down")

    async def main() -> Lookup | None:
        on_warn: Any = sink
        core: AsyncCore[Req] = AsyncCore(Options(api_key="k_1", on_warn=on_warn), lambda _: None)
        return await core.evaluate(Req())

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        lookup = asyncio.run(main())

    assert lookup is not None and lookup.blocked is False
    assert "could not resolve a client address" in caplog.text
    assert "the warning sink is down" in caplog.text


def test_an_async_on_warn_on_a_guard_loses_no_line(caplog: pytest.LogCaptureFixture) -> None:
    async def sink(message: str) -> None:
        pass

    on_warn: Any = sink
    guard = Guard({"asn": {"type": "hosting"}}, on_warn=on_warn)

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        guard.blocks(Lookup(blocked=False, ip=PUBLIC_IP, result=to_result(FREE)))

    assert "asn.type" in caplog.text and "on_warn must be a plain function" in caplog.text


def test_an_on_warn_that_schedules_its_own_task_is_left_to_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    said: list[str] = []
    tasks: list[asyncio.Task[None]] = []

    async def send(message: str) -> None:
        said.append(message)

    def on_warn(message: str) -> Any:
        tasks.append(asyncio.ensure_future(send(message)))
        return tasks[-1]

    async def main() -> None:
        core: AsyncCore[Req] = AsyncCore(Options(api_key="k_1", on_warn=on_warn), lambda _: None)
        await core.evaluate(Req())
        await asyncio.gather(*tasks)

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        asyncio.run(main())

    assert len(said) == 1 and _lines(caplog) == []


@pytest.mark.parametrize("how", ["stuck", "cancels itself"])
def test_an_async_on_warn_that_never_delivers_neither_holds_nor_fails_the_request(
    how: str, caplog: pytest.LogCaptureFixture
) -> None:
    async def sink(message: str) -> None:
        if how == "stuck":
            await asyncio.Event().wait()
        raise asyncio.CancelledError

    async def main() -> Lookup | None:
        on_warn: Any = sink
        core: AsyncCore[Req] = AsyncCore(
            Options(api_key="k_1", timeout=0.05, on_warn=on_warn), lambda _: None
        )
        return await asyncio.wait_for(core.evaluate(Req()), 5)

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        lookup = asyncio.run(main())

    assert lookup is not None and lookup.blocked is False
    assert "could not resolve a client address" in caplog.text


def test_a_request_canceled_while_an_async_on_warn_runs_stays_canceled(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def sink(message: str) -> None:
        await asyncio.Event().wait()

    async def main() -> bool:
        on_warn: Any = sink
        core: AsyncCore[Req] = AsyncCore(Options(api_key="k_1", on_warn=on_warn), lambda _: None)
        request = asyncio.ensure_future(core.evaluate(Req()))
        await asyncio.sleep(0.05)
        request.cancel()
        await asyncio.wait([request])
        return request.cancelled()

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        assert asyncio.run(main()) is True

    assert "could not resolve a client address" in caplog.text


@pytest.mark.parametrize("fail_closed", [False, True], ids=["fail-open", "fail-closed"])
@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_lookup_that_raises_anything_else_is_logged_once_a_minute(
    flavor: str, fail_closed: bool, caplog: pytest.LogCaptureFixture
) -> None:
    client: Any = InternetData() if flavor == "sync" else AsyncInternetData()
    if flavor == "sync":
        client.close()
    else:
        asyncio.run(client.aclose())
    options: Options[Req] = Options(client=client, fail_closed=fail_closed)
    built: Any = (Core if flavor == "sync" else AsyncCore)(options, default_selector)

    with caplog.at_level(logging.ERROR, logger="internetdata"):
        for _ in range(3):
            found = (
                built.evaluate(Req()) if flavor == "sync" else asyncio.run(built.evaluate(Req()))
            )
            assert found is not None and found.blocked is fail_closed
            assert type(found.error) is RuntimeError

    [line] = [record.getMessage() for record in caplog.records]
    assert "a lookup raised RuntimeError" in line
    assert ("refused" if fail_closed else "let through") in line
    assert PUBLIC_IP not in line and "closed." not in line
