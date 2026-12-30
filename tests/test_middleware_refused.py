"""What the middleware keeps out of its printed form, and refuses where it is configured."""

from __future__ import annotations

from typing import Any

from internetdata.middleware import Core, Options, RequestView, bind_selectors


def view(request: object) -> RequestView:
    return RequestView(lambda name: None, lambda: None)


def test_printing_a_middleware_shows_neither_the_key_nor_a_password() -> None:
    options: Options[Any] = Options(api_key="k_secret", base_url="https://bob:hunter2@h.example")
    core = Core(options, bind_selectors(view).default)

    for printed in (repr(options), repr(core._options), repr(vars(core))):
        assert "k_secret" not in printed and "hunter2" not in printed
