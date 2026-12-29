"""An answer past what Python can read is the retried `server_error` of any other the client
cannot read, never a raw `RecursionError` or `OverflowError`, and in a batch it is the failing
address's alone."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientAdapter, ClientFactory

from internetdata import InternetDataError

PLACE = next(c for c in TESTDATA["lookup"] if c["name"] == "paid-full-shape")["body"]

CALLS: dict[str, Callable[[ClientAdapter], Any]] = {
    "lookup": lambda client: client.lookup("8.8.8.8"),
    "my_ip": lambda client: client.my_ip(),
    "list": lambda client: client.database.list(),
    "my_entitlement": lambda client: client.my_entitlement(),
    "oauth": lambda client: client.oauth.metadata(),
}

DEEP = "[" * 200_000 + "]" * 200_000


class Raw:
    """A transport answering every request with `body` as it stands, counting them."""

    def __init__(self, status: int, body: str) -> None:
        self.asked = 0
        self.status = status
        self.body = body
        self.transport = httpx.MockTransport(self._serve)

    def _serve(self, request: httpx.Request) -> httpx.Response:
        self.asked += 1
        return httpx.Response(
            self.status, content=self.body, headers={"content-type": "application/json"}
        )


def failure(call: Callable[[], Any]) -> InternetDataError:
    with pytest.raises(InternetDataError) as raised:
        call()
    return raised.value


@pytest.mark.parametrize("name", list(CALLS))
@pytest.mark.parametrize(
    "body",
    [DEEP, '{"ip": "8.8.8.8", "extra": ' + DEEP + "}", '{"databases": ' + DEEP + "}"],
    ids=["alone", "an extra member", "a catalog"],
)
def test_json_nested_past_pythons_limit_is_its_failure(
    make_client: ClientFactory, name: str, body: str
) -> None:
    origin = Raw(200, body)
    client = make_client(transport=origin.transport, cache=False, retries=0)

    err = failure(lambda: CALLS[name](client))

    assert (err.kind, err.status) == ("server_error", 200), repr(err)


@pytest.mark.parametrize(("status", "kind"), [(401, "unauthorized"), (500, "server_error")])
def test_a_failure_with_such_a_body_keeps_its_status(
    make_client: ClientFactory, status: int, kind: str
) -> None:
    client = make_client(transport=Raw(status, DEEP).transport, cache=False, retries=0)

    err = failure(lambda: client.lookup("8.8.8.8"))

    assert (err.kind, err.status) == (kind, status), repr(err)


def test_a_latitude_past_a_floats_range_is_its_failure_and_one_entrys_in_a_batch(
    make_client: ClientFactory,
) -> None:
    huge = {**PLACE, "ip": "8.8.8.8", "location": {**PLACE["location"], "latitude": 10**400}}
    origin = Raw(200, json.dumps(huge))
    client = make_client(transport=origin.transport, cache=False, retries=0)
    assert failure(lambda: client.lookup("8.8.8.8")).kind == "server_error"

    good = {**PLACE, "ip": "9.9.9.9"}
    batch = Raw(200, json.dumps({"results": {"8.8.8.8": huge, "9.9.9.9": good}}))
    client = make_client(transport=batch.transport, cache=False, retries=0)
    entries = client.lookup_batch(["8.8.8.8", "9.9.9.9"])
    assert isinstance(entries["8.8.8.8"], InternetDataError)
    assert getattr(entries["9.9.9.9"], "ip", None) == "9.9.9.9"


def test_an_entry_status_past_a_floats_range_is_one_entrys_failure(
    make_client: ClientFactory,
) -> None:
    good = json.dumps({**PLACE, "ip": "9.9.9.9"})
    body = f'{{"results": {{"9.9.9.9": {good}}}, "errors": {{"8.8.8.8": {{"status": 1e400}}}}}}'
    client = make_client(transport=Raw(200, body).transport, cache=False, retries=0)

    entries = client.lookup_batch(["8.8.8.8", "9.9.9.9"])

    assert isinstance(entries["8.8.8.8"], InternetDataError)
    assert entries["8.8.8.8"].kind == "server_error"
    assert getattr(entries["9.9.9.9"], "ip", None) == "9.9.9.9"
