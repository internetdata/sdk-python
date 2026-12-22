"""The one exception this library raises, and how a response becomes one."""

from __future__ import annotations

import datetime
import math
import re
from typing import Any, Generic, Literal, TypeVar

import httpx

__all__ = [
    "CappedAnswerError",
    "ErrorKind",
    "InternetDataError",
    "OauthAccessDeniedError",
    "OauthError",
    "OauthExpiredTokenError",
]

ErrorKind = Literal[
    "bad_request",
    "unauthorized",
    "forbidden",
    "rate_limited",
    "quota_exceeded",
    "server_error",
    "network",
]
"""Why a request failed.

`rate_limited` and `quota_exceeded` both arrive as HTTP 429 and are NOT the same thing.
A rate limit is the API protecting itself, or a burst of free lookups, and carries
`Retry-After`; retrying works. A spent allowance carries no such header and retrying will
not help: a key's organization has used its quota, or a paid plan's overage cap, until it
resets or the organization turns on overage or raises the cap; with no key, the address's
lookups for the UTC day are used until 00:00 UTC, and a free key answers. The header is the
only thing that distinguishes them.
"""

_RETRYABLE: frozenset[str] = frozenset({"rate_limited", "server_error", "network"})


class InternetDataError(Exception):
    """Every failure this library reports, discriminated by `kind`."""

    kind: ErrorKind
    status: int | None
    retry_after_seconds: float | None

    def __init__(
        self,
        kind: ErrorKind,
        message: str,
        status: int | None = None,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.status = status
        self.retry_after_seconds = retry_after_seconds

    @property
    def message(self) -> str:
        return str(self)

    @property
    def retryable(self) -> bool:
        """Whether retrying this exact request could succeed."""
        return self.kind in _RETRYABLE

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(kind={self.kind!r}, status={self.status!r}, "
            f"message={str(self)!r})"
        )


ResultT = TypeVar("ResultT")

#: What a capped answer's error says: no figure and no plan, since the answer is the same
#: whatever the quota was.
CAPPED_MESSAGE = "this organization's quota is used up; this answer has the basics"


class CappedAnswerError(InternetDataError, Generic[ResultT]):
    """A lookup answered with `cap_reached` true, the basics only, in place of a `429` (none
    is served today: a key past its organization's quota, or a paid key's overage cap, is
    refused with a `429` and raised as `quota_exceeded`). Were one served, without this an
    integration would run on without the fields it was built on and nobody would notice.

    Its `kind` is `quota_exceeded`, never retryable, with `status` 200. `result` is the
    answer itself, typed as the call's (`Result`, `AsnResult` or `DomainResult`), so a
    catch that carries on with the basics has them:

    ```python
    try:
        result = client.lookup(ip)
    except CappedAnswerError as err:
        result = err.result
    ```

    No client option turns it off. A batch holds one as that address's value.
    """

    result: ResultT
    """The answer the API served: every member it carries, `cap_reached` true."""

    def __init__(self, result: ResultT) -> None:
        super().__init__("quota_exceeded", CAPPED_MESSAGE, 200)
        self.result = result


class OauthError(InternetDataError):
    """The authorization server refusing an OAuth request, such as `slow_down` or
    `invalid_grant`. Never retryable: every token exchange spends what it presents.

    Its `kind` follows the status like any response's, so a 401 here is `unauthorized` and
    means an unregistered `client_id`, never the API key, which these requests do not carry.
    """

    error_code: str
    """The server's code, kept as sent."""
    error_description: str | None
    """The server's explanation, when it sent one."""

    def __init__(
        self, error_code: str, error_description: str | None = None, status: int | None = None
    ) -> None:
        kind = (
            "bad_request" if status is None else error_from_response(status, _NO_HEADERS, None).kind
        )
        message = error_code if error_description is None else f"{error_code}: {error_description}"
        super().__init__(kind, message, status)
        self.error_code = error_code
        self.error_description = error_description

    @property
    def retryable(self) -> bool:
        return False


class OauthAccessDeniedError(OauthError):
    """The person refused the sign-in. Its device code is spent, so a new attempt starts over."""

    def __init__(self, error_description: str | None = None, status: int | None = None) -> None:
        super().__init__("access_denied", error_description, status)


class OauthExpiredTokenError(OauthError):
    """The device code is no longer valid: it expired, or was already used or refused. A poll
    that outlives the code raises this itself, with a `status` of None."""

    def __init__(self, error_description: str | None = None, status: int | None = None) -> None:
        super().__init__("expired_token", error_description, status)


def oauth_error_from(error_code: str, error_description: str | None, status: int) -> OauthError:
    if error_code == "access_denied":
        return OauthAccessDeniedError(error_description, status)
    if error_code == "expired_token":
        return OauthExpiredTokenError(error_description, status)
    return OauthError(error_code, error_description, status)


def error_from_response(status: int, headers: httpx.Headers, body: Any) -> InternetDataError:
    """Classify a failed response.

    Everything outside the four named statuses is decided by its RANGE rather than by an
    enumerated list, which is the whole point: a 404 from a database ID that does not
    exist has to land on a client error, and mapping 400/401/403/429 and letting the rest
    fall through to `server_error` retries it twice before failing. Three of the four
    first SDKs shipped exactly that bug, so the shared corpus pins both 404 shapes.
    """
    message = _message_of(body) or f"request failed with status {status}"
    retry_after = _parse_retry_after(headers.get("retry-after"))

    if status == 429:
        # Present means transient, absent means a quota is spent. Nothing else in
        # the response separates the two.
        if retry_after is None:
            return InternetDataError("quota_exceeded", message, status)
        return InternetDataError("rate_limited", message, status, retry_after)
    if status == 401:
        return InternetDataError("unauthorized", message, status)
    if status == 403:
        return InternetDataError("forbidden", message, status)
    if 400 <= status < 500:
        return InternetDataError("bad_request", message, status)
    return InternetDataError("server_error", message, status)


_NO_HEADERS = httpx.Headers()


def _message_of(body: Any) -> str | None:
    """The API's own message: a lookup's `error`, or a database call's result code, `rc`.

    The two APIs behind this host answer with different envelopes, so both are read here
    and a caller never has to know which one they hit. `rc` is deliberately not an enum in
    the spec, so a code added later stays readable by a client generated today. Passing it
    through verbatim is what keeps that promise: a caller switching on `NOT_LICENSED` versus
    `LICENSE_EXPIRED` needs the string, not a status.
    """
    if not isinstance(body, dict):
        return None
    for key in ("error", "rc"):
        value = body.get(key)
        if isinstance(value, str) and value != "":
            return value
    return None


# `Retry-After` is a count of seconds or an HTTP date in one of RFC 9110's three forms,
# always GMT, and nothing else: `float()` also read `+1`, `1_0`, `1e3` and `1.5` as counts,
# and `email.utils` read a date in any zone, without its day name or with a two-digit year,
# so `1_0` held a call ten seconds and a `PST` date eight hours (2.7.1, measured 2026-10-12).
_SECONDS = re.compile(r"[0-9]+")
_MONTH = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
_CLOCK = r"([0-9]{2}):([0-9]{2}):([0-9]{2})"
_IMF_FIXDATE = re.compile(
    rf"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun), ([0-9]{{2}}) {_MONTH} ([0-9]{{4}}) {_CLOCK} GMT"
)
_RFC850_DATE = re.compile(
    rf"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), ([0-9]{{2}})-{_MONTH}-([0-9]{{2}}) {_CLOCK} GMT"
)
_ASCTIME_DATE = re.compile(
    rf"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) {_MONTH} ([0-9]{{2}}| [0-9]) {_CLOCK} ([0-9]{{4}})"
)
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _parse_retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    value = value.strip(" \t")
    if _SECONDS.fullmatch(value):
        # A count of any length: float() reads one past its range as inf, never raising.
        return float(value)
    when = _http_date(value)
    if when is None:
        return None
    delta = (when - datetime.datetime.now(datetime.UTC)).total_seconds()
    return max(0.0, math.ceil(delta))


# The moment an HTTP date names, or None for anything else, a day no calendar has included.
def _http_date(value: str) -> datetime.datetime | None:
    if match := _IMF_FIXDATE.fullmatch(value):
        day, month, year, hour, minute, second = match.groups()
        full_year = int(year)
    elif match := _RFC850_DATE.fullmatch(value):
        day, month, year, hour, minute, second = match.groups()
        # RFC 9110: a two-digit year more than 50 years ahead is the most recent past one.
        this_year = datetime.datetime.now(datetime.UTC).year
        full_year = this_year - this_year % 100 + int(year)
        if full_year > this_year + 50:
            full_year -= 100
    elif match := _ASCTIME_DATE.fullmatch(value):
        month, day, hour, minute, second, year = match.groups()
        full_year = int(year)
    else:
        return None
    try:
        return datetime.datetime(
            full_year,
            _MONTHS.index(month) + 1,
            int(day),
            int(hour),
            int(minute),
            int(second),
            tzinfo=datetime.UTC,
        )
    except ValueError:
        return None
