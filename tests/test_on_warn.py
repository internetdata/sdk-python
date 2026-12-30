"""An async `on_warn`'s lines belong to the request that said them: a core is one instance for
a whole application, so one list for them all let a request be held by another's line, and two
threads take the same one."""

from __future__ import annotations

import asyncio
import itertools
import logging
import sys
import threading
import time
from typing import Any

import httpx
import pytest
from helpers import TESTDATA

from internetdata import AsyncInternetData
from internetdata.middleware import AsyncCore, Options

FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


def address(request: str) -> str:
    return request


def test_a_request_is_held_by_its_own_lines_alone() -> None:
    async def main() -> None:
        looking = asyncio.Event()
        release = asyncio.Event()
        awaited_by: list[asyncio.Task[Any] | None] = []

        async def serve(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/9.9.9.9":
                looking.set()
                await release.wait()
            return httpx.Response(200, json={**FREE, "ip": request.url.path[1:]})

        async def warn(message: str) -> None:
            awaited_by.append(asyncio.current_task())

        async def yes() -> bool:
            return True

        # Warned of before the first request's lookup, so its line waits while that runs.
        skip: Any = lambda ip: yes() if ip == "9.9.9.9" else False
        on_warn: Any = warn
        async with AsyncInternetData("k_1", transport=httpx.MockTransport(serve)) as client:
            core: AsyncCore[str] = AsyncCore(
                Options(client=client, skip=skip, on_warn=on_warn), address
            )
            first = asyncio.ensure_future(core.evaluate("9.9.9.9"))
            await looking.wait()
            await core.evaluate("8.8.8.8")
            assert awaited_by == [], "another request was handed the first one's line"
            release.set()
            await first
            assert awaited_by == [first]

    asyncio.run(main())


def test_the_lines_of_one_request_share_one_timeout(caplog: pytest.LogCaptureFixture) -> None:
    async def warn(message: str) -> None:
        await asyncio.Event().wait()

    async def yes() -> bool:
        return True

    async def main() -> float:
        transport = httpx.MockTransport(lambda _: httpx.Response(200, json=FREE))
        skip: Any = lambda _: yes()
        on_warn: Any = warn
        async with AsyncInternetData("k_1", transport=transport) as client:
            # Two lines in one request: what `skip` answered, and a member the plan leaves out.
            core: AsyncCore[str] = AsyncCore(
                Options(
                    client=client,
                    skip=skip,
                    on_warn=on_warn,
                    block_condition={"asn": {"type": "hosting"}},
                    timeout=0.5,
                ),
                address,
            )
            started = time.monotonic()
            await core.evaluate("9.9.9.9")
            return time.monotonic() - started

    with caplog.at_level(logging.WARNING, logger="internetdata"):
        held = asyncio.run(main())

    assert 0.45 <= held < 0.95, held
    assert "skip answered an awaitable" in caplog.text and "asn.type" in caplog.text


def test_two_threads_sharing_a_core_never_take_each_others_lines() -> None:
    said: list[int] = []
    raised: list[BaseException] = []
    down = httpx.MockTransport(lambda _: httpx.Response(503, json={}))
    client = AsyncInternetData("k_1", cache=False, retries=0, transport=down)
    # A minute passes at every look at the clock, so every failed lookup says a line.
    minutes = itertools.count(step=61)

    async def warn(message: str) -> None:
        said.append(threading.get_ident())

    on_warn: Any = warn
    core: AsyncCore[str] = AsyncCore(
        Options(client=client, on_warn=on_warn), address, timer=lambda: float(next(minutes))
    )

    async def requests() -> None:
        for _ in range(1500):
            await core.evaluate("9.9.9.9")

    def serve() -> None:
        try:
            asyncio.run(requests())
        except BaseException as err:  # noqa: BLE001 - read on the test's own thread
            raised.append(err)

    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=serve) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        sys.setswitchinterval(interval)

    assert raised == []
    assert said
