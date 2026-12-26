"""What the API answers, and the one place the wire shape becomes an idiomatic one.

The generated models are a wire contract rather than an API: the spec spells
`license_type` as a nullable enum, which the generator renders as a union of three
identical enum classes, and nobody should have to read that. These are frozen
dataclasses of plain values, built straight from the served JSON, with `raw` kept beside
them so a field this pinned spec predates is still reachable.
"""

from __future__ import annotations

import dataclasses
import datetime
import re
import types
import typing
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal, TypeVar, get_args

from ._generated.models.database_format import DatabaseFormat
from .errors import InternetDataError

__all__ = [
    "DATABASE_FORMATS",
    "LICENSE_TYPES",
    "STANDINGS",
    "AbuseContact",
    "Asn",
    "AsnHostedDomains",
    "AsnPrefix",
    "AsnResult",
    "BitTorrentDetail",
    "BotDetail",
    "CarrierDetail",
    "ClassDetail",
    "CohostedDomains",
    "Company",
    "Database",
    "DatabaseMetadata",
    "DatabaseVersion",
    "DeviceAuthorization",
    "DisposableDetail",
    "DnsAddressRecord",
    "DnsCnameRecord",
    "DnsMxRecord",
    "DnsNsRecord",
    "DnsResolverDetail",
    "DomainBacklinks",
    "DomainCompany",
    "DomainDns",
    "DomainHost",
    "DomainIpRange",
    "DomainIpRanges",
    "DomainIpRangesDomain",
    "DomainRedirects",
    "DomainResult",
    "DomainReverseIp",
    "DomainReverseMx",
    "DomainReverseNs",
    "DomainWeb",
    "DomainWebLinks",
    "Download",
    "Entitlement",
    "EntitlementApikey",
    "EntitlementPlan",
    "EntitlementPlanTier",
    "EntitlementUsage",
    "Flag",
    "Format",
    "HostedDomains",
    "LicenseType",
    "Location",
    "MetadataColumn",
    "OauthMetadata",
    "Outcome",
    "PlaceDetail",
    "ProxyDetail",
    "PubproxyDetail",
    "Result",
    "ReverseAsn",
    "ReverseIp",
    "Rwhois",
    "SatelliteDetail",
    "SmtpDetail",
    "SshDetail",
    "Standing",
    "TokenResponse",
    "UserAgentVerdict",
    "WebDetail",
    "Whois",
]

Format = Literal["csvgz", "mmdb"]
"""The file formats a database version can be built in.

A request names one of these. An answer can carry a format the API added after this
release, which comes back as the string served.

Which of them a given version HAS is `DatabaseVersion.formats`; asking for another is a
`bad_request` rather than a gap, because the `_provider` catalogs are keyed by provider
ID and no MMDB exists for them.
"""

Standing = Literal["licensed", "expired", "unlicensed"]
"""Where your organization stands with one database family. One the API adds after this
release comes back as the string served."""

LicenseType = Literal["evaluation", "standard", "redistribute"]
"""What a license permits you to do with the data. `None` when there is no license. One the
API adds after this release comes back as the string served."""

DATABASE_FORMATS: tuple[Format, ...] = get_args(Format)
"""Every `Format`, at runtime.

A `Literal` is erased to nothing a program can check against, so a format read from a
flag, a form or a config file has these to be tested against before a call.
"""


def wire_format(format: object) -> DatabaseFormat:
    """`format` as a request names it. An answer may carry a format this release was not
    built with, which reads as served, but a request naming one is refused here, before the
    network, as the API would refuse it a round trip later."""
    if not isinstance(format, str) or format not in DATABASE_FORMATS:
        raise ValueError(f"{format!r} is not a valid DatabaseFormat")
    return DatabaseFormat(format)


STANDINGS: tuple[Standing, ...] = get_args(Standing)
"""Every `Standing`, at runtime."""

LICENSE_TYPES: tuple[LicenseType, ...] = get_args(LicenseType)
"""Every `LicenseType`, at runtime. `None`, for no license, is not one of them."""

Outcome = Literal["ok", "unauthorized", "denied", "expired", "unknown", "unavailable"]
"""How one download attempt ended, refusals included. One the API adds after this release
comes back as the string served."""


@dataclass(frozen=True, slots=True)
class DatabaseVersion:
    """One published version of a family.

    Old versions are frozen rather than migrated, so several stay downloadable at once.
    `id` is what `download`, `checksums` and `metadata` take; the family `base` is what a
    license is held against.
    """

    id: str
    version: int
    summary: str
    formats: tuple[Format, ...]
    # The formats an evaluation sample is published in, None when there is none.
    sample_formats: tuple[Format, ...] | None = None


@dataclass(frozen=True, slots=True)
class Database:
    """One database FAMILY, with your organization's license beside it.

    A family your organization has never licensed is still listed, with `standing` set to
    `unlicensed`, so you can see what else exists. One that is `open` is free under
    CC BY-SA 4.0, and every organization holds a `standard` license to it from the start,
    which `standing` and `license_type` report like any other.

    A rolling license carries `renews_at`, when it next renews, and `notice_due_at`, the
    last day notice of non-renewal can be given for the term ending then. Both are None
    when there is no license, when it has no defined term, or when `expires` sets a hard
    stop instead; `notice_due_at` is None too when the agreement records no notice period.
    """

    base: str
    name: str
    summary: str
    standing: Standing
    license_type: LicenseType | None
    starts: datetime.datetime | None
    expires: datetime.datetime | None
    # Keyword-only with a default, so a Database built by hand before 2.2.0 still builds;
    # the parser always sets both.
    renews_at: datetime.datetime | None = field(default=None, kw_only=True)
    notice_due_at: datetime.datetime | None = field(default=None, kw_only=True)
    versions: tuple[DatabaseVersion, ...]
    raw: dict[str, Any] = field(default_factory=dict)
    # Keyword-only with a default, so a Database built by hand before 2.7.0 still builds;
    # the parser always sets it.
    open: bool = field(default=False, kw_only=True)


@dataclass(frozen=True, slots=True)
class MetadataColumn:
    """One column of a published file. `description` is absent on older builds."""

    name: str
    type: str
    description: str | None = None


@dataclass(frozen=True, slots=True)
class DatabaseMetadata:
    """What is inside one database: freshness, row count, columns, samples and sizes.

    Poll this to decide whether today's build is worth fetching. `size` is keyed by
    format and is in bytes, which is what a caller should budget a transfer against
    before starting one.
    """

    id: str
    updated: datetime.date
    entries: int
    schema: dict[str, tuple[MetadataColumn, ...]]
    size: dict[str, int]
    update_freq: str | None = None
    sample: dict[str, tuple[dict[str, Any], ...]] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)
    # Bytes per format and row count of the evaluation sample, where one is published.
    sample_size: dict[str, int] | None = None
    sample_entries: int | None = None


@dataclass(frozen=True, slots=True)
class Download:
    """One download ATTEMPT by your organization, refusals included.

    `bytes` is the object size when the link was minted rather than bytes delivered: the
    transfer is a presigned redirect straight to object storage, so the API never
    observes how much of it was taken.
    """

    dataset_id: str
    format: str
    outcome: Outcome
    created: datetime.datetime
    bytes: int | None = None
    http_status: int | None = None
    apikey_id: str | None = None
    client_ip: str | None = None
    user_agent: str | None = None
    # Whether this was the evaluation sample rather than the database itself. Keyword-only
    # with a default, so a Download built by hand before 2.5.0 still builds; the parser
    # always sets it.
    sample: bool = field(default=False, kw_only=True)
    # A download of an Open database. Keyword-only with a default, so a Download built
    # by hand before 2.7.0 still builds.
    open: bool = field(default=False, kw_only=True)


def to_database(body: dict[str, Any]) -> Database:
    return Database(
        base=_present(body, "base", str),
        name=_present(body, "name", str),
        summary=_present(body, "summary", str),
        standing=_present(body, "standing", str),
        license_type=_nullable(body, "license_type", str),
        starts=_datetime(body["starts"], "starts"),
        expires=_datetime(body["expires"], "expires"),
        renews_at=_datetime(body["renews_at"], "renews_at"),
        notice_due_at=_datetime(body["notice_due_at"], "notice_due_at"),
        versions=tuple(to_version(v) for v in _present(body, "versions", list)),
        raw=body,
        open=_present(body, "open", bool),
    )


def to_version(body: dict[str, Any]) -> DatabaseVersion:
    sample_formats = _nullable(body, "sample_formats", list, absent=True)
    return DatabaseVersion(
        id=_present(body, "id", str),
        version=_present(body, "version", int),
        summary=_present(body, "summary", str),
        formats=_strings(_present(body, "formats", list), "formats"),
        sample_formats=None
        if sample_formats is None
        else _strings(sample_formats, "sample_formats"),
    )


def to_metadata(body: dict[str, Any]) -> DatabaseMetadata:
    schema = _present(body, "schema", dict)
    sample = _of_type(body.get("sample", {}), "sample", dict)
    return DatabaseMetadata(
        id=_present(body, "id", str),
        updated=_date(_present(body, "updated", str), "updated"),
        entries=_present(body, "entries", int),
        schema={
            fmt: tuple(
                to_column(_of_type(c, "schema", dict)) for c in _of_type(cols, "schema", list)
            )
            for fmt, cols in schema.items()
        },
        size=_sizes(_present(body, "size", dict), "size"),
        update_freq=_nullable(body, "update_freq", str, absent=True),
        sample={
            fmt: tuple(_of_type(row, "sample", dict) for row in _of_type(rows, "sample", list))
            for fmt, rows in sample.items()
        },
        raw=body,
        sample_size=_sizes(body["sample_size"], "sample_size")
        if body.get("sample_size") is not None
        else None,
        sample_entries=_nullable(body, "sample_entries", int, absent=True),
    )


def to_column(body: dict[str, Any]) -> MetadataColumn:
    return MetadataColumn(
        name=_present(body, "name", str),
        type=_present(body, "type", str),
        description=_nullable(body, "description", str, absent=True),
    )


def to_download(body: dict[str, Any]) -> Download:
    return Download(
        dataset_id=_present(body, "dataset_id", str),
        format=_present(body, "format", str),
        outcome=_present(body, "outcome", str),
        created=_date_time(_present(body, "created", str), "created"),
        bytes=_nullable(body, "bytes", int),
        http_status=_nullable(body, "http_status", int),
        apikey_id=_nullable(body, "apikey_id", str),
        client_ip=_nullable(body, "client_ip", str),
        user_agent=_nullable(body, "user_agent", str),
        sample=_present(body, "sample", bool),
        open=_present(body, "open", bool),
    )


def _present(body: dict[str, Any], name: str, kind: type) -> Any:
    """A member the spec requires and never sends as null, of the type it gives.

    A null one is the server's failure, raised for the caller to report as one, rather
    than handed back in the answer: 2.7.1 listed a family whose `base` was null as a
    family with no base (measured 2026-10-12). So is one of another type: 2.7.4 handed
    back a version served as `"3"` as that string (measured 2026-10-16).
    """
    value = body[name]
    if value is None:
        raise ValueError(f"{name} is null")
    return _of_type(value, name, kind)


def _nullable(body: dict[str, Any], name: str, kind: type, absent: bool = False) -> Any:
    """A member that may be null, or with `absent` left out, and is otherwise of `kind`."""
    value = body.get(name) if absent else body[name]
    return None if value is None else _of_type(value, name, kind)


def _of_type(value: Any, name: str, kind: type) -> Any:
    # A bool is an int to isinstance, and neither may stand for the other.
    if isinstance(value, bool) != (kind is bool) or not isinstance(value, kind):
        raise ValueError(f"{name} is not a {kind.__name__}: {value!r}")
    return value


def _strings(values: list[Any], name: str) -> tuple[Any, ...]:
    return tuple(_of_type(v, name, str) for v in values)


def _sizes(sizes: Any, name: str) -> dict[str, int]:
    return {fmt: _of_type(n, name, int) for fmt, n in _of_type(sizes, name, dict).items()}


def _datetime(value: Any, name: str) -> datetime.datetime | None:
    """A NULLABLE wire timestamp. A license with no end date carries `expires: null`.

    A value that is neither null nor readable raises, and the caller reports it as the
    server's failure rather than as None, which would quietly read as "no end date".
    """
    return None if value is None else _date_time(value, name)


# The spec's `date-time` and `date` are RFC 3339's, and only those are read: `fromisoformat`
# took a date-time with no offset as a naive datetime, which no aware one can be compared
# with, a date alone as midnight, `+0500`, `+05`, `+05:00:30`, `+05:60` as an hour more,
# a space for the `T`, no seconds, a comma for the point, week dates and `20261005`
# (2.9.2, measured 2026-10-25). RFC 3339 allows a lowercase `t` and `z`, which it refused.
_DIGITS2 = "([0-9]{2})"
_FULL_DATE = re.compile(rf"([0-9]{{4}})-{_DIGITS2}-{_DIGITS2}")
_DATE_TIME = re.compile(
    rf"([0-9]{{4}})-{_DIGITS2}-{_DIGITS2}[Tt]{_DIGITS2}:{_DIGITS2}:{_DIGITS2}(?:\.([0-9]+))?"
    rf"(?:[Zz]|([+-]){_DIGITS2}:{_DIGITS2})"
)


def _date(value: str, name: str) -> datetime.date:
    match = _FULL_DATE.fullmatch(value)
    if match is None:
        raise ValueError(f"{name} is not an RFC 3339 date: {value!r}")
    # A day its month lacks, 30 February, raises here.
    return datetime.date(*(int(part) for part in match.groups()))


def _date_time(value: Any, name: str) -> datetime.datetime:
    match = _DATE_TIME.fullmatch(_of_type(value, name, str))
    if match is None:
        raise ValueError(f"{name} is not an RFC 3339 date-time: {value!r}")
    year, month, day, hour, minute, second, fraction, sign, offset_hour, offset_minute = (
        match.groups()
    )
    zone = datetime.UTC
    if sign is not None:
        if int(offset_hour) > 23 or int(offset_minute) > 59:
            raise ValueError(f"{name} has no such offset: {value!r}")
        offset = datetime.timedelta(hours=int(offset_hour), minutes=int(offset_minute))
        zone = datetime.timezone(-offset if sign == "-" else offset)
    # A day its month lacks, an hour of 24 and a leap second's 60 raise here; past six
    # digits a fraction is cut, as `fromisoformat` cuts it.
    return datetime.datetime(
        int(year),
        int(month),
        int(day),
        int(hour),
        int(minute),
        int(second),
        int((fraction or "")[:6].ljust(6, "0")),
        tzinfo=zone,
    )


# The lookups. A member the spec does not require is one your plan does not include, and
# reads as None, never False, 0 or "": `None` is "not in your plan", `False` is "checked,
# and no". Each type is frozen, because a cached answer is handed to every later caller of
# the same address. Read by `_record`, member by member, from the type each field names.

#: Marks a member the spec requires that still has a default, so building the type by hand
#: without it keeps working: `_record` refuses an answer where it is absent or null.
_REQUIRED: dict[str, bool] = {"required": True}

#: Marks a member an answer may leave out and the spec never lets be null: absent reads None
#: as any optional member does, and `_record` still refuses a null, a value of another type
#: and a present object's own missing member.
_NEVER_NULL: dict[str, bool] = {"never_null": True}

#: Marks a day the spec gives `format: date` that the type hands back as the served string:
#: `_record` refuses one that is no RFC 3339 full-date on a day its month has, as it refuses
#: a member of the wrong type, so a malformed day is the server's failure, never an answer.
_DAY: dict[str, bool] = {"day": True}


def _wire_required(member: dataclasses.Field[Any]) -> bool:
    """Whether an answer must carry `member`: it has no default, or it is marked `_REQUIRED`."""
    return member.default is dataclasses.MISSING or bool(member.metadata.get("required"))


Flag = Literal[
    "is_vpn",
    "is_tor",
    "is_relay",
    "is_resproxy",
    "is_dcproxy",
    "is_mobproxy",
    "is_pubproxy",
    "is_hosting",
    "is_cdn",
    "is_anycast",
    "is_carrier",
    "is_satellite",
    "is_ssh",
    "is_smtp",
    "is_web",
    "is_dns_resolver",
    "is_bittorrent",
    "is_bot",
    "is_ispproxy",
    "is_place",
]

EntitlementPlanTier = Literal["free", "starter", "scale", "max"]
"""The pricing tier a plan grants. One the API adds after this release comes back as the
string served."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassDetail:
    """A row of VPN IP, Tor IP, Relay IP, Hosting IP or CDN IP. Present and empty (every
    field None) when the flag above it is false. `provider` is empty for an unattributed
    range, and on Tor."""

    provider: str | None = None
    provider_name: str | None = None
    confidence: str | None = None
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class ProxyDetail:
    """A row of Residential, Datacenter or Mobile Proxy IP, over a rolling 90-day window.
    Empty when the flag above it is false."""

    provider: str | None = None
    provider_name: str | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)
    hits: int | None = None
    hits_days_pct: int | None = None
    providers_num: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class IspproxyDetail:
    """A row of ISP Proxy IP: a proxy server in a datacenter, on address space an internet
    service provider registers or announces, listed in the last 90 days. Empty (every field
    `None`) when `is_ispproxy` is false.

    `provider` is empty where the address is unattributed, and the likely one below `high`
    confidence. `confidence` is how sure we are that the address is an ISP proxy: `high`
    where we're sure, `medium` where it likely is, and `low` where it may be, on evidence too
    weak to block it on alone; one the API adds after this release comes back as the string
    served. Unlike `ProxyDetail` there are no hit counts.
    """

    provider: str | None = None
    provider_name: str | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)
    confidence: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class PubproxyDetail:
    """A row of Public Proxy IP: a public proxy listens here (`entry`), or its traffic
    leaves from here (`exit`). Empty when `is_pubproxy` is false."""

    entry: bool | None = None
    exit: bool | None = None
    protocols: tuple[str, ...] | None = None
    num_ports: int | None = None
    num_proxies: int | None = None
    last_seen: str | None = field(default=None, metadata=_DAY)
    last_usable: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class CarrierDetail:
    """The mobile carrier, from Carrier IP. Empty when `is_carrier` is false."""

    name: str | None = None
    mcc: str | None = None
    mnc: str | None = None
    country: str | None = None
    confidence: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class SatelliteDetail:
    """The satellite operator, from Satellite IP. Empty when `is_satellite` is false."""

    provider: str | None = None
    provider_name: str | None = None
    orbit: str | None = None
    segment: str | None = None
    country: str | None = None
    asn: int | None = None
    confidence: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class SshDetail:
    """The SSH server answering here. Empty when `is_ssh` is false."""

    port: int | None = None
    banner: str | None = None
    host_key_fp: str | None = None
    session_ok: bool | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class SmtpDetail:
    """The SMTP server answering here. Empty when `is_smtp` is false."""

    port: int | None = None
    banner: str | None = None
    session_ok: bool | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class WebDetail:
    """One port of Web IP that answered."""

    port: int
    tls_ok: bool
    session_ok: bool
    status_code: int
    server: str
    location: str
    title: str
    cert_subject_cn: str
    cert_subject_o: str
    cert_issuer_dn: str
    cert_browser_trusted: bool
    tls_version: str
    first_seen: str = field(metadata=_DAY)
    last_seen: str = field(metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DnsResolverDetail:
    """The open DNS resolver answering here. Empty when `is_dns_resolver` is false."""

    port: int | None = None
    recursion_available: bool | None = None
    rcode: int | None = None
    answer_correct: bool | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class BitTorrentDetail:
    """BitTorrent clients seen here. Empty when `is_bittorrent` is false."""

    verified: bool | None = None
    id_matches_ip: bool | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)
    last_reachable: str | None = None
    days_seen: int | None = None
    num_ports: int | None = None
    peak_num_ports: int | None = None
    indexer: bool | None = None
    clients: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class PlaceDetail:
    """The place an address's range serves, from IP Place, on the answers of a paid plan that
    includes it: an airport, a hotel, a campus and the like. Empty (every field `None`) when
    `is_place` is false.

    `category` is one of IP Place's, a list that grows, and `iata` an airport's three-letter
    code, empty for any other place. `name` and `brand` are empty where not known, `name` also
    for a place that moves. `city` and `country` are the place's, or the range's where the
    place's are not known, and `region` is the state or province that city is in. `confidence`
    is `high` or `medium`: how sure we are that the range serves the place, `medium` less sure
    than `high`. `latitude` and `longitude`, on a plan that includes them, are as exact as
    `coord_precision` says: `place`, `address`, `postal_code` or `city`, and empty for a place
    that moves. They are None where the answer leaves them out and where the API serves `null`,
    for a place that moves, never 0.
    """

    category: str | None = None
    name: str | None = None
    brand: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    city: str | None = None
    country: str | None = None
    iata: str | None = None
    confidence: str | None = None
    coord_precision: str | None = None
    region: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class BotDetail:
    """Whose bot uses the address, from Bot IP, on the answers of a paid plan that includes it.
    Empty (every field `None`) when `is_bot` is false.

    `provider` (its ID in Bot Provider) and `provider_name` name the bot's operator, or, for
    an address that is not verified, the operator its claim named: empty where none is known.
    `agents` names the bots the address serves as their user agents name them, or, for an
    address that is not verified, the bots it claimed to be, and `categories` what they do:
    both in the order served, empty where none is known. `verified` is whether the operator
    vouches for the address, and `verified_by` how, the empty string when it does not.
    """

    provider: str | None = None
    provider_name: str | None = None
    agents: tuple[str, ...] | None = None
    categories: tuple[str, ...] | None = None
    verified: bool | None = None
    identity: str | None = None
    verified_by: str | None = None
    confidence: str | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class UserAgentVerdict:
    """The agent a request's user agent names, and whether the address bears it out. Only on
    the answer of a paid plan that includes it, to a lookup that sent a user agent; a bogon,
    answered locally, carries none."""

    #: The agent it names, such as `Googlebot` or `Chrome`; `Unknown` where it names none.
    agent: str
    #: `browser`, `inapp`, `automation`, `bot`, `ai-bot`, `http-client` or `unknown`.
    kind: str
    #: `verified`, `spoofed`, `unverifiable` or `not_bot`. One the API adds after this
    #: release comes back as the string served.
    verdict: Literal["verified", "spoofed", "unverifiable", "not_bot"]


@dataclass(frozen=True, slots=True, kw_only=True)
class Location:
    """Where the address is, on every answer. A field is the empty string where it is not
    known, and None where your plan does not include it."""

    continent: str
    continent_name: str
    country: str
    country_name: str
    timezone: str
    currency_code: str
    currency_name: str
    currency_symbol: str
    flag_emoji: str
    flag_unicode: str
    region: str | None = None
    region_code: str | None = None
    city: str | None = None
    postal_code: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    accuracy_radius: int | None = None
    geoname_id: str | None = None
    dma_code: str | None = None
    last_changed: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Asn:
    """The network announcing the address, from IP ASN, on every answer: `asn` is 0 where
    none does. `type` is on a paid plan that includes it: an answer without it, as a free key's
    is, reads None."""

    asn: int
    name: str
    domain: str
    type: str | None = field(default=None, metadata=_NEVER_NULL)
    prefix: str
    #: On every answer. Typed optional so an `Asn` built by hand without it still builds;
    #: an answer without it is refused, as the spec requires it.
    country: str | None = field(default=None, metadata=_REQUIRED)
    #: As `country`.
    rpki_status: str | None = field(default=None, metadata=_REQUIRED)


@dataclass(frozen=True, slots=True, kw_only=True)
class Company:
    """Who uses the address, from IP Company, on the answer of a paid plan that includes it. An
    answer without it reads None on `Result.company`."""

    name: str
    domain: str
    type: str | None = None
    country: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class AbuseContact:
    """Where to report abuse from the address, from IP Abuse Contact, on the answer of a paid plan
    that includes it. An answer without it reads None on `Result.abuse`."""

    email: str
    name: str | None = None
    phone: str | None = None
    address: str | None = None
    country: str | None = None
    network: str | None = None
    validated: bool | None = None
    unvalidated_since: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Whois:
    """IP Whois's most specific record covering the address."""

    id: str
    name: str
    org: str
    country: str
    status: str
    source: str
    domain: str
    abuse_email: str
    asn: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Rwhois:
    """IP RWHOIS's most specific network covering the address."""

    id: str
    name: str
    country: str
    source: str
    domain: str
    abuse_email: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ReverseIp:
    """From Reverse IP: how many registered domains resolve to the address, and the 10 most
    popular."""

    total: int
    #: Up to 10 of them, the most popular first; empty when none does.
    domains: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class HostedDomains:
    """Deprecated: `Result.hosted_domains` is served beside `Result.reverse_ip`, the same
    answer, and goes in a later major. Use `ReverseIp`, which this type matches.

    How many registered domains resolve to the address, and the 10 most popular."""

    total: int
    #: Up to 10 of them, the most popular first; empty when none does.
    domains: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Result:
    """What a lookup answers.

    An **optional** member is one your plan does not include. It never means "we could
    not check", so `None` and `False` are genuinely different answers: `None` is "not in
    your plan", `False` is "checked, and no". Use `flagged()` when you only care whether
    the address is flagged. That holds inside a shared object too: `location.city` is
    None on a plan without it.

    `is_bot`, `is_carrier`, `is_satellite`, `is_ssh`, `is_smtp`, `is_web`, `is_dns_resolver`,
    `is_bittorrent`, `is_ispproxy`, `ispproxy`, `is_place`, `place`, `asn.type`, `company` and
    `abuse` read None on an answer that leaves them out, as the basics do, never False, "" or an
    empty object. `raw` holds the members the answer carried.

    An answer with `cap_reached` true (none is served today: a key past its organization's
    quota is refused with a `429`, raised as `quota_exceeded`) raises `CappedAnswerError`
    instead, carrying this type as its `result`.

    A detail object that is present but empty (every field `None`, Web IP's an empty
    tuple) means the flag above it is false.

    Frozen, because a cached answer is handed to every later caller of the same address.
    """

    ip: str
    is_bogon: bool
    is_vpn: bool | None = None
    is_tor: bool
    is_relay: bool
    is_resproxy: bool | None = None
    is_dcproxy: bool | None = None
    is_mobproxy: bool | None = None
    is_pubproxy: bool | None = None
    is_hosting: bool | None = None
    is_cdn: bool | None = None
    is_anycast: bool
    #: `is_carrier` to `is_bittorrent`, and `is_bot` below, are on a paid plan that includes
    #: them. An answer without one, as a free key's is, reads None here.
    is_carrier: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_satellite: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_ssh: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_smtp: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_web: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_dns_resolver: bool | None = field(default=None, metadata=_NEVER_NULL)
    is_bittorrent: bool | None = field(default=None, metadata=_NEVER_NULL)

    vpn: ClassDetail | None = None
    tor: ClassDetail
    relay: ClassDetail
    resproxy: ProxyDetail | None = None
    dcproxy: ProxyDetail | None = None
    mobproxy: ProxyDetail | None = None
    pubproxy: PubproxyDetail | None = None
    hosting: ClassDetail | None = None
    cdn: ClassDetail | None = None
    carrier: CarrierDetail | None = None
    satellite: SatelliteDetail | None = None
    ssh: SshDetail | None = None
    smtp: SmtpDetail | None = None
    web: tuple[WebDetail, ...] | None = None
    dns_resolver: DnsResolverDetail | None = None
    bittorrent: BitTorrentDetail | None = None

    location: Location
    asn: Asn
    #: `company` and `abuse` are on a paid plan that includes them. An answer without one reads
    #: None here.
    company: Company | None = field(default=None, metadata=_NEVER_NULL)
    hostname: str
    abuse: AbuseContact | None = field(default=None, metadata=_NEVER_NULL)
    whois: Whois | None = None
    rwhois: Rwhois | None = None
    reverse_ip: ReverseIp | None = None
    #: Deprecated: the same answer as `reverse_ip`, which replaces it; removed in a later major.
    hosted_domains: HostedDomains | None = None

    #: On every answer, false: a key past its organization's quota, or a paid key's overage
    #: cap, is refused with a `429` rather than answered, and the member stays for the clients
    #: that read it. True would raise `CappedAnswerError` from the call, with this answer as
    #: its `result`. None where the answer lacks it.
    cap_reached: bool | None = None

    #: Whether an automated client, a crawler, a monitor, a scanner or a webhook sender, uses
    #: the address. On a paid plan that includes it.
    is_bot: bool | None = field(default=None, metadata=_NEVER_NULL)
    #: Whose bot it is, on the answers of a paid plan that includes it: empty when `is_bot` is
    #: false, None where your plan does not include it.
    bot: BotDetail | None = None
    #: On the answer of a paid plan that includes it, to a lookup that sent a user agent:
    #: whose bot it names, and whether this address is it. None when no agent was sent or the
    #: plan lacks it.
    user_agent: UserAgentVerdict | None = None

    #: Whether the address is an ISP proxy: a proxy server in a datacenter, on address space an
    #: internet service provider registers or announces. On a paid plan that includes it; None
    #: on an answer without it, as a free key's is.
    is_ispproxy: bool | None = field(default=None, metadata=_NEVER_NULL)
    #: The ISP proxy's row, on the answers of a paid plan that includes it: empty when
    #: `is_ispproxy` is false, None where your plan does not include it.
    ispproxy: IspproxyDetail | None = field(default=None, metadata=_NEVER_NULL)

    #: Whether the address's range serves a place, such as an airport, a hotel or a campus. On a
    #: paid plan that includes it; None on an answer without it, as a free key's is.
    is_place: bool | None = field(default=None, metadata=_NEVER_NULL)
    #: The place, on the answers of a paid plan that includes it: empty when `is_place` is false,
    #: None where your plan does not include it.
    place: PlaceDetail | None = field(default=None, metadata=_NEVER_NULL)

    raw: dict[str, Any] = field(default_factory=dict)

    def flagged(self, flag: Flag) -> bool:
        """Whether a flag is present AND true, with anything your plan does not include
        reading as false.

        Python has no `??`, and `result.is_hosting` is three-valued, so every caller who
        only wants a yes-or-no would otherwise write the same coalesce by hand.
        """
        return getattr(self, flag) is True


@dataclass(frozen=True, slots=True, kw_only=True)
class AsnPrefix:
    """One prefix an AS announces, from BGP Route."""

    prefix: str
    peer_count: int
    rpki_status: str
    first_seen: str = field(metadata=_DAY)
    country: str
    size: int
    other_origins: tuple[int, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class ReverseAsn:
    """From Reverse ASN: how many registered domains the AS hosts, and the 10 most popular."""

    total: int
    #: Up to 10 of them, the most popular first; empty when none does.
    domains: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class AsnHostedDomains:
    """Deprecated: `AsnResult.hosted_domains` is served beside `AsnResult.reverse_asn`, the
    same answer, and goes in a later major. Use `ReverseAsn`, which this type matches.

    How many registered domains the AS hosts, and the 10 most popular."""

    total: int
    #: Up to 10 of them, the most popular first; empty when none does.
    domains: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class AsnResult:
    """What an AS lookup answers: its registration on every plan, and on a paid plan more, by
    what the plan includes: its ASN Whois record, its counts and every prefix it announces,
    then its rank, Tier 1 flag, upstreams, peers and downstreams, and the domains it hosts.
    None is "not in your plan", as on `Result`. An AS no database knows answers its number
    with empty values."""

    asn: int
    name: str
    country: str
    registry: str
    allocated: str
    domain: str
    type: str | None = None
    num_ips: int | None = None
    num_prefixes4: int | None = None
    num_prefixes6: int | None = None
    rpki_valid: int | None = None
    rpki_invalid: int | None = None
    rpki_not_found: int | None = None
    whois: dict[str, str] | None = None
    prefixes: tuple[AsnPrefix, ...] | None = None
    #: Its rank in ASN Extended by customer cone, 1 the largest; 0 for an AS seen in no AS path.
    rank: int | None = None
    #: Whether it is one of the transit-free networks at the top of the hierarchy.
    tier1: bool | None = None
    num_upstreams: int | None = None
    #: The AS numbers it gets transit from, ascending, up to 20000.
    upstreams: tuple[int, ...] | None = None
    num_peers: int | None = None
    #: The AS numbers it exchanges its own and its customers' routes with, up to 20000.
    peers: tuple[int, ...] | None = None
    num_downstreams: int | None = None
    #: The AS numbers it provides transit to, ascending, up to 20000.
    downstreams: tuple[int, ...] | None = None
    reverse_asn: ReverseAsn | None = None
    #: Deprecated: the same answer as `reverse_asn`, which replaces it; removed in a later major.
    hosted_domains: AsnHostedDomains | None = None
    #: As `Result.cap_reached`.
    cap_reached: bool | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class DnsAddressRecord:
    """An A or AAAA record."""

    ip: str
    last_seen: str = field(metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DnsMxRecord:
    """An MX record."""

    priority: int
    host: str
    last_seen: str = field(metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DnsNsRecord:
    """An NS record."""

    host: str
    last_seen: str = field(metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DnsCnameRecord:
    """A CNAME record."""

    target: str
    last_seen: str = field(metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainDns:
    """A domain's records in Domain DNS, up to 100 a type."""

    a: tuple[DnsAddressRecord, ...]
    aaaa: tuple[DnsAddressRecord, ...]
    mx: tuple[DnsMxRecord, ...]
    ns: tuple[DnsNsRecord, ...]
    cname: tuple[DnsCnameRecord, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainIpRange:
    """One range an organization holds."""

    range: str
    name: str
    country: str
    #: The organization's domain the range is listed under; None when the answer leaves it out.
    domain: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainIpRangesDomain:
    """One of the organization's domains, with the ranges listed under it."""

    domain: str
    #: How many ranges are listed under it.
    total: int
    #: IPv4 addresses across them.
    ipv4: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainIpRanges:
    """The organization's IP ranges, from Domain IP Ranges. `domain` is its main domain where
    it has several, and `total` counts the ranges across every domain in `domains`."""

    domain: str
    redirects_to: str
    total: int
    ipv4: int
    ranges: tuple[DomainIpRange, ...]
    #: Each of the organization's domains its ranges are listed under, with its own counts;
    #: None when the answer leaves it out.
    domains: tuple[DomainIpRangesDomain, ...] | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class DisposableDetail:
    """A row of Disposable Domain. Empty when `is_disposable` is false."""

    confidence: str | None = None
    providers: tuple[str, ...] | None = None
    first_seen: str | None = field(default=None, metadata=_DAY)
    last_seen: str | None = field(default=None, metadata=_DAY)


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainHost:
    """An address the domain resolves to, and the network announcing it."""

    ip: str
    #: As an address lookup's `asn`; every member empty where IP ASN holds none.
    asn: Asn


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainReverseIp:
    """From Reverse IP: the other registered domains on the domain's first IPv4 address,
    how many and the 10 most popular."""

    #: The domain's first IPv4 address, empty where it has none.
    ip: str
    total: int
    #: Up to 10 of them, the most popular first, the domain itself left out.
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class CohostedDomains:
    """Deprecated: `DomainResult.cohosted_domains` is served beside `DomainResult.reverse_ip`,
    the same answer, and goes in a later major. Use `DomainReverseIp`, which this type matches.

    The other registered domains on the domain's first IPv4 address, how many and the 10
    most popular."""

    #: The domain's first IPv4 address, empty where it has none.
    ip: str
    total: int
    #: Up to 10 of them, the most popular first, the domain itself left out.
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainReverseNs:
    """From Reverse NS: the registered domains using the domain as their nameserver, how many
    and the 10 most popular."""

    total: int
    #: Up to 10 of them, the most popular first, the domain itself left out.
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainReverseMx:
    """From Reverse MX: the registered domains using the domain as their mail server, how
    many and the 10 most popular."""

    total: int
    #: Up to 10 of them, the most popular first, the domain itself left out.
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainCompany:
    """The company IP Company names by the domain, else by its registrable domain: the same
    company an address lookup shows for its addresses. Every member is `''` when none."""

    #: The company, by the name most of its addresses carry; `''` when none.
    name: str
    #: Its domain, the registrable one when the domain looked up is a subdomain of it.
    domain: str
    #: What kind of organization: hosting, isp, business, education, government.
    type: str
    #: ISO 3166 country code, the one most of its addresses carry.
    country: str


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainWebLinks:
    """The external hosts the home page links to."""

    total: int
    #: Up to 10 of them.
    hosts: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainWeb:
    """What our crawl last read of the domain's own home page, every member empty where it
    holds none."""

    url: str
    title: str
    description: str
    #: The day it was last read, empty when the crawl holds no page.
    last_seen: str
    links: DomainWebLinks


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainRedirects:
    """The registered domains whose home page redirects to this one, how many and the 10
    most popular."""

    total: int
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainBacklinks:
    """The registered domains whose home page links to this one, how many and the 10 most
    popular."""

    total: int
    domains: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class DomainResult:
    """What a domain lookup answers: on every plan whether it is registered and which DNS
    record types it has; on a paid plan more, by what the plan includes: the records, the
    organization's IP ranges and whether it is a disposable email domain, then the network
    announcing each address, the other domains on its first IPv4 address, the domains naming
    it their nameserver (`reverse_ns`) or mail server (`reverse_mx`), its home page, and the
    domains whose home page redirects or links to it, then the company IP Company names by
    it (`company`). None is "not in your plan", as on `Result`."""

    domain: str
    is_registered: bool
    is_disposable: bool | None = None
    has_a: bool
    has_aaaa: bool
    has_mx: bool
    has_ns: bool
    has_cname: bool
    dns: DomainDns | None = None
    hosting: tuple[DomainHost, ...] | None = None
    reverse_ip: DomainReverseIp | None = None
    #: Deprecated: the same answer as `reverse_ip`, which replaces it; removed in a later major.
    cohosted_domains: CohostedDomains | None = None
    ip_ranges: DomainIpRanges | None = None
    disposable: DisposableDetail | None = None
    web: DomainWeb | None = None
    redirects: DomainRedirects | None = None
    backlinks: DomainBacklinks | None = None
    reverse_ns: DomainReverseNs | None = None
    reverse_mx: DomainReverseMx | None = None
    company: DomainCompany | None = None
    #: As `Result.cap_reached`.
    cap_reached: bool | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class EntitlementApikey:
    """The key the call was made with: `expires` is None for a key that does not expire,
    and `allowed_cidrs` empty for one usable from anywhere."""

    id: uuid.UUID
    expires: datetime.datetime | None
    allowed_cidrs: tuple[str, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class EntitlementPlan:
    """The plan the key's organization is on."""

    key: str
    #: The plan's name as the site and console show it, `Free` for `free`. Show this,
    #: and compare against `key`, which is never renamed.
    name: str
    tier: EntitlementPlanTier


@dataclass(frozen=True, slots=True, kw_only=True)
class EntitlementUsage:
    """What the organization's quota has spent, from `window_start` to `window_end`:
    `hard_limit` is where answers stop (on the free plan, the quota), None where no overage
    cap stops them past `quota`, which is not the same as zero."""

    requests: int
    quota: int
    hard_limit: int | None
    window_start: datetime.datetime
    window_end: datetime.datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class Entitlement:
    """What a key may spend, and what it has."""

    org_id: uuid.UUID
    apikey: EntitlementApikey
    plan: EntitlementPlan
    usage: EntitlementUsage


def to_result(body: dict[str, Any]) -> Result:
    """One served answer as a `Result`, every member read on PRESENCE rather than
    truthiness, or a plan that includes a field and answers `false` would lose it.

    A member of another type than the spec gives it, or a required one absent or null, is
    the server's failure, raised for the caller to report as one, from a lookup and a batch
    entry alike.
    """
    result = _record(Result, body, "answer")
    if result.ip == "":
        raise ValueError("the answer's ip is not an address: ''")
    return result


def to_asn_result(body: dict[str, Any]) -> AsnResult:
    return _record(AsnResult, body, "answer")


def to_domain_result(body: dict[str, Any]) -> DomainResult:
    return _record(DomainResult, body, "answer")


def to_entitlement(body: dict[str, Any]) -> Entitlement:
    return _record(Entitlement, body, "answer")


R = TypeVar("R")


def _record(cls: type[R], body: Any, name: str) -> R:
    """`body` as `cls`, each member read by the type its field names: one with no default
    must be present and is null only where that type allows None, and one defaulting to
    None reads as None when absent or null, a `_NEVER_NULL` member as None when absent and
    refused null. `raw` is the body itself."""
    body = _of_type(body, name, dict)
    hints = _hints(cls)
    values: dict[str, Any] = {}
    for member in dataclasses.fields(cls):  # type: ignore[arg-type]
        if member.name == "raw":
            values["raw"] = body
            continue
        wire = f"{name}.{member.name}"
        required = _wire_required(member)
        if member.name not in body:
            if required:
                raise KeyError(wire)
            continue
        value = body[member.name]
        arms = _arms(hints[member.name])
        if value is None:
            if (
                type(None) not in arms
                or member.metadata.get("required")
                or member.metadata.get("never_null")
            ):
                raise ValueError(f"{wire} is null")
            values[member.name] = None
            continue
        (kind,) = (arm for arm in arms if arm is not type(None))
        values[member.name] = _value(value, kind, wire)
        if member.metadata.get("day"):
            _date(values[member.name], wire)
    return cls(**values)


def _value(value: Any, kind: Any, name: str) -> Any:
    origin = typing.get_origin(kind)
    if origin is tuple:
        return tuple(_value(item, get_args(kind)[0], name) for item in _of_type(value, name, list))
    if origin is dict:
        return {
            key: _value(item, get_args(kind)[1], name)
            for key, item in _of_type(value, name, dict).items()
        }
    if origin is Literal:
        # A closed vocabulary in an answer is the API's to extend: a value this release was
        # not built with comes back as the string served, and only a string reads.
        return _of_type(value, name, str)
    if isinstance(kind, type) and dataclasses.is_dataclass(kind):
        return _record(kind, value, name)
    if kind is float:
        # JSON does not tell 48 from 48.0, so an integer stands for a number; a bool never.
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"{name} is not a number: {value!r}")
        return float(value)
    if kind is datetime.datetime:
        return _date_time(value, name)
    if kind is uuid.UUID:
        return uuid.UUID(_of_type(value, name, str))
    return _of_type(value, name, kind)


def _arms(hint: Any) -> tuple[Any, ...]:
    if typing.get_origin(hint) in (typing.Union, types.UnionType):
        return get_args(hint)
    return (hint,)


_HINTS: dict[type, dict[str, Any]] = {}


def _hints(cls: type) -> dict[str, Any]:
    """A dataclass's field types, its string annotations resolved once."""
    hints = _HINTS.get(cls)
    if hints is None:
        hints = _HINTS[cls] = typing.get_type_hints(cls)
    return hints


@dataclass(frozen=True, slots=True)
class OauthMetadata:
    """The authorization server's discovery document (RFC 8414)."""

    issuer: str
    authorization_endpoint: str
    token_endpoint: str
    device_authorization_endpoint: str | None = None
    revocation_endpoint: str | None = None
    scopes_supported: tuple[str, ...] | None = None
    response_types_supported: tuple[str, ...] | None = None
    grant_types_supported: tuple[str, ...] | None = None
    code_challenge_methods_supported: tuple[str, ...] | None = None
    token_endpoint_auth_methods_supported: tuple[str, ...] | None = None
    authorization_response_iss_parameter_supported: bool | None = None
    service_documentation: str | None = None
    client_id_metadata_document_supported: bool | None = None
    registration_endpoint: str | None = None


@dataclass(frozen=True, slots=True)
class DeviceAuthorization:
    """A started device sign-in. Show the person `verification_uri` and `user_code`, then
    pass this to `poll_device_token`. `expires_in` and `interval` are seconds.

    `device_code` is left out of the repr, because it is what redeems the sign-in.
    """

    device_code: str = field(repr=False)
    user_code: str
    verification_uri: str
    expires_in: int
    interval: int
    verification_uri_complete: str | None = None


@dataclass(frozen=True, slots=True)
class Pkce:
    """One sign-in's PKCE pair: `challenge` goes in the authorization URL, `verifier` to the
    code exchange. The verifier is left out of the repr, so logging the pair does not leak it.
    """

    verifier: str = field(repr=False)
    challenge: str
    method: Literal["S256"] = "S256"


@dataclass(frozen=True, slots=True)
class TokenResponse:
    """What a token exchange answers.

    `apikey_id` names the API key the person picked, and `apikey` is its secret. Either can
    be None: no key was picked, or their role no longer reveals keys. `apikey` also stays
    None after a refresh, which never hands a secret over, and for a key created before
    secrets could be revealed. The secrets are left out of the repr, so logging one does
    not leak them.
    """

    access_token: str = field(repr=False)
    token_type: str
    expires_in: int
    refresh_token: str | None = field(default=None, repr=False)
    scope: str | None = None
    apikey_id: str | None = None
    apikey: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ClientRegistration:
    """A registered client, public and with no secret: it proves each sign-in with PKCE.

    `client_id` goes to `authorization_url` and `exchange_authorization_code`.
    `client_id_issued_at` is Unix seconds, and `client_name` the name the person will see,
    a placeholder when none was given or none can be shown. `token_endpoint_auth_method` is
    always `none`, and `scope` the most this client may be granted.
    """

    client_id: str
    client_id_issued_at: int
    client_name: str
    redirect_uris: tuple[str, ...]
    token_endpoint_auth_method: str
    grant_types: tuple[str, ...] | None = None
    response_types: tuple[str, ...] | None = None
    scope: str | None = None


def to_oauth_metadata(body: Any, status: int) -> OauthMetadata:
    return OauthMetadata(**_members(body, _OAUTH_METADATA, status))


def to_device_authorization(body: Any, status: int) -> DeviceAuthorization:
    return DeviceAuthorization(**_members(body, _DEVICE_AUTHORIZATION, status))


def to_token_response(body: Any, status: int) -> TokenResponse:
    return TokenResponse(**_members(body, _TOKEN_RESPONSE, status))


def to_client_registration(body: Any, status: int) -> ClientRegistration:
    return ClientRegistration(**_members(body, _CLIENT_REGISTRATION, status))


# A member's type on the wire, and whether a 2xx without it is malformed.
_Member = tuple[Literal["str", "int", "bool", "strs"], bool]

_OAUTH_METADATA: dict[str, _Member] = {
    "issuer": ("str", True),
    "authorization_endpoint": ("str", True),
    "token_endpoint": ("str", True),
    "device_authorization_endpoint": ("str", False),
    "revocation_endpoint": ("str", False),
    "scopes_supported": ("strs", False),
    "response_types_supported": ("strs", False),
    "grant_types_supported": ("strs", False),
    "code_challenge_methods_supported": ("strs", False),
    "token_endpoint_auth_methods_supported": ("strs", False),
    "authorization_response_iss_parameter_supported": ("bool", False),
    "service_documentation": ("str", False),
    "client_id_metadata_document_supported": ("bool", False),
    "registration_endpoint": ("str", False),
}

_DEVICE_AUTHORIZATION: dict[str, _Member] = {
    "device_code": ("str", True),
    "user_code": ("str", True),
    "verification_uri": ("str", True),
    "verification_uri_complete": ("str", False),
    "expires_in": ("int", True),
    "interval": ("int", True),
}

_TOKEN_RESPONSE: dict[str, _Member] = {
    "access_token": ("str", True),
    "token_type": ("str", True),
    "expires_in": ("int", True),
    "refresh_token": ("str", False),
    "scope": ("str", False),
    "apikey_id": ("str", False),
    "apikey": ("str", False),
}

_CLIENT_REGISTRATION: dict[str, _Member] = {
    "client_id": ("str", True),
    "client_id_issued_at": ("int", True),
    "client_name": ("str", True),
    "redirect_uris": ("strs", True),
    "token_endpoint_auth_method": ("str", True),
    "grant_types": ("strs", False),
    "response_types": ("strs", False),
    "scope": ("str", False),
}

_WIRE_NAMES = {"apikey_id": "mslm:apikey_id", "apikey": "mslm:apikey"}


# Only the declared members are copied, on PRESENCE, so an absent one stays None and an
# empty `scope` stays "". A null reads as absent. Anything undeclared is dropped.
def _members(body: Any, members: dict[str, _Member], status: int) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise InternetDataError("server_error", "the answer was not a JSON object", status)
    out: dict[str, Any] = {}
    for name, (kind, required) in members.items():
        wire = _WIRE_NAMES.get(name, name)
        value = body.get(wire)
        if value is None:
            if required:
                raise InternetDataError("server_error", f"the answer carried no {wire}", status)
            continue
        out[name] = _typed(value, kind, wire, status)
    return out


def _typed(value: Any, kind: str, wire: str, status: int) -> Any:
    if kind == "strs" and isinstance(value, list) and all(isinstance(v, str) for v in value):
        return tuple(value)
    if kind == "str" and isinstance(value, str):
        return value
    if kind == "bool" and isinstance(value, bool):
        return value
    # bool is an int in Python, and never a count of seconds.
    if kind == "int" and isinstance(value, int) and not isinstance(value, bool):
        return value
    if kind == "int" and isinstance(value, float) and value.is_integer():
        return int(value)
    raise InternetDataError("server_error", f"the answer's {wire} is not a {kind}", status)
