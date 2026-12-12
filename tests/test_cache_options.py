"""A cache size or TTL no cache can keep is refused when the client is built, with nothing
sent. 3.4.0 took each: a size of 0 sent the request and then raised a raw `ValueError` from
the cache, losing the answer, a TTL that is not a number raised a raw `TypeError` after it,
a size of 1.5, NaN, infinity or `True` built a cache, and a TTL of 0, NaN, a negative or a
nanosecond built one that kept nothing."""

from __future__ import annotations

import math
from typing import Any

import pytest
from helpers import ClientFactory, Stub, answer

from internetdata._core import Cache

IP = "45.83.91.1"

BAD_SIZES = [0, -1, 1.5, math.nan, math.inf, -math.inf, True, "x", None, [10]]
BAD_TTLS = [0, 0.0, -1, 1e-9, 0.0005, math.nan, math.inf, -math.inf, True, "x", None, [60], 10**400]
GOOD_SIZES = [1, 2, 10_000, 5.0, 2**40]
GOOD_TTLS = [0.001, 0.5, 1, 3600, 6 * 3600, 1e9]


def stub() -> Stub:
    return Stub({f"/{IP}": {"body": answer(IP)}})


@pytest.mark.parametrize("size", BAD_SIZES, ids=repr)
def test_a_cache_size_no_cache_can_hold_is_refused_when_the_client_is_built(
    make_client: ClientFactory, size: Any
) -> None:
    served = stub()
    with pytest.raises(ValueError, match="cache_max_size"):
        make_client(transport=served.transport, cache_max_size=size)
    assert served.calls == []


@pytest.mark.parametrize("ttl", BAD_TTLS, ids=repr)
def test_a_cache_ttl_that_keeps_nothing_is_refused_when_the_client_is_built(
    make_client: ClientFactory, ttl: Any
) -> None:
    served = stub()
    with pytest.raises(ValueError, match="cache_ttl"):
        make_client(transport=served.transport, cache_ttl=ttl)
    assert served.calls == []


@pytest.mark.parametrize("size", BAD_SIZES, ids=repr)
def test_the_cache_refuses_a_size_it_cannot_hold(size: Any) -> None:
    with pytest.raises(ValueError, match="cache_max_size"):
        Cache(size, 60.0)


@pytest.mark.parametrize("ttl", BAD_TTLS, ids=repr)
def test_the_cache_refuses_a_ttl_that_keeps_nothing(ttl: Any) -> None:
    with pytest.raises(ValueError, match="cache_ttl"):
        Cache(10, ttl)


@pytest.mark.parametrize("size", GOOD_SIZES, ids=repr)
@pytest.mark.parametrize("ttl", GOOD_TTLS[2:], ids=repr)
def test_a_whole_size_from_1_and_a_ttl_of_a_millisecond_or_more_serve_from_the_cache(
    make_client: ClientFactory, size: Any, ttl: Any
) -> None:
    served = stub()
    client = make_client(transport=served.transport, cache_max_size=size, cache_ttl=ttl)
    assert client.lookup(IP).ip == IP
    assert client.lookup(IP).ip == IP
    assert len(served.calls) == 1


@pytest.mark.parametrize("ttl", GOOD_TTLS, ids=repr)
def test_a_ttl_of_a_millisecond_or_more_builds_a_client(
    make_client: ClientFactory, ttl: float
) -> None:
    make_client(transport=stub().transport, cache_ttl=ttl)


def test_a_cache_of_one_entry_keeps_the_answers_of_a_batch_it_can_hold(
    make_client: ClientFactory,
) -> None:
    served = Stub({"/batch": {"body": {"results": {IP: answer(IP)}, "errors": {}}}})
    client = make_client(transport=served.transport, cache_max_size=1)
    assert set(client.lookup_batch([IP])) == {IP}
    client.lookup_batch([IP])
    assert len(served.calls) == 1


def test_cache_false_still_turns_the_cache_off(make_client: ClientFactory) -> None:
    served = stub()
    client = make_client(transport=served.transport, cache=False)
    client.lookup(IP)
    client.lookup(IP)
    assert len(served.calls) == 2
