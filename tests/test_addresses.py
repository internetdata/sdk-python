"""What a lookup and a batch take as an address, and what the AS and domain lookups take: an
address is a string or an `ipaddress` address and nothing else, an AS a whole number or its text
(`"AS15169"`), a domain a string.

3.4.2 took anything. `lookup_batch([ip_address("8.8.8.8")])` raised a raw `TypeError` from the
JSON encoder while `lookup(ip_address("8.8.8.8"))` was refused as no address, `lookup_batch("8.8.8.8")`
sent the addresses `8` and `.`, and `lookup_asn(None)`, `lookup_asn(True)` and `lookup_domain(5)`
sent `GET /asn/None`, `/asn/True` and `/domain/5` (measured 2026-12-13).
"""

from __future__ import annotations

import ipaddress
import json
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory, Lookups, answer

from internetdata import InternetDataError, Result

PUBLIC = "8.8.8.8"
V6 = "2001:4860:4860::8888"
ASN: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == "asn-paid-answer")["body"]

NOT_AN_ADDRESS: dict[str, Any] = {
    "None": None,
    "an int": 123,
    "an int that is an IPv4 address": 3232235777,
    "a float": 8.8,
    "bytes": b"8.8.8.8",
    "a list": ["8.8.8.8"],
    "an object": object(),
    "an interface, which is an address and a mask": ipaddress.ip_interface("8.8.8.8/24"),
}

NOT_AN_AS: dict[str, Any] = {
    "None": None,
    "True": True,
    "False": False,
    "a float": 15169.0,
    "bytes": b"15169",
    "a list": [15169],
    "an object": object(),
}

NOT_A_DOMAIN: dict[str, Any] = {
    "None": None,
    "an int": 5,
    "True": True,
    "bytes": b"example.com",
    "a list": ["example.com"],
    "an object": object(),
}


class Recorder:
    """A transport answering every address as a clean one, keeping each request."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.path == "/batch":
            ips = json.loads(request.content)["ips"]
            results = {ip: answer(ip) for ip in ips}
            return httpx.Response(200, json={"results": results, "errors": {}})
        if request.url.path.startswith("/asn/"):
            return httpx.Response(200, json=ASN)
        return httpx.Response(200, json=answer(request.url.path[1:]))

    @property
    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]

    def batched(self) -> list[dict[str, Any]]:
        return [json.loads(request.content) for request in self.requests]


def refused(call: Any) -> InternetDataError:
    with pytest.raises(InternetDataError) as caught:
        call()
    assert caught.value.kind == "bad_request"
    assert caught.value.retryable is False
    assert caught.value.status is None
    return caught.value


@pytest.mark.parametrize("given", list(NOT_AN_ADDRESS.values()), ids=list(NOT_AN_ADDRESS))
def test_a_lookup_refuses_what_is_not_an_address_and_sends_nothing(
    make_client: ClientFactory, given: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)

    refused(lambda: client.lookup(given))

    assert sent.requests == []


@pytest.mark.parametrize("given", list(NOT_AN_ADDRESS.values()), ids=list(NOT_AN_ADDRESS))
def test_a_batch_refuses_an_entry_that_is_not_an_address_before_sending_any(
    make_client: ClientFactory, given: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)

    refused(lambda: client.lookup_batch([PUBLIC, "1.1.1.1", given]))

    assert sent.requests == [], "the addresses that were fine are not sent either"


@pytest.mark.parametrize(
    "batch", ["8.8.8.8", b"8.8.8.8", bytearray(b"8.8.8.8"), None, 8], ids=lambda b: repr(b)
)
def test_a_batch_refuses_a_string_or_anything_that_is_not_a_list_of_addresses(
    make_client: ClientFactory, batch: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)

    refused(lambda: client.lookup_batch(batch))

    assert sent.requests == []


@pytest.mark.parametrize("given", list(NOT_AN_AS.values()), ids=list(NOT_AN_AS))
def test_an_as_lookup_refuses_what_is_not_an_as_and_sends_nothing(
    make_client: ClientFactory, given: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport, retries=2)

    refused(lambda: client.lookup_asn(given))

    assert sent.requests == []


@pytest.mark.parametrize("given", list(NOT_A_DOMAIN.values()), ids=list(NOT_A_DOMAIN))
def test_a_domain_lookup_refuses_what_is_not_a_string_and_sends_nothing(
    make_client: ClientFactory, given: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport, retries=2)

    refused(lambda: client.lookup_domain(given))

    assert sent.requests == []


@pytest.mark.parametrize("given", [15169, "15169", "AS15169", "as15169"])
def test_an_as_lookup_sends_a_number_or_its_text_as_given(
    make_client: ClientFactory, given: Any
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)

    client.lookup_asn(given)

    assert sent.paths == [f"/asn/{given}"]


def test_a_lookup_takes_an_ipaddress_address_as_its_text_and_shares_the_cache(
    make_client: ClientFactory,
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)

    by_object = client.lookup(ipaddress.ip_address(PUBLIC))
    by_text = client.lookup(PUBLIC)
    by_v6 = client.lookup(ipaddress.ip_address(V6))

    assert by_object.ip == by_text.ip == PUBLIC and by_v6.ip == V6
    assert sent.paths == [f"/{PUBLIC}", f"/{V6}"], "the text was answered from the cache"
    assert client.lookup(ipaddress.ip_address("10.0.0.1")).is_bogon is True
    assert client.lookup(ipaddress.ip_address("::ffff:10.0.0.1")).is_bogon is True
    assert len(sent.requests) == 2, "a bogon is answered locally, mapped or not"


def test_a_batch_takes_ipaddress_addresses_keyed_by_their_text(
    make_client: ClientFactory,
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)
    batch = [
        ipaddress.ip_address(PUBLIC),
        "1.1.1.1",
        ipaddress.ip_address(V6),
        PUBLIC,
        ipaddress.ip_address("10.0.0.1"),
        ipaddress.ip_address("::ffff:9.9.9.9"),
    ]

    answers = client.lookup_batch(batch)

    # Python's own spelling of the mapped address: 3.13 prints its IPv4 tail, 3.12 hex.
    mapped = str(ipaddress.ip_address("::ffff:9.9.9.9"))
    assert list(answers) == [PUBLIC, "1.1.1.1", V6, "10.0.0.1", mapped]
    assert all(isinstance(found, Result) for found in answers.values())
    assert answers["10.0.0.1"].is_bogon is True
    assert sent.batched() == [{"ips": [PUBLIC, "1.1.1.1", V6, "9.9.9.9"]}], (
        "once each, the bogon local, the mapped one as the IPv4 it carries"
    )


def test_a_batch_takes_its_user_agents_keyed_by_an_ipaddress_address_too(
    make_client: ClientFactory,
) -> None:
    sent = Recorder()
    client = make_client(transport=sent.transport)
    agent = "Googlebot/2.1"

    client.lookup_batch(
        [ipaddress.ip_address(PUBLIC), "1.1.1.1"], user_agents={ipaddress.ip_address(PUBLIC): agent}
    )

    assert sent.batched() == [{"ips": [PUBLIC, "1.1.1.1"], "user_agents": {PUBLIC: agent}}]


def test_a_batch_mixing_an_address_object_with_texts_answers_each_as_the_contract_says(
    make_client: ClientFactory,
) -> None:
    stub = Lookups({PUBLIC: {"body": answer(PUBLIC, is_vpn=True)}})
    client = make_client(transport=stub.transport)

    answers = client.lookup_batch(
        [ipaddress.ip_address(PUBLIC), "10.0.0.1", "not an address", PUBLIC, "1.1.1.1"]
    )

    assert list(answers) == [PUBLIC, "10.0.0.1", "not an address", "1.1.1.1"]
    found = answers[PUBLIC]
    assert isinstance(found, Result) and found.is_vpn is True
    assert isinstance(answers["10.0.0.1"], Result)
    for text in ("not an address", "1.1.1.1"):
        refusal = answers[text]
        assert isinstance(refusal, InternetDataError), "the API's verdict, per address"
        assert refusal.kind == "bad_request"
    assert len(stub.calls) == 1
