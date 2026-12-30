"""The wait between one attempt and the next."""

from __future__ import annotations

import pytest

from internetdata import InternetDataError, _core


def test_the_wait_between_retries_never_passes_what_a_clock_can_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 1.0)
    failure = InternetDataError("server_error", "no", 503)

    waits = [
        _core.retry_delay(failure, attempt, float("inf"))
        for attempt in (0, 1, 5, 6, 33, 1024, 100_000)
    ]

    assert waits == [1.0, 2.0, 32.0, 60.0, 60.0, 60.0, 60.0]
