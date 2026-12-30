"""What the middleware keeps out of its printed form, and refuses where it is configured."""

from __future__ import annotations

import datetime
import types
from typing import Any

import pytest

from internetdata.middleware import Core, Options, RequestView, bind_selectors, validate
from internetdata.models import ClassDetail


def view(request: object) -> RequestView:
    return RequestView(lambda name: None, lambda: None)


def test_printing_a_middleware_shows_neither_the_key_nor_a_password() -> None:
    options: Options[Any] = Options(api_key="k_secret", base_url="https://bob:hunter2@h.example")
    core = Core(options, bind_selectors(view).default)

    for printed in (repr(options), repr(core._options), repr(vars(core))):
        assert "k_secret" not in printed and "hunter2" not in printed


@pytest.mark.parametrize(
    ("depth", "error"),
    [("1", TypeError), (1.5, TypeError), (None, TypeError), (True, TypeError), (-1, ValueError)],
)
def test_a_depth_that_is_no_count_is_refused_where_it_is_set(
    depth: Any, error: type[Exception]
) -> None:
    selectors = bind_selectors(view)

    with pytest.raises(error, match="xff_ip_selector"):
        selectors.xff(depth)


@pytest.mark.parametrize(
    "want",
    [
        {"CU": 1}.keys(),
        {"CU": 1}.values(),
        (c for c in ["CU"]),
        b"CU",
        object(),
        datetime.date(2026, 9, 1),
        types.MappingProxyType({"code": "CU"}),
    ],
    ids=["keys", "values", "generator", "bytes", "object", "date", "mappingproxy"],
)
def test_a_term_no_answer_can_be_compared_with_is_refused(want: Any) -> None:
    with pytest.raises(TypeError, match="location.country"):
        validate({"location": {"country": want}})


def test_a_detail_object_is_still_a_term() -> None:
    validate({"vpn": ClassDetail(provider="nordvpn")})
