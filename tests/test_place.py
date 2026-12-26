"""IP Place: `is_place` and `place`, and the place's own point.

The point is the one pair of members the spec lets a lookup send as `null`: `latitude` and
`longitude` are numbers, or `null` for a place that moves, and a null reads as None on every
call, never 0. A string or a bool there is the server's failure, as any wrong-typed member is.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from helpers import TESTDATA, ClientFactory, as_wire

from internetdata import InternetDataError, PlaceDetail, Result
from internetdata._generated.models.lookup_response import LookupResponse

EVERY_DETAIL: dict[str, Any] = next(
    c for c in TESTDATA["lookup"] if c["name"] == "paid-every-detail"
)["body"]
FREE: dict[str, Any] = next(c for c in TESTDATA["lookup"] if c["name"] == "free-answer")["body"]
ADDRESS = "185.143.36.10"

# `paid-every-detail`'s place, with a point of its own.
WITH_POINT: dict[str, Any] = {**EVERY_DETAIL, "ip": ADDRESS}
WITHOUT_POINT: dict[str, Any] = {
    **WITH_POINT,
    "place": {**EVERY_DETAIL["place"], "latitude": None, "longitude": None},
}

CALLS = ("lookup", "my_ip", "a batch entry")


def serving(body: dict[str, Any]) -> httpx.MockTransport:
    """Every route answers `body`, a batch's entry for each address asked."""

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/batch":
            ips = json.loads(request.content)["ips"]
            return httpx.Response(200, json={"results": {ip: body for ip in ips}, "errors": {}})
        return httpx.Response(200, json=body)

    return httpx.MockTransport(handle)


def read(make_client: ClientFactory, body: dict[str, Any], call: str) -> Result:
    client = make_client(transport=serving(body), cache=False, retries=0)
    if call == "lookup":
        return client.lookup(ADDRESS)
    if call == "my_ip":
        return client.my_ip()
    entry = client.lookup_batch([ADDRESS])[ADDRESS]
    if isinstance(entry, InternetDataError):
        raise entry
    assert isinstance(entry, Result)
    return entry


@pytest.mark.parametrize("call", CALLS)
def test_a_place_with_a_point_reads_its_numbers_as_floats(
    make_client: ClientFactory, call: str
) -> None:
    result = read(make_client, WITH_POINT, call)

    assert result.is_place is True
    assert result.place == PlaceDetail(
        category="airport",
        name="London Heathrow Airport",
        brand="Heathrow Airport Holdings",
        latitude=51.472,
        longitude=-0.46145,
        city="London",
        country="GB",
        iata="LHR",
        confidence="medium",
        coord_precision="place",
        region="England",
    )
    assert result.place is not None
    assert isinstance(result.place.latitude, float)
    assert isinstance(result.place.longitude, float)
    assert result.flagged("is_place") is True


@pytest.mark.parametrize("call", CALLS)
def test_a_place_with_a_null_point_reads_it_as_none_never_zero(
    make_client: ClientFactory, call: str
) -> None:
    result = read(make_client, WITHOUT_POINT, call)

    assert result.is_place is True
    assert result.place is not None
    assert result.place.latitude is None
    assert result.place.longitude is None
    assert result.place.category == "airport", "the rest of the place reads as served"
    assert result.place.iata == "LHR"
    assert result.raw["place"]["latitude"] is None, "raw keeps the answer as served"
    assert "latitude" not in as_wire(result.place)


@pytest.mark.parametrize("call", CALLS)
@pytest.mark.parametrize("member", ["latitude", "longitude"])
@pytest.mark.parametrize("value", ["x", "51.4775", True, False, [], {}])
def test_a_point_that_is_no_number_is_the_servers_failure(
    make_client: ClientFactory, call: str, member: str, value: Any
) -> None:
    body = {**WITH_POINT, "place": {**WITH_POINT["place"], member: value}}

    with pytest.raises(InternetDataError) as caught:
        read(make_client, body, call)

    assert (caught.value.kind, caught.value.status) == ("server_error", 200), repr(caught.value)


@pytest.mark.parametrize("member", ["latitude", "longitude"])
@pytest.mark.parametrize("value", [0, 0.0, -0.0, 48])
def test_a_point_of_zero_or_a_whole_number_is_a_number(
    make_client: ClientFactory, member: str, value: Any
) -> None:
    body = {**WITH_POINT, "place": {**WITH_POINT["place"], member: value}}

    result = read(make_client, body, "lookup")

    assert result.place is not None
    assert getattr(result.place, member) == float(value)
    assert isinstance(getattr(result.place, member), float)


@pytest.mark.parametrize("call", CALLS)
def test_an_address_that_serves_no_place_reads_an_empty_one(
    make_client: ClientFactory, call: str
) -> None:
    body = {**EVERY_DETAIL, "ip": ADDRESS, "is_place": False, "place": {}}

    result = read(make_client, body, call)

    assert result.is_place is False
    assert result.place == PlaceDetail()
    assert result.flagged("is_place") is False


@pytest.mark.parametrize("call", CALLS)
def test_a_free_answer_carries_neither_member(make_client: ClientFactory, call: str) -> None:
    assert "is_place" not in FREE and "place" not in FREE

    result = read(make_client, {**FREE, "ip": ADDRESS}, call)

    assert (result.is_place, result.place) == (None, None)
    assert result.flagged("is_place") is False
    assert "place" not in result.raw


@pytest.mark.parametrize("value", [None, [], "x", 1, True])
def test_a_place_that_is_no_object_is_the_servers_failure(
    make_client: ClientFactory, value: Any
) -> None:
    with pytest.raises(InternetDataError) as caught:
        read(make_client, {**WITH_POINT, "place": value}, "lookup")

    assert (caught.value.kind, caught.value.status) == ("server_error", 200)


def test_the_generated_model_reads_a_null_point_as_none_and_a_number_as_it_is() -> None:
    null_point = LookupResponse.from_dict(WITHOUT_POINT)
    with_point = LookupResponse.from_dict(WITH_POINT)

    assert null_point.place.latitude is None  # type: ignore[union-attr]
    assert null_point.place.longitude is None  # type: ignore[union-attr]
    assert with_point.place.latitude == 51.472  # type: ignore[union-attr]
    assert with_point.place.longitude == -0.46145  # type: ignore[union-attr]
    assert null_point.is_place is True
