"""The framework-agnostic half of a web middleware.

An adapter - internetdata-django, internetdata-flask, internetdata-fastapi - keeps
only the parts that are genuinely framework-shaped and shares everything here, so the
shared conformance corpus is asserted once for Python rather than once per framework.
"""

from __future__ import annotations

import asyncio
import contextvars
import functools
import hashlib
import inspect
import ipaddress
import logging
import re
import string
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Generic, Literal, NamedTuple, TypeVar

from cachetools import TLRUCache

from .._core import (
    DEFAULT_BASE_URL,
    Address,
    _is_address_object,
    check_api_key,
    check_retries,
    check_timeout,
)
from ..aio import AsyncInternetData
from ..bogon import carried, is_bogon, unmapped, without_zone
from ..client import InternetData
from ..errors import InternetDataError
from ..models import Result
from ._crawlers import CRAWLER_TERMS
from .condition import Conditions, matches, missing_members, validate

__all__ = [
    "MAX_AGENTS_PER_ADDRESS",
    "AsyncCore",
    "Core",
    "Guard",
    "IpSelector",
    "Lookup",
    "Options",
    "RequestView",
    "Selectors",
    "UserAgentSelector",
    "bind_selectors",
    "names_crawler",
    "verified",
]

Req = TypeVar("Req")

#: How the client address is decided.
#:
#: There is no portable answer: a framework's own accessor may return the socket peer,
#: or may already have walked a proxy chain, depending on the framework and on how the
#: application configured it. You know your framework and your edge, so this is yours
#: to choose.
IpSelector = Callable[[Req], "str | None"]

# What the core takes from a selector, wider than the shared selectors answer: an `ipaddress`
# address too.
_AnySelector = Callable[[Req], "str | Address | None"]

#: What to do when a condition names a member the plan does not serve.
MissingFieldAction = Literal["warn", "raise", "ignore"]

_log = logging.getLogger("internetdata")

# Defaults set for a request path rather than for a script: failing open quickly beats
# holding a visitor while we try again.
DEFAULT_TIMEOUT = 2.5
DEFAULT_RETRIES = 0

#: The most crawler agents one address is looked up with while it is remembered.
MAX_AGENTS_PER_ADDRESS = 4

# All of a User-Agent the API reads, in bytes of UTF-8. More would only lengthen the lookup's
# URL, and a URL too long fails the lookup, which lets the request through.
_MAX_AGENT_BYTES = 1024

# How long an address's crawler agents are remembered, from the first: the client's default
# cache TTL. Addresses remembered at once are bounded too, so a flood of them cannot grow it.
_AGENTS_TTL = 60 * 60.0
_AGENTS_MAX_ADDRESSES = 10_000

# The most often one middleware says a lookup failed, in seconds, on each of three clocks: a
# spent quota or a capped answer, a refused key, and a failure that passes by itself. Each is the
# same on every request while it lasts, so saying so once a minute is a signal and once per
# request is an outage of its own.
CAPPED_LOG_INTERVAL = 60.0

# Failures of the key, told at error level, and failures that pass by themselves, told as
# warnings. Any other kind is told nowhere, since a visitor can cause a ``bad_request``, but for
# one carrying a 404 to an address with no zone: the API answers no such address with one, so the
# base URL names no lookup API.
_KEY_REFUSED = ("unauthorized", "forbidden")
_TRANSIENT = ("network", "server_error", "rate_limited")

# What a middleware built with no key warns of, once.
_NO_KEY = (
    "no API key is set, so addresses are looked up on the small quota this server's own address "
    "has, with the basic fields alone. Pass api_key, or a client of your own: "
    "https://app.internetdata.io"
)

# What the non-public-address warning is warned once by. Its message names the address, which a
# visitor can write into a header the selector trusts, so keyed on the message it would be logged
# and remembered again for every new one.
_BOGON_WARNING = "non-public client address"

# Said once, beside the first line an async ``on_warn`` would have lost.
_UNAWAITED = (
    "internetdata: on_warn must be a plain function here: it answered an awaitable that "
    "nothing awaits, so the line above went to the log instead"
)

# The core whose ``evaluate`` is under way in this context, and the lines of that call an async
# ``on_warn`` is still to be awaited with. A core is one instance for every request, so a list on
# it had one request await another's line, and two threads take the same one.
_Line = tuple[Awaitable[object], str]
_WAITING: contextvars.ContextVar[tuple[object, list[_Line]] | None] = contextvars.ContextVar(
    "internetdata_on_warn", default=None
)

# The one member of an answer that a request sending no agent never gets, so a condition
# naming it is no plan gap for that request.
_UNSENT = ("user_agent",)

# The longest answer of a selector read for a port or brackets: an address, its zone and a port
# are far shorter, and a header a visitor writes can be megabytes.
_MAX_PORTED = 128

_PORT = re.compile(r":[0-9]{1,5}")

# ``str.lower`` is Unicode-aware (the Kelvin sign lowercases to ``k``), and the terms are
# plain ASCII, so only A-Z is folded.
_ASCII_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)


def _check_callable(value: object, name: str) -> None:
    """Refuse an option that is set and cannot be called as the core calls it, where the
    middleware is built: built, one that is no function raised `TypeError` out of every request."""
    if value is not None and not callable(value):
        raise TypeError(
            f"internetdata: {name} must be callable, or None to leave it unset, "
            f"not {type(value).__name__}"
        )
    # Called and never awaited: an async ``skip`` answered a coroutine, which is true, so
    # every request was skipped, and an async ``ip_selector`` resolved no address.
    called = value
    while isinstance(called, functools.partial):
        called = called.func
    if inspect.iscoroutinefunction(called) or inspect.iscoroutinefunction(
        getattr(called, "__call__", None)  # noqa: B004 - the object's own async __call__
    ):
        raise TypeError(f"internetdata: {name} must not be async: it is called, never awaited")


def _without_port(text: str) -> str:
    """`text` without the port and the brackets a proxy wrote round a visitor's address:
    ``a.b.c.d:port``, ``[v6]:port`` and ``[v6]``, the IPv4-mapped form read as the IPv4 address
    it carries. Anything else is as it stands, a bare IPv6 address included, whose last group
    looks like a port."""
    if len(text) > _MAX_PORTED:
        return text
    kind: type[ipaddress.IPv4Address | ipaddress.IPv6Address]
    if text.startswith("["):
        address, closed, port = text[1:].partition("]")
        kind = ipaddress.IPv6Address
        read = closed == "]" and (port == "" or _PORT.fullmatch(port) is not None)
    else:
        address, colon, port = text.partition(":")
        kind = ipaddress.IPv4Address
        read = _PORT.fullmatch(colon + port) is not None
    if not read:
        return text
    try:
        kind(address)
    except ValueError:
        return text
    return unmapped(address)


def names_crawler(agent: str) -> bool:
    """Whether a ``User-Agent`` names a crawler, the only kind of agent whose verdict can
    be ``verified`` or ``spoofed``. It errs toward a match, which costs a lookup."""
    lower = agent.translate(_ASCII_LOWER)
    return any(term in lower for term in CRAWLER_TERMS)


@dataclass(frozen=True, slots=True)
class RequestView:
    """Enough of an incoming request for a selector to work with, whatever framework it
    came from. An adapter supplies one of these per request."""

    #: A request header by name, case-insensitively.
    header: Callable[[str], str | None]
    #: The framework's own client-address accessor, whatever that resolves to here.
    framework_ip: Callable[[], str | None]


@dataclass(frozen=True, slots=True)
class Lookup:
    """What a middleware attached to the request, whether or not it succeeded."""

    #: Whether the condition matched. Always False when no condition was configured.
    blocked: bool
    #: The address that was classified, as the selector resolved it.
    ip: str | None = None
    #: The answer. None when the lookup failed, and when it was capped: a capped answer is a
    #: failed lookup, so nothing is attached (the basics are the error's ``result``).
    result: Result | None = None
    #: Why the lookup failed, a ``CappedAnswerError`` for a capped answer. None when it
    #: succeeded.
    error: Exception | None = None
    #: Whether the request passed as a crawler: its answer's ``user_agent.verdict`` is
    #: ``verified``, or, where its agent was not sent, ``bot.verified`` is true.
    crawler: bool = False
    #: Whether ``allow_bots`` is on and this request's lookup sent no agent: its agent
    #: names no crawler, it carried none, or its address is not public or is past its bound.
    #: The answer has no ``user_agent`` then, whatever the plan serves, so a condition naming
    #: it is no plan gap.
    agent_unsent: bool = False


@dataclass(slots=True)
class Options(Generic[Req]):
    """How a middleware behaves. Everything is optional, though a server wants an
    `api_key`, a free one from https://app.internetdata.io: every lookup it makes counts
    against its organization's quota."""

    #: An existing client to use. Prefer this if you already hold one: two clients mean
    #: two caches, and a cache is per instance because two keys can be on different
    #: plans and entitled to different fields.
    client: InternetData | AsyncInternetData | None = None
    # Neither is printed: a repr, or a traceback that records local variables, showed the
    # key and a base URL's password.
    api_key: str | None = field(default=None, repr=False)
    base_url: str | None = field(default=None, repr=False)
    #: How long a lookup may hold the request, in seconds. Defaults to 2.5, which None reads
    #: as too, a much tighter bound than a client's own. Applied to each lookup rather than
    #: to the client, so it holds for a ``client`` you pass in without changing that client's
    #: timeout for anything else it does. Anything else that is not a finite number above 0
    #: is a ``ValueError`` when the middleware is built.
    timeout: float | None = DEFAULT_TIMEOUT
    #: Retry attempts for a transient failure. Defaults to 0, which None reads as too, unlike
    #: the client's 2. Anything else but a whole number from 0, or ``math.inf``, is a
    #: ``ValueError`` when the middleware is built.
    retries: float | None = DEFAULT_RETRIES
    #: How the client address is decided. Defaults to the framework's own accessor.
    ip_selector: _AnySelector[Req] | None = None
    #: What to block on. Leave it None to only enrich the request and leave the
    #: decision to your own code.
    block_condition: Conditions | None = None
    #: Block when the lookup itself fails. Defaults to False, so our outage does not
    #: become yours.
    fail_closed: bool = False
    #: What to do when the condition names a member your plan does not serve.
    on_missing_field: MissingFieldAction = "warn"
    #: Skip classification for this request entirely.
    skip: Callable[[Req], bool] | None = None
    #: Where warnings go, a lookup that failed in passing included. Defaults to the
    #: "internetdata" logger, where a refused key, a spent quota and a lookup answered with a
    #: 404, a wrong ``base_url``, are logged as errors. ``AsyncCore`` awaits an ``async def``
    #: one before the request goes on, for ``timeout`` at the most however many lines the
    #: request said; the lines of one that nothing can await, ``Core``'s, ``Guard``'s and those
    #: said while a middleware is built, go to the logger instead.
    on_warn: Callable[[str], object] | None = None
    #: Let a verified crawler through. On, the request's own ``User-Agent``, its first 1,024
    #: bytes, goes with its lookup when it names a crawler and the client address is public,
    #: and a request whose answer's ``user_agent.verdict`` is
    #: ``verified`` is never refused, by ``block_condition`` or by a per-view guard; the
    #: answer is still attached. Any other agent, an absent or an empty header sends none,
    #: since the verdict could only be ``not_bot``. One address is looked up with at most
    #: ``MAX_AGENTS_PER_ADDRESS`` crawler agents an hour: past those, the lookup sends none,
    #: and the request passes as a crawler only where the answer's ``bot.verified`` is true.
    #: Off by default, so the cache keeps one answer per address rather than one per agent.
    #: Only the answer of a paid plan that includes it carries the verdict: a free key's answer
    #: or a bogon peer never gets one, and lets nothing through.
    allow_bots: bool = False
    _warned: set[str] = field(default_factory=set, repr=False)


#: The request's own ``User-Agent`` header, None when it sent none.
UserAgentSelector = Callable[[Req], "str | None"]


class _Base(Generic[Req]):
    def __init__(
        self,
        options: Options[Req],
        default_ip_selector: _AnySelector[Req],
        user_agent: UserAgentSelector[Req] | None,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        validate(options.block_condition)
        # None is unset here: handed to a lookup it would be the client's own, 30 s and 2.
        self._timeout = DEFAULT_TIMEOUT if options.timeout is None else options.timeout
        self._retries = DEFAULT_RETRIES if options.retries is None else options.retries
        check_timeout(self._timeout)
        check_retries(self._retries)
        _check_callable(options.ip_selector, "ip_selector")
        _check_callable(options.skip, "skip")
        if options.allow_bots and user_agent is None:
            raise ValueError(
                "internetdata: allow_bots needs the request's User-Agent; pass the core a "
                "user_agent selector that reads it"
            )
        self._options = options
        self._condition = options.block_condition
        self._selector = default_ip_selector if options.ip_selector is None else options.ip_selector
        self._user_agent = user_agent
        self._agents = _CrawlerAgents() if options.allow_bots else None
        self._warned: set[str] = set()
        self._timer = timer
        # When each clock of CAPPED_LOG_INTERVAL last let a line through.
        self._logged: dict[str, float] = {}
        self._logged_lock = threading.Lock()

    @property
    def blocking(self) -> bool:
        """Whether a condition was configured at all."""
        return self._condition is not None

    def _warn(self, message: str, key: str | None = None) -> None:
        if _first(self._warned, message if key is None else key):
            self._tell(message)

    def _tell(self, message: str) -> None:
        pending = _say(self._options.on_warn, message)
        if pending is not None:
            self._hold(pending, message)

    def _hold(self, pending: Awaitable[object], message: str) -> None:
        """An async ``on_warn``'s line, which nothing here can await."""
        _log_unawaited(self._warned, pending, message)

    def _skips(self, request: Req) -> bool:
        if self._options.skip is None:
            return False
        answer: object = self._options.skip(request)
        # A plain function around an async one gets past the check where the middleware is
        # built, and its coroutine is true, which would skip every request.
        if inspect.isawaitable(answer):
            if inspect.iscoroutine(answer):
                answer.close()
            self._warn(
                "skip answered an awaitable, which is never awaited, so no request is "
                "skipped; pass a function that is not async"
            )
            return False
        return bool(answer)

    def _resolve(self, request: Req) -> str | Lookup:
        found: object = self._selector(request)
        if inspect.iscoroutine(found):
            found.close()
        # An `ipaddress` address is taken as a lookup takes it.
        if _is_address_object(found):
            found = str(found)
        # Anything else but text is no address, as an empty answer is none.
        ip = _without_port(found.strip()) if isinstance(found, str) else ""
        if not ip:
            self._warn(
                "could not resolve a client address from this request; pass an "
                "ip_selector that knows where yours comes from"
            )
            return Lookup(
                blocked=self._options.fail_closed,
                error=InternetDataError("bad_request", "no client address on the request"),
            )
        if is_bogon(ip):
            # Expected in local development. Anywhere else it means a proxy sits in
            # front and its own address is what reached us. A zone is any text after the
            # %, a visitor's included, so no log line carries it.
            self._warn(
                f"resolved the client address as {without_zone(ip)}, which is not a public "
                "address. If this application runs behind a proxy or load balancer, "
                "configure its trusted-proxy setting or pass an ip_selector that reads "
                "your edge's header.",
                _BOGON_WARNING,
            )
        return ip

    def _claim(self, ip: str, request: Req) -> _Claim | None:
        """What this request's lookup sends, None where ``allow_bots`` is off, the request's
        ``User-Agent`` names no crawler (an absent or an empty one included) or the address is
        not public. A header the selector reads can name any text at all, so a bound is kept
        for a public address alone, under its canonical text: every spelling of one address
        shares it."""
        if self._agents is None or self._user_agent is None:
            return None
        header = self._user_agent(request)
        if not header:
            return None
        header = _cut_agent(header)
        if not names_crawler(header):
            return None
        address = _public_address(ip)
        if address is None:
            return None
        return _Claim(self._agents.agent_for(address, header))

    def _decide(self, ip: str, result: Result, claim: _Claim | None) -> Lookup:
        # With allow_bots on, a request that sent no agent has no verdict to lack.
        unsent = self._agents is not None and (claim is None or claim.agent is None)
        if self._condition is not None:
            self._report_missing(result, unsent)
        if (
            claim is not None
            and claim.agent is not None
            and result.user_agent is None
            and not result.is_bogon
        ):
            _report_unverified(self._options.on_missing_field, self._warn)
        crawler = claim is not None and (
            _vouches_for_address(result) if claim.agent is None else verified(result)
        )
        return Lookup(
            blocked=self._condition is not None
            and not crawler
            and matches(self._condition, result),
            ip=ip,
            result=result,
            crawler=crawler,
            agent_unsent=unsent,
        )

    def _warn_unkeyed(self) -> None:
        """Warn of a middleware that builds its own client with no key: it still works, on the
        quota of the server's own address, which an unset environment variable reaches
        silently."""
        if self._options.client is None and check_api_key(self._options.api_key) is None:
            self._warn(_NO_KEY)

    def _failed(self, ip: str, error: Exception) -> Lookup:
        if isinstance(error, InternetDataError):
            if error.kind == "quota_exceeded":
                self._log_spent(ip, error)
            elif error.kind in _KEY_REFUSED:
                self._log_refused_key(error.kind)
            elif error.kind in _TRANSIENT:
                self._warn_unchecked(error.kind)
            # A zoned address is sent with its zone, free text a visitor may write, and a
            # gateway that decodes "%2F" may answer that path 404 itself.
            elif error.kind == "bad_request" and error.status == 404 and "%" not in ip:
                self._log_wrong_base_url()
        else:
            self._report_unexpected(type(error).__name__)
        return Lookup(blocked=self._options.fail_closed, ip=ip, error=error)

    def _due(self, clock: str) -> bool:
        """Whether `clock` lets another line through, noting that it did."""
        now = self._timer()
        with self._logged_lock:
            last = self._logged.get(clock)
            if last is not None and now - last < CAPPED_LOG_INTERVAL:
                return False
            self._logged[clock] = now
        return True

    def _log_refused_key(self, kind: str) -> None:
        """A key the API refuses fails every lookup alike, and a site that fails open would run
        unchecked, so it is logged at error level. The line holds nothing of the answer or the
        request."""
        if not self._due("key"):
            return
        _log.error(
            "internetdata: a lookup raised %s: the API refused this API key, so requests are "
            "not being checked. This one was %s, with nothing attached. Set a key that works "
            "(logged at most once a minute).",
            kind,
            "refused" if self._options.fail_closed else "let through",
        )

    def _log_wrong_base_url(self) -> None:
        """A base URL naming no lookup API fails every lookup alike, so it is logged at error
        level, on the refused key's clock. The line holds nothing of the answer or the request,
        and not the base URL, which may hold a password."""
        if not self._due("key"):
            return
        _log.error(
            "internetdata: a lookup raised bad_request: it was answered with a 404, which the "
            "API never sends for an address, so requests are not being checked. This one was "
            "%s, with nothing attached. Check the base URL (logged at most once a minute).",
            "refused" if self._options.fail_closed else "let through",
        )

    def _report_unexpected(self, raised: str) -> None:
        """A lookup that raised something other than this library's error, such as a client
        that was closed, is logged at error level. The line holds the exception's type alone,
        since its message can hold the request's text."""
        if not self._due("unexpected"):
            return
        _log.error(
            "internetdata: a lookup raised %s, so requests are not being checked. This one was "
            "%s, with nothing attached (logged at most once a minute).",
            raised,
            "refused" if self._options.fail_closed else "let through",
        )

    def _warn_unchecked(self, kind: str) -> None:
        """A failure that passes by itself, told through ``on_warn`` again each minute it
        lasts."""
        if not self._due("transient"):
            return
        outcome = "refused" if self._options.fail_closed else "let through"
        self._tell(
            f"a lookup raised {kind}, so this request was {outcome} without being checked "
            "(logged at most once a minute)."
        )

    def _log_spent(self, ip: str, error: InternetDataError) -> None:
        """A spent quota, a ``429`` or a capped answer, fails every request alike until the
        quota resets, and a site that fails open would never see it, so it is logged at error
        level, at most once a minute for this middleware however many requests fail open."""
        if not self._due("quota"):
            return
        _log.error(
            "internetdata: the lookup for %s failed with %s: %s. The request is %s. Logged at "
            "most once a minute.",
            without_zone(ip),
            error.kind,
            error,
            "refused" if self._options.fail_closed else "let through with no answer attached",
        )

    def _report_missing(self, result: Result, unsent: bool) -> None:
        if self._condition is None:
            return
        _report_missing(
            "block_condition",
            self._condition,
            result,
            self._options.on_missing_field,
            self._warn,
            unserved=_UNSENT if unsent else (),
        )


class Core(_Base[Req]):
    """Resolve an address, classify it, and decide whether the condition matched.

    For a WSGI framework - Django, Flask - where the request path is synchronous.
    ``user_agent`` reads the request's ``User-Agent``, which ``allow_bots`` needs.
    """

    def __init__(
        self,
        options: Options[Req],
        default_ip_selector: _AnySelector[Req],
        user_agent: UserAgentSelector[Req] | None = None,
        *,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(options, default_ip_selector, user_agent, timer)
        client = options.client
        if client is None:
            client = InternetData(
                api_key=options.api_key, base_url=options.base_url or DEFAULT_BASE_URL
            )
        if isinstance(client, AsyncInternetData):
            raise TypeError("Core needs a InternetData; use AsyncCore for an async client")
        self._client = client
        self._warn_unkeyed()

    def evaluate(self, request: Req) -> Lookup | None:
        """Classify one request. Answers None when skip claimed it."""
        if self._skips(request):
            return None
        resolved = self._resolve(request)
        if isinstance(resolved, Lookup):
            return resolved
        claim = self._claim(resolved, request)
        try:
            result = self._client.lookup(
                resolved,
                user_agent=claim.agent if claim else None,
                retries=self._retries,
                timeout=self._timeout,
            )
        except Exception as error:  # noqa: BLE001 - a failed lookup must never propagate
            return self._failed(resolved, error)
        return self._decide(resolved, result, claim)


class AsyncCore(_Base[Req]):
    """The same, for an ASGI framework - FastAPI, Starlette, Litestar."""

    def __init__(
        self,
        options: Options[Req],
        default_ip_selector: _AnySelector[Req],
        user_agent: UserAgentSelector[Req] | None = None,
        *,
        timer: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(options, default_ip_selector, user_agent, timer)
        client = options.client
        if client is None:
            client = AsyncInternetData(
                api_key=options.api_key, base_url=options.base_url or DEFAULT_BASE_URL
            )
        if not isinstance(client, AsyncInternetData):
            raise TypeError("AsyncCore needs an AsyncInternetData; use Core for a sync client")
        self._client = client
        self._warn_unkeyed()

    def _hold(self, pending: Awaitable[object], message: str) -> None:
        waiting = _WAITING.get()
        # None outside ``evaluate``, as while the core is being built, where nothing can await.
        if waiting is None or waiting[0] is not self:
            super()._hold(pending, message)
        else:
            waiting[1].append((pending, message))

    async def _deliver(self, lines: list[_Line]) -> None:
        """Await an async ``on_warn`` with each of one request's lines, holding that request no
        longer for them all than a lookup may."""
        if not lines:
            return
        end = asyncio.get_running_loop().time() + self._timeout
        for index, (pending, message) in enumerate(lines):
            try:
                async with asyncio.timeout_at(end):
                    await pending
            except asyncio.CancelledError:
                task = asyncio.current_task()
                # The request's own cancellation, not one `on_warn` raised by itself.
                if task is not None and task.cancelling():
                    _log.warning("%s", message)
                    for unsent, line in lines[index + 1 :]:
                        if inspect.iscoroutine(unsent):
                            unsent.close()
                        _log.warning("%s", line)
                    raise
                _sink_failed(message)
            except Exception:  # noqa: BLE001 - a warning sink that fails must never fail the request
                _sink_failed(message)

    async def evaluate(self, request: Req) -> Lookup | None:
        """Classify one request. Answers None when skip claimed it."""
        lines: list[_Line] = []
        token = _WAITING.set((self, lines))
        try:
            return await self._classify(request)
        finally:
            _WAITING.reset(token)
            await self._deliver(lines)

    async def _classify(self, request: Req) -> Lookup | None:
        if self._skips(request):
            return None
        resolved = self._resolve(request)
        if isinstance(resolved, Lookup):
            return resolved
        claim = self._claim(resolved, request)
        try:
            result = await self._client.lookup(
                resolved,
                user_agent=claim.agent if claim else None,
                retries=self._retries,
                timeout=self._timeout,
            )
        except Exception as error:  # noqa: BLE001 - a failed lookup must never propagate
            return self._failed(resolved, error)
        return self._decide(resolved, result, claim)


class Guard:
    """A block condition for one view, judged against the answer a middleware already
    attached to the request.

    A middleware is one instance for the whole application, so its ``block_condition``
    refuses on every view. An adapter's per-view check holds one of these instead: it
    reads the attached :class:`Lookup` and makes no request of its own, so a visitor is
    still looked up once however many views judge them. An answer whose
    ``user_agent.verdict`` is ``verified``, which only a middleware with ``allow_bots`` on
    asks for, is never refused here either.
    """

    def __init__(
        self,
        condition: Conditions,
        *,
        fail_closed: bool = False,
        on_missing_field: MissingFieldAction = "warn",
        on_warn: Callable[[str], object] | None = None,
        name: str = "block condition",
    ) -> None:
        if condition is None:
            raise ValueError("internetdata: a per-view check needs a condition to block on")
        validate(condition)
        self._condition = condition
        self._fail_closed = fail_closed
        self._on_missing_field = on_missing_field
        self._on_warn = on_warn
        self._name = name
        self._warned: set[str] = set()

    def blocks(self, lookup: Lookup) -> bool:
        """Whether this view refuses the visitor the middleware classified.

        A failed lookup carries no answer to judge, so it blocks only with
        ``fail_closed``. A condition naming a member the plan does not serve is reported
        once, as the middleware reports its own. A verified crawler is never refused.
        """
        if lookup.result is None:
            return self._fail_closed
        _report_missing(
            self._name,
            self._condition,
            lookup.result,
            self._on_missing_field,
            lambda message: _warn_once(self._warned, self._on_warn, message),
            unserved=_UNSENT if lookup.agent_unsent else (),
        )
        return not (lookup.crawler or verified(lookup.result)) and matches(
            self._condition, lookup.result
        )


def verified(result: Result) -> bool:
    """Whether the answer vouches for the request's user agent: its operator confirms the
    address as the crawler it says it is."""
    return result.user_agent is not None and result.user_agent.verdict == "verified"


def _vouches_for_address(result: Result) -> bool:
    return result.bot is not None and result.bot.verified is True


def _cut_agent(agent: str) -> str:
    """The first 1,024 bytes of UTF-8 of `agent`, cut between two characters."""
    raw = agent.encode("utf-8", "surrogatepass")
    if len(raw) <= _MAX_AGENT_BYTES:
        return agent
    end = _MAX_AGENT_BYTES
    # A byte 10xxxxxx is inside a character.
    while raw[end] & 0xC0 == 0x80:
        end -= 1
    return raw[:end].decode("utf-8", "surrogatepass")


def _public_address(ip: str) -> str | None:
    """The canonical text of the public address `ip` names, or None for a bogon, for text that
    is no address and for a zoned IPv6 address, whose zone is any text at all."""
    try:
        address = ipaddress.ip_address(carried(ip))
    except ValueError:
        return None
    text = str(address)
    if is_bogon(text) or (isinstance(address, ipaddress.IPv6Address) and address.scope_id):
        return None
    return text


class _Claim(NamedTuple):
    """A request from a public address whose ``User-Agent`` names a crawler."""

    #: The agent the lookup sends, None past the address's bound.
    agent: str | None


class _Remembered(NamedTuple):
    expires: float
    digests: tuple[bytes, ...]


class _CrawlerAgents:
    """The crawler agents each address was looked up with.

    Only a crawler's agent is sent, and an address claiming more than
    ``MAX_AGENTS_PER_ADDRESS`` of them in an hour sends none past those, so a visitor
    inventing an agent per request spends at most that many lookups. An address is held,
    under its canonical text, for an hour from its first agent, which adding another does not
    extend, and each agent as a digest, so an entry's size does not depend on what a visitor
    sends.

    ``TLRUCache`` is not thread-safe and the sync core serves a threaded server.
    """

    def __init__(self, timer: Callable[[], float] = time.monotonic) -> None:
        self._entries: TLRUCache[str, _Remembered] = TLRUCache(
            maxsize=_AGENTS_MAX_ADDRESSES,
            ttu=lambda _ip, held, _now: held.expires,
            timer=timer,
        )
        self._timer = timer
        self._lock = threading.Lock()

    def agent_for(self, ip: str, agent: str) -> str | None:
        """The agent to send for this one, None once the address has used its bound."""
        digest = hashlib.blake2b(agent.encode("utf-8", "surrogatepass"), digest_size=16).digest()
        with self._lock:
            held = self._entries.get(ip)
            known = held.digests if held else ()
            if digest in known:
                return agent
            if len(known) >= MAX_AGENTS_PER_ADDRESS:
                return None
            expires = held.expires if held else self._timer() + _AGENTS_TTL
            self._entries[ip] = _Remembered(expires, (*known, digest))
            return agent


def _report_unverified(action: MissingFieldAction, warn: Callable[[str], None]) -> None:
    # Only a served answer that lacks a verdict reaches here, since a bogon is answered
    # locally and never carries one: the plan does not include it.
    if action == "ignore":
        return
    message = (
        "allow_bots sends the request's User-Agent, but an answer carries no user_agent "
        "verdict, which your plan does not include, so no crawler is let through. A "
        "free key never gets one."
    )
    if action == "raise":
        raise ValueError(f"internetdata: {message}")
    warn(message)


def _report_missing(
    name: str,
    condition: Conditions,
    result: Result,
    action: MissingFieldAction,
    warn: Callable[[str], None],
    unserved: tuple[str, ...] = (),
) -> None:
    if action == "ignore":
        return
    missing = [m for m in missing_members(condition, result) if m not in unserved]
    if not missing:
        return
    message = (
        f"{name} names {', '.join(missing)}, which your plan does not include, so those "
        'terms can never match. An absent member means "not in your plan", not "checked, '
        'and no".'
    )
    if action == "raise":
        raise ValueError(f"internetdata: {message}")
    warn(message)


# A misconfiguration is the same on every request, so saying so once is a warning and
# saying so a million times is an outage of its own. `key` is what counts as the same warning
# where the message holds something a request chose.
def _first(warned: set[str], key: str) -> bool:
    if key in warned:
        return False
    warned.add(key)
    return True


def _warn_once(warned: set[str], on_warn: Callable[[str], object] | None, message: str) -> None:
    if _first(warned, message):
        pending = _say(on_warn, message)
        if pending is not None:
            _log_unawaited(warned, pending, message)


def _say(on_warn: Callable[[str], object] | None, message: str) -> Awaitable[object] | None:
    """Hand `message` to `on_warn`, or to the log where none is set or it raises. Answers what
    `on_warn` returned where that is an awaitable nothing has scheduled, an ``async def``'s
    coroutine: the line is lost unless the caller awaits it or hands it to `_log_unawaited`."""
    if on_warn is None:
        _log.warning("%s", message)
        return None
    try:
        answer = on_warn(message)
    except Exception:  # noqa: BLE001 - a warning sink that fails must never fail the request
        _sink_failed(message)
        return None
    # A task or a future runs by itself.
    if inspect.isawaitable(answer) and not asyncio.isfuture(answer):
        return answer
    return None


def _sink_failed(message: str) -> None:
    _log.warning("%s", message)
    _log.exception("internetdata: on_warn failed, so the warning above went to the log")


def _log_unawaited(warned: set[str], pending: Awaitable[object], message: str) -> None:
    if inspect.iscoroutine(pending):
        pending.close()
    _log.warning("%s", message)
    if _first(warned, _UNAWAITED):
        _log.warning("%s", _UNAWAITED)


@dataclass(frozen=True, slots=True)
class Selectors(Generic[Req]):
    """The shared selectors, bound to one framework's request type."""

    #: The framework's own client-address accessor. What that resolves to depends on
    #: the framework and on how you configured it.
    default: IpSelector[Req]
    #: An address from ``X-Forwarded-For``.
    #:
    #: The LEFT-MOST entry is whatever the caller sent, because proxies append, so a
    #: visitor who sets the header themselves appears first and this returns their
    #: forgery. It is only trustworthy when an edge you control overwrites the header.
    #: When you know how many proxies sit in front, count from the right with ``depth``:
    #: 1 is the address your nearest proxy saw.
    xff: Callable[..., IpSelector[Req]]
    #: An address from a single-value header, for an edge that writes one -
    #: ``header("CF-Connecting-IP")`` behind Cloudflare. Falls back to the framework's
    #: accessor when the header is absent.
    header: Callable[[str], IpSelector[Req]]


def bind_selectors(view: Callable[[Req], RequestView]) -> Selectors[Req]:
    """Give an adapter the shared selectors under its own request type.

    The adapter passes a function exposing its request once, so a caller writing a
    custom selector still works with the object they know.
    """

    def default(request: Req) -> str | None:
        return view(request).framework_ip()

    def xff(depth: int = 0) -> IpSelector[Req]:
        # Here, where the middleware is configured: a string from the environment or a float
        # failed every request, and a negative one read the entry the visitor writes.
        if isinstance(depth, bool) or not isinstance(depth, int):
            raise TypeError(f"xff_ip_selector takes a whole number, not {type(depth).__name__}")
        if depth < 0:
            raise ValueError(f"xff_ip_selector takes a number from 0, not {depth}")

        def select(request: Req) -> str | None:
            seen = view(request)
            raw = seen.header("X-Forwarded-For") or ""
            chain = [entry.strip() for entry in raw.split(",") if entry.strip()]
            if not chain:
                return seen.framework_ip()
            if depth <= 0 or depth > len(chain):
                return chain[0]
            return chain[-depth]

        return select

    def header(name: str) -> IpSelector[Req]:
        def select(request: Req) -> str | None:
            seen = view(request)
            value = (seen.header(name) or "").strip()
            return value or seen.framework_ip()

        return select

    return Selectors(default=default, xff=xff, header=header)
