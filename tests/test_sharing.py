"""Concurrent misses for one address share one request, a batch's included.

Driven on the clients themselves rather than the one-surface adapter, which runs each
async call in an event loop of its own: sharing needs the callers in one.
"""

from __future__ import annotations

import asyncio
import http.server
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Self

import httpx
import pytest
from helpers import answer

from internetdata import AsyncInternetData, CappedAnswerError, InternetData, InternetDataError

# Long enough that a call started a quarter of it later is still concurrent.
STAGGER = 0.4


class Origin:
    """Answers after a delay, and records each path and each batch's addresses, so a
    request shared or sent twice shows in the count."""

    def __init__(
        self, delay: float, refuse: set[str] | None = None, capped: set[str] | None = None
    ) -> None:
        self.paths: list[str] = []
        self.batched: list[list[str]] = []
        self.refuse = refuse if refuse is not None else set()
        self.capped = capped if capped is not None else set()
        self._delay = delay
        self._lock = threading.Lock()
        self.sync = httpx.MockTransport(self._handle_sync)
        self.aio = httpx.MockTransport(self._handle_async)

    def _handle_sync(self, request: httpx.Request) -> httpx.Response:
        self._record(request)
        time.sleep(self._delay)
        return self._answer(request)

    async def _handle_async(self, request: httpx.Request) -> httpx.Response:
        self._record(request)
        await asyncio.sleep(self._delay)
        return self._answer(request)

    def _record(self, request: httpx.Request) -> None:
        with self._lock:
            self.paths.append(request.url.path)
            if request.url.path == "/batch":
                self.batched.append(json.loads(request.content)["ips"])

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/batch":
            results: dict[str, Any] = {}
            errors: dict[str, Any] = {}
            for ip in json.loads(request.content)["ips"]:
                if ip in self.refuse:
                    errors[ip] = {"status": 403, "error": "forbidden"}
                else:
                    results[ip] = self._body(ip)
            return httpx.Response(200, json={"results": results, "errors": errors})
        ip = request.url.path.lstrip("/")
        if ip in self.refuse:
            return httpx.Response(403, json={"error": "forbidden"})
        return httpx.Response(200, json=self._body(ip))

    def _body(self, ip: str) -> dict[str, Any]:
        return answer(ip, cap_reached=True) if ip in self.capped else answer(ip)


def in_threads(*calls: Any) -> list[Any]:
    """Runs each call on a thread of its own, the nth started n quarter-staggers in when
    asked, and returns each outcome, an exception included."""
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        futures = [pool.submit(call) for call in calls]
        outcomes: list[Any] = []
        for future in futures:
            try:
                outcomes.append(future.result())
            except Exception as err:  # noqa: BLE001 - the outcome is what is asserted
                outcomes.append(err)
    return outcomes


def later(call: Any) -> Any:
    def run() -> Any:
        time.sleep(STAGGER / 4)
        return call()

    return run


def test_sync_concurrent_misses_for_one_address_share_one_request() -> None:
    origin = Origin(0.2)
    with InternetData(transport=origin.sync) as client:
        outcomes = in_threads(*[lambda: client.lookup("45.83.91.1")] * 20)
    assert origin.paths == ["/45.83.91.1"], f"20 callers sent {len(origin.paths)} requests"
    assert all(outcome.ip == "45.83.91.1" for outcome in outcomes)


def test_async_concurrent_misses_for_one_address_share_one_request() -> None:
    origin = Origin(0.2)

    async def main() -> list[Any]:
        async with AsyncInternetData(transport=origin.aio) as client:
            return await asyncio.gather(*(client.lookup("45.83.91.1") for _ in range(20)))

    outcomes = asyncio.run(main())
    assert origin.paths == ["/45.83.91.1"], f"20 callers sent {len(origin.paths)} requests"
    assert all(outcome.ip == "45.83.91.1" for outcome in outcomes)


def test_sync_a_shared_capped_answer_raises_in_every_waiter_with_a_copy_of_its_own() -> None:
    origin = Origin(0.2, capped={"45.83.91.1"})
    with InternetData(transport=origin.sync) as client:
        outcomes = in_threads(*[lambda: client.lookup("45.83.91.1")] * 8)
    assert origin.paths == ["/45.83.91.1"], f"8 callers sent {len(origin.paths)} requests"
    assert all(isinstance(outcome, CappedAnswerError) for outcome in outcomes)
    assert len({id(outcome) for outcome in outcomes}) == 8, "one instance raised in every thread"
    assert all(outcome.result.cap_reached is True for outcome in outcomes)


def test_async_a_shared_capped_answer_raises_in_every_waiter_with_a_copy_of_its_own() -> None:
    origin = Origin(0.2, capped={"45.83.91.1"})

    async def main() -> list[Any]:
        async with AsyncInternetData(transport=origin.aio) as client:
            return await asyncio.gather(
                *(client.lookup("45.83.91.1") for _ in range(8)), return_exceptions=True
            )

    outcomes = asyncio.run(main())
    assert origin.paths == ["/45.83.91.1"], f"8 callers sent {len(origin.paths)} requests"
    assert all(isinstance(outcome, CappedAnswerError) for outcome in outcomes)
    assert len({id(outcome) for outcome in outcomes}) == 8, "one instance raised in every task"


def test_sync_a_batch_joining_a_capped_lookup_in_flight_gets_the_error_for_its_entry() -> None:
    origin = Origin(0.4, capped={"45.83.91.1"})
    with InternetData(transport=origin.sync) as client:
        outcomes = in_threads(
            lambda: client.lookup("45.83.91.1"),
            later(lambda: client.lookup_batch(["45.83.91.1", "45.83.91.2"])),
        )
    assert isinstance(outcomes[0], CappedAnswerError)
    entries = outcomes[1]
    assert isinstance(entries["45.83.91.1"], CappedAnswerError)
    assert entries["45.83.91.1"].result.cap_reached is True
    assert entries["45.83.91.2"].ip == "45.83.91.2"
    assert origin.paths.count("/45.83.91.1") == 1 and "/batch" in origin.paths
    assert origin.batched == [["45.83.91.2"]], "the capped address was awaited, not sent again"


def test_sync_a_shared_failure_reaches_every_waiter_and_is_not_cached() -> None:
    origin = Origin(0.2, refuse={"45.83.91.1"})
    with InternetData(transport=origin.sync, retries=0) as client:
        outcomes = in_threads(*[lambda: client.lookup("45.83.91.1")] * 5)
        assert len(origin.paths) == 1
        for outcome in outcomes:
            assert isinstance(outcome, InternetDataError)
            assert outcome.kind == "forbidden"
        assert len({id(outcome) for outcome in outcomes}) == 5, "waiters raised one instance"
        origin.refuse.clear()
        assert client.lookup("45.83.91.1").ip == "45.83.91.1"
    assert len(origin.paths) == 2, "the failure was cached"


def test_sync_a_batch_awaits_a_lookup_in_flight() -> None:
    origin = Origin(STAGGER)
    with InternetData(transport=origin.sync) as client:
        _, batch = in_threads(
            lambda: client.lookup("45.83.91.1"),
            later(lambda: client.lookup_batch(["45.83.91.1", "45.83.91.2"])),
        )
    assert batch["45.83.91.1"].ip == "45.83.91.1"
    assert origin.batched == [["45.83.91.2"]], "the batch sent the address in flight again"
    assert len(origin.paths) == 2


def test_async_a_batch_awaits_a_lookup_in_flight() -> None:
    origin = Origin(STAGGER)

    async def main() -> Any:
        async with AsyncInternetData(transport=origin.aio) as client:

            async def batch() -> Any:
                await asyncio.sleep(STAGGER / 4)
                return await client.lookup_batch(["45.83.91.1", "45.83.91.2"])

            return (await asyncio.gather(client.lookup("45.83.91.1"), batch()))[1]

    answers = asyncio.run(main())
    assert answers["45.83.91.1"].ip == "45.83.91.1"
    assert origin.batched == [["45.83.91.2"]], "the batch sent the address in flight again"


def test_sync_a_lookup_takes_the_answer_of_the_batch_it_joined() -> None:
    origin = Origin(STAGGER, refuse={"45.83.91.2"})
    with InternetData(transport=origin.sync) as client:
        _, served, refused = in_threads(
            lambda: client.lookup_batch(["45.83.91.1", "45.83.91.2"]),
            later(lambda: client.lookup("45.83.91.1")),
            later(lambda: client.lookup("45.83.91.2")),
        )
    assert served.ip == "45.83.91.1"
    assert isinstance(refused, InternetDataError) and refused.kind == "forbidden"
    assert origin.paths == ["/batch"]


def test_async_a_lookup_takes_the_answer_of_the_batch_it_joined() -> None:
    origin = Origin(STAGGER, refuse={"45.83.91.2"})

    async def main() -> Any:
        async with AsyncInternetData(transport=origin.aio) as client:

            async def lookup(ip: str) -> Any:
                await asyncio.sleep(STAGGER / 4)
                try:
                    return await client.lookup(ip)
                except InternetDataError as err:
                    return err

            return await asyncio.gather(
                client.lookup_batch(["45.83.91.1", "45.83.91.2"]),
                lookup("45.83.91.1"),
                lookup("45.83.91.2"),
            )

    _, served, refused = asyncio.run(main())
    assert served.ip == "45.83.91.1"
    assert isinstance(refused, InternetDataError) and refused.kind == "forbidden"
    assert origin.paths == ["/batch"]


def test_async_a_waiter_outlives_the_leader_it_joined_and_its_own_cancel_is_its_own() -> None:
    origin = Origin(STAGGER)

    async def main() -> Any:
        async with AsyncInternetData(transport=origin.aio) as client:
            leader = asyncio.ensure_future(client.lookup("45.83.91.1"))
            await asyncio.sleep(STAGGER / 8)
            quitter = asyncio.ensure_future(client.lookup("45.83.91.1"))
            waiter = asyncio.ensure_future(client.lookup("45.83.91.1"))
            await asyncio.sleep(STAGGER / 8)
            quitter.cancel()
            leader.cancel()
            with pytest.raises(asyncio.CancelledError):
                await leader
            with pytest.raises(asyncio.CancelledError):
                await quitter
            return await waiter

    assert asyncio.run(main()).ip == "45.83.91.1"
    assert len(origin.paths) == 2, "the waiter should have asked again, once"


@pytest.mark.parametrize("kind", ["sync", "async"])
def test_a_client_without_a_cache_shares_nothing(kind: str) -> None:
    origin = Origin(0.1)
    if kind == "sync":
        with InternetData(transport=origin.sync, cache=False) as client:
            in_threads(
                *[lambda: client.lookup("45.83.91.1")] * 3,
                *[lambda: client.lookup_batch(["45.83.91.1"])] * 2,
            )
    else:

        async def main() -> None:
            async with AsyncInternetData(transport=origin.aio, cache=False) as client:
                await asyncio.gather(
                    *(client.lookup("45.83.91.1") for _ in range(3)),
                    *(client.lookup_batch(["45.83.91.1"]) for _ in range(2)),
                )

        asyncio.run(main())
    assert len(origin.paths) == 5


class KeptAlive:
    """A local API on HTTP/1.1, so a client keeps its connection and reuses it. A lookup
    answers its address, and a download redirects to the file."""

    def __init__(self, delay: float = 0.0) -> None:
        self.paths: list[str] = []
        paths = self.paths
        lock = threading.Lock()

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self) -> None:
                path = self.path.partition("?")[0]
                with lock:
                    paths.append(path)
                time.sleep(delay)
                if path == "/blob":
                    self.send(200, b"rows", {})
                elif path.startswith("/api/v2/database/"):
                    self.send(302, b"", {"Location": f"{url}/blob"})
                else:
                    body = json.dumps(answer(path.removeprefix("/"))).encode()
                    self.send(200, body, {"Content-Type": "application/json"})

            def send(self, status: int, body: bytes, headers: dict[str, str]) -> None:
                self.send_response(status)
                for name, value in {**headers, "Content-Length": str(len(body))}.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_: Any) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        url = self.url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def __enter__(self) -> Self:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def test_one_async_client_serves_one_event_loop_after_another() -> None:
    with KeptAlive() as server:
        client = AsyncInternetData("k_1", base_url=server.url)

        async def look(ip: str) -> str:
            found = await client.lookup(ip)
            assert await client.database.download_bytes("bogon_ip_v1", "csvgz") == b"rows"
            return found.ip

        addresses = ["45.83.91.1", "45.83.91.2", "45.83.91.3"]
        assert [asyncio.run(look(ip)) for ip in addresses] == addresses
        # The cache is shared by the loops.
        assert asyncio.run(client.lookup("45.83.91.1")).ip == "45.83.91.1"
    assert [path for path in server.paths if path.count("/") == 1 and path != "/blob"] == [
        f"/{ip}" for ip in addresses
    ]


def test_event_loops_running_at_once_share_no_request() -> None:
    with KeptAlive(delay=STAGGER) as server:
        client = AsyncInternetData("k_1", base_url=server.url)
        found: list[str] = []

        def run() -> None:
            found.append(asyncio.run(client.lookup("45.83.91.1")).ip)

        threads = [threading.Thread(target=run) for _ in range(2)]
        for thread in threads:
            thread.start()
            time.sleep(STAGGER / 4)
        for thread in threads:
            thread.join(10)
    assert found == ["45.83.91.1", "45.83.91.1"]


def test_a_closed_client_stays_closed_on_every_event_loop() -> None:
    with KeptAlive() as server:
        client = AsyncInternetData("k_1", base_url=server.url)

        async def look_and_close() -> None:
            async with client:
                await client.lookup("45.83.91.1")

        asyncio.run(look_and_close())
        with pytest.raises(RuntimeError, match="closed"):
            asyncio.run(client.lookup("45.83.91.2"))
        asyncio.run(client.aclose())


def test_closing_stops_an_event_loop_that_is_still_running() -> None:
    with KeptAlive() as server:
        client = AsyncInternetData("k_1", base_url=server.url)
        other = asyncio.new_event_loop()
        try:
            other.run_until_complete(client.lookup("45.83.91.1"))
            asyncio.run(client.aclose())
            with pytest.raises(RuntimeError, match="closed"):
                other.run_until_complete(client.lookup("45.83.91.2"))
            other.run_until_complete(client.aclose())
        finally:
            other.close()
    assert server.paths == ["/45.83.91.1"]


ABANDONED = [f"45.83.91.{i}" for i in range(1, 7)]


class Interrupt(BaseException):
    pass


def test_sync_a_batch_that_waited_on_an_interrupted_one_asks_again_as_one_batch() -> None:
    origin = Origin(STAGGER)
    interrupted: list[bool] = []

    def serve(request: httpx.Request) -> httpx.Response:
        response = origin._handle_sync(request)
        if not interrupted:
            interrupted.append(True)
            raise Interrupt
        return response

    with InternetData(transport=httpx.MockTransport(serve), timeout=None) as client:

        def lead() -> Any:
            try:
                return client.lookup_batch(ABANDONED)
            except Interrupt:
                return None

        led, waited = in_threads(lead, later(lambda: client.lookup_batch(ABANDONED)))

    assert led is None
    assert [waited[ip].ip for ip in ABANDONED] == ABANDONED
    assert origin.paths == ["/batch", "/batch"]
    assert origin.batched == [ABANDONED, ABANDONED]


def test_async_a_batch_that_waited_on_a_canceled_one_asks_again_as_one_batch() -> None:
    origin = Origin(STAGGER)

    async def main() -> Any:
        async with AsyncInternetData(transport=origin.aio) as client:
            leader = asyncio.ensure_future(client.lookup_batch(ABANDONED))
            await asyncio.sleep(STAGGER / 4)
            waiter = asyncio.ensure_future(
                client.lookup_batch(ABANDONED, user_agents={}, concurrency=2)
            )
            await asyncio.sleep(STAGGER / 4)
            leader.cancel()
            return await waiter

    waited = asyncio.run(main())

    assert [waited[ip].ip for ip in ABANDONED] == ABANDONED
    assert origin.paths == ["/batch", "/batch"]
    assert origin.batched == [ABANDONED, ABANDONED]
