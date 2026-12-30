"""Deciding whether an answer is worth blocking.

The condition is written in the shape of a `Result` and keyed by the same names the
API uses, so what you write here reads like what you get back.
"""

from __future__ import annotations

import dataclasses
import decimal
import math
import numbers
from collections.abc import Mapping
from typing import Any

__all__ = [
    "BlockCondition",
    "Conditions",
    "constraint_count",
    "matches",
    "missing_members",
    "validate",
]

#: What makes a request worth blocking. Only the members you name are considered, and
#: they must all hold.
#:
#: A value may be a scalar (equality, strings without regard to case), a list meaning
#: any-of, a dict of ``gte``/``gt``/``lte``/``lt`` bounding a number, or a nested
#: condition. Against a member the answer holds as a list, any one element matching is
#: enough (``{"web": {"port": 443}}``). A member set to ``False`` or ``None`` is ignored entirely - a condition
#: states the positive signals you act on, so there is no way to write "block when this
#: is false", which would otherwise read as blocking everybody. A limit of ``None`` in a
#: bound is unset, and a bound with no limit set is ignored as ``None`` is::
#:
#:     {"location": {"country": ["CU", "IR", "KP"]}}
#:     [{"is_vpn": True}, {"is_tor": True}]
#:     {"is_vpn": True, "vpn": {"provider": "nordvpn"}}
#:     {"is_dcproxy": True, "dcproxy": {"hits": {"gte": 5}}}
#:
#: Blocking on residential proxies or on hosting also turns away people using iCloud Private
#: Relay, Apple's service for iPhone and Mac, since its addresses often read as both.
BlockCondition = dict[str, Any]

#: One condition, or a list (or tuple) of them meaning any one blocking is enough.
Conditions = BlockCondition | list[BlockCondition] | tuple[BlockCondition, ...]

_BOUND_KEYS = frozenset({"gte", "gt", "lte", "lt"})


def matches(condition: Conditions, result: Any) -> bool:
    """Whether an answer satisfies the condition, and should therefore be blocked."""
    for one in _as_list(condition):
        if _matches_object(one, result):
            return True
    return False


def missing_members(condition: Conditions, result: Any) -> list[str]:
    """The members a condition names that this answer did not carry: a top-level member,
    or a paid one inside an object every plan gets, by its path (``location.city``).

    A field your plan does not include is absent rather than false, so a condition
    naming one can never match and the block would silently never fire. A detail object
    present but empty (every field None) is a real answer meaning the flag above it is
    false, so nothing inside one is reported: ``vpn`` empty is not a plan gap. A
    populated object carries every member the plan includes, so a member missing there
    is one. A condition laid over a number, a string or a flag is reported by its path too
    (``resproxy.hits.gtee``, a misspelled ``gte``).

    A bogon's answer reports nothing missing: it is synthesized in the widest shape, so
    every member is present but a user agent's verdict, which this client leaves out for a
    bogon and which no plan gap explains. A term inside a missing object reports the
    object's name (``company``).
    """
    if getattr(result, "is_bogon", False) is True:
        return []
    missing: list[str] = []
    for one in _as_list(condition):
        _collect_missing(one, result, "", missing)
    return missing


def validate(condition: Conditions | None) -> None:
    """Refuse a condition that constrains nothing or is no mapping, an empty list of them, and a
    limit or a term no answer can be compared with.

    Ignoring ``False`` means ``{"is_vpn": False}`` and ``{}`` have no terms left to
    satisfy, so they would match every answer and block all traffic. Nobody writes that
    on purpose, and failing when the middleware is built beats discovering it in
    production. An empty list is the opposite mistake: it matches nothing, so the
    middleware built with one is configured to block and never does, which ``None`` says
    plainly.

    A bound's limit that is no number (NaN, text, a bool, a list or an object) is refused: a
    NaN limit held for every answer carrying the member, and text raised on every request. A
    NaN given as a term equals no answer, and neither does a term such as ``bytes``, a date, a
    dict's keys or a generator, which raise ``TypeError``. A limit of ``None`` is unset, and a bound with no
    limit set constrains nothing.
    """
    if condition is None:
        return
    if isinstance(condition, list | tuple) and not condition:
        raise ValueError(
            "internetdata: an empty list of block conditions blocks nothing; leave "
            "block_condition as None to only enrich the request, or list the conditions to "
            "block on"
        )
    for one in _as_list(condition):
        if constraint_count(one) == 0:
            raise ValueError(
                f"internetdata: block condition {one!r} constrains nothing, which would "
                "block every request; a member set to False or None is ignored, so state "
                "the positive signals you act on"
            )
        if not isinstance(one, Mapping):
            raise TypeError(
                f"internetdata: block condition {one!r} is no mapping of members to the values "
                'that block, such as {"is_vpn": True}; a list of them blocks on any one'
            )
        for member, want in one.items():
            _check_term(want, str(member))


def _check_term(want: Any, path: str) -> None:
    """Refuse what no answer can be compared with under `path`, naming it: a bound's limit that
    is no number, a NaN, and a value of a type no member of an answer can equal."""
    if isinstance(want, dict) and _is_bound(want):
        for side, limit in _limits(want).items():
            if not _is_number(limit):
                got = "NaN" if _is_nan(limit) else type(limit).__name__
                raise ValueError(
                    f"internetdata: block condition {path}.{side} must be a number, not {got}"
                )
    elif isinstance(want, dict):
        for member, inner in want.items():
            _check_term(inner, f"{path}.{member}")
    elif isinstance(want, (list, tuple, set, frozenset)):
        for entry in want:
            _check_term(entry, path)
    elif _is_nan(want):
        raise ValueError(f"internetdata: block condition {path} is NaN, which no answer equals")
    elif want is not None and not (
        isinstance(want, (str, numbers.Real, decimal.Decimal)) or dataclasses.is_dataclass(want)
    ):
        raise TypeError(
            f"internetdata: block condition {path} is a {type(want).__name__}, which no answer "
            "can be compared with; give a value, a dict, or a list, tuple or set of them"
        )


def _is_number(value: Any) -> bool:
    """A real number, a ``Decimal`` included, and never a bool or a NaN."""
    real = isinstance(value, (numbers.Real, decimal.Decimal)) and not isinstance(value, bool)
    return real and not _is_nan(value)


def _is_nan(value: Any) -> bool:
    if isinstance(value, decimal.Decimal):
        return value.is_nan()
    # A rational is never NaN, and one past a float's range would not convert.
    if not isinstance(value, numbers.Real) or isinstance(value, numbers.Rational):
        return False
    return math.isnan(value)


def _limits(bound: dict[str, Any]) -> dict[str, Any]:
    """The limits a bound sets: one of ``None`` is unset."""
    return {side: limit for side, limit in bound.items() if limit is not None}


def constraint_count(condition: Any) -> int:
    """How many leaf constraints a condition actually carries."""
    if condition is None or condition is False:
        return 0
    if isinstance(condition, dict):
        if _is_bound(condition):
            return 1 if _limits(condition) else 0
        return sum(constraint_count(value) for value in condition.values())
    if isinstance(condition, (list, tuple, set, frozenset)):
        return sum(constraint_count(entry) for entry in condition)
    return 1


def _as_list(condition: Conditions) -> list[BlockCondition]:
    if isinstance(condition, list | tuple):
        return list(condition)
    return [condition]


def _collect_missing(
    condition: BlockCondition,
    value: Any,
    prefix: str,
    missing: list[str],
) -> None:
    for member, want in condition.items():
        if constraint_count(want) == 0:
            continue
        path = f"{prefix}{member}"
        got = getattr(value, member, None)
        if got is None:
            if path not in missing:
                missing.append(path)
            continue
        if not isinstance(want, dict) or _is_bound(want):
            continue
        if _populated(got):
            _collect_missing(want, got, f"{path}.", missing)
        elif not dataclasses.is_dataclass(got) and not isinstance(got, tuple):
            # A condition laid over a number, a string or a flag can never match, which is
            # how a misspelled bound operator ({"gtee": 5}) reads.
            for name, inner in want.items():
                if constraint_count(inner) and f"{path}.{name}" not in missing:
                    missing.append(f"{path}.{name}")


def _populated(value: Any) -> bool:
    """Whether a member is an object holding at least one field: an empty detail object
    is the answer under a false flag, never a plan gap."""
    if not dataclasses.is_dataclass(value) or isinstance(value, type):
        return False
    return any(getattr(value, field.name) is not None for field in dataclasses.fields(value))


def _matches_object(condition: BlockCondition, value: Any) -> bool:
    for member, want in condition.items():
        if constraint_count(want) == 0:
            continue
        if not _matches_value(want, getattr(value, member, None)):
            return False
    return True


def _matches_value(want: Any, got: Any) -> bool:
    """Whether one value satisfies one want.

    An ABSENT member arrives here as ``None``, which is exactly what "not in your plan"
    looks like. Every branch below must therefore reject it, which is what makes an
    unserved member fail a match rather than pass it. A new branch that does not would
    silently let a member nobody was served block a request.

    A member the answer holds as a list (``web``'s rows, ``pubproxy.protocols``) matches
    when ANY element matches the want, each element read by these same rules: an object
    term must hold on one element. An empty list matches nothing.
    """
    if isinstance(got, tuple):
        return any(_matches_value(want, element) for element in got)
    if isinstance(want, (list, tuple, set, frozenset)):
        # An entry with no term (a `None`, or a mapping of them) is no choice: read as a
        # condition it would match anything, so one unset setting would block everybody.
        return any(_matches_value(entry, got) for entry in want if constraint_count(entry))
    if isinstance(want, dict):
        if _is_bound(want):
            return _matches_bound(want, got)
        return _matches_object(want, got)
    if isinstance(want, str) and isinstance(got, str):
        # Providers are lowercase slugs and countries uppercase codes on the wire, and a
        # caller should not have to know which, so a string compares without case.
        return want.casefold() == got.casefold()
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    return bool(want == got)


def _matches_bound(bound: dict[str, Any], got: Any) -> bool:
    limits = _limits(bound)
    if not limits or isinstance(got, bool) or not isinstance(got, (int, float)):
        return False
    if "gte" in limits and got < limits["gte"]:
        return False
    if "gt" in limits and got <= limits["gt"]:
        return False
    if "lte" in limits and got > limits["lte"]:
        return False
    return not ("lt" in limits and got >= limits["lt"])


def _is_bound(value: dict[str, Any]) -> bool:
    return len(value) > 0 and _BOUND_KEYS.issuperset(value)
