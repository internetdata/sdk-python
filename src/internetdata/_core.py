"""Plumbing the sync and the async client both need: transport wiring, the deadline on
each attempt, response unwrapping, the retry policy, and the per-instance cache."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import contextvars
import dataclasses
import hashlib
import ipaddress
import json
import math
import os
import re
import secrets
import sys
import threading
import time
from collections.abc import Awaitable, Callable, Generator, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import IO, Any, TypeVar, cast
from urllib.parse import quote, urlsplit, urlunsplit

import httpx
from cachetools import TLRUCache

from ._generated.client import AuthenticatedClient, Client
from ._generated.models.batch_lookup_request import BatchLookupRequest
from ._generated.models.batch_lookup_request_user_agents import BatchLookupRequestUserAgents
from ._generated.types import UNSET, Unset
from .bogon import carried, without_zone
from .errors import CappedAnswerError, InternetDataError, error_from_response, oauth_error_from
from .models import (
    AsnResult,
    Database,
    DomainResult,
    Download,
    Pkce,
    Result,
    to_database,
    to_download,
    to_result,
)

DEFAULT_BASE_URL = "https://api.internetdata.io"
DEFAULT_CONCURRENCY = 8
DEFAULT_RETRIES = 2
DEFAULT_CACHE_MAX_SIZE = 10_000
DEFAULT_CACHE_TTL = 3600.0
DEFAULT_TIMEOUT = 30.0
DEFAULT_DOWNLOADS_LIMIT = 50

# The most addresses POST /batch takes in one call, and the longest body it reads, refusing a
# longer one whole with a 413. A larger batch is sent in chunks within both.
BATCH_MAX = 1000
BATCH_MAX_BYTES = 512 * 1024
# A batch's body before any entry is in it, spaced as httpx 0.27 writes it.
_BATCH_ENVELOPE = len('{"ips": [], "user_agents": {}}')

OAUTH_METADATA_PATH = "/.well-known/oauth-authorization-server"
OAUTH_DEVICE_AUTHORIZATION_PATH = "/oauth/device_authorization"
OAUTH_TOKEN_PATH = "/oauth/token"
OAUTH_REVOKE_PATH = "/oauth/revoke"
OAUTH_AUTHORIZE_PATH = "/oauth/authorize"
OAUTH_REGISTER_PATH = "/oauth/register"
DEVICE_CODE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"

# One chunk of a transfer, and therefore the ceiling on what a download of any size
# costs in memory.
TRANSFER_CHUNK_BYTES = 1 << 20

_BACKOFF_BASE = 1.0
# The longest the backoff waits between two attempts. Doubling without an end, it passed what
# `time.sleep` can wait at the 34th retry.
_BACKOFF_CAP = 60.0

# The longest wait the sync client's clock can count, about 292 years: past it a lock's
# wait, `socket.settimeout` and `time.sleep` all raise OverflowError instead.
WAIT_CEILING = threading.TIMEOUT_MAX

# The longest `Retry-After` waited as given, 2^31 - 1 ms, the bound every SDK takes. One
# past it is still a throttle, waited out on the backoff: as given, 2147484 held a call
# for 24.8 days, and 9223372036854775807, 1e400 or a year-9999 date raised a raw
# OverflowError from the sync client's sleep (measured on 2.6.0, 2026-09-30).
RETRY_AFTER_CEILING = 2147483.647

# An `expires_in` past this, about 146 billion years, is a deadline nobody reaches. The
# cap keeps the poll's deadline a float: past 1.8e308 adding it to the clock raises.
POLL_DEADLINE_CAP = 2**62

T = TypeVar("T")


def check_base_url(base_url: str | None) -> str:
    """`base_url`, or the default for None or an empty one, once it is an http or https URL with
    a host that httpx can read, no raw backslash or control character before the path,
    and no ``@`` past the host.

    Refused where it is SET: `https://h:abc` raised a raw `httpx.InvalidURL` from every call,
    while a port past 65535, or a URL with no scheme or no host, failed each one (3.7.0). Never
    repeated, since it may hold a password, and raised outside the `except`, since httpx's
    message can quote it."""
    if base_url is None or base_url == "":
        return DEFAULT_BASE_URL
    if not isinstance(base_url, str):
        raise TypeError(f"base_url must be a string or None, not {type(base_url).__name__}")
    try:
        url = httpx.URL(base_url)
        # Both are read here as a request reads them: an IDNA host is decoded on reading it.
        sendable = (
            url.scheme in ("http", "https")
            and url.host != ""
            and (url.port is None or 0 <= url.port <= 65535)
        )
    except (httpx.InvalidURL, UnicodeError):
        sendable = False
    if not sendable:
        raise ValueError(
            "base_url is not an http or https URL that a request can be sent to: check its "
            "scheme, its host and its port"
        )
    after = base_url.partition("://")[2]
    past = re.search(r"[/?#]", after)
    authority = after if past is None else after[: past.start()]
    # A browser ends the host at a backslash. httpx can treat it as part of a login
    # and send the key to the host after the @ instead.
    if re.search(r"[\\\x00-\x1f\x7f]", authority):
        raise ValueError(
            "base_url has a backslash or a control character before its path. "
            "Write a backslash in a username or password as %5C."
        )
    # A password with a raw /, ? or # ends the host early, so every @ past the host is refused:
    # `https://alice:123/456@api.internetdata.io` names the host `alice` and the port 123, and
    # the API key would be sent there.
    if past is not None and "@" in after[past.start() :]:
        raise ValueError(
            "base_url holds an @ past its host, as a password with a raw /, ? or # leaves one: "
            "percent-encode the password, and write a literal @ as %40"
        )
    return base_url


class _Login(httpx.BasicAuth):
    """A base URL's user and password, as httpx sends them, but never over the API key's header
    and to no other origin than the base URL's: not to the apex, where `oauth` asks for a base
    URL on the API host."""

    def __init__(self, url: httpx.URL) -> None:
        super().__init__(url.username, url.password)
        self._origin = (url.scheme, url.host, url.port)

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        at = (request.url.scheme, request.url.host, request.url.port)
        if at != self._origin or "authorization" in request.headers:
            yield request
        else:
            yield from super().auth_flow(request)


def split_login(base_url: str) -> tuple[str, httpx.BasicAuth | None]:
    """`base_url` without the user and password inside it, and the header they make.

    Kept in the URL, they were printed by httpx's own request log and by whatever dumped the
    client, and `authorization_url` put them in a link for a visitor's browser.

    A base URL holding one that no request could be sent to is refused, and not repeated."""
    if "@" not in base_url:
        return base_url, None
    try:
        url = httpx.URL(base_url)
    except httpx.InvalidURL:
        url = None
    # Raised outside the `except`, since httpx's message can quote part of a password.
    if url is None or url.scheme not in ("http", "https") or not url.host:
        raise ValueError(
            "base_url holds a user or a password, and is no http or https URL that a request "
            "can be sent to"
        )
    if not url.userinfo:
        return base_url, None
    auth = _Login(url) if url.username or url.password else None
    return str(url.copy_with(userinfo=b"")), auth


def build_client(
    api_key: str | None,
    base_url: str,
    timeout: float | None,
    transport: httpx.BaseTransport | httpx.AsyncBaseTransport | None,
    auth: httpx.BasicAuth | None = None,
) -> AuthenticatedClient:
    """The generated client, wired for one of ours. `auth` is the base URL's login.

    The transport is injected through `httpx_args` rather than with
    `set_httpx_client()`, which silently bypasses auth: the generated client only adds
    the `Authorization` header when it CONSTRUCTS the httpx client itself.
    """
    api_key = check_api_key(api_key)
    # httpx drops one trailing slash when it joins a path onto the base URL and keeps the
    # rest, so a second or third reached the API as `//api/v2/database/list`, which prod
    # answers with a redirect this client does not follow: every call failed (2.7.3,
    # measured 2026-10-16).
    base_url = base_url.rstrip("/")
    httpx_args: dict[str, Any] = {}
    if transport is not None:
        httpx_args["transport"] = transport
    if auth is not None:
        httpx_args["auth"] = auth
    headers = {"User-Agent": user_agent()}
    if api_key is None:
        # Every generated endpoint function types `client` as `AuthenticatedClient` because
        # every operation lists a security scheme, but a client with no key must send NO
        # `Authorization` header rather than an empty one: `Bearer ` with nothing after it
        # is a header httpx refuses, so every call would fail unsent. The two classes are
        # interchangeable where the endpoints use them, so that one is built as `Client` and
        # the cast lives here instead of at every call site.
        return cast(
            AuthenticatedClient,
            Client(
                base_url=base_url,
                headers=headers,
                timeout=httpx.Timeout(timeout),
                httpx_args=httpx_args,
            ),
        )
    return AuthenticatedClient(
        base_url=base_url,
        token=api_key,
        headers=headers,
        timeout=httpx.Timeout(timeout),
        httpx_args=httpx_args,
    )


def user_agent() -> str:
    """`internetdata-python/<version>`, on every request this library makes, object storage's
    included, so its traffic, and which releases are still in use, can be counted. Read at
    call time: the package's `__init__` imports this module before it sets the version."""
    from . import __version__

    return f"internetdata-python/{__version__}"


# A base URL on the API host (`api.`, or `api-<env>.` for an environment).
_API_HOST = re.compile(r"api(?:-([^.]+))?\.(.+)", re.IGNORECASE)


def oauth_base(base_url: str) -> str:
    """Where the `oauth` accessor asks: the apex the API host serves, since InternetData's
    authorization server issues at the apex, not on the API host. `api.` is dropped and
    `api-<env>.` becomes `<env>.`, so `https://api.internetdata.io` signs in at
    `https://internetdata.io`; any other base URL is used as given."""
    base_url = base_url.rstrip("/")
    parts = urlsplit(base_url)
    # An empty login leaves its `@` behind.
    match = _API_HOST.fullmatch(parts.netloc.removeprefix("@"))
    if match is None:
        return base_url
    env, rest = match.groups()
    return urlunsplit(parts._replace(netloc=f"{env}.{rest}" if env else rest))


def build_transfer_client(
    timeout: float | None, transport: httpx.BaseTransport | None
) -> httpx.Client:
    """A SECOND client, holding no credential, for the object-storage leg of a download.

    The API answers a download with a `302` to a presigned URL, and that URL authorizes
    itself. Following the redirect on the API client would forward the key to a host with
    no business holding it. Worth more than tidiness: object storage answers 400 to a
    request carrying both a presigned signature and an `Authorization` header, so
    forwarding the key does not merely leak it, it breaks the download.

    Only the connect phase keeps the client's timeout. That timeout is a sane bound on a
    metadata call and the wrong one on a body that reaches gigabytes, which would
    otherwise be cut off mid-transfer. Redirects ARE followed here, unlike on the API
    client: object storage behind a CDN answers one, and there is no credential to leak
    by going along with it.
    """
    return httpx.Client(
        headers={"User-Agent": user_agent()},
        timeout=httpx.Timeout(None, connect=timeout),
        transport=transport,
        follow_redirects=True,
        event_hooks={"request": [lambda req: check_port(req.url)]},
    )


def build_async_transfer_client(
    timeout: float | None, transport: httpx.AsyncBaseTransport | None
) -> httpx.AsyncClient:
    """`build_transfer_client`, for asyncio."""

    async def check(req: httpx.Request) -> None:
        check_port(req.url)

    return httpx.AsyncClient(
        headers={"User-Agent": user_agent()},
        timeout=httpx.Timeout(None, connect=timeout),
        transport=transport,
        follow_redirects=True,
        event_hooks={"request": [check]},
    )


def check_port(url: httpx.URL) -> None:
    """Refuse a port that is none, which httpx lets through: past 65535 the sync client's
    socket connected to the number's low 16 bits, another service's port, and the async one
    raised a raw `ExceptionGroup`, as it did for a negative one."""
    if url.port is not None and not 0 <= url.port <= 65535:
        raise InternetDataError("network", "the URL's port is not between 0 and 65535")


# What fetching and reading a download raise: a link httpx cannot parse or a host it cannot
# encode included. A full disk stays an `OSError`.
_TRANSFER_FAILURES = (httpx.HTTPError, httpx.InvalidURL, UnicodeError)


def transferred(step: Callable[[], T], status: int | None = None) -> T:
    """`step`, its failure to fetch or read a download raised as this library's `network`
    error. Raised outside the `except`, so the error holds neither a cause nor a context:
    httpx's own error holds the request, and with it the signed link."""
    try:
        return step()
    except _TRANSFER_FAILURES as exc:
        failure = InternetDataError("network", str(exc) or type(exc).__name__, status)
    raise failure


async def transferred_async(step: Callable[[], Awaitable[T]], status: int | None = None) -> T:
    """`transferred`, awaited."""
    try:
        return await step()
    except _TRANSFER_FAILURES as exc:
        failure = InternetDataError("network", str(exc) or type(exc).__name__, status)
    raise failure


def check_api_key(api_key: str | None) -> str | None:
    """`api_key` without the blanks around it, or None when nothing else is left.

    Refused where it is SET when a control character remains, or a character outside
    ASCII, which httpx cannot put in a header: a CR, LF or NUL failed every call as a
    retried `network` error with nothing sent, a C1 control or any other non-ASCII
    character as a raw `UnicodeEncodeError` (2.7.3, measured 2026-10-16), while a tab or
    DEL went out on the wire. Untrimmed, a key of blanks was sent as one rather than as no
    key, and failed every call the same way (2.7.1, measured 2026-10-12).
    """
    if api_key is None:
        return None
    if not isinstance(api_key, str):
        raise TypeError(f"api_key must be a string or None, not {type(api_key).__name__}")
    key = api_key.strip()
    if any(ord(char) < 0x20 or ord(char) >= 0x7F for char in key):
        raise ValueError("api_key holds a control character or one outside ASCII")
    return key or None


def check_build(build: str | None) -> str | Unset:
    """`build` as the download takes it: unset for None or an empty name, so a value read
    from an unset setting downloads the live build."""
    if build is None or build == "":
        return UNSET
    if not isinstance(build, str):
        raise TypeError(f"build must be a build's name, a string, not {build!r}")
    return build


def check_timeout(timeout: float | None) -> float | None:
    """`timeout`, once it is a bound an attempt can meet.

    Refused where it is SET, because nothing downstream refuses it: zero, a negative
    number, NaN or a string reached the first call and failed it, and every call after,
    as a retried `network` error after three seconds of backoff, or for a string as a
    `server_error` blaming the API. So is anything past `WAIT_CEILING`, infinity
    included, since the sync client's wait cannot hold it: 1e300 failed every call with
    a raw `OverflowError` (2.6.0, measured 2026-09-30). None is the spelling for no bound.

    Compared rather than handed to `math.isfinite`, which raised a raw `OverflowError` for
    an integer too large for a float, such as 10**400 (2.9.2, measured 2026-10-25). NaN
    fails both comparisons.
    """
    if timeout is None:
        return None
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, int | float)
        or not 0 < timeout <= WAIT_CEILING
    ):
        raise ValueError(
            f"timeout must be a number of seconds greater than 0 and at most "
            f"{WAIT_CEILING:.0f}, or None for no bound, not {timeout!r}"
        )
    return timeout


def check_retries(retries: float) -> float:
    """`retries`, once it is a count of retries: a whole number from 0, or `math.inf` to
    retry a failing call until it succeeds.

    Refused where it is SET, because nothing downstream refuses it: NaN compares false with
    every attempt number, so a failing call was retried until it succeeded, a negative read
    as 0, 1.5 as two retries, and a string or None raised a raw `TypeError` out of every
    call that failed, a 404 included (2.9.2, measured 2026-10-25).
    """
    if (
        isinstance(retries, bool)
        or not isinstance(retries, int | float)
        or not retries >= 0
        or (isinstance(retries, float) and not (retries.is_integer() or retries == math.inf))
    ):
        raise ValueError(f"retries must be a whole number from 0, or math.inf, not {retries!r}")
    return retries


#: What a lookup takes as an address: its text, or an `ipaddress` address.
Address = str | ipaddress.IPv4Address | ipaddress.IPv6Address


def check_address(ip: object) -> str:
    """`ip` as the text a request sends, refused as `bad_request` before anything is sent
    unless it is an IP address: a string that holds one, an IPv6 one with any zone included, or
    an `ipaddress` address (an interface, `8.8.8.8/24`, is an address with a mask, never an
    address). The API answers an AS (`AS15169`) or a domain at the lookup's own path, and that
    answer is not a lookup's, so sent, it came back as a retried `server_error` the caller
    could do nothing with."""
    if isinstance(ip, str):
        try:
            ipaddress.ip_address(without_zone(ip))
            return ip
        except ValueError:
            pass
    elif _is_address_object(ip):
        return str(ip)
    # Never the text itself, which a visitor may have written.
    raise InternetDataError(
        "bad_request",
        "not an IP address: look up an AS with lookup_asn, and a domain with lookup_domain",
    )


def _is_address_object(ip: object) -> bool:
    return isinstance(ip, ipaddress.IPv4Address | ipaddress.IPv6Address) and not isinstance(
        ip, ipaddress.IPv4Interface | ipaddress.IPv6Interface
    )


def check_addresses(ips: Iterable[object]) -> list[str]:
    """A batch's addresses as the text each is sent as, in order, or the `bad_request` for the
    batch or the entry that is none. A string or bytes is an iterable of the characters or the
    numbers it holds, so 3.4.2 sent `"8.8.8.8"` as the addresses `8` and `.`. A string that is
    no address is still sent, for the API to refuse it by its entry."""
    if isinstance(ips, str | bytes | bytearray) or not isinstance(ips, Iterable):
        raise InternetDataError(
            "bad_request",
            f"a batch takes a list of addresses, not {type(ips).__name__}: "
            "one address is a list of one, or a call to lookup",
        )
    return [_entry(ip) for ip in ips]


def _entry(ip: object) -> str:
    if isinstance(ip, str):
        return ip
    if _is_address_object(ip):
        return str(ip)
    raise InternetDataError(
        "bad_request",
        f"an address must be a string or an ipaddress address, not {type(ip).__name__}",
    )


def check_asn(asn: object) -> int | str:
    """`asn` as `lookup_asn` sends it, refused as `bad_request` before anything is sent unless
    it is a whole number or its text (`"AS15169"`, as the API reads it): `None` sent `GET
    /asn/None` and `True` `/asn/True` (3.4.2, measured 2026-12-13)."""
    if isinstance(asn, str) or (isinstance(asn, int) and not isinstance(asn, bool)):
        return asn
    raise InternetDataError(
        "bad_request",
        f"an AS must be a whole number or its text, such as 'AS15169', not {type(asn).__name__}",
    )


def check_domain(domain: object) -> str:
    """`domain` as `lookup_domain` sends it, refused as `bad_request` before anything is sent
    unless it is a string: `5` sent `GET /domain/5` (3.4.2, measured 2026-12-13)."""
    if isinstance(domain, str):
        return domain
    raise InternetDataError(
        "bad_request", f"a domain must be a string, not {type(domain).__name__}"
    )


def check_cache_max_size(max_size: float) -> int:
    """`cache_max_size`, once a cache can hold it: a whole number of entries from 1.

    Refused where it is SET, because the cache refuses it too late or not at all: 0 sent the
    request, then raised a raw `ValueError` from the cache and lost the answer (a batch's
    too), -1, a string or None raised a raw error out of the constructor, and 1.5, NaN,
    infinity and `True` were taken (3.4.0, measured 2026-12-12). A whole float such as 1e5
    reads as that many entries.
    """
    if (
        isinstance(max_size, bool)
        or not isinstance(max_size, int | float)
        or not max_size >= 1
        or (isinstance(max_size, float) and not (math.isfinite(max_size) and max_size.is_integer()))
    ):
        raise ValueError(f"cache_max_size must be a whole number from 1, not {max_size!r}")
    return int(max_size)


def check_cache_ttl(ttl: float) -> float:
    """`cache_ttl`, once an answer outlives the lookup that cached it: a finite number of
    seconds from `MIN_CACHE_TTL`.

    Refused where it is SET: a string or None raised a raw `TypeError` on the first lookup
    served, after its request, and 0, NaN, a negative number or a nanosecond built a cache
    that kept nothing (3.4.0, measured 2026-12-12).
    """
    if (
        isinstance(ttl, bool)
        or not isinstance(ttl, int | float)
        or not MIN_CACHE_TTL <= ttl <= sys.float_info.max
    ):
        raise ValueError(
            f"cache_ttl must be a finite number of seconds from {MIN_CACHE_TTL}, not {ttl!r}"
        )
    return float(ttl)


def call_retries(retries: float | None) -> float | None:
    """A per-call `retries`, checked as the client's is, or None for the client's own."""
    return None if retries is None else check_retries(retries)


def check_client_concurrency(concurrency: int) -> int:
    """A client's `concurrency`, once it is a whole number of at least 1, refused where it
    is SET as a retry count is: taken as it came, 0, -1, NaN and `True` would run each batch
    one chunk at a time, 1.5 two, and a string, None or a list fail every batch that sent
    anything with a raw `TypeError` (measured on the VPNDetection SDK, 2026-11-11)."""
    if isinstance(concurrency, bool) or not isinstance(concurrency, int) or concurrency < 1:
        raise ValueError(f"concurrency must be a whole number of at least 1, not {concurrency!r}")
    return concurrency


def check_concurrency(concurrency: int | None) -> None:
    """Refuse a per-call concurrency that could never send a chunk, before anything is sent,
    rather than quietly running it as 1."""
    if concurrency is None:
        return
    if isinstance(concurrency, bool) or not isinstance(concurrency, int) or concurrency < 1:
        raise InternetDataError(
            "bad_request", f"concurrency must be a whole number of at least 1, got {concurrency!r}"
        )


#: What the cache and the registry of requests in flight key on: an address, and the user
#: agent sent with it or None. An answer to one carries that agent's verdict, so it is
#: never served for the address alone or for another agent.
Key = tuple[str, str | None]


# A surrogate has no UTF-8, so no request can hold one.
_SURROGATE = re.compile(r"[\ud800-\udfff]")


def check_user_agent(user_agent: str | None) -> str | None:
    """The user agent a lookup sends, None for none: the empty string is none, as the API
    reads `user_agent=`, and a long one is sent whole for the API to cut. A surrogate goes as
    U+FFFD: a visitor writes the agent, and a lookup refused over it would let that visitor
    through a middleware. Anything but a string is a `TypeError` here, before it can reach the
    query string as its repr."""
    if user_agent is None or user_agent == "":
        return None
    if not isinstance(user_agent, str):
        raise TypeError(f"user_agent must be a string or None, not {type(user_agent).__name__}")
    return _SURROGATE.sub("\ufffd", user_agent)


def check_user_agents(user_agents: Mapping[str, str] | None) -> dict[str, str]:
    """A batch's user agents, keyed by each address as the batch sends it (an IPv4-mapped
    one as the IPv4 it carries, an IPv6 one in its canonical text), with every empty agent
    dropped."""
    if user_agents is None:
        return {}
    if not isinstance(user_agents, Mapping):
        raise TypeError(
            f"user_agents must map addresses to agents, not {type(user_agents).__name__}"
        )
    agents: dict[str, str] = {}
    for ip, agent in user_agents.items():
        checked = check_user_agent(agent)
        if checked is not None:
            # A key that is an `ipaddress` address names the entry given as that address.
            named = str(ip) if _is_address_object(ip) else ip
            agents[carried(named)] = checked
    return agents


def batch_request(chunk: list[str], agents: dict[str, str]) -> BatchLookupRequest:
    """One chunk's body. `user_agents` goes only when an address of THIS chunk carries an
    agent, never as `{}`, and is keyed by each address exactly as `ips` sends it."""
    sent = {ip: agents[ip] for ip in chunk if ip in agents}
    user_agents: BatchLookupRequestUserAgents | Unset = UNSET
    if sent:
        user_agents = BatchLookupRequestUserAgents()
        user_agents.additional_properties = sent
    return BatchLookupRequest(ips=list(chunk), user_agents=user_agents)


def batch_chunks(ips: list[str], agents: dict[str, str]) -> list[list[str]]:
    """The requests a batch is sent in, each of at most `BATCH_MAX` addresses and
    `BATCH_MAX_BYTES` of body, so over-long lines never fail the addresses beside them. An
    entry too long to fit alone is sent alone, and the API's 413 is its error. Measured
    entry by entry: serialized together, a thousand enormous lines are a body of any size."""
    chunks: list[list[str]] = []
    chunk: list[str] = []
    size = _BATCH_ENVELOPE
    for ip in ips:
        # Its text and a comma in `ips`, and the text again beside its agent in `user_agents`.
        entry = _json_bytes(ip) + 2
        agent = agents.get(ip)
        if agent is not None:
            entry += _json_bytes(ip) + _json_bytes(agent) + 4
        if chunk and (len(chunk) == BATCH_MAX or size + entry > BATCH_MAX_BYTES):
            chunks.append(chunk)
            chunk, size = [], _BATCH_ENVELOPE
        chunk.append(ip)
        size += entry
    if chunk:
        chunks.append(chunk)
    return chunks


# At least the bytes `text` takes in a JSON body: every other character than ASCII is counted
# escaped, as httpx 0.27 writes it and 0.28 does not. A string longer than any body is not
# serialized at all.
def _json_bytes(text: str) -> int:
    return len(text) if len(text) > BATCH_MAX_BYTES else len(json.dumps(text))


def entry_error(entry: dict[str, Any]) -> InternetDataError:
    """A per-entry failure inside a successful batch: the status the single lookup would
    have answered, and its message, with no headers at all - so a 429 here is a spent
    quota, which is the only kind the API puts in an entry."""
    return error_from_response(int(entry["status"]), httpx.Headers(), {"error": entry.get("error")})


def batch_body(res: httpx.Response) -> dict[str, Any]:
    """A chunk's answer, once it holds `results` or `errors` and neither is anything but a
    map, a null included. Anything else is the whole chunk unreadable, a retried
    `server_error` carrying the status. Each entry is read on its own by `batch_answers`, so
    one it cannot read is that address's error alone."""
    body = unwrap(res)
    members = [body[name] for name in ("results", "errors") if name in body]
    if not members or not all(isinstance(m, dict) for m in members):
        raise InternetDataError(
            "server_error", "the batch answer held neither results nor errors", res.status_code
        )
    return body


def batch_answers(chunk: list[str], body: dict[str, Any]) -> dict[str, Result | InternetDataError]:
    """One chunk's answer, mapped back onto the addresses it was asked about.

    Every address lands in exactly one of `results` and `errors`; an address in neither
    is the server breaking its own contract, and is reported as such rather than lost.
    """
    results = body.get("results") or {}
    errors = body.get("errors") or {}
    out: dict[str, Result | InternetDataError] = {}
    for ip in chunk:
        if ip in results:
            try:
                out[ip] = parse_entry(results[ip], to_result, 200)
            except InternetDataError as err:
                out[ip] = err
        elif ip in errors:
            try:
                out[ip] = entry_error(errors[ip])
            except _UNREADABLE as exc:
                out[ip] = malformed(exc, 200)
        else:
            out[ip] = InternetDataError(
                "server_error", f"the batch answer did not include {ip}", 200
            )
    return out


def storage_refusal(res: httpx.Response) -> InternetDataError:
    """What object storage refusing a download link becomes.

    The body is deliberately left unread: the status is what separates a lapsed link from
    a refused one, and nothing bounds the size of an error page.
    """
    return error_from_response(
        res.status_code,
        res.headers,
        {"rc": f"object storage refused the download link with status {res.status_code}"},
    )


def assert_whole_transfer(res: httpx.Response, written: int) -> None:
    """Check what arrived against what was promised.

    A transfer that dies mid-body can reach a client as a plain end of stream, and a
    short file that looks complete is worse than no file at all: the next run reads it as
    a whole database.

    Skipped when the body was decoded on the way in, because `Content-Length` then
    describes the ENCODED bytes and disagreeing with it is correct rather than short. A
    chunked response declares no length; httpx raises for itself when one of those is cut
    off.
    """
    declared = res.headers.get("content-length")
    encoding = res.headers.get("content-encoding", "identity").strip().lower()
    if declared is None or encoding not in ("", "identity"):
        return
    try:
        expected = int(declared)
    except ValueError:
        return
    if expected != written:
        raise InternetDataError(
            "network",
            f"the transfer ended after {written} of {expected} bytes",
            res.status_code,
        )


@contextlib.contextmanager
def part_file(destination: str | os.PathLike[str]) -> Iterator[IO[bytes]]:
    """A download's bytes, landing beside `destination` and moved onto it at the end.

    Two failures this prevents, and only the first is the obvious one. A transfer that
    dies half way leaves no truncated file carrying the real name. And a refresh that
    fails leaves yesterday's good copy untouched, which opening the destination itself
    could not do: that truncates it before the first byte of the new one arrives.
    """
    partial = os.fspath(destination) + ".part"
    try:
        with open(partial, "wb") as sink:
            yield sink
        os.replace(partial, destination)
    except BaseException:
        Path(partial).unlink(missing_ok=True)
        raise


def request(
    endpoint: ModuleType,
    client: AuthenticatedClient,
    bound: float | None,
    *,
    decode: bool = True,
    **params: Any,
) -> httpx.Response:
    """One attempt at one generated endpoint, finished within `bound` seconds, or unbounded
    when that is None, and its answer checked by `decoded` unless `decode` is False. A lookup
    and a batch chunk are not: `models._record` reads them, and the generated decoder refuses
    a null member it reads as absent.

    Assembled from the endpoint module's `_get_kwargs` and `_build_response` because its
    `sync_detailed` sends through httpx alone, and httpx has no bound on the attempt.
    """
    http = client.get_httpx_client()
    req = written(
        lambda: http.build_request(**endpoint._get_kwargs(**params), timeout=httpx.Timeout(bound))
    )
    res = exchange(http, req, bound)
    return decoded(endpoint, client, res) if decode else res


async def request_async(
    endpoint: ModuleType,
    client: AuthenticatedClient,
    bound: float | None,
    *,
    decode: bool = True,
    **params: Any,
) -> httpx.Response:
    """`request`, awaited."""
    http = client.get_async_httpx_client()
    req = written(
        lambda: http.build_request(**endpoint._get_kwargs(**params), timeout=httpx.Timeout(bound))
    )
    res = await exchange_async(http, req, bound)
    return decoded(endpoint, client, res) if decode else res


def written(build: Callable[[], httpx.Request]) -> httpx.Request:
    """The request `build` makes, or a `bad_request` for text no request can hold: one with no
    UTF-8 was a raw `UnicodeEncodeError`, and one of 100 KB in the URL a raw
    `httpx.InvalidURL` (3.7.1). The message never repeats the text."""
    try:
        return build()
    except (httpx.InvalidURL, UnicodeError):
        pass
    raise InternetDataError(
        "bad_request", "no request can hold this text: it is too long or has no UTF-8"
    )


def unsendable(ip: str) -> InternetDataError | None:
    """The error of a batch entry whose address has no UTF-8, which would otherwise fail every
    address sent with it, or None. A user agent's surrogate is replaced before this."""
    try:
        ip.encode("utf-8")
    except UnicodeError:
        return InternetDataError("bad_request", "no request can hold this text: it has no UTF-8")
    return None


# What reading a body raises, the generated decoder included: `OverflowError` is a number past
# a float's range, and `RecursionError` JSON nested past Python's limit.
_UNREADABLE = (AttributeError, KeyError, OverflowError, RecursionError, TypeError, ValueError)


def decoded(
    endpoint: ModuleType, client: AuthenticatedClient, res: httpx.Response
) -> httpx.Response:
    """`res`, once the generated decoder has read it, where it is a 2xx.

    The generated code eagerly decodes the body of every DOCUMENTED status into its model,
    and it raises four different ways doing it: a body that is not JSON is a `ValueError`
    out of `json()`, an object missing a required key a `KeyError`, an enum member that is
    no string a `ValueError` out of its constructor, and an ID of the wrong
    type, the entitlement's `org_id` as a number, an `AttributeError` out of `UUID()`. On a
    2xx each is the server sending an answer this client cannot read, so each is the one
    error type here, a retried `server_error` carrying the status.

    Any other status is left to `unwrap`, which classifies it by the status alone, whatever
    its body. Decoded too, a proxy's HTML page on a 401, a 404 or an empty 403 was a
    retried `server_error` with no status, sent three times (2.7.1, measured 2026-10-12).
    """
    if 200 <= res.status_code < 300:
        try:
            endpoint._build_response(client=client, response=_capitalized(res))
        except _UNREADABLE as exc:
            raise malformed(exc, res.status_code) from exc
    return res


# A JSON string holding an RFC 3339 date-time, in either case.
_DATE_TIME_STRING = re.compile(
    rb'"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?'
    rb'(?:[Zz]|[+-][0-9]{2}:[0-9]{2})"'
)


def _capitalized(res: httpx.Response) -> httpx.Response:
    """`res`, each date-time in it with its `t` and `z` in capitals, for the generated decoder
    alone: its `fromisoformat` refuses the lowercase `z` RFC 3339 allows, which failed the
    entitlement's usage window and a download's `created` (2.9.2 to 3.4.0). The hand-written
    models read each date-time of the answer itself, and read both cases."""
    content = _DATE_TIME_STRING.sub(lambda match: match[0].upper(), res.content)
    if content == res.content:
        return res
    return httpx.Response(
        res.status_code, headers={"content-type": "application/json"}, content=content
    )


def exchange(http: httpx.Client, req: httpx.Request, bound: float | None) -> httpx.Response:
    """One attempt at `req`, its whole body read, finished within `bound` seconds or failed
    as a `network` error.

    httpx bounds each PHASE of a request (connect, write, every read), not the attempt, so a
    body trickling in a byte at a time outlasts any timeout it is given. The attempt runs on
    a thread of its own and the caller waits at most `bound` for it; one abandoned stops at
    its next chunk, or at the per-phase bound `req` also carries.
    """
    with _host_errors():
        check_port(req.url)
        return _exchange(http, req, bound)


def _exchange(http: httpx.Client, req: httpx.Request, bound: float | None) -> httpx.Response:
    if bound is None:
        return http.send(req)
    finished = threading.Event()
    abandoned = threading.Event()
    outcome: list[httpx.Response | BaseException] = []
    context = contextvars.copy_context()

    def attempt() -> None:
        try:
            outcome.append(context.run(_read_whole, http, req, abandoned))
        except BaseException as exc:  # noqa: BLE001 - raised again on the caller's thread
            outcome.append(exc)
        finally:
            finished.set()

    threading.Thread(target=attempt, name="internetdata-attempt", daemon=True).start()
    try:
        if not finished.wait(bound):
            raise _deadline_passed(bound)
    finally:
        abandoned.set()
    if isinstance(outcome[0], BaseException):
        raise outcome[0]
    return outcome[0]


async def exchange_async(
    http: httpx.AsyncClient, req: httpx.Request, bound: float | None
) -> httpx.Response:
    """`exchange`, awaited. Cancelling the attempt closes its connection, so no thread is
    needed to leave it behind."""
    with _host_errors():
        check_port(req.url)
        return await _exchange_async(http, req, bound)


# A host no resolver can encode, the API's own or one a redirect names, was a raw
# `UnicodeError` out of the call. So was a `Location` such as `http:host`, which httpx reads
# even where it follows no redirect, a raw `httpx.InvalidURL`: the request is built by now.
@contextlib.contextmanager
def _host_errors() -> Iterator[None]:
    try:
        yield
    except UnicodeError as exc:
        raise InternetDataError("network", str(exc)) from None
    except httpx.InvalidURL:
        raise InternetDataError(
            "server_error", "the API answered with a redirect to no URL"
        ) from None


async def _exchange_async(
    http: httpx.AsyncClient, req: httpx.Request, bound: float | None
) -> httpx.Response:
    if bound is None:
        return await http.send(req)
    deadline = asyncio.timeout(bound)
    try:
        async with deadline:
            return await http.send(req)
    except TimeoutError:
        if not deadline.expired():
            raise
        raise _deadline_passed(bound) from None


def oauth_request(
    client: AuthenticatedClient,
    method: str,
    path: str,
    form: dict[str, str] | None,
    bound: float | None,
    body: dict[str, Any] | None = None,
) -> httpx.Response:
    """One attempt at an OAuth endpoint, carrying no credential, its failure raised. `body`
    goes as JSON, for `register`; every other one sends a form or nothing."""
    http = client.get_httpx_client()
    req = written(lambda: _oauth_build(http, method, path, form, bound, body))
    return oauth_checked(exchange(http, req, bound))


async def oauth_request_async(
    client: AuthenticatedClient,
    method: str,
    path: str,
    form: dict[str, str] | None,
    bound: float | None,
    body: dict[str, Any] | None = None,
) -> httpx.Response:
    """`oauth_request`, awaited."""
    http = client.get_async_httpx_client()
    req = written(lambda: _oauth_build(http, method, path, form, bound, body))
    return oauth_checked(await exchange_async(http, req, bound))


def registration_body(redirect_uris: Sequence[str], client_name: str | None) -> dict[str, Any]:
    """`register`'s JSON body: the redirect URIs in the order given, then `client_name`
    unless it is None or empty. No URI at all, an empty one, or one with no UTF-8 (a lone
    surrogate) is refused before anything is sent."""
    if isinstance(redirect_uris, str) or not redirect_uris:
        raise ValueError(f"redirect_uris must list at least one URI, not {redirect_uris!r}")
    uris = list(redirect_uris)
    for i, uri in enumerate(uris):
        _check_text(f"redirect_uris[{i}]", uri)
    body: dict[str, Any] = {"redirect_uris": uris}
    if client_name:
        _check_text("client_name", client_name)
        body["client_name"] = client_name
    return body


def _check_text(name: str, value: Any) -> None:
    if not isinstance(value, str) or value == "":
        raise ValueError(f"{name} must be a non-empty string, not {value!r}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{name} has no UTF-8 to send: {value!r}") from exc


def authorization_url(
    base_url: str,
    client_id: str,
    redirect_uri: str,
    code_challenge: str,
    optional: dict[str, str | None],
) -> str:
    """The authorization code flow's URL, built with no request: the five parameters every
    one carries, then `scope`, `state` and `resource` when given and not empty.

    Each value is percent-encoded over UTF-8 with only A-Z a-z 0-9 - . _ ~ left literal, so
    a space is %20 and never +. A required value that is empty, or has no UTF-8 (a lone
    surrogate), is refused.
    """
    required = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "code_challenge": code_challenge,
    }
    for name, value in required.items():
        if not isinstance(value, str) or not value:
            raise ValueError(f"{name} must be a non-empty string, not {value!r}")
    params = [
        ("response_type", "code"),
        *required.items(),
        ("code_challenge_method", "S256"),
        *((name, value) for name, value in optional.items() if value),
    ]
    encoded = []
    for name, value in params:
        try:
            encoded.append(f"{name}={quote(value, safe='')}")
        except UnicodeEncodeError as exc:
            raise ValueError(f"{name} has no UTF-8 to send: {value!r}") from exc
    return f"{base_url.rstrip('/')}{OAUTH_AUTHORIZE_PATH}?{'&'.join(encoded)}"


def create_pkce() -> Pkce:
    """A fresh PKCE pair, from 32 bytes of the system's secure random source."""
    verifier = _base64url(secrets.token_bytes(32))
    return Pkce(verifier=verifier, challenge=pkce_challenge(verifier))


def pkce_challenge(verifier: str) -> str:
    """The `S256` challenge for a PKCE verifier: its SHA-256, as unpadded base64url."""
    return _base64url(hashlib.sha256(verifier.encode("utf-8")).digest())


def _base64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def oauth_checked(res: httpx.Response) -> httpx.Response:
    """A 2xx as it came, or the failure it describes.

    Only a 4xx whose body is a JSON object with a STRING `error` is an OAuth refusal. Every
    5xx, whatever its body says, is the server failing, and is retried wherever the
    operation retries.
    """
    status = res.status_code
    if 200 <= status < 300:
        return res
    body = _decode(res.content)
    if 400 <= status < 500 and isinstance(body, dict) and isinstance(body.get("error"), str):
        description = body.get("error_description")
        raise oauth_error_from(
            body["error"], description if isinstance(description, str) else None, status
        )
    raise error_from_response(status, res.headers, body)


def oauth_body(res: httpx.Response) -> Any:
    """A 2xx OAuth answer's JSON, or None when it does not parse."""
    return _decode(res.content)


class Clock:
    """The device poll's wait and its deadline, replaced together in tests."""

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        # In parts, since `time.sleep` raises past WAIT_CEILING rather than waiting.
        while seconds > 0:
            part = min(seconds, WAIT_CEILING)
            time.sleep(part)
            seconds -= part


class AsyncClock:
    """`Clock`, awaited."""

    def now(self) -> float:
        return time.monotonic()

    async def sleep(self, seconds: float) -> None:
        await asyncio.sleep(seconds)


def malformed(exc: Exception, status: int) -> InternetDataError:
    return InternetDataError("server_error", f"malformed response from the API: {exc}", status)


def unwrap(res: httpx.Response) -> dict[str, Any]:
    """The response body as it came off the wire, or the failure it describes."""
    body = _decode(res.content)
    status = res.status_code
    if not 200 <= status < 300:
        raise error_from_response(status, res.headers, body)
    if not isinstance(body, dict):
        raise InternetDataError("server_error", "the API answered with a non-object body", status)
    return body


def as_error(exc: InternetDataError | httpx.HTTPError) -> InternetDataError:
    """A transport failure, as the one error type this library raises.

    Deliberately narrow: anything else is a bug rather than a failed request, and turning
    it into a `network` error here would hide it behind a retry.
    """
    if isinstance(exc, InternetDataError):
        return exc
    return InternetDataError("network", str(exc) or type(exc).__name__)


def parse_body(res: httpx.Response, parse: Callable[[dict[str, Any]], T]) -> T:
    """A served body through the model layer, with a malformed one reported as the
    server's failure, carrying its status, rather than as a traceback out of a dataclass
    constructor."""
    return parse_entry(unwrap(res), parse, res.status_code)


def parse_entry(body: Any, parse: Callable[[dict[str, Any]], T], status: int) -> T:
    """`parse_body` for a body already decoded: an answer, or one entry of a batch's."""
    if not isinstance(body, dict):
        raise InternetDataError("server_error", "the API answered with a non-object body", status)
    try:
        return parse(body)
    # AttributeError too: metadata's `schema` or `sample` as an array instead of an object
    # escaped 2.7.1 raw, out of `.items()` (measured 2026-10-12).
    except _UNREADABLE as exc:
        raise malformed(exc, status) from exc


def redirect_location(res: httpx.Response) -> str:
    """Where a `302` points, once that is a whole http or https URL, or whatever the API said
    instead. The message never repeats the link, which is signed."""
    location: str | None = res.headers.get("location")
    if res.status_code == 302 and location and _names_a_host(location):
        return location
    unwrap(res)
    raise InternetDataError(
        "server_error", "expected a redirect to object storage", res.status_code
    )


def _names_a_host(link: str) -> bool:
    try:
        parts = urlsplit(link)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


def databases_of(body: dict[str, Any]) -> list[Database]:
    """Exactly the families the server listed for THIS key, in the order it listed them.

    Nothing is added here, and nothing may be: a family built for a single customer is
    absent from this array for every organization that does not license it, so filling a
    gap from any other source would publish the fact that the family exists.

    An object where the list is due is refused rather than read as one with nothing in it:
    `{"databases": {}}` answered an empty catalog (2.9.2, measured 2026-10-25).
    """
    return [to_database(d) for d in _listed(body, "databases")]


def downloads_of(body: dict[str, Any]) -> list[Download]:
    return [to_download(d) for d in _listed(body, "downloads")]


def _listed(body: dict[str, Any], name: str) -> list[Any]:
    value = body[name]
    if not isinstance(value, list):
        raise TypeError(f"{name} is not a list: {value!r}")
    return value


def checksums_of(body: dict[str, Any]) -> dict[str, str]:
    """The digests, unwrapped one level past the envelope, the four the spec requires
    among them as strings.

    The response carries `id` and `format` beside them, so reading a top-level `sha256`
    finds nothing. That exact mistake shipped in another binding's 1.0.x, which is why
    the shared corpus pins the depth.

    `id` and `format` are read too, though nothing returns them: a null or numeric `id`
    came back as a whole answer, and so did `checksums` sent as a list of pairs (2.9.2,
    measured 2026-10-25).
    """
    for member in ("id", "format"):
        if not isinstance(body[member], str):
            raise TypeError(f"the checksum answer's {member} is not a string: {body[member]!r}")
    if not isinstance(body["checksums"], dict):
        raise TypeError(f"checksums is not an object: {body['checksums']!r}")
    digests = dict(body["checksums"])
    for algorithm in ("md5", "sha1", "sha256", "sha512"):
        if not isinstance(digests[algorithm], str):
            raise TypeError(f"the {algorithm} checksum is not a string: {digests[algorithm]!r}")
    return digests


def retry_delay(err: InternetDataError, attempt: int, retries: float) -> float | None:
    """How long to wait before attempt `attempt + 1`, or None when there must not be one.

    A server-supplied `Retry-After` wins over the backoff schedule outright: it is the
    only thing that makes a 429 worth retrying at all, so second-guessing it with a
    shorter wait would just spend the next attempt on the same rejection. One past
    `RETRY_AFTER_CEILING` is waited out on the backoff instead.
    """
    if attempt >= retries or not err.retryable:
        return None
    if err.retry_after_seconds is not None and err.retry_after_seconds <= RETRY_AFTER_CEILING:
        return err.retry_after_seconds
    # The exponent is bounded too: `2.0**1024` is past a float's range.
    return min(_BACKOFF_BASE * (2.0 ** min(attempt, 30)), _BACKOFF_CAP)


# The longest a capped answer is cached, in seconds.
REDUCED_TTL = 60.0
# The shortest TTL a cache is built with (seconds): a millisecond, below which an answer is
# gone before the next lookup can read it.
MIN_CACHE_TTL = 0.001

A = TypeVar("A", Result, AsnResult, DomainResult)


def raise_if_capped(answer: A) -> A:
    """The answer, or `CappedAnswerError` carrying it when its `cap_reached` is true
    (none does today). Raised outside every retry loop, fresh or from the cache, so a hit
    raises again and nothing sends a second request for it."""
    if answer.cap_reached is True:
        raise CappedAnswerError(answer)
    return answer


def own_entries(answers: dict[str, Result | InternetDataError]) -> None:
    """Each batch entry as the caller's own, in place: an answer with its own `raw`, and one
    whose `cap_reached` is true as its `CappedAnswerError`, as a failing address's value is its
    error, so the batch returns."""
    for ip, answer in answers.items():
        if isinstance(answer, Result):
            answer = own_answer(answer)
            answers[ip] = CappedAnswerError(answer) if answer.cap_reached is True else answer


def own_answer(result: Result) -> Result:
    """`result` with a `raw` that no other call holds. The cache, and a request calls share,
    hand one answer to all of them, so a caller editing its `raw` edited theirs."""
    # Walked without recursion: an answer can nest deeper than Python code can follow.
    top: dict[str, Any] = dict(result.raw)
    unread: list[Any] = [top]
    while unread:
        held = unread.pop()
        for key, value in held.items() if isinstance(held, dict) else enumerate(held):
            if isinstance(value, dict | list):
                held[key] = value.copy()
                unread.append(held[key])
    return dataclasses.replace(result, raw=top)


class Cache:
    """A per-client result cache.

    Never global or static: two clients with different keys are on different plans and
    entitled to different fields, so a shared cache would serve one of them the other's
    shape. The lock is not optional, because the sync batch drives lookups from a thread
    pool and `TLRUCache` is not thread-safe.

    A capped answer (none is served today) stays a minute at most rather than the TTL, so
    whatever ends it reaches the caller soon. It is still cached, or a busy process would
    send every repeat of an address to the API, and each hit raises again.

    A size or TTL it could not keep an answer under is a `ValueError` here, where the client
    is built.
    """

    def __init__(
        self, max_size: int, ttl: float, timer: Callable[[], float] = time.monotonic
    ) -> None:
        self._ttl = check_cache_ttl(ttl)
        self._entries: TLRUCache[Key, Result] = TLRUCache(
            maxsize=check_cache_max_size(max_size), ttu=self._expires, timer=timer
        )
        self._lock = threading.Lock()

    def _expires(self, _key: Key, result: Result, now: float) -> float:
        if result.cap_reached is True:
            return now + min(self._ttl, REDUCED_TTL)
        return now + self._ttl

    def get(self, key: Key) -> Result | None:
        with self._lock:
            return self._entries.get(key)

    def put(self, key: Key, result: Result) -> None:
        with self._lock:
            self._entries[key] = result


class Abandoned(Exception):
    """A request's leader stopped before its answer landed; a waiter asks again."""


class Flights:
    """The addresses with a request in flight, so concurrent misses share one. Each is
    keyed with the user agent it is sent with, so only callers asking for the same pair
    share a request.

    A lookup that misses joins the request in flight for its address or leads one; a batch
    joins those and boards the rest before it builds its chunks, so a lookup arriving
    meanwhile awaits the batch. The registry is ours rather than a coalescing cache's
    because a batch has to know which addresses it leads before it sends any. `make` builds
    what a waiter blocks or awaits on: a `concurrent.futures.Future` for the sync client,
    the running loop's future for the async one.
    """

    def __init__(self, make: Callable[[], Any]) -> None:
        self._make = make
        self._lock = threading.Lock()
        self._flights: dict[Key, Any] = {}

    def board(self, keys: list[Key]) -> tuple[dict[Key, Any], dict[Key, Any]]:
        led: dict[Key, Any] = {}
        joined: dict[Key, Any] = {}
        with self._lock:
            for key in keys:
                flight = self._flights.get(key)
                if flight is not None:
                    joined[key] = flight
                    continue
                flight = self._make()
                self._flights[key] = flight
                led[key] = flight
        return led, joined

    def land(self, key: Key, flight: Any, answer: Result | BaseException) -> None:
        """Hands every waiter the answer and takes the address off the board. Cache a
        served answer FIRST: a caller that missed just before it landed finds no flight
        after this, and reads the cache again before it sends."""
        with self._lock:
            if self._flights.get(key) is flight:
                del self._flights[key]
        if flight.done():
            return
        if isinstance(answer, BaseException):
            flight.set_exception(answer)
            # Retrieved here, so an answer nobody joined logs no warning when collected.
            flight.exception()
        else:
            flight.set_result(answer)


def landed_error(err: InternetDataError) -> InternetDataError:
    """One waiter's own copy of a shared failure, so raising it in one thread or task
    never grows the traceback another raises. Built by hand: `copy.copy` calls the
    constructor with `args` alone, which lacks the kind."""
    clone = type(err).__new__(type(err), *err.args)
    clone.__dict__.update(err.__dict__)
    clone.__cause__ = err.__cause__
    return clone


# The generated client bakes the API key into every request it builds. None of the OAuth
# endpoints reads one, and on the token endpoint an `Authorization` header reads as client
# authentication, which these public clients do not have. So it comes off here, in the one
# place every OAuth request is built.
def _oauth_build(
    http: httpx.Client | httpx.AsyncClient,
    method: str,
    path: str,
    form: dict[str, str] | None,
    bound: float | None,
    body: dict[str, Any] | None = None,
) -> httpx.Request:
    req = http.build_request(method, path, data=form, json=body, timeout=httpx.Timeout(bound))
    req.headers.pop("authorization", None)
    return req


# Reads the body on the attempt's own thread, and gives up between chunks once the caller
# has stopped waiting, which closes the connection rather than draining a trickle.
def _read_whole(
    http: httpx.Client, req: httpx.Request, abandoned: threading.Event
) -> httpx.Response:
    res = http.send(req, stream=True)
    try:
        if isinstance(res.stream, httpx.SyncByteStream):
            res.stream = _Abandonable(res.stream, abandoned, req)
        res.read()
    finally:
        res.close()
    return res


class _Abandonable(httpx.SyncByteStream):
    def __init__(
        self, inner: httpx.SyncByteStream, abandoned: threading.Event, req: httpx.Request
    ) -> None:
        self._inner = inner
        self._abandoned = abandoned
        self._req = req

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self._inner:
            if self._abandoned.is_set():
                raise httpx.ReadError("abandoned once its deadline passed", request=self._req)
            yield chunk

    def close(self) -> None:
        self._inner.close()


def _deadline_passed(bound: float) -> InternetDataError:
    return InternetDataError("network", f"the request did not complete within {bound:g} seconds")


def _decode(content: bytes) -> Any:
    try:
        return json.loads(content)
    # JSON nested past Python's recursion limit is as unreadable as JSON cut short.
    except (RecursionError, ValueError):
        return None
