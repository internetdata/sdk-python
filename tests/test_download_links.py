"""A download link that cannot be fetched or parsed, and a transfer that dies part way, each
end as this library's `network` error, and one that is no whole http or https URL as the
`server_error` of an empty one. No message, cause or trace holds the signed link."""

from __future__ import annotations

import threading
import traceback
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

import pytest
from helpers import ClientFactory

from internetdata import InternetDataError

SIGNATURE = "X-Amz-Signature=sig0123456789"


class Origin:
    """The API and object storage in one local server: the download route redirects to
    `link`, and every other path is storage."""

    def __init__(self, port: int) -> None:
        self.url = f"http://127.0.0.1:{port}"
        self.port = port
        self.link = ""
        self.stored: list[str] = []


@pytest.fixture
def origin() -> Iterator[Origin]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            if self.path.startswith("/api/"):
                self.redirect(served.link)
                return
            served.stored.append(self.path)
            if self.path.startswith("/hop"):
                self.redirect(unquote(self.path.split("?to=")[1]))
                return
            self.close_connection = True
            self.send_response(200)
            if self.path.startswith("/cut"):
                self.send_header("Content-Length", "1000")
                self.end_headers()
                self.wfile.write(b"x" * 10)
            elif self.path.startswith("/chunks"):
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                self.wfile.write(b"a\r\nxxxxxxxxxx\r\n")
            else:
                self.send_header("Content-Length", "10")
                self.send_header("Content-Encoding", "gzip")
                self.end_headers()
                self.wfile.write(b"x" * 10)

        def redirect(self, to: str) -> None:
            self.send_response(302)
            self.send_header("Location", to)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    served = Origin(server.server_address[1])
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    try:
        yield served
    finally:
        server.shutdown()
        server.server_close()


# Each as `{url}` and `{port}` fill it in, `{wrapped}` being the port plus 65536.
LINKS = {
    "a port past 65535": "http://127.0.0.1:99999/blob?SIG",
    "a port that wraps to the origin's": "http://127.0.0.1:{wrapped}/blob?SIG",
    "a port that is no number": "http://127.0.0.1:abc/blob?SIG",
    "a login and a closed port": "http://u:pw@127.0.0.1:1/blob?SIG",
    "a host that does not resolve": "http://no-such-host.invalid/blob?SIG",
    "a label too long": "http://" + "a" * 70 + ".example/blob?SIG",
    "an empty label": "http://a..b/blob?SIG",
    "a bad punycode label": "http://xn--a/blob?SIG",
    "a closed port": "http://127.0.0.1:1/blob?SIG",
    "a second hop past 65535": "{url}/hop?SIG&to=" + quote("http://127.0.0.1:99999/y", safe=""),
    "a body cut short": "{url}/cut?SIG",
    "a chunked body cut short": "{url}/chunks?SIG",
    "a body that is not the gzip it says": "{url}/gzip?SIG",
}


@pytest.mark.parametrize("method", ["download", "download_bytes"])
@pytest.mark.parametrize("link", LINKS.values(), ids=LINKS)
def test_a_link_that_cannot_be_fetched_is_a_network_error_that_never_holds_it(
    make_client: ClientFactory, origin: Origin, tmp_path: Path, link: str, method: str
) -> None:
    origin.link = link.replace("SIG", SIGNATURE).format(
        url=origin.url, port=origin.port, wrapped=origin.port + 65536
    )
    client = make_client(base_url=origin.url, retries=0)
    rest: tuple[Any, ...] = (tmp_path / "file",) if method == "download" else ()

    with pytest.raises(InternetDataError) as refused:
        getattr(client.database, method)("bogon_ip_v1", "csvgz", *rest)

    err = refused.value
    assert err.kind == "network", err
    assert err.__cause__ is None
    # httpx's own error holds the request, so no error left on this one may hold the link.
    held: BaseException | None = err
    while held is not None:
        request = getattr(held, "_request", None)
        assert request is None or "sig0123456789" not in str(request.url), repr(held)
        held = held.__cause__ or held.__context__
    trace = "".join(traceback.format_exception(err))
    assert "sig0123456789" not in f"{err} {err!r} {trace}"
    assert list(tmp_path.iterdir()) == [], "a failed download leaves no file"


NOT_WHOLE = {
    "a path": "/blob?SIG",
    "no scheme": "//127.0.0.1:{port}/blob?SIG",
    "a name": "blob?SIG",
    "another scheme": "ftp://127.0.0.1/blob?SIG",
    "no host": "http:///blob?SIG",
    "a port and no host": "http://:{port}/blob?SIG",
}


@pytest.mark.parametrize("method", ["download_url", "download", "download_bytes"])
@pytest.mark.parametrize("link", NOT_WHOLE.values(), ids=NOT_WHOLE)
def test_a_link_that_is_no_whole_url_is_never_handed_back(
    make_client: ClientFactory, origin: Origin, tmp_path: Path, link: str, method: str
) -> None:
    origin.link = link.replace("SIG", SIGNATURE).format(port=origin.port)
    client = make_client(base_url=origin.url, retries=0)
    rest: tuple[Any, ...] = (tmp_path / "file",) if method == "download" else ()

    with pytest.raises(InternetDataError) as refused:
        getattr(client.database, method)("bogon_ip_v1", "csvgz", *rest)

    err = refused.value
    assert (err.kind, err.status, err.retryable) == ("server_error", 302, True), err
    assert "sig0123456789" not in "".join(traceback.format_exception(err))
    assert origin.stored == []
    assert list(tmp_path.iterdir()) == [], "a failed download leaves no file"


@pytest.mark.parametrize("method", ["download_url", "download"])
def test_a_link_httpx_cannot_read_is_the_librarys_own_error(
    make_client: ClientFactory, origin: Origin, tmp_path: Path, method: str
) -> None:
    origin.link = f"http:127.0.0.1/blob?{SIGNATURE}"
    client = make_client(base_url=origin.url, retries=0)
    rest: tuple[Any, ...] = (tmp_path / "file",) if method == "download" else ()

    with pytest.raises(InternetDataError) as refused:
        getattr(client.database, method)("bogon_ip_v1", "csvgz", *rest)

    assert refused.value.kind == "server_error", refused.value
    assert "sig0123456789" not in "".join(traceback.format_exception(refused.value))
    assert origin.stored == []


def test_a_port_that_wraps_reaches_nothing(make_client: ClientFactory, origin: Origin) -> None:
    origin.link = f"http://127.0.0.1:{origin.port + 65536}/blob?{SIGNATURE}"

    with pytest.raises(InternetDataError):
        make_client(base_url=origin.url).database.download_bytes("bogon_ip_v1", "csvgz")

    assert origin.stored == []
