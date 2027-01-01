"""A user and a password inside a base URL go on each API request as a Basic header where
there is no key, and where there is one the key goes instead. They never reach the apex the
sign-in calls go to, nothing the library prints, nor a link for a visitor's browser. A base URL no request
could be sent to is refused where the client is built, without being repeated."""

from __future__ import annotations

import asyncio
import logging
import pprint
import threading
import traceback
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import AsyncInternetData, InternetData, InternetDataError
from internetdata.middleware import Core, Options, RequestView, bind_selectors

PASSWORD = "hunter2"
BASIC = "Basic Ym9iOmh1bnRlcjI="
FREE = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]


@pytest.fixture
def origin() -> Iterator[tuple[str, list[tuple[str, str | None]]]]:
    """A local server answering every request with a 404: its host and port, and each path
    asked with the `Authorization` it came with."""
    asked: list[tuple[str, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append((self.path, self.headers.get("Authorization")))
            self.send_response(404)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield f"127.0.0.1:{server.server_address[1]}", asked
    finally:
        server.shutdown()
        server.server_close()


def dumped(value: object) -> str:
    """Everything a dump of `value` shows, three attributes deep."""
    seen: list[str] = []

    def walk(at: object, depth: int) -> None:
        seen.append(repr(at))
        if depth == 3:
            return
        members = getattr(at, "__dict__", None)
        if members is None:
            members = {n: getattr(at, n, None) for n in getattr(at, "__slots__", ())}
        for member in members.values():
            walk(member, depth + 1)

    walk(value, 0)
    return pprint.pformat(seen)


@pytest.mark.parametrize("key", ["k_1", None], ids=["keyed", "keyless"])
def test_a_login_goes_as_a_header_and_is_printed_nowhere(
    make_client: ClientFactory,
    caplog: pytest.LogCaptureFixture,
    origin: tuple[str, list[tuple[str, str | None]]],
    key: str | None,
) -> None:
    host, asked = origin
    client = make_client(base_url=f"http://bob:{PASSWORD}@{host}", api_key=key, retries=0)

    with caplog.at_level(logging.DEBUG):
        for call in (lambda: client.lookup("8.8.8.8"), client.database.list):
            with pytest.raises(InternetDataError) as refused:
                call()
            assert PASSWORD not in "".join(traceback.format_exception(refused.value))

    sent = BASIC if key is None else f"Bearer {key}"
    assert asked == [("/8.8.8.8", sent), ("/api/v2/database/list", sent)]
    assert PASSWORD not in caplog.text
    assert PASSWORD not in dumped(client.client)
    link = client.oauth.authorization_url("cid", "https://app.example/cb", "challenge")
    assert link.startswith(f"http://{host}/oauth/authorize?"), link


class Api:
    """Every API call's answer, and each request's host, path and `Authorization` headers."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, str, list[str]]] = []
        self.transport = httpx.MockTransport(self)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = request.url
        self.asked.append((url.host, url.path, request.headers.get_list("Authorization")))
        if url.path == "/api/v2/database/download":
            return httpx.Response(302, headers={"location": "https://store.example/x?sig=1"})
        if url.path == "/api/v2/database/list":
            return httpx.Response(200, json={"databases": []})
        if request.method == "POST" and url.path == "/batch":
            return httpx.Response(200, json={"results": {"9.9.9.9": {**FREE, "ip": "9.9.9.9"}}})
        if url.path == "/oauth/revoke":
            return httpx.Response(200, json={})
        return httpx.Response(200, json={**FREE, "ip": "8.8.8.8"})


@pytest.mark.parametrize("key", ["k_1", None], ids=["keyed", "keyless"])
def test_every_api_request_carries_the_key_and_the_login_only_without_one(
    make_client: ClientFactory, key: str | None
) -> None:
    api = Api()
    client = make_client(
        base_url=f"https://bob:{PASSWORD}@gateway.example", api_key=key, transport=api.transport
    )

    client.lookup("8.8.8.8")
    client.lookup_batch(["9.9.9.9"])
    client.database.list()
    link = client.database.download_url("vpn_ip_v1", "mmdb")

    sent = [BASIC if key is None else f"Bearer {key}"]
    assert [headers for _, _, headers in api.asked] == [sent] * 4
    assert link == "https://store.example/x?sig=1"


@pytest.mark.parametrize("key", ["k_1", None], ids=["keyed", "keyless"])
@pytest.mark.parametrize(
    ("host", "apex"),
    [
        ("api.internetdata.io", "internetdata.io"),
        ("api-staging.internetdata.io", "staging.internetdata.io"),
        ("gateway.example", "gateway.example"),
    ],
)
def test_the_sign_in_calls_go_to_the_apex_which_never_gets_the_login(
    make_client: ClientFactory, host: str, apex: str, key: str | None
) -> None:
    api = Api()
    client = make_client(
        base_url=f"https://bob:{PASSWORD}@{host}/", api_key=key, transport=api.transport
    )

    client.oauth.revoke("cid", "token")
    link = client.oauth.authorization_url("cid", "https://app.example/cb", "challenge")

    # A gateway signs in through itself, so its login still goes there.
    assert api.asked == [(apex, "/oauth/revoke", [BASIC] if host == apex else [])]
    assert link.startswith(f"https://{apex}/oauth/authorize?"), link
    assert PASSWORD not in link and "bob" not in link


def test_an_empty_login_still_signs_in_at_the_apex(make_client: ClientFactory) -> None:
    client = make_client(base_url="https://@api.internetdata.io")

    link = client.oauth.authorization_url("cid", "https://app.example/cb", "challenge")

    assert link.startswith("https://internetdata.io/oauth/authorize?"), link


UNSENDABLE = [
    f"bob:{PASSWORD}@api.example",
    f"//bob:{PASSWORD}@api.example",
    f"ftp://bob:{PASSWORD}@api.example",
    f" https://bob:{PASSWORD}@api.example",
    f"https://bob:{PASSWORD}@",
    f"https://bob:{PASSWORD}@api.example:abc",
    f"https://bob:{PASSWORD}@[::1",
    f"https://bob:{PASSWORD}#x@api.example",
    f"https://bob:{PASSWORD}?x@api.example",
    f"https://bob:{PASSWORD}/x@api.example",
    f"https://bob:{PASSWORD}\n@api.example",
]


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
@pytest.mark.parametrize("base_url", UNSENDABLE, ids=ascii)
def test_a_login_no_request_could_carry_is_refused_without_being_repeated(
    kind: type[InternetData | AsyncInternetData], base_url: str
) -> None:
    with pytest.raises(ValueError, match="base_url") as refused:
        kind(base_url=base_url)

    assert PASSWORD not in "".join(traceback.format_exception(refused.value))
    assert refused.value.__context__ is None


def test_a_middleware_refuses_one_where_it_is_built() -> None:
    def view(_: None) -> RequestView:
        return RequestView(header=lambda _: None, framework_ip=lambda: None)

    selectors = bind_selectors(view)
    with pytest.raises(ValueError, match="base_url"):
        Core(Options(api_key="k_1", base_url=f"ftp://bob:{PASSWORD}@h"), selectors.default)


@pytest.mark.parametrize("flavor", ["sync", "async"])
def test_a_base_url_with_no_login_is_taken_as_before(flavor: str) -> None:
    kind = InternetData if flavor == "sync" else AsyncInternetData
    seen: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(404, json={})

    client = kind(
        base_url="https://h.example/a%40b", transport=httpx.MockTransport(serve), retries=0
    )
    with pytest.raises(InternetDataError):
        if isinstance(client, InternetData):
            client.lookup("8.8.8.8")
        else:
            asyncio.run(client.lookup("8.8.8.8"))
    assert seen == ["https://h.example/a%40b/8.8.8.8"]


# A password with a raw /, ? or # ends the host early, so the URL read as another host's.
CORPUS = TESTDATA["baseUrlLogin"]
REFUSED = [
    *CORPUS["refused"],
    "https://alice:/456@api.internetdata.io",
    "https://alice:123/x/@y/z@api.internetdata.io",
    "https://alice:1/@localhost:8080",
    "https://alice:123/456@[::1]",
    "https://alice/456@api.internetdata.io",
    "https://bob:pw@alice:123/456@api.internetdata.io",
    "https://proxy.example.test/v1/@edge",
    "https://proxy.example.test:8443/v1/@edge",
    "https://proxy.example.test/a@b",
    "https://proxy.example.test/@v1",
    "https://[::1]/a@b",
    "https://proxy.example.test/v1?to=ops@edge",
    "https://proxy.example.test/v1#@edge",
    "https://proxy.example.test//@edge",
    "https://proxy.example.test/v1\\@edge",
    "https://proxy.example.test\\@edge",
    "https://proxy.example.test:8443\\@edge/v1",
    "https://alice:123\\456@edge",
    "https://proxy.example.test\t@edge",
    "https://proxy.example.test\x7f@edge",
]
# A literal @ is written %40, and a login before the host is taken as it is.
ACCEPTED = [
    *CORPUS["accepted"],
    "https://proxy.example.test/v1/%40edge",
    "https://proxy.example.test:8443/a%40b?to=ops%40edge#%40",
    "https://bob:p%40ss@proxy.example.test/",
    "https://bob:pa@ss@proxy.example.test",
    "https://alice%5Cuser:pa%09ss@proxy.example.test",
    "https://proxy.example.test/a\\b",
]


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
@pytest.mark.parametrize("base_url", REFUSED)
def test_a_password_that_ends_the_host_early_is_refused_where_it_is_set(
    kind: type[InternetData | AsyncInternetData], base_url: str
) -> None:
    sent: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        sent.append(str(request.url))
        return httpx.Response(404, json={})

    with pytest.raises(ValueError, match="base_url") as refused:
        kind("k_1", base_url=base_url, transport=httpx.MockTransport(serve))

    told = str(refused.value)
    for part in ("alice", "123", "456", "internetdata", "localhost", "edge", base_url):
        assert part not in told
    assert refused.value.__context__ is None and sent == []


@pytest.mark.parametrize("kind", [InternetData, AsyncInternetData])
@pytest.mark.parametrize("base_url", ACCEPTED)
def test_an_at_sign_written_as_an_escape_or_before_the_host_is_taken(
    kind: type[InternetData | AsyncInternetData], base_url: str
) -> None:
    kind("k_1", base_url=base_url)
