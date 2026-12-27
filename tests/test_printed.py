"""What a dump of a client, and of a failed call's local variables, prints: never the API key,
nor a password in the base URL."""

from __future__ import annotations

import base64
import pprint
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from helpers import ClientFactory

import internetdata
from internetdata import AsyncInternetData, InternetData, InternetDataError
from internetdata.middleware import (
    AsyncCore,
    Core,
    Options,
    RequestView,
    Selectors,
    bind_selectors,
)

KEY = "k_printed_3f9a"
PASSWORD = "hunter2"
SECRETS = (KEY, PASSWORD, base64.b64encode(f"bob:{PASSWORD}".encode()).decode())
PACKAGE = str(Path(internetdata.__file__).parent)


def printed(value: object, depth: int = 2) -> str:
    """What `repr`, `pprint` and `vars` print of `value`, of its attributes and of theirs."""
    out = [repr(value), pprint.pformat(value)]
    members = getattr(value, "__dict__", None)
    if members is not None:
        out.append(pprint.pformat(vars(value)))
        if depth:
            out.extend(printed(member, depth - 1) for member in members.values())
    return "\n".join(out)


def local_variables(error: BaseException) -> str:
    """The local variables of each of this library's frames on the way to `error`, its causes
    included, as a traceback that records them prints them."""
    out: list[str] = []
    seen: list[BaseException] = []
    todo: list[BaseException | None] = [error]
    while todo:
        at = todo.pop()
        if at is None or at in seen:
            continue
        seen.append(at)
        trace = traceback.TracebackException.from_exception(at, capture_locals=True)
        out.extend(
            f"{frame.name}: {frame.locals}"
            for frame in trace.stack
            if frame.filename.startswith(PACKAGE)
        )
        todo += [at.__cause__, at.__context__]
    return "\n".join(out)


def assert_no_secret(text: str) -> None:
    for secret in SECRETS:
        found = text.find(secret)
        assert found < 0, text[max(0, found - 200) : found + 60]


def middleware_core(client: InternetData | AsyncInternetData) -> Any:
    selectors: Selectors[None] = bind_selectors(lambda _: RequestView(lambda _: None, lambda: None))
    if isinstance(client, InternetData):
        return Core(Options(client=client), selectors.default)
    return AsyncCore(Options(client=client), selectors.default)


def test_neither_the_key_nor_a_password_is_printed(make_client: ClientFactory) -> None:
    def refused(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    adapter = make_client(
        api_key=KEY,
        base_url=f"https://bob:{PASSWORD}@api.example",
        transport=httpx.MockTransport(refused),
        retries=0,
    )
    client = adapter.client

    def dumps() -> str:
        core = middleware_core(client)
        return "\n".join(map(printed, (client, client.database, client.oauth, core)))

    assert_no_secret(dumps())
    calls: list[Callable[[], object]] = [
        lambda: adapter.lookup("8.8.8.8"),
        adapter.database.list,
        lambda: adapter.database.download_bytes("x", "mmdb"),
        lambda: adapter.oauth.revoke("cid", "token"),
    ]
    for call in calls:
        with pytest.raises(InternetDataError) as failed:
            call()
        frames = local_variables(failed.value)
        assert "'client': " in frames, frames
        assert_no_secret(frames)
    # A client that has sent a request holds the key in its headers as well.
    assert_no_secret(dumps())
