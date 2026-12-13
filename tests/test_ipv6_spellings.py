"""One IPv6 address has many spellings, and a client sees one address.

A proxy header can carry `2606:4700:4700:0:0:0:0:1111` or `2A00:1450::1` where the socket peer
is always `2606:4700:4700::1111` or `2a00:1450::1`, and the API answers the canonical text
whichever it is sent. Through 3.4.2 each spelling was its own cache entry, its own request and
its own bound of four crawler agents, so four spellings let sixteen agents through, and a batch's
`user_agents` key spelled unlike its address was silently dropped.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import threading
from typing import Any

import httpx
import pytest
from helpers import ClientFactory, answer

from internetdata import AsyncInternetData, InternetData, Result
from internetdata.middleware import AsyncCore, Core, Guard, Lookup, Options

GROUPS: list[dict[str, Any]] = [
    {
        "carries": "2606:4700:4700::1111",
        "ips": [
            "2606:4700:4700::1111",
            "2606:4700:4700:0:0:0:0:1111",
            "2606:4700:4700:0000:0000:0000:0000:1111",
            "2606:4700:4700:0:0::1111",
        ],
        "why": "zero groups written out, padded or partly compressed: one address",
    },
    {
        "carries": "2a00:1450::1",
        "ips": ["2A00:1450::1", "2a00:1450:0:0:0:0:0:1", "2a00:1450::0001"],
        "why": "uppercase hex and a padded group: hex is case-blind",
    },
    {
        "carries": "2001:4860:4801:10::1",
        "ips": ["2001:4860:4801:0010:0000:0000:0000:0001", "2001:4860:4801:10::1"],
        "why": "the fully padded form a proxy header can carry, and its compressed form",
    },
    {
        "carries": "8.8.8.8",
        "ips": ["8.8.8.8", "::ffff:8.8.8.8", "0:0:0:0:0:FFFF:808:808"],
        "why": "an IPv4-mapped address in any spelling is the IPv4 address it carries",
    },
]
IDS = [group["carries"] for group in GROUPS]


class Origin:
    """Answers every address as the API does, in its canonical text, as a verified crawler's,
    and records what each request carried."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self._lock = threading.Lock()
        self.sync = httpx.MockTransport(self._handle_sync)
        self.aio = httpx.MockTransport(self._handle_async)

    def transport(self, kind: str) -> httpx.MockTransport:
        return self.sync if kind == "sync" else self.aio

    @property
    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]

    @property
    def batches(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests if r.url.path == "/batch"]

    @property
    def agents(self) -> list[str]:
        """The agents that reached the origin, one lookup's each."""
        found = (request.url.params.get("user_agent") for request in self.requests)
        return [agent for agent in found if agent]

    def _handle_sync(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            self.requests.append(request)
        return self._answer(request)

    async def _handle_async(self, request: httpx.Request) -> httpx.Response:
        return self._handle_sync(request)

    def _body(self, text: str, agent: str | None) -> dict[str, Any]:
        body = answer(str(ipaddress.ip_address(text)), bot={"verified": True})
        if agent:
            body["user_agent"] = {"agent": agent[:16], "kind": "bot", "verdict": "verified"}
        return body

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/batch":
            sent = json.loads(request.content)
            agents = sent.get("user_agents") or {}
            results = {ip: self._body(ip, agents.get(ip)) for ip in sent["ips"]}
            return httpx.Response(200, json={"results": results, "errors": {}})
        return httpx.Response(
            200, json=self._body(request.url.path[1:], request.url.params.get("user_agent"))
        )


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_every_spelling_of_an_address_is_one_cached_request(
    make_client: ClientFactory, group: dict[str, Any]
) -> None:
    origin = Origin()
    client = make_client(transport=origin.transport(make_client.kind))

    answers = [client.lookup(spelling) for spelling in group["ips"]]

    assert origin.paths == [f"/{group['carries']}"], group["why"]
    assert {answer.ip for answer in answers} == {group["carries"]}


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_a_batch_sends_an_address_once_and_answers_each_spelling_as_passed(
    make_client: ClientFactory, group: dict[str, Any]
) -> None:
    origin = Origin()
    client = make_client(transport=origin.transport(make_client.kind))
    spellings = group["ips"]

    answers = client.lookup_batch(spellings)

    assert origin.batches == [{"ips": [group["carries"]]}], group["why"]
    assert list(answers) == spellings, "each key is the address as it was passed"
    for spelling in spellings:
        found = answers[spelling]
        assert isinstance(found, Result)
        assert found.ip == group["carries"]
    assert len({id(answers[spelling]) for spelling in spellings}) == 1, "one answer, many keys"


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_a_lookup_and_a_batch_share_one_cache_entry_across_spellings(
    make_client: ClientFactory, group: dict[str, Any]
) -> None:
    first, *rest = group["ips"]
    looked_up = Origin()
    client = make_client(transport=looked_up.transport(make_client.kind))

    client.lookup(first)
    batched = client.lookup_batch(rest)
    client.lookup(rest[-1])

    assert looked_up.paths == [f"/{group['carries']}"], "the lookup's answer served the batch"
    assert list(batched) == rest

    batched_first = Origin()
    other = make_client(transport=batched_first.transport(make_client.kind))
    other.lookup_batch(rest)
    other.lookup(first)

    assert batched_first.paths == ["/batch"], "the batch's answer served the lookup"


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_a_batch_keys_the_user_agents_by_the_text_it_sends(
    make_client: ClientFactory, group: dict[str, Any]
) -> None:
    origin = Origin()
    client = make_client(transport=origin.transport(make_client.kind))
    agent = "Examplebot/1.0"

    client.lookup_batch(group["ips"], user_agents={group["ips"][-1]: agent})

    assert origin.batches == [{"ips": [group["carries"]], "user_agents": {group["carries"]: agent}}]


def test_an_ipv4_address_a_bogon_and_a_zoned_address_are_sent_as_given(
    make_client: ClientFactory,
) -> None:
    origin = Origin()
    client = make_client(transport=origin.transport(make_client.kind))

    bogon = client.lookup("FE80:0:0:0:0:0:0:1")
    mapped = client.lookup("::FFFF:10.0.0.1")
    client.lookup("9.9.9.9")
    client.lookup("2606:4700:4700::1111%eth0")
    batched = client.lookup_batch(["FE80:0:0:0:0:0:0:1", "fe80::1", "9.9.9.1"])

    assert bogon.is_bogon and bogon.ip == "FE80:0:0:0:0:0:0:1", (
        "a bogon keeps the text it was given"
    )
    assert mapped.is_bogon and mapped.ip == "10.0.0.1"
    assert list(batched) == ["FE80:0:0:0:0:0:0:1", "fe80::1", "9.9.9.1"]
    assert [a.ip for a in batched.values() if isinstance(a, Result)] == [
        "FE80:0:0:0:0:0:0:1",
        "fe80::1",
        "9.9.9.1",
    ]
    assert origin.paths[:2] == ["/9.9.9.9", "/2606:4700:4700::1111%eth0"]
    assert origin.batches == [{"ips": ["9.9.9.1"]}]


class Req:
    def __init__(self, ip: str, user_agent: str) -> None:
        self.ip = ip
        self.user_agent = user_agent


def crawler(spelling: int, n: int) -> str:
    return f"Mozilla/5.0 (compatible; Examplebot/{spelling}.{n})"


def asked(group: dict[str, Any]) -> list[Req]:
    """Five crawler agents from each spelling, no agent twice."""
    return [
        Req(spelling, crawler(i, n)) for i, spelling in enumerate(group["ips"]) for n in range(5)
    ]


def passed_as_crawler(group: dict[str, Any], seen: list[Lookup | None], origin: Origin) -> None:
    """The spellings of one address used one bound of four: the first four agents reached
    the origin and each later request went bare, passing because its address is vouched
    for, as a `Guard` on the same answer agrees."""
    guard = Guard({"ip": [group["carries"]]}, fail_closed=True)
    wanted = [crawler(0, n) for n in range(4)]
    assert origin.agents == wanted, group["why"]
    for position, found in enumerate(seen):
        assert found is not None
        assert found.crawler is True, position
        assert found.agent_unsent is (position >= 4), position
        assert found.blocked is False, position
        assert guard.blocks(found) is False, position


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_the_spellings_of_an_address_share_one_bound_of_four_agents(
    group: dict[str, Any],
) -> None:
    origin = Origin()
    client = InternetData(transport=origin.sync)
    core: Core[Req] = Core(
        Options(client=client, allow_bots=True, block_condition={"ip": [group["carries"]]}),
        lambda r: r.ip,
        lambda r: r.user_agent,
    )

    seen = [core.evaluate(Req(request.ip, request.user_agent)) for request in asked(group)]

    passed_as_crawler(group, seen, origin)


@pytest.mark.parametrize("group", GROUPS, ids=IDS)
def test_the_async_core_shares_the_bound_across_spellings_too(group: dict[str, Any]) -> None:
    origin = Origin()

    async def run() -> list[Lookup | None]:
        async with AsyncInternetData(transport=origin.aio) as client:
            core: AsyncCore[Req] = AsyncCore(
                Options(client=client, allow_bots=True, block_condition={"ip": [group["carries"]]}),
                lambda r: r.ip,
                lambda r: r.user_agent,
            )
            return [await core.evaluate(request) for request in asked(group)]

    passed_as_crawler(group, asyncio.run(run()), origin)
