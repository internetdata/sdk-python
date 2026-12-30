"""What the core takes, a type checker takes too: a selector answering an `ipaddress` address,
and an async `on_warn`. mypy reads this file."""

from __future__ import annotations

import asyncio
import ipaddress

import httpx
from helpers import TESTDATA

from internetdata import AsyncInternetData
from internetdata.middleware import AsyncCore, Guard, Options

FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


def test_an_address_selector_and_an_async_on_warn_type_check() -> None:
    said: list[str] = []

    def select(request: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
        return ipaddress.ip_address(request)

    async def warn(message: str) -> None:
        said.append(message)

    async def main() -> None:
        transport = httpx.MockTransport(lambda _: httpx.Response(200, json=FREE))
        async with AsyncInternetData("k_1", transport=transport) as client:
            options: Options[str] = Options(client=client, ip_selector=select, on_warn=warn)
            core = AsyncCore(options, select)
            found = await core.evaluate("9.9.9.9")
            assert found is not None and found.ip == "9.9.9.9"
            Guard({"is_vpn": True}, on_warn=warn)

    asyncio.run(main())
