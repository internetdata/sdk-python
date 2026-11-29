"""A capped answer ends with the next day's full answers or a raised cap, so it is cached for a
minute at most rather than for the client's TTL, and every hit raises again."""

from __future__ import annotations

import contextlib
from typing import Any

import pytest
from helpers import ClientFactory, Stub, answer

from internetdata import CappedAnswerError
from internetdata._core import Cache

FLAGS: dict[str, dict[str, Any]] = {
    "45.83.91.1": {},
    "45.83.91.2": {"cap_reached": False},
    "45.83.91.4": {"cap_reached": True},
}

CASES = [
    ("45.83.91.1", 3600.0, 3600.0),
    ("45.83.91.2", 3600.0, 3600.0),
    ("45.83.91.4", 3600.0, 60.0),
    ("45.83.91.4", 5.0, 5.0),
    ("45.83.91.1", 5.0, 5.0),
]


class FakeTimer:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def stub() -> Stub:
    routes: dict[str, dict[str, Any]] = {
        f"/{ip}": {"body": answer(ip, **flags)} for ip, flags in FLAGS.items()
    }
    routes["/batch"] = {
        "body": {"results": {ip: answer(ip, **flags) for ip, flags in FLAGS.items()}, "errors": {}}
    }
    return Stub(routes)


@pytest.mark.parametrize("how", ["lookup", "lookup_batch"])
@pytest.mark.parametrize(("ip", "ttl", "want"), CASES)
def test_each_answer_is_cached_as_long_as_its_flags_allow(
    make_client: ClientFactory, how: str, ip: str, ttl: float, want: float
) -> None:
    client = make_client(transport=stub().transport)
    timer = FakeTimer()
    cache = Cache(100, ttl, timer=timer)
    client.client._cache = cache

    if how == "lookup":
        with contextlib.suppress(CappedAnswerError):
            client.lookup(ip)
    else:
        client.lookup_batch([ip, "45.83.91.1"])

    timer.now += want - 0.01
    assert cache.get((ip, None)) is not None, f"{ip} under a {ttl} s TTL went stale early"
    timer.now += 0.02
    assert cache.get((ip, None)) is None, f"{ip} under a {ttl} s TTL outlived {want} s"


def test_a_capped_answer_is_still_cached_so_each_repeat_raises_and_sends_nothing(
    make_client: ClientFactory,
) -> None:
    s = stub()
    client = make_client(transport=s.transport)

    for _ in range(3):
        with pytest.raises(CappedAnswerError) as caught:
            client.lookup("45.83.91.4")
        assert caught.value.result.cap_reached is True

    assert len(s.requests) == 1


def test_a_capped_answer_that_ends_with_the_minute_is_asked_for_again(
    make_client: ClientFactory,
) -> None:
    s = stub()
    client = make_client(transport=s.transport)
    timer = FakeTimer()
    client.client._cache = Cache(100, 3600.0, timer=timer)

    with pytest.raises(CappedAnswerError):
        client.lookup("45.83.91.4")
    timer.now += 61.0
    with pytest.raises(CappedAnswerError):
        client.lookup("45.83.91.4")

    assert len(s.requests) == 2
