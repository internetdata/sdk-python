"""A base URL no request could be sent to is refused where the client is built, without being
repeated, and an empty or a missing one is the default."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from internetdata import AsyncInternetData, InternetData
from internetdata.middleware import (
    AsyncCore,
    Core,
    Options,
    RequestView,
    Selectors,
    bind_selectors,
)

UNSENDABLE = [
    "https://h.example:abc",
    "https://h.example:65536",
    "https://h.example:99999/v",
    "https://h.example:-1",
    "http://[::1",
    "https://é..example",
    "https://xn--a",
    "https://h.example\n",
    "h.example",
    "localhost:8080",
    "ftp://h.example",
    "https://",
    "/v1",
]


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
@pytest.mark.parametrize("base_url", UNSENDABLE, ids=ascii)
def test_a_base_url_no_request_could_be_sent_to_is_refused_where_it_is_set(
    kind: type[InternetData | AsyncInternetData], base_url: str
) -> None:
    with pytest.raises(ValueError, match="base_url") as refused:
        kind("k_1", base_url=base_url)

    assert base_url not in str(refused.value)
    assert refused.value.__context__ is None


@pytest.mark.parametrize("core", [Core, AsyncCore])
def test_a_middleware_refuses_one_where_it_is_built(
    core: type[Core[None] | AsyncCore[None]],
) -> None:
    selectors: Selectors[None] = bind_selectors(lambda _: RequestView(lambda _: None, lambda: None))

    with pytest.raises(ValueError, match="base_url"):
        core(Options(api_key="k_1", base_url="https://h.example:abc"), selectors.default)


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
@pytest.mark.parametrize("base_url", ["", None], ids=["empty", "none"])
def test_an_empty_or_a_missing_base_url_is_the_default(
    kind: type[InternetData | AsyncInternetData], base_url: str | None
) -> None:
    seen: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"ip": "8.8.8.8"})

    client = kind(
        "k_1",
        base_url=base_url,  # type: ignore[arg-type]
        transport=httpx.MockTransport(serve),
        retries=0,
    )

    async def ask(client: AsyncInternetData) -> None:
        await client.my_entitlement()

    with pytest.raises(Exception, match="malformed"):
        if isinstance(client, InternetData):
            client.my_entitlement()
        else:
            asyncio.run(ask(client))

    assert seen == ["https://api.internetdata.io/api/v1/entitlement"]
    link = client.oauth.authorization_url("cid", "https://app.example/cb", "challenge")
    assert link.startswith("https://internetdata.io/oauth/authorize?"), link


def test_the_highest_and_the_lowest_port_are_taken() -> None:
    for base_url in ("https://h.example:0", "https://h.example:65535"):
        InternetData(base_url=base_url)
