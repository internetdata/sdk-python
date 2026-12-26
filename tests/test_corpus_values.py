"""The corpus's `retryAfter` and `unreadable` values, each through a response a local origin
serves."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import InternetDataError, _core

RETRY_AFTER: dict[str, Any] = TESTDATA["retryAfter"]
UNREADABLE: dict[str, Any] = TESTDATA["unreadable"]


@pytest.fixture(autouse=True)
def tiny_backoff(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.01)


@contextmanager
def origin(status: int, body: bytes, headers: dict[str, str]) -> Iterator[tuple[str, list[str]]]:
    """A local server answering every request alike: its URL, and the paths it was asked."""
    asked: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.path)
            self.send_response(status)
            for name, value in {**headers, "Content-Length": str(len(body))}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", asked
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("case", RETRY_AFTER["cases"], ids=lambda c: c["value"])
def test_corpus_retry_after(make_client: ClientFactory, case: dict[str, str]) -> None:
    kind, requests = ("quota_exceeded", 1) if case["expect"] == "quota" else ("rate_limited", 2)
    body = json.dumps(RETRY_AFTER["body"]).encode()
    headers = {"Content-Type": "application/json", "Retry-After": case["value"]}

    with origin(RETRY_AFTER["status"], body, headers) as (url, asked):
        client = make_client(base_url=url, retries=1)
        # On a thread of its own, so a wait as long as the header asks fails instead of hanging.
        answer: Future[Any] = Future()

        def call() -> None:
            try:
                answer.set_result(client.lookup("8.8.8.8"))
            except BaseException as error:  # noqa: BLE001 - handed to the test's thread
                answer.set_exception(error)

        threading.Thread(target=call, daemon=True).start()
        with pytest.raises(InternetDataError) as refused:
            answer.result(timeout=10)

    assert (refused.value.kind, len(asked)) == (kind, requests)


@pytest.mark.parametrize("control", UNREADABLE["controls"], ids=lambda c: c["name"])
def test_corpus_unreadable_controls_answer(
    make_client: ClientFactory, control: dict[str, str]
) -> None:
    ip = json.loads(control["text"])["ip"]
    headers = {"Content-Type": "application/json"}
    with origin(UNREADABLE["status"], control["text"].encode(), headers) as (url, _):
        assert make_client(base_url=url, retries=0).lookup(ip).ip == ip


@pytest.mark.parametrize("case", UNREADABLE["cases"], ids=lambda c: c["name"])
def test_corpus_unreadable(make_client: ClientFactory, case: dict[str, str]) -> None:
    expect = UNREADABLE["expect"]
    headers = {"Content-Type": "application/json"}

    with origin(UNREADABLE["status"], case["text"].encode(), headers) as (url, asked):
        client = make_client(base_url=url, retries=1)
        try:
            client.lookup("146.70.116.130")
        except InternetDataError as error:
            got = (error.kind, error.retryable, error.status, len(asked))
        else:
            pytest.fail(f"unreadable/{case['name']}: answered, want {expect['kind']}")

    want = (expect["kind"], expect["retryable"], UNREADABLE["status"], 2)
    assert got == want, f"unreadable/{case['name']}"
