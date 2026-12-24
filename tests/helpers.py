"""Test doubles and corpus loading, shared by every test module.

Every corpus assertion runs against BOTH clients. `ClientAdapter` drives the async one
through the synchronous surface so the corpus is written once: two bindings that disagree
with each other are exactly what the corpus exists to catch, and asserting only the sync
client would leave half of this library unchecked.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import socket
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn, Self

import httpx
import pytest

from internetdata import AsyncInternetData, InternetData, Result
from internetdata._core import Address, AsyncClock, Clock

TESTDATA: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent.parent / "testdata" / "testdata.json").read_text()
)

API = "https://api.example"
API_KEY = "secret-key"

# The flags an answer may leave out, the free plan's does, and that read None then, never False.
# The one list every check on them reads.
LEFT_OUT_FLAGS = (
    "is_bot",
    "is_carrier",
    "is_satellite",
    "is_ssh",
    "is_smtp",
    "is_web",
    "is_dns_resolver",
    "is_bittorrent",
    "is_ispproxy",
    "is_place",
)

# The objects an answer may leave out the same way: None, never an empty object.
LEFT_OUT_OBJECTS = ("company", "abuse")

LIST_PATH = "/api/v2/database/list"
DOWNLOAD_PATH = "/api/v2/database/download"
METADATA_PATH = "/api/v2/database/metadata"
CHECKSUM_PATH = "/api/v2/database/checksum"
DOWNLOADS_PATH = "/api/v2/database/downloads"


class ClientFactory:
    """Builds clients of one flavor and closes every one of them afterwards.

    Carries `kind` because a test double sometimes has to know which flavor it is about
    to serve: a handler that blocks a thread is right for the sync client and wrong for
    the async one, where it would serialize the very thing under test.
    """

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self._built: list[ClientAdapter] = []

    def __call__(self, **options: Any) -> ClientAdapter:
        adapter = ClientAdapter(self.kind, **options)
        self._built.append(adapter)
        return adapter

    def close_all(self) -> None:
        for adapter in self._built:
            adapter.close()


class ClientAdapter:
    """One synchronous surface over both clients.

    The download path is not one method shared by two clients: the async one writes each
    chunk from a worker thread rather than blocking the event loop, so it is genuinely
    different code and has to be asserted as such.
    """

    def __init__(self, kind: str, **options: Any) -> None:
        options.setdefault("api_key", API_KEY)
        options.setdefault("base_url", API)
        self.kind = kind
        self.client: InternetData | AsyncInternetData = (
            InternetData(**options) if kind == "sync" else AsyncInternetData(**options)
        )
        self.database = DatabaseAdapter(self.client)
        self.oauth = OauthAdapter(self.client)

    def is_bogon(self, ip: str) -> bool:
        return self.client.is_bogon(ip)

    def lookup(self, ip: Address, **kwargs: Any) -> Result:
        return self._call("lookup", ip, **kwargs)  # type: ignore[no-any-return]

    def lookup_asn(self, asn: Any, **kwargs: Any) -> Any:
        return self._call("lookup_asn", asn, **kwargs)

    def lookup_domain(self, domain: str, **kwargs: Any) -> Any:
        return self._call("lookup_domain", domain, **kwargs)

    def my_ip(self, **kwargs: Any) -> Result:
        return self._call("my_ip", **kwargs)  # type: ignore[no-any-return]

    def my_entitlement(self, **kwargs: Any) -> Any:
        return self._call("my_entitlement", **kwargs)

    def lookup_batch(self, ips: Any, **kwargs: Any) -> dict[str, Any]:
        return self._call("lookup_batch", ips, **kwargs)  # type: ignore[no-any-return]

    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        method = getattr(self.client, name)
        if isinstance(self.client, InternetData):
            return method(*args, **kwargs)
        return asyncio.run(method(*args, **kwargs))

    def close(self) -> None:
        if isinstance(self.client, InternetData):
            self.client.close()
        else:
            asyncio.run(self.client.aclose())


class DatabaseAdapter:
    """The `database` surface of whichever client this run is exercising."""

    def __init__(self, client: InternetData | AsyncInternetData) -> None:
        self._client = client

    def list(self, **kwargs: Any) -> Any:
        return self._call("list", **kwargs)

    def metadata(self, database_id: str, **kwargs: Any) -> Any:
        return self._call("metadata", database_id, **kwargs)

    def checksums(self, database_id: str, format: str, **kwargs: Any) -> Any:
        return self._call("checksums", database_id, format, **kwargs)

    def downloads(self, *args: Any, **kwargs: Any) -> Any:
        return self._call("downloads", *args, **kwargs)

    def download_url(self, database_id: str, format: str, **kwargs: Any) -> Any:
        return self._call("download_url", database_id, format, **kwargs)

    def download(self, database_id: str, format: str, path: Any, **kwargs: Any) -> Any:
        return self._call("download", database_id, format, path, **kwargs)

    def download_bytes(self, database_id: str, format: str, **kwargs: Any) -> Any:
        return self._call("download_bytes", database_id, format, **kwargs)

    # Keyword arguments are forwarded untouched and none is named here: a `timeout`
    # in this signature would swallow the TypeError a transfer must raise for one.
    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        method = getattr(self._client.database, name)
        if isinstance(self._client, InternetData):
            return method(*args, **kwargs)
        return asyncio.run(method(*args, **kwargs))


class OauthAdapter:
    """The `oauth` surface of whichever client this run is exercising."""

    def __init__(self, client: InternetData | AsyncInternetData) -> None:
        self._client = client

    def use_clock(self, clock: FakeClock) -> None:
        if isinstance(self._client, InternetData):
            self._client.oauth._clock = clock
        else:
            self._client.oauth._clock = AsyncFakeClock(clock)

    def metadata(self, **kwargs: Any) -> Any:
        return self._call("metadata", **kwargs)

    def device_authorization(self, client_id: str, **kwargs: Any) -> Any:
        return self._call("device_authorization", client_id, **kwargs)

    def exchange_device_code(self, client_id: str, device_code: str, **kwargs: Any) -> Any:
        return self._call("exchange_device_code", client_id, device_code, **kwargs)

    def exchange_refresh_token(self, client_id: str, refresh_token: str, **kwargs: Any) -> Any:
        return self._call("exchange_refresh_token", client_id, refresh_token, **kwargs)

    def exchange_authorization_code(
        self, client_id: str, code: str, code_verifier: str, redirect_uri: str, **kwargs: Any
    ) -> Any:
        return self._call(
            "exchange_authorization_code", client_id, code, code_verifier, redirect_uri, **kwargs
        )

    def revoke(self, client_id: str, token: str, **kwargs: Any) -> Any:
        return self._call("revoke", client_id, token, **kwargs)

    def register(self, redirect_uris: Any, **kwargs: Any) -> Any:
        return self._call("register", redirect_uris, **kwargs)

    # These three make no request, so they are plain methods on both clients.
    def authorization_url(self, *args: Any, **kwargs: Any) -> Any:
        return self._client.oauth.authorization_url(*args, **kwargs)

    def create_pkce(self) -> Any:
        return self._client.oauth.create_pkce()

    def pkce_challenge(self, verifier: str) -> Any:
        return self._client.oauth.pkce_challenge(verifier)

    def poll_device_token(self, client_id: str, device: Any, **kwargs: Any) -> Any:
        return self._call("poll_device_token", client_id, device, **kwargs)

    def _call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        method = getattr(self._client.oauth, name)
        if isinstance(self._client, InternetData):
            return method(*args, **kwargs)
        return asyncio.run(method(*args, **kwargs))


# Past this many requests, waits or clock reads, a loop under test fails its test.
LOOP_BOUND = 16


class LoopBound:
    """Ends a test whose code under test does not end.

    Past its cap a stub or a fake clock calls `trip`, which BLOCKS for good rather than
    raising: an exception can be swallowed by the very loop it is meant to stop, a wait
    cannot. `settle` notices the trip and fails the test from outside the call.
    """

    def __init__(self) -> None:
        self.why = ""
        self.tripped = threading.Event()

    def trip(self, why: str) -> NoReturn:
        self.why = why
        self.tripped.set()
        threading.Event().wait()
        raise AssertionError("unreachable")


def settle(call: Callable[[], Any], bound: LoopBound | None = None, within: float = 10.0) -> Any:
    """What `call` returned, or the exception it raised, run on a thread of its own so a
    call that never ends fails the test instead of hanging the suite."""
    outcome: list[Any] = []

    def run() -> None:
        try:
            outcome.append(call())
        except BaseException as exc:  # noqa: BLE001 - the outcome under test
            outcome.append(exc)

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    give_up = time.monotonic() + within
    while worker.is_alive():
        if bound is not None and bound.tripped.is_set():
            pytest.fail(f"{bound.why}: the call under test does not end")
        if time.monotonic() > give_up:
            pytest.fail(f"the call under test did not settle within {within}s")
        worker.join(0.02)
    return outcome[0]


class FakeClock(Clock):
    """A poll's sleep and monotonic clock, replaced together, recording every wait in
    seconds. Past LOOP_BOUND waits, or twice that many clock reads, it trips `bound`."""

    def __init__(self, bound: LoopBound, short: float = 0.0) -> None:
        self.waits: list[float] = []
        self._elapsed = 0.0
        self._reads = 0
        self._bound = bound
        # Each wait of at least 1 ms wakes this many seconds before the clock has moved
        # its delay, as a runtime timer may.
        self._short = short

    def now(self) -> float:
        self._reads += 1
        if self._reads > 2 * LOOP_BOUND:
            self._bound.trip(f"read the clock {self._reads} times")
        return self._elapsed

    def sleep(self, seconds: float) -> None:
        if len(self.waits) == LOOP_BOUND:
            self._bound.trip(f"waited more than {LOOP_BOUND} times")
        self.waits.append(seconds)
        self._elapsed += seconds - self._short if seconds >= 0.001 else seconds


class AsyncFakeClock(AsyncClock):
    """`FakeClock`, for the async client."""

    def __init__(self, clock: FakeClock) -> None:
        self._clock = clock

    def now(self) -> float:
        return self._clock.now()

    async def sleep(self, seconds: float) -> None:
        self._clock.sleep(seconds)


class OauthStub:
    """Answers from a list of replies in order, repeating the last, and keeps every request
    that left the client. Past `limit` requests it trips `bound` rather than answering."""

    def __init__(
        self, replies: list[dict[str, Any]], bound: LoopBound, limit: int = LOOP_BOUND
    ) -> None:
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)
        self._replies = replies
        self._bound = bound
        self._limit = limit

    def _handle(self, request: httpx.Request) -> httpx.Response:
        if len(self.requests) == self._limit:
            self._bound.trip(f"sent more than {self._limit} request(s)")
        self.requests.append(request)
        reply = self._replies[min(len(self.requests), len(self._replies)) - 1]
        body = reply["rawBody"] if "rawBody" in reply else json.dumps(reply["body"])
        return httpx.Response(
            reply["status"], content=body.encode(), headers={"content-type": "application/json"}
        )


class Stub:
    """A transport that answers one route from a table and records every request.

    Keyed by path, so a test says what `/api/v2/database/list` answers without having to
    know how the client spells the query string. Recording the requests is what lets a
    test assert how MANY were made, which is the only way to tell a retry policy from an
    intention.
    """

    def __init__(self, routes: dict[str, dict[str, Any]]) -> None:
        self.routes = routes
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    @property
    def calls(self) -> list[str]:
        return [str(request.url) for request in self.requests]

    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        route = self.routes.get(request.url.path)
        if route is None:
            return httpx.Response(404, json={"rc": "UNKNOWN_DATASET"})
        if "raw" in route:
            # Bytes as they are, for a body that is not JSON at all.
            return httpx.Response(
                route.get("status", 200), content=route["raw"], headers=route.get("headers")
            )
        return httpx.Response(
            route.get("status", 200), json=self._body(route), headers=route.get("headers")
        )

    def _served(self, path: str) -> int:
        return len([request for request in self.requests if request.url.path == path])

    def _body(self, route: dict[str, Any]) -> Any:
        """One body, or the next of several.

        A route carrying `bodies` answers them in order and then repeats the last, which
        is how a test says "the second key sees a different catalog" without standing up
        a second transport and losing the shared request record.
        """
        if "bodies" not in route:
            return route["body"]
        bodies = route["bodies"]
        return bodies[min(self._served(self.requests[-1].url.path) - 1, len(bodies) - 1)]


class Lookups:
    """A transport that answers lookups from a table keyed by address, and records what it
    was asked for, so "never touched the network" is asserted rather than assumed."""

    def __init__(self, routes: dict[str, dict[str, Any]]) -> None:
        self.routes = routes
        self.calls: list[str] = []
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(f"{request.method} {request.url}")
        if request.url.path == "/batch":
            return self._batch(request)
        ip = _ip_of(request)
        route = self.routes.get(ip)
        if route is None:
            return httpx.Response(400, json={"error": "not a valid IP address"})
        return httpx.Response(
            route.get("status", 200), json=route["body"], headers=route.get("headers")
        )

    # A POST /batch is answered the way the API answers one: every address the table
    # knows is a result if its route is a 200 and an entry error otherwise, and an
    # unknown address is the 400 the API gives a string that is not one.
    def _batch(self, request: httpx.Request) -> httpx.Response:
        results: dict[str, Any] = {}
        errors: dict[str, Any] = {}
        for ip in json.loads(request.content or b"{}").get("ips", []):
            route = self.routes.get(ip)
            if route is None:
                errors[ip] = {"status": 400, "error": "not a valid IP address"}
            elif route.get("status", 200) == 200:
                results[ip] = route["body"]
            else:
                errors[ip] = {"status": route["status"], "error": route["body"].get("error")}
        return httpx.Response(200, json={"results": results, "errors": errors})


class Meter:
    """A transport that answers slowly enough for concurrent calls to overlap, and
    records the peak number in flight.

    Asserting the PEAK is the only way to tell a real limit from an option that was
    accepted and ignored. The sync client drives this from a thread pool, so the counters
    need a lock; the async one drives it from one event loop, where they do not.
    """

    def __init__(self, kind: str, delay: float = 0.02) -> None:
        self.in_flight = 0
        self.peak = 0
        self.calls = 0
        self._lock = threading.Lock()
        handler = self._handle_sync if kind == "sync" else self._handle_async
        self.transport = httpx.MockTransport(handler)
        self._delay = delay

    def _handle_sync(self, request: httpx.Request) -> httpx.Response:
        self._enter()
        time.sleep(self._delay)
        return self._leave(request)

    async def _handle_async(self, request: httpx.Request) -> httpx.Response:
        self._enter()
        await asyncio.sleep(self._delay)
        return self._leave(request)

    def _enter(self) -> None:
        with self._lock:
            self.calls += 1
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)

    def _leave(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self.in_flight -= 1
        # A batch arrives as one POST per chunk, so it is answered from the addresses in
        # the body rather than from the path.
        if request.url.path == "/batch":
            ips = json.loads(request.content or b"{}").get("ips", [])
            return httpx.Response(
                200, json={"results": {ip: answer(ip) for ip in ips}, "errors": {}}
            )
        return httpx.Response(200, json=answer(_ip_of(request)))


def answer(ip: str, /, **members: Any) -> dict[str, Any]:
    """The smallest answer the API serves for `ip`: the free plan's shape, with `members` laid
    over it."""
    free = TESTDATA["lookup"][0]["body"]
    return {**free, "ip": ip, **members}


def as_wire(value: Any) -> Any:
    """A lookup answer, or any part of it, back in the shape the API serves it: every member
    this library read as None left out, and a tuple as a list. `raw` is not part of it."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            member.name: as_wire(getattr(value, member.name))
            for member in dataclasses.fields(value)
            if member.name != "raw" and getattr(value, member.name) is not None
        }
    if isinstance(value, tuple):
        return [as_wire(item) for item in value]
    if isinstance(value, dict):
        return {key: as_wire(item) for key, item in value.items()}
    return value


def _ip_of(request: httpx.Request) -> str:
    return request.url.path.lstrip("/")


class LocalServer:
    """A real socket on 127.0.0.1, answering each connection's one request from a thread.

    What a deadline is tested against: `MockTransport` never consults a timeout. Past
    `MAX_REQUESTS` it stops accepting, so a retry loop that never ends waits for good instead
    of spinning, and `settle` fails the test from outside it.
    """

    MAX_REQUESTS = 20

    def __init__(self) -> None:
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._listener.settimeout(0.05)
        host, port = self._listener.getsockname()[:2]
        self.url = f"http://{host}:{port}"
        self.paths: list[str] = []
        self.closed = threading.Event()
        threading.Thread(target=self._serve, daemon=True).start()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.closed.set()
        self._listener.close()

    def answer(self, conn: socket.socket, path: str) -> None:
        raise NotImplementedError

    def _serve(self) -> None:
        while not self.closed.is_set():
            if len(self.paths) >= self.MAX_REQUESTS:
                self.closed.wait(0.05)
                continue
            try:
                conn, _ = self._listener.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        with conn:
            try:
                conn.settimeout(3.0)
                request_line = conn.recv(65536).decode("latin-1").split("\r\n", 1)[0]
                path = request_line.split(" ")[1].split("?", 1)[0] if " " in request_line else ""
                self.paths.append(path)
                self.answer(conn, path)
            except OSError:
                return


class SlowBody(LocalServer):
    """Answers every request with a 200's headers and the first byte of its body, then a
    byte every `trickle` seconds, or nothing more when that is None.

    What httpx's own timeout cannot bound: it limits each read rather than the attempt, so a
    trickle faster than the bound resets it forever. Each response gives up after
    `for_at_most` seconds, so a client that stops honoring its bound fails its test instead
    of hanging the suite.
    """

    def __init__(self, trickle: float | None, for_at_most: float = 3.0) -> None:
        self._trickle = trickle
        self._for_at_most = for_at_most
        super().__init__()

    def answer(self, conn: socket.socket, path: str) -> None:
        give_up = time.monotonic() + self._for_at_most
        conn.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
            b"Content-Length: 100000\r\nConnection: close\r\n\r\n{"
        )
        gap = self._for_at_most if self._trickle is None else self._trickle
        while not self.closed.wait(gap) and time.monotonic() < give_up:
            if self._trickle is not None:
                conn.sendall(b" ")


class SlowTransfer(LocalServer):
    """The API's `302` to a blob on this same server, and that blob in two halves with
    `pause` seconds between them.

    A pause longer than a client's timeout outlasts it twice over: in total, and as the one
    gap between two reads. So neither a deadline over the transfer nor a bound on each read
    can pass unseen.
    """

    BODY = bytes(range(256)) * 64

    def __init__(self, pause: float) -> None:
        self._pause = pause
        super().__init__()

    def answer(self, conn: socket.socket, path: str) -> None:
        if path == DOWNLOAD_PATH:
            conn.sendall(
                f"HTTP/1.1 302 Found\r\nLocation: {self.url}/blob\r\n"
                "Content-Length: 0\r\nConnection: close\r\n\r\n".encode()
            )
            return
        half = len(self.BODY) // 2
        conn.sendall(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\n"
            + f"Content-Length: {len(self.BODY)}\r\nConnection: close\r\n\r\n".encode()
            + self.BODY[:half]
        )
        if not self.closed.wait(self._pause):
            conn.sendall(self.BODY[half:])


def database(base: str, **overrides: Any) -> dict[str, Any]:
    """One served catalog entry, in the wire shape, with the boring fields filled in."""
    entry: dict[str, Any] = {
        "base": base,
        "name": base.replace("_", " ").title(),
        "summary": f"{base} rows",
        "standing": "licensed",
        "open": False,
        "license_type": "standard",
        "starts": "2026-01-01T00:00:00.000Z",
        "expires": None,
        "renews_at": None,
        "notice_due_at": None,
        "versions": [
            {
                "id": f"{base}_v1",
                "version": 1,
                "summary": f"{base} v1",
                "formats": ["csvgz", "mmdb"],
            }
        ],
    }
    entry.update(overrides)
    return entry


PINNED_SPEC = Path(__file__).resolve().parent.parent / "spec" / "openapi.yaml"

# The operations the lookup types read the answers of; the hand-written database and OAuth types
# read every other one, but IAM's (`account*`) and v1's, which this client never calls.
LOOKUP_OPERATIONS = frozenset(
    {"lookupIp", "lookupMyIp", "lookupAsn", "lookupDomain", "lookupBatch", "myEntitlement"}
)


def pinned_spec() -> dict[str, Any]:
    from ruamel.yaml import YAML

    spec: dict[str, Any] = YAML(typ="safe").load(PINNED_SPEC.read_text())
    return spec


def _operations(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        operation["operationId"]: operation
        for path, item in spec["paths"].items()
        if not path.startswith("/api/v1/")
        for operation in item.values()
        if isinstance(operation, dict) and "operationId" in operation
    }


def client_operations(spec: dict[str, Any]) -> set[str]:
    """Every operation whose answer this client reads."""
    return {name for name in _operations(spec) if not name.startswith("account")}


def answered_schemas(spec: dict[str, Any], operations: frozenset[str] | set[str]) -> set[str]:
    """Each object schema the 2xx answers of `operations` reach through their `$ref`s, by
    name: the types a hand-written model has to read."""
    seen: set[str] = set()
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for entry in node:
                walk(entry)
        if not isinstance(node, dict):
            return
        ref = node.get("$ref")
        if ref is None:
            for value in node.values():
                walk(value)
            return
        if ref in seen:
            return
        seen.add(ref)
        target = spec
        for part in ref.removeprefix("#/").split("/"):
            target = target[part]
        if ref.startswith("#/components/schemas/") and "properties" in target:
            found.add(ref.rsplit("/", 1)[1])
        walk(target)

    for name, operation in _operations(spec).items():
        if name in operations:
            for status, response in operation["responses"].items():
                if str(status).startswith("2"):
                    walk(response)
    return found
