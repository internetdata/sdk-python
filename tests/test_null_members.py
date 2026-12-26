"""A null anywhere the spec allows none is refused, on every call that reads an answer.

The API leaves a member out rather than sending it as null. An intermediary or a server
rewriting the answer that sends one has lost something, and read as absent it answered with a
detail, a city or a day silently missing. `place.latitude` and `place.longitude` are the only
members a lookup may send as null, for a place that moves.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import typing
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory

from internetdata import InternetDataError, Result
from internetdata.models import AsnResult, DomainResult, _arms, _hints

ADDRESS = "8.8.8.8"


def corpus(name: str) -> dict[str, Any]:
    body: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == name)["body"]
    return body


# What each answer is read as, and the corpus case whose body holds the most members of it.
ANSWERS: dict[str, tuple[Any, dict[str, Any]]] = {
    "result": (Result, corpus("paid-every-detail")),
    "asn": (AsnResult, corpus("asn-paid-answer")),
    "domain": (DomainResult, corpus("domain-paid-answer")),
}


def members(model: Any, body: Any, path: tuple[str | int, ...] = ()) -> list[tuple[Any, bool]]:
    """Each member `body` serves, at any depth, as its path and whether the spec lets it be
    null."""
    found: list[tuple[Any, bool]] = []
    hints = _hints(model)
    for member in dataclasses.fields(model):
        if member.name == "raw" or member.name not in body:
            continue
        arms = _arms(hints[member.name])
        found.append(((*path, member.name), bool(member.metadata.get("nullable"))))
        (kind,) = (arm for arm in arms if arm is not type(None))
        value = body[member.name]
        if dataclasses.is_dataclass(kind) and isinstance(value, dict):
            found += members(kind, value, (*path, member.name))
        elif typing.get_origin(kind) is tuple and isinstance(value, list):
            item = typing.get_args(kind)[0]
            if dataclasses.is_dataclass(item):
                for n, entry in enumerate(value):
                    if isinstance(entry, dict):
                        found += members(item, entry, (*path, member.name, n))
    return found


def named(path: tuple[str | int, ...]) -> str:
    return ".".join(str(step) for step in path)


Member = tuple[str, tuple[str | int, ...]]
NULLABLE: list[Member] = []
REFUSED: list[Member] = []
for _kind, (_model, _body) in ANSWERS.items():
    for _path, _nullable in members(_model, _body):
        (NULLABLE if _nullable else REFUSED).append((_kind, _path))


def ids(served: list[Member]) -> list[str]:
    return [f"{kind}:{named(path)}" for kind, path in served]


def with_member(body: dict[str, Any], path: tuple[str | int, ...], *, null: bool) -> dict[str, Any]:
    """A copy of `body` with the member at `path` null, or left out."""
    copied = copy.deepcopy(body)
    holder: Any = copied
    for step in path[:-1]:
        holder = holder[step]
    if null:
        holder[path[-1]] = None
    else:
        del holder[path[-1]]
    return copied


def serving(body: dict[str, Any]) -> httpx.MockTransport:
    """Every route answers `body`, a batch's entry for each address asked."""

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/batch":
            ips = json.loads(request.content)["ips"]
            return httpx.Response(200, json={"results": {ip: body for ip in ips}, "errors": {}})
        return httpx.Response(200, json=body)

    return httpx.MockTransport(handle)


def read(make_client: ClientFactory, kind: str, body: dict[str, Any]) -> dict[str, Any]:
    """What each call that reads a `kind` answer made of `body`: the answer, or the error."""
    client = make_client(transport=serving(body), cache=False, retries=0)
    calls: dict[str, dict[str, Callable[[], Any]]] = {
        "result": {
            "lookup": lambda: client.lookup(ADDRESS),
            "my_ip": lambda: client.my_ip(),
            "a batch entry": lambda: client.lookup_batch([ADDRESS])[ADDRESS],
        },
        "asn": {"lookup_asn": lambda: client.lookup_asn(9009)},
        "domain": {"lookup_domain": lambda: client.lookup_domain("example.com")},
    }
    outcomes: dict[str, Any] = {}
    for call, send in calls[kind].items():
        try:
            outcomes[call] = send()
        except InternetDataError as err:
            outcomes[call] = err
    return outcomes


def as_read(answer: Any) -> Any:
    """`answer` without its `raw`, which keeps the answer as served, null included."""
    return dataclasses.replace(answer, raw={})


def test_the_members_checked_are_the_ones_the_corpus_serves() -> None:
    assert set(ids(NULLABLE)) == {"result:place.latitude", "result:place.longitude"}
    refused = set(ids(REFUSED))
    for member in (
        "result:ip",
        "result:tor",
        "result:is_vpn",
        "result:vpn",
        "result:web",
        "result:bot",
        "result:whois",
        "result:cap_reached",
        "result:ssh.first_seen",
        "result:vpn.provider",
        "result:location.city",
        "result:location.latitude",
        "result:place.city",
        "asn:whois",
        "asn:rank",
        "domain:dns",
        "domain:company",
        "domain:ip_ranges.domains",
    ):
        assert member in refused, member
    assert len(refused) > 100


@pytest.mark.parametrize(("kind", "path"), NULLABLE, ids=ids(NULLABLE))
def test_a_member_the_spec_types_nullable_reads_its_null_as_none(
    make_client: ClientFactory, kind: str, path: tuple[str | int, ...]
) -> None:
    _, body = ANSWERS[kind]
    nulled = with_member(body, path, null=True)

    sent = read(make_client, kind, nulled)
    left_out = read(make_client, kind, with_member(body, path, null=False))

    assert sent.keys() == left_out.keys()
    for call, answer in sent.items():
        assert not isinstance(answer, InternetDataError), f"{call} refused it: {answer!r}"
        assert as_read(answer) == as_read(left_out[call]), call
        assert answer.raw == nulled, f"{call}: raw is the answer as served"


@pytest.mark.parametrize(("kind", "path"), REFUSED, ids=ids(REFUSED))
def test_any_other_member_sent_as_null_is_refused_on_every_call(
    make_client: ClientFactory, kind: str, path: tuple[str | int, ...]
) -> None:
    _, body = ANSWERS[kind]

    sent = read(make_client, kind, with_member(body, path, null=True))

    for call, answer in sent.items():
        assert isinstance(answer, InternetDataError), f"{call} read it as {answer!r}"
        assert (answer.kind, answer.status) == ("server_error", 200), f"{call}: {answer!r}"


@pytest.mark.parametrize("member", ["results", "errors"])
def test_a_batch_answer_holding_a_null_map_is_refused(
    make_client: ClientFactory, member: str
) -> None:
    body: dict[str, Any] = {"results": {ADDRESS: corpus("paid-every-detail")}, "errors": {}}
    body[member] = None
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json=body))
    client = make_client(transport=transport, cache=False, retries=0)

    answer = client.lookup_batch([ADDRESS])[ADDRESS]

    assert isinstance(answer, InternetDataError), answer
    assert (answer.kind, answer.status) == ("server_error", 200)
