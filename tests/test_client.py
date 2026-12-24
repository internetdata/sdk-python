"""The Python-specific API surface, as distinct from the shared conformance corpus."""

from __future__ import annotations

import asyncio
import dataclasses
import datetime
import inspect
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast, get_args

import attrs
import httpx
import pytest
from helpers import (
    API,
    API_KEY,
    CHECKSUM_PATH,
    DOWNLOAD_PATH,
    DOWNLOADS_PATH,
    LIST_PATH,
    LOOKUP_OPERATIONS,
    METADATA_PATH,
    ClientFactory,
    FakeClock,
    LoopBound,
    SlowBody,
    Stub,
    answered_schemas,
    client_operations,
    database,
    pinned_spec,
    settle,
)

from internetdata import (
    AsyncInternetData,
    ClientRegistration,
    Database,
    DatabaseMetadata,
    DatabaseVersion,
    DeviceAuthorization,
    Download,
    InternetData,
    InternetDataError,
    MetadataColumn,
    OauthMetadata,
    Outcome,
    TokenResponse,
    _core,
)
from internetdata._generated.models.client_registration import (
    ClientRegistration as WireClientRegistration,
)
from internetdata._generated.models.database import Database as WireDatabase
from internetdata._generated.models.database_metadata import (
    DatabaseMetadata as WireDatabaseMetadata,
)
from internetdata._generated.models.database_metadata_column import (
    DatabaseMetadataColumn as WireDatabaseMetadataColumn,
)
from internetdata._generated.models.database_version import DatabaseVersion as WireDatabaseVersion
from internetdata._generated.models.device_authorization import (
    DeviceAuthorization as WireDeviceAuthorization,
)
from internetdata._generated.models.download import Download as WireDownload
from internetdata._generated.models.download_outcome import DownloadOutcome as WireDownloadOutcome
from internetdata._generated.models.oauth_metadata import OauthMetadata as WireOauthMetadata
from internetdata._generated.models.token_response import TokenResponse as WireTokenResponse
from internetdata.errors import error_from_response
from internetdata.models import (
    _CLIENT_REGISTRATION,
    _DEVICE_AUTHORIZATION,
    _OAUTH_METADATA,
    _TOKEN_RESPONSE,
    _WIRE_NAMES,
)

METADATA = {
    "id": "bogon_ip_v1",
    "update_freq": "daily",
    "updated": "2026-09-04",
    "entries": 1234,
    "schema": {
        "csvgz": [
            {"name": "first_ip", "type": "string", "description": "First address"},
            {"name": "last_ip", "type": "string"},
        ]
    },
    "sample": {"csvgz": [{"first_ip": "10.0.0.0", "last_ip": "10.255.255.255"}]},
    "size": {"csvgz": 760, "mmdb": 3524},
}

DOWNLOADS = {
    "downloads": [
        {
            "dataset_id": "bogon_ip_v1",
            "format": "csvgz",
            "outcome": "ok",
            "bytes": 760,
            "http_status": 302,
            "apikey_id": "ak_1",
            "client_ip": "203.0.113.4",
            "user_agent": "curl/8.5.0",
            "sample": False,
            "open": True,
            "created": "2026-09-04T10:00:00.000Z",
        },
        {
            "dataset_id": "vpn_ip_v1",
            "format": "mmdb",
            "outcome": "denied",
            "bytes": None,
            "http_status": 403,
            "apikey_id": None,
            "client_ip": None,
            "user_agent": None,
            "sample": True,
            "open": False,
            "created": "2026-09-04T09:00:00.000Z",
        },
    ]
}

# Far under SlowBody's three seconds, so a client that ignores its bound fails on how long
# the call took rather than on the server giving up.
TIMEOUT = 0.3
# A byte every 20 ms, so no single read ever waits long enough for httpx's own bound.
TRICKLE = 0.02
# What starting a thread or an event loop may add to a deadline.
SLACK = 0.25
# The client's bound sits far above the call's, so an override accepted and ignored fails
# on how long the call took rather than passing on the timeout it hit anyway.
CLIENT_TIMEOUT = 0.6
CALL_TIMEOUT = 0.1

# Every call that asks the API a question, called with the keyword arguments given.
JSON_CALLS: dict[str, Callable[..., Any]] = {
    "list": lambda client, **kw: client.database.list(**kw),
    "metadata": lambda client, **kw: client.database.metadata("bogon_ip_v1", **kw),
    "checksums": lambda client, **kw: client.database.checksums("bogon_ip_v1", "csvgz", **kw),
    "downloads": lambda client, **kw: client.database.downloads(**kw),
    "download_url": lambda client, **kw: client.database.download_url("bogon_ip_v1", "csvgz", **kw),
}

DEVICE = DeviceAuthorization(
    device_code="mo_dc_x",
    user_code="BCDF-GHJK",
    verification_uri="https://app.example.test/device",
    expires_in=900,
    interval=5,
)

# Every `oauth` call, called with the keyword arguments given; each takes a per-call timeout.
OAUTH_CALLS: dict[str, Callable[..., Any]] = {
    "oauth.metadata": lambda client, **kw: client.oauth.metadata(**kw),
    "oauth.device_authorization": lambda client, **kw: client.oauth.device_authorization(
        "your-client-id", **kw
    ),
    "oauth.exchange_device_code": lambda client, **kw: client.oauth.exchange_device_code(
        "your-client-id", "mo_dc_x", **kw
    ),
    "oauth.exchange_refresh_token": lambda client, **kw: client.oauth.exchange_refresh_token(
        "your-client-id", "mo_rt_x", **kw
    ),
    "oauth.revoke": lambda client, **kw: client.oauth.revoke("your-client-id", "mo_rt_x", **kw),
    "oauth.poll_device_token": lambda client, **kw: client.oauth.poll_device_token(
        "your-client-id", DEVICE, **kw
    ),
}

# Every lookup, called with the keyword arguments given; each takes `retries` and `timeout`.
# A batch carries an address's failure as its value, so it is raised here, as a lookup's is.
LOOKUP_CALLS: dict[str, Callable[..., Any]] = {
    "lookup": lambda client, **kw: client.lookup("9.9.9.9", **kw),
    "lookup_asn": lambda client, **kw: client.lookup_asn(9009, **kw),
    "lookup_domain": lambda client, **kw: client.lookup_domain("example.com", **kw),
    "my_ip": lambda client, **kw: client.my_ip(**kw),
    "my_entitlement": lambda client, **kw: client.my_entitlement(**kw),
    "lookup_batch": lambda client, **kw: _raised(
        client.lookup_batch(["9.9.9.9", "8.8.8.8"], **kw)["9.9.9.9"]
    ),
}

# Every call that asks the API a question and reads its answer.
ASKING: dict[str, Callable[..., Any]] = {**JSON_CALLS, **LOOKUP_CALLS}

# Every call that takes a per-call timeout.
PER_CALL: dict[str, Callable[..., Any]] = {**JSON_CALLS, **LOOKUP_CALLS, **OAUTH_CALLS}

# The two transfers, which must REFUSE a per-call timeout rather than ignore one.
TRANSFERS: dict[str, Callable[..., Any]] = {
    "download": lambda client, path, **kw: client.database.download(
        "bogon_ip_v1", "csvgz", path, **kw
    ),
    "download_bytes": lambda client, _path, **kw: client.database.download_bytes(
        "bogon_ip_v1", "csvgz", **kw
    ),
}


def test_metadata_is_typed_rather_than_a_bag_of_strings(make_client: ClientFactory) -> None:
    stub = Stub({METADATA_PATH: {"body": METADATA}})
    client = make_client(transport=stub.transport)

    meta = client.database.metadata("bogon_ip_v1")

    assert meta.id == "bogon_ip_v1"
    # A date, not the wire's string: this is the whole reason the model layer exists.
    assert meta.updated == datetime.date(2026, 9, 4)
    assert meta.entries == 1234
    assert meta.update_freq == "daily"
    assert meta.size == {"csvgz": 760, "mmdb": 3524}
    assert [column.name for column in meta.schema["csvgz"]] == ["first_ip", "last_ip"]
    assert meta.schema["csvgz"][0].description == "First address"
    assert meta.schema["csvgz"][1].description is None, "an absent description is not a blank one"
    assert meta.sample["csvgz"][0]["first_ip"] == "10.0.0.0"
    assert meta.raw == METADATA, "raw is the wire object, for anything this spec predates"
    assert stub.requests[0].url.params["id"] == "bogon_ip_v1"


def test_a_refusal_is_listed_beside_a_success(make_client: ClientFactory) -> None:
    """A denial is what answers "it stopped working", so it has to survive the mapping
    with its nulls intact rather than being dropped or defaulted."""
    stub = Stub({DOWNLOADS_PATH: {"body": DOWNLOADS}})
    client = make_client(transport=stub.transport)

    attempts = client.database.downloads()

    assert [a.outcome for a in attempts] == ["ok", "denied"]
    assert attempts[0].bytes == 760
    assert attempts[0].created == datetime.datetime(2026, 9, 4, 10, 0, tzinfo=datetime.UTC)
    denied = attempts[1]
    assert denied.bytes is None, "a refusal moved no bytes, which is not zero bytes"
    assert denied.http_status == 403
    assert denied.apikey_id is None and denied.client_ip is None
    assert [a.sample for a in attempts] == [False, True]
    assert [a.open for a in attempts] == [True, False]


def test_the_downloads_limit_reaches_the_wire(make_client: ClientFactory) -> None:
    stub = Stub({DOWNLOADS_PATH: {"body": DOWNLOADS}})
    client = make_client(transport=stub.transport)

    client.database.downloads(5)

    assert stub.requests[0].url.params["limit"] == "5"


def test_a_licence_with_no_end_date_reads_as_none(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"body": {"databases": [database("bogon_ip")]}}})
    client = make_client(transport=stub.transport)

    family = client.database.list()[0]

    assert family.starts == datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    assert family.expires is None
    assert family.renews_at is None
    assert family.notice_due_at is None


def test_an_open_family_is_read_beside_its_standing(make_client: ClientFactory) -> None:
    served = [
        database("asn", standing="unlicensed", open=True, license_type=None, starts=None),
        database("vpn_ip"),
    ]
    stub = Stub({LIST_PATH: {"body": {"databases": served}}})
    client = make_client(transport=stub.transport)

    families = client.database.list()

    assert [(f.open, f.standing) for f in families] == [(True, "unlicensed"), (False, "licensed")]


def test_a_rolling_license_carries_its_renewal_dates(make_client: ClientFactory) -> None:
    served = database(
        "bogon_ip",
        renews_at="2027-01-01T00:00:00.000Z",
        notice_due_at="2026-10-02T00:00:00.000Z",
    )
    stub = Stub({LIST_PATH: {"body": {"databases": [served]}}})
    client = make_client(transport=stub.transport)

    family = client.database.list()[0]

    assert family.renews_at == datetime.datetime(2027, 1, 1, tzinfo=datetime.UTC)
    assert family.notice_due_at == datetime.datetime(2026, 10, 2, tzinfo=datetime.UTC)


# Each hand-written database and OAuth type beside the generated model of the same spec schema.
WIRE_MODELS = [
    (WireDatabase, Database),
    (WireDatabaseVersion, DatabaseVersion),
    (WireDatabaseMetadata, DatabaseMetadata),
    (WireDatabaseMetadataColumn, MetadataColumn),
    (WireDownload, Download),
    (WireOauthMetadata, OauthMetadata),
    (WireDeviceAuthorization, DeviceAuthorization),
    (WireTokenResponse, TokenResponse),
    (WireClientRegistration, ClientRegistration),
]


def test_every_schema_a_database_or_oauth_answer_reaches_has_its_model() -> None:
    """The list the pin below runs over, held to the spec's `$ref`s: a schema a re-pin adds is
    checked by nothing until it has its row. A checksum answer is handed back as a dict."""
    spec = pinned_spec()
    reached = answered_schemas(spec, client_operations(spec) - LOOKUP_OPERATIONS)
    typed = {wire.__name__ for wire, _ in WIRE_MODELS}
    assert reached - typed - {"DbChecksums"} == set()


@pytest.mark.parametrize(
    ("schema", "members"),
    [
        ("OauthMetadata", _OAUTH_METADATA),
        ("DeviceAuthorization", _DEVICE_AUTHORIZATION),
        ("TokenResponse", _TOKEN_RESPONSE),
        ("ClientRegistration", _CLIENT_REGISTRATION),
    ],
)
def test_what_an_oauth_answer_must_carry_is_what_the_pinned_spec_requires(
    schema: str, members: dict[str, tuple[str, bool]]
) -> None:
    served = pinned_spec()["components"]["schemas"][schema]
    ours = {_WIRE_NAMES.get(name, name): required for name, (_, required) in members.items()}
    assert set(ours) == set(served["properties"])
    assert {name for name, required in ours.items() if required} == set(served.get("required", []))


@pytest.mark.parametrize(("wire", "ours"), WIRE_MODELS)
def test_every_field_the_pinned_spec_serves_is_on_the_model(wire: Any, ours: Any) -> None:
    """The staleness pin on the hand-written models.

    They parse the keys they name and nothing else, so a field a re-pin adds reaches the
    generated code and `raw` while the typed model never hears of it: `renews_at` and
    `notice_due_at` sat that way from the 2026-09-09 re-pin until 2.2.0. The generated
    classes come from the same pinned spec, which makes them the list to check against.
    The generator suffixes a name that shadows a builtin with `_`, and spells `mslm:apikey`
    and `mslm:apikey_id` as `mslmapikey` and `mslmapikey_id`, which the model names
    `apikey` and `apikey_id`.
    """
    renamed = {"mslmapikey": "apikey", "mslmapikey_id": "apikey_id"}
    served = {renamed.get(f.name, f.name).rstrip("_") for f in attrs.fields(wire)}
    served -= {"additional_properties"}
    modeled = {f.name for f in dataclasses.fields(ours)} - {"raw"}
    assert served - modeled == set(), f"{ours.__name__} lacks what the spec serves"


def test_the_outcome_vocabulary_is_the_pinned_specs() -> None:
    """The staleness pin on `Outcome`, the one hand-written Literal the corpus does not
    carry: the generated enum comes from the same pinned spec, so a re-pin that adds an
    outcome turns this red instead of leaving the type a member short."""
    assert sorted(get_args(Outcome)) == sorted(member.value for member in WireDownloadOutcome)


def test_a_database_cannot_be_mutated(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"body": {"databases": [database("bogon_ip")]}}})
    client = make_client(transport=stub.transport)

    family = client.database.list()[0]

    with pytest.raises(dataclasses.FrozenInstanceError):
        family.standing = "licensed"


def test_a_malformed_body_is_the_servers_failure_not_a_traceback(
    make_client: ClientFactory,
) -> None:
    """A 200 missing a required key must not surface as a KeyError out of the model
    layer: the caller catches one exception type from this library, or none."""
    stub = Stub({LIST_PATH: {"body": {"databases": [{"base": "bogon_ip"}]}}})
    client = make_client(transport=stub.transport, retries=0)

    with pytest.raises(InternetDataError) as caught:
        client.database.list()

    assert caught.value.kind == "server_error"
    assert "malformed response" in caught.value.message


JSON_CALL_PATHS = {
    "list": LIST_PATH,
    "metadata": METADATA_PATH,
    "checksums": CHECKSUM_PATH,
    "downloads": DOWNLOADS_PATH,
    "download_url": DOWNLOAD_PATH,
    "lookup": "/9.9.9.9",
    "lookup_asn": "/asn/9009",
    "lookup_domain": "/domain/example.com",
    "my_ip": "/myip",
    "my_entitlement": "/api/v1/entitlement",
    "lookup_batch": "/batch",
}

UNREADABLE_2XX = {
    "html": b"<html><body>Bad gateway</body></html>",
    "cut off": b'{"databases": [',
    "empty": b"",
    "null": b"null",
    "array": b"[]",
    "empty object": b"{}",
}


@pytest.mark.parametrize("body", UNREADABLE_2XX)
@pytest.mark.parametrize("call", ASKING)
def test_a_2xx_the_call_cannot_read_is_a_retried_server_error_with_its_status(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, call: str, body: str
) -> None:
    """Retried, but with no status, through 2.7.1. For `download_url` a 200 stands for the
    302 it did not send."""
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    stub = Stub({JSON_CALL_PATHS[call]: {"raw": UNREADABLE_2XX[body]}})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        ASKING[call](client)

    assert caught.value.kind == "server_error"
    assert caught.value.status == 200
    assert len(stub.requests) == 3


def _without(member: str, entry: dict[str, Any]) -> dict[str, Any]:
    return {**entry, member: None}


def _version_without(member: str) -> dict[str, Any]:
    family = database("bogon_ip")
    return {**family, "versions": [_without(member, family["versions"][0])]}


DIGESTS = {"md5": "m", "sha1": "s1", "sha256": "s256", "sha512": "s512"}

# Each member the spec requires and never sends as null, sent as null; and metadata's two
# maps sent as arrays, which escaped 2.7.1 as a raw AttributeError.
UNREADABLE_MEMBERS: dict[str, tuple[str, dict[str, Any]]] = {
    **{
        f"list {m}": (LIST_PATH, {"databases": [_without(m, database("bogon_ip"))]})
        for m in ("base", "name", "summary", "standing", "open", "versions")
    },
    **{
        f"list version {m}": (LIST_PATH, {"databases": [_version_without(m)]})
        for m in ("id", "version", "summary", "formats")
    },
    **{
        f"metadata {m}": (METADATA_PATH, _without(m, METADATA))
        for m in ("id", "updated", "entries", "schema", "size")
    },
    "metadata column name": (
        METADATA_PATH,
        {**METADATA, "schema": {"csvgz": [{"name": None, "type": "string"}]}},
    ),
    "metadata schema array": (METADATA_PATH, {**METADATA, "schema": []}),
    "metadata sample array": (METADATA_PATH, {**METADATA, "sample": []}),
    **{
        f"downloads {m}": (
            DOWNLOADS_PATH,
            {"downloads": [_without(m, cast(list[dict[str, Any]], DOWNLOADS["downloads"])[0])]},
        )
        for m in ("dataset_id", "format", "outcome", "sample", "open", "created")
    },
    **{
        f"checksums {m}": (
            CHECKSUM_PATH,
            {"id": "bogon_ip_v1", "format": "csvgz", "checksums": _without(m, DIGESTS)},
        )
        for m in ("md5", "sha256")
    },
    "checksums number": (
        CHECKSUM_PATH,
        {"id": "bogon_ip_v1", "format": "csvgz", "checksums": {**DIGESTS, "sha1": 5}},
    ),
}


def _with(member: str, value: Any, entry: dict[str, Any]) -> dict[str, Any]:
    return {**entry, member: value}


def _version_with(member: str, value: Any) -> dict[str, Any]:
    family = database("bogon_ip")
    return {**family, "versions": [_with(member, value, family["versions"][0])]}


_DOWNLOAD = cast(list[dict[str, Any]], DOWNLOADS["downloads"])[0]

# A member of another type than the spec gives it, which 2.7.4 handed back in the answer:
# a version served as "3" came back as that string (measured 2026-10-16).
UNREADABLE_MEMBERS.update(
    {
        "list version as a numeric string": (
            LIST_PATH,
            {"databases": [_version_with("version", "3")]},
        ),
        "list version as true": (LIST_PATH, {"databases": [_version_with("version", True)]}),
        "list format as a number": (LIST_PATH, {"databases": [_version_with("formats", [1])]}),
        "list base as a number": (
            LIST_PATH,
            {"databases": [_with("base", 7, database("bogon_ip"))]},
        ),
        "list open as a string": (
            LIST_PATH,
            {"databases": [_with("open", "false", database("bogon_ip"))]},
        ),
        "list license_type as a number": (
            LIST_PATH,
            {"databases": [_with("license_type", 1, database("bogon_ip"))]},
        ),
        "metadata entries as a string": (METADATA_PATH, _with("entries", "42", METADATA)),
        "metadata size as a string": (METADATA_PATH, _with("size", {"csvgz": "760"}, METADATA)),
        "downloads bytes as a string": (
            DOWNLOADS_PATH,
            {"downloads": [_with("bytes", "760", _DOWNLOAD)]},
        ),
        "downloads sample as 1": (DOWNLOADS_PATH, {"downloads": [_with("sample", 1, _DOWNLOAD)]}),
    }
)

_CHECKSUM = {"id": "bogon_ip_v1", "format": "csvgz", "checksums": DIGESTS}

# Each of these came back from 2.9.2 as an answer (measured 2026-10-25): an object where a
# list is due as an empty one, a member typed nowhere but the spec as served, a
# `license_type` outside its three, and a checksum answer's unread `id` whatever it held.
UNREADABLE_MEMBERS.update(
    {
        "list databases as an object": (LIST_PATH, {"databases": {}}),
        "downloads as an object": (DOWNLOADS_PATH, {"downloads": {}}),
        "list license_type as a number": (
            LIST_PATH,
            {"databases": [_with("license_type", 7, database("bogon_ip"))]},
        ),
        "list sample_formats as an object": (
            LIST_PATH,
            {"databases": [_version_with("sample_formats", {})]},
        ),
        "metadata update_freq as a number": (METADATA_PATH, _with("update_freq", 1, METADATA)),
        "metadata column description as a number": (
            METADATA_PATH,
            {**METADATA, "schema": {"csvgz": [{"name": "ip", "type": "string", "description": 1}]}},
        ),
        "metadata columns as an object": (METADATA_PATH, {**METADATA, "schema": {"csvgz": {}}}),
        "metadata sample rows as an object": (METADATA_PATH, {**METADATA, "sample": {"csvgz": {}}}),
        "metadata sample row as pairs": (
            METADATA_PATH,
            {**METADATA, "sample": {"csvgz": [[["first_ip", "10.0.0.0"]]]}},
        ),
        **{
            f"downloads {m} as a number": (DOWNLOADS_PATH, {"downloads": [_with(m, 7, _DOWNLOAD)]})
            for m in ("apikey_id", "client_ip", "user_agent")
        },
        "checksums id as null": (CHECKSUM_PATH, _with("id", None, _CHECKSUM)),
        "checksums id as a number": (CHECKSUM_PATH, _with("id", 7, _CHECKSUM)),
        "checksums as pairs": (CHECKSUM_PATH, _with("checksums", list(DIGESTS.items()), _CHECKSUM)),
    }
)

# What `fromisoformat` read as a date-time and RFC 3339 does not (2.9.2, measured
# 2026-10-25): no offset, which made a naive datetime, a date alone, a space for the `T`,
# offsets without their colon, with seconds or past 23:59, no seconds, a comma for the
# point, the basic format and a week date. Then what neither reads.
NOT_DATE_TIMES = [
    "2026-10-05T10:00:00",
    "2026-10-05",
    "2026-10-05 10:00:00Z",
    "2026-10-05T10:00:00+0500",
    "2026-10-05T10:00:00+05",
    "2026-10-05T10:00:00+05:00:30",
    "2026-10-05T10:00:00+05:60",
    "2026-10-05T10:00:00+24:00",
    "2026-10-05T10:00Z",
    "2026-10-05T10:00:00,5Z",
    "20261005T100000Z",
    "2026-W41-1T10:00:00Z",
    "2026-10-5T10:00:00Z",
    " 2026-10-05T10:00:00Z",
    "2026-02-30T10:00:00Z",
    "2026-10-05T23:59:60Z",
    "tomorrow",
]

# The same for `updated`, a `date`: the basic format and week dates were read.
NOT_DATES = ["20261005", "2026-W41-1", "2026-W41", "2026-10-5", "2026-02-30", "2026-10-05T00:00Z"]

for _value in NOT_DATE_TIMES:
    UNREADABLE_MEMBERS[f"list starts {_value!r}"] = (
        LIST_PATH,
        {"databases": [database("bogon_ip", starts=_value)]},
    )
    UNREADABLE_MEMBERS[f"downloads created {_value!r}"] = (
        DOWNLOADS_PATH,
        {"downloads": [_with("created", _value, _DOWNLOAD)]},
    )
for _value in NOT_DATES:
    UNREADABLE_MEMBERS[f"metadata updated {_value!r}"] = (
        METADATA_PATH,
        _with("updated", _value, METADATA),
    )

MEMBER_CALLS = {LIST_PATH: "list", METADATA_PATH: "metadata", DOWNLOADS_PATH: "downloads"}


@pytest.mark.parametrize("case", UNREADABLE_MEMBERS)
def test_an_answer_missing_what_the_spec_requires_is_a_retried_server_error(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    """2.7.1 handed a null required member back in the answer, and raised a raw
    AttributeError for metadata's `schema` or `sample` sent as an array."""
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    path, body = UNREADABLE_MEMBERS[case]
    stub = Stub({path: {"body": body}})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        JSON_CALLS[MEMBER_CALLS.get(path, "checksums")](client)

    assert (caught.value.kind, caught.value.status) == ("server_error", 200)
    assert len(stub.requests) == 3


@pytest.mark.parametrize(
    "value",
    [
        "2026-10-05T10:00:00Z",
        "2026-10-05t10:00:00z",
        "2026-10-05T10:00:00-00:00",
        "2026-10-05T15:30:00+05:30",
        "2026-10-05T05:00:00.123456789-05:00",
    ],
)
def test_an_rfc_3339_date_time_is_read_as_the_instant_it_names(
    make_client: ClientFactory, value: str
) -> None:
    """In each of RFC 3339's spellings, the lowercase ones `fromisoformat` refused included;
    past six digits a fraction is cut."""
    stub = Stub({LIST_PATH: {"body": {"databases": [database("bogon_ip", starts=value)]}}})
    client = make_client(transport=stub.transport)

    starts = client.database.list()[0].starts

    assert starts is not None and starts.utcoffset() is not None
    expected = datetime.datetime(2026, 10, 5, 10, tzinfo=datetime.UTC)
    assert starts.replace(microsecond=0) == expected
    assert starts.microsecond == (123456 if "." in value else 0)


@pytest.mark.parametrize(
    "value", ["2026-10-05t10:00:00z", "2026-10-05T10:00:00z", "2026-10-05t10:00:00Z"]
)
def test_a_downloads_created_is_read_in_lowercase_too(
    make_client: ClientFactory, value: str
) -> None:
    """The generated decoder's `fromisoformat` refuses the lowercase `z` RFC 3339 allows, and
    `created` is a member it reads, so it failed the call as a retried `server_error` (through
    3.4.0); `list` reads its dates by hand and never did."""
    stub = Stub({DOWNLOADS_PATH: {"body": {"downloads": [_with("created", value, _DOWNLOAD)]}}})
    client = make_client(transport=stub.transport)

    created = client.database.downloads()[0].created

    assert created == datetime.datetime(2026, 10, 5, 10, tzinfo=datetime.UTC)


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (401, b"<html>401</html>", "unauthorized"),
        (401, b"{}", "unauthorized"),
        (403, b"", "forbidden"),
        (404, b"<html>Not Found</html>", "bad_request"),
        (400, b"null", "bad_request"),
    ],
)
@pytest.mark.parametrize("call", ASKING)
def test_a_4xx_is_classified_by_its_status_whatever_its_body(
    make_client: ClientFactory, call: str, status: int, body: bytes, kind: str
) -> None:
    """A proxy's page on a 4xx is still the client's error, sent once. Read through the
    generated decoder, it was a retried server error with no status (2.7.1)."""
    stub = Stub({JSON_CALL_PATHS[call]: {"status": status, "raw": body}})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        ASKING[call](client)

    assert (caught.value.kind, caught.value.status) == (kind, status)
    assert len(stub.requests) == 1


@pytest.mark.parametrize("call", ASKING)
def test_a_5xx_page_is_a_retried_server_error_with_its_status(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    stub = Stub({JSON_CALL_PATHS[call]: {"status": 503, "raw": b"<html>503</html>"}})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        ASKING[call](client)

    assert (caught.value.kind, caught.value.status) == ("server_error", 503)
    assert len(stub.requests) == 3


def test_a_server_error_is_retried_and_then_reported(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"status": 503, "body": {"rc": "UNAVAILABLE"}}})
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        client.database.list()

    assert caught.value.kind == "server_error"
    # One initial attempt plus two retries.
    assert len(stub.requests) == 3


def test_retries_are_configurable_on_the_client(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"status": 503, "body": {"rc": "UNAVAILABLE"}}})
    client = make_client(transport=stub.transport, retries=0)

    with pytest.raises(InternetDataError):
        client.database.list()

    assert len(stub.requests) == 1


@pytest.mark.parametrize("client", [InternetData, AsyncInternetData])
@pytest.mark.parametrize(
    "retries", [-1, float("nan"), 1.5, float("-inf"), "2", None, True, 10**400 * -1]
)
def test_a_retry_count_that_is_not_a_whole_number_from_0_is_refused_when_the_client_is_built(
    client: type[InternetData | AsyncInternetData], retries: Any
) -> None:
    """Accepted by 2.9.2: NaN retried a failing call until it succeeded, -1 read as 0, 1.5 as
    two retries, and a string or None raised a raw TypeError out of every failing call."""
    with pytest.raises(ValueError, match="retries"):
        client(API_KEY, retries=retries)


@pytest.mark.parametrize("retries", [0, 2, 2.0])
def test_a_whole_retry_count_is_what_a_failing_call_spends(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, retries: float
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    stub = Stub({LIST_PATH: {"status": 503, "body": {"rc": "UNAVAILABLE"}}})
    client = make_client(transport=stub.transport, retries=retries)

    with pytest.raises(InternetDataError):
        client.database.list()

    assert len(stub.requests) == retries + 1


def test_an_infinite_retry_count_retries_until_the_call_succeeds(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    sent: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        if len(sent) <= 6:
            return httpx.Response(503, json={"rc": "UNAVAILABLE"})
        return httpx.Response(200, json={"databases": []})

    client = make_client(transport=httpx.MockTransport(handler), retries=float("inf"))

    assert client.database.list() == []
    assert len(sent) == 7


def test_a_spent_quota_is_never_retried(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"status": 429, "body": {"rc": "QUOTA_EXCEEDED"}}})
    client = make_client(transport=stub.transport, retries=3)

    with pytest.raises(InternetDataError) as caught:
        client.database.list()

    # A 429 with no Retry-After is a spent quota; knocking again cannot help.
    assert caught.value.kind == "quota_exceeded"
    assert len(stub.requests) == 1


def test_a_rate_limit_is_retried_and_honors_retry_after(make_client: ClientFactory) -> None:
    stub = Stub(
        {
            LIST_PATH: {
                "status": 429,
                "body": {"rc": "RATE_LIMITED"},
                "headers": {"Retry-After": "0"},
            }
        }
    )
    client = make_client(transport=stub.transport, retries=2)

    with pytest.raises(InternetDataError) as caught:
        client.database.list()

    assert caught.value.kind == "rate_limited"
    assert caught.value.retry_after_seconds == 0
    assert len(stub.requests) == 3


@pytest.mark.parametrize(
    "retry_after", ["2147484", "9223372036854775807", "9" * 400, "Fri, 31 Dec 9999 23:59:59 GMT"]
)
def test_a_retry_after_past_the_ceiling_waits_the_backoff_and_stays_a_throttle(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch, retry_after: str
) -> None:
    """As given, 2147484 held the call for 24.8 days, and the rest raised a raw
    OverflowError from the sync client's sleep."""
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    headers = {"Retry-After": retry_after}
    stub = Stub({LIST_PATH: {"status": 429, "body": {"rc": "RATE_LIMITED"}, "headers": headers}})
    client = make_client(transport=stub.transport, retries=1)

    outcome = settle(client.database.list, within=5.0)

    assert isinstance(outcome, InternetDataError), f"settled with {outcome!r}"
    assert outcome.kind == "rate_limited"
    assert len(stub.requests) == 2


@pytest.mark.parametrize(
    "retry_after",
    [
        "-1",
        "x",
        "tomorrow",
        "+1",
        "0x10",
        "1_0",
        "1e3",
        "1.5",
        "inf",
        "1e400",
        "2026-10-12T06:00:00Z",
        "Mon, 12 Oct 2026 06:00:00 +0500",
        "Mon, 12 Oct 2026 06:00:00 PST",
        "12 Oct 2026 06:00:00 GMT",
        "Mon, 12 Oct 26 06:00:00 GMT",
        "Tue, 31 Nov 2026 10:00:00 GMT",
        "Mon, 12 Oct 2026 25:61:61 GMT",
    ],
)
def test_a_retry_after_that_is_neither_seconds_nor_an_http_date_is_a_spent_quota(
    make_client: ClientFactory, retry_after: str
) -> None:
    """`float()` and `email.utils` read `+1` as a second, `1_0` as ten, `1e3` as a thousand
    and a date in any zone (2.7.1). RFC 9110 admits digits, or a date in one of three
    forms, in GMT."""
    headers = {"Retry-After": retry_after}
    stub = Stub({LIST_PATH: {"status": 429, "body": {"rc": "LIMITED"}, "headers": headers}})
    # No retries, so a value misread as a long wait fails here rather than holding the run.
    client = make_client(transport=stub.transport, retries=0)

    with pytest.raises(InternetDataError) as caught:
        client.database.list()

    assert caught.value.kind == "quota_exceeded"
    assert caught.value.retry_after_seconds is None


@pytest.mark.parametrize(
    "form",
    [
        lambda when: when.strftime("%a, %d %b %Y %H:%M:%S GMT"),
        lambda when: when.strftime("%A, %d-%b-%y %H:%M:%S GMT"),
        lambda when: when.strftime("%a %b ") + f"{when.day:2d}" + when.strftime(" %H:%M:%S %Y"),
    ],
    ids=["imf-fixdate", "rfc850", "asctime"],
)
def test_a_retry_after_date_is_read_in_each_of_rfc_9110s_three_forms(
    form: Callable[[datetime.datetime], str],
) -> None:
    # Computed as the case runs: a date made up front can have passed by the time it is read.
    when = datetime.datetime.now(datetime.UTC) + datetime.timedelta(seconds=100)
    headers = httpx.Headers({"Retry-After": form(when)})

    err = error_from_response(429, headers, None)

    assert err.kind == "rate_limited"
    assert err.retry_after_seconds is not None
    assert 98 <= err.retry_after_seconds <= 101


def test_a_retry_after_is_waited_as_given_up_to_the_ceiling() -> None:
    def throttled(seconds: float) -> InternetDataError:
        return InternetDataError("rate_limited", "RATE_LIMITED", 429, seconds)

    assert _core.retry_delay(throttled(2147483.647), 0, 1) == 2147483.647
    assert _core.retry_delay(throttled(2147483.648), 0, 1) == _core._BACKOFF_BASE


def test_a_transport_failure_surfaces_as_a_network_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with (
        InternetData(API_KEY, transport=httpx.MockTransport(refuse), retries=0) as client,
        pytest.raises(InternetDataError) as caught,
    ):
        client.database.list()

    assert caught.value.kind == "network"
    assert caught.value.retryable is True


@pytest.mark.parametrize("call", ASKING)
def test_the_timeout_bounds_a_trickling_body_on_every_json_call(
    make_client: ClientFactory, call: str
) -> None:
    with SlowBody(trickle=TRICKLE) as server:
        client = make_client(base_url=server.url, timeout=TIMEOUT, retries=0)
        elapsed, outcome = _timed(lambda: ASKING[call](client))

    _assert_timed_out(outcome)
    _assert_one_bound(elapsed)


# httpx's per-read bound catches a full stall on its own, so this passes without the
# deadline; the trickle above is what proves the deadline exists.
def test_a_body_that_stalls_after_its_headers_is_bounded(make_client: ClientFactory) -> None:
    with SlowBody(trickle=None) as server:
        client = make_client(base_url=server.url, timeout=TIMEOUT, retries=0)
        elapsed, outcome = _timed(client.database.list)

    _assert_timed_out(outcome)
    _assert_one_bound(elapsed)


def test_a_second_call_is_held_to_the_clients_bound_too(make_client: ClientFactory) -> None:
    with SlowBody(trickle=TRICKLE) as server:
        client = make_client(base_url=server.url, timeout=TIMEOUT, retries=0)
        first, first_outcome = _timed(client.database.list)
        second, second_outcome = _timed(client.database.list)

    _assert_timed_out(first_outcome)
    _assert_one_bound(first)
    _assert_timed_out(second_outcome)
    _assert_one_bound(second)


# The bound is on each ATTEMPT, so a retried call takes one bound per attempt in total.
def test_a_timed_out_attempt_is_retried_under_a_bound_of_its_own(
    make_client: ClientFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_core, "_BACKOFF_BASE", 0.0)
    with SlowBody(trickle=TRICKLE) as server:
        client = make_client(base_url=server.url, timeout=TIMEOUT, retries=1)
        elapsed, outcome = _timed(client.database.list)

    assert server.paths == [LIST_PATH, LIST_PATH], "a timed-out attempt was not retried"
    _assert_timed_out(outcome)
    assert 2 * TIMEOUT - 0.05 <= elapsed < 2 * TIMEOUT + SLACK, (
        f"two attempts took {elapsed:.2f}s, not one bound each"
    )


@pytest.mark.parametrize("call", PER_CALL)
def test_a_per_call_timeout_bounds_a_trickling_body_and_leaves_the_clients_own_alone(
    make_client: ClientFactory, call: str
) -> None:
    bound = LoopBound()
    with SlowBody(trickle=TRICKLE) as server:
        client = make_client(base_url=server.url, timeout=CLIENT_TIMEOUT, retries=0)
        client.oauth.use_clock(FakeClock(bound))
        overridden, first = _timed(lambda: PER_CALL[call](client, timeout=CALL_TIMEOUT), bound)
        default, second = _timed(lambda: PER_CALL[call](client), bound)

    _assert_timed_out(first)
    _assert_bounded_by(overridden, CALL_TIMEOUT)
    # A per-call value written onto the one httpx client every call shares passes the
    # call above and fails this one, which is what the second call is here for.
    _assert_timed_out(second)
    _assert_bounded_by(default, CLIENT_TIMEOUT)


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), 1e300, 10**400, "30", True])
@pytest.mark.parametrize("call", PER_CALL)
def test_a_per_call_timeout_no_attempt_can_meet_is_refused_before_any_request(
    make_client: ClientFactory, call: str, timeout: Any
) -> None:
    """Accepted, each of these failed the call instead, after the retries' backoff."""
    stub = Stub({})
    client = make_client(transport=stub.transport, retries=0)
    clock = FakeClock(LoopBound())
    client.oauth.use_clock(clock)

    with pytest.raises(ValueError, match="timeout"):
        PER_CALL[call](client, timeout=timeout)

    assert stub.requests == []
    # The poll waits before its first request, so a check made only there comes too late.
    assert clock.waits == []


@pytest.mark.parametrize("call", TRANSFERS)
def test_a_transfer_refuses_a_per_call_timeout(
    make_client: ClientFactory, call: str, tmp_path: Path
) -> None:
    """A transfer is exempt from the deadline, so the option is not in its signature and
    Python refuses it for us. Accepted and quietly ignored, a caller would be told
    nothing; honored, a bound that suits a JSON call would abandon a healthy download."""
    stub = Stub({})
    client = make_client(transport=stub.transport, retries=0)
    path = tmp_path / "bogon_ip_v1.csv.gz"

    with pytest.raises(TypeError, match="timeout"):
        TRANSFERS[call](client, path, timeout=CALL_TIMEOUT)

    assert stub.requests == []
    assert not path.exists()


@pytest.mark.parametrize("name", JSON_CALLS)
def test_every_json_call_takes_a_per_call_timeout(make_client: ClientFactory, name: str) -> None:
    """The other half of the refusal above, which without this would pass just as well on
    a surface that had never been given a per-call timeout at all."""
    timeout = inspect.signature(getattr(make_client().client.database, name)).parameters["timeout"]

    assert timeout.kind is inspect.Parameter.KEYWORD_ONLY
    assert timeout.default is None


def test_the_default_timeout_is_thirty_seconds() -> None:
    for client in (InternetData, AsyncInternetData):
        assert inspect.signature(client).parameters["timeout"].default == 30


@pytest.mark.parametrize("client", [InternetData, AsyncInternetData])
@pytest.mark.parametrize(
    "timeout", [0, -1, 0.0, float("nan"), float("inf"), 9223372037, 1e300, 10**400, "30", True]
)
def test_a_timeout_no_attempt_can_meet_is_refused_when_the_client_is_built(
    client: type[InternetData | AsyncInternetData], timeout: Any
) -> None:
    """Accepted, each of these failed every call instead, after the retries' backoff."""
    with pytest.raises(ValueError, match="timeout"):
        client(API_KEY, timeout=timeout)


@pytest.mark.parametrize("timeout", [None, 0.25, 1, 30, 9223372036])
def test_a_usable_timeout_builds_a_client(timeout: float | None) -> None:
    InternetData(API_KEY, timeout=timeout).close()
    asyncio.run(AsyncInternetData(API_KEY, timeout=timeout).aclose())


# Refused before the network, and never retried: a typo is the caller's, not a failure of
# the server's to wait out. A format an answer may carry once the API adds it, `parquet`, is
# still one this release cannot ask for.
@pytest.mark.parametrize("fmt", ["zip", "parquet"])
@pytest.mark.parametrize("call", ["checksums", "download_url"])
def test_an_unpublished_format_is_refused_before_any_request(
    make_client: ClientFactory, fmt: str, call: str
) -> None:
    stub = Stub({CHECKSUM_PATH: {"body": {"checksums": {"sha256": "00"}}}})
    client = make_client(transport=stub.transport, retries=2)

    started = time.monotonic()
    with pytest.raises(ValueError, match=fmt):
        getattr(client.database, call)("bogon_ip_v1", fmt)

    assert stub.requests == []
    assert time.monotonic() - started < 0.5, "the refusal was retried"


def test_the_base_url_is_overridable(make_client: ClientFactory) -> None:
    stub = Stub({LIST_PATH: {"body": {"databases": []}}})
    client = make_client(transport=stub.transport)

    client.database.list()

    assert str(stub.requests[0].url) == f"{API}{LIST_PATH}"


# A `standing` the API adds after this client was generated reads as served: through 2.15.2
# the generated decoder refused it, failing the whole listing as a `server_error`.
def test_a_value_this_client_was_not_generated_for_comes_back_as_served(
    make_client: ClientFactory,
) -> None:
    stub = Stub({LIST_PATH: {"body": {"databases": [database("bogon_ip", standing="trial")]}}})
    client = make_client(transport=stub.transport, retries=0)

    (listed,) = client.database.list()

    assert listed.standing == "trial"
    assert listed.raw["standing"] == "trial"


def _timed(call: Callable[[], Any], bound: LoopBound | None = None) -> tuple[float, Any]:
    """How long `call` took to settle, and what it settled with."""
    started = time.monotonic()
    outcome = settle(call, bound)
    return time.monotonic() - started, outcome


def _assert_timed_out(outcome: Any) -> None:
    assert isinstance(outcome, InternetDataError), f"settled with {outcome!r}"
    assert outcome.kind == "network", outcome
    assert outcome.retryable is True


def _assert_one_bound(elapsed: float) -> None:
    _assert_bounded_by(elapsed, TIMEOUT)


def _assert_bounded_by(elapsed: float, bound: float) -> None:
    """One bound's worth of waiting, with an UPPER and a LOWER limit: without the upper a
    call that gave up at some other bound passes, and without the lower one abandoned at
    its first chunk does."""
    assert bound - 0.05 <= elapsed < bound + SLACK, (
        f"gave up after {elapsed:.2f}s against a {bound}s bound"
    )


def _raised(answer: object) -> object:
    """A batch answer, raised when it is an error, so a batch fails the way a lookup does."""
    if isinstance(answer, BaseException):
        raise answer
    return answer
