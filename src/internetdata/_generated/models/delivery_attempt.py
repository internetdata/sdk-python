from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DeliveryAttempt")


@_attrs_define
class DeliveryAttempt:
    """An attempt to deliver a file, or a test.

    Attributes:
        id (str): The attempt's ID.
        destination_id (UUID): The destination's ID.
        destination_name (str): The destination's label.
        kind (str): The kind of destination.
        dataset_id (None | str): The database ID, or null for a test.
        format_ (None | str): The file format.
        build (None | str): The build the file belongs to.
        outcome (str): `ok`, `failed`, `denied` (not licensed) or `expired` (the license ended).
        trigger (str): `release` for a new build, `retry` after a failure, `manual` for Deliver
            now, `test`, or `cleanup` when `archive` removes old builds.
        error_code (None | str): The failure's code.
        error (None | str): The failure's message.
        bytes_ (int | None): The size of the file in bytes.
        duration_ms (int | None): The duration in milliseconds.
        created (datetime.datetime): When the attempt was made.
    """

    id: str
    destination_id: UUID
    destination_name: str
    kind: str
    dataset_id: None | str
    format_: None | str
    build: None | str
    outcome: str
    trigger: str
    error_code: None | str
    error: None | str
    bytes_: int | None
    duration_ms: int | None
    created: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        destination_id = str(self.destination_id)

        destination_name = self.destination_name

        kind = self.kind

        dataset_id: None | str
        dataset_id = self.dataset_id

        format_: None | str
        format_ = self.format_

        build: None | str
        build = self.build

        outcome = self.outcome

        trigger = self.trigger

        error_code: None | str
        error_code = self.error_code

        error: None | str
        error = self.error

        bytes_: int | None
        bytes_ = self.bytes_

        duration_ms: int | None
        duration_ms = self.duration_ms

        created = self.created.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "destination_id": destination_id,
                "destination_name": destination_name,
                "kind": kind,
                "dataset_id": dataset_id,
                "format": format_,
                "build": build,
                "outcome": outcome,
                "trigger": trigger,
                "error_code": error_code,
                "error": error,
                "bytes": bytes_,
                "duration_ms": duration_ms,
                "created": created,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        id = d.pop("id")

        destination_id = UUID(d.pop("destination_id"))

        destination_name = d.pop("destination_name")

        kind = d.pop("kind")

        def _parse_dataset_id(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        dataset_id = _parse_dataset_id(d.pop("dataset_id"))

        def _parse_format_(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        format_ = _parse_format_(d.pop("format"))

        def _parse_build(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        build = _parse_build(d.pop("build"))

        outcome = d.pop("outcome")

        trigger = d.pop("trigger")

        def _parse_error_code(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error_code = _parse_error_code(d.pop("error_code"))

        def _parse_error(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        error = _parse_error(d.pop("error"))

        def _parse_bytes_(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        bytes_ = _parse_bytes_(d.pop("bytes"))

        def _parse_duration_ms(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        duration_ms = _parse_duration_ms(d.pop("duration_ms"))

        created = datetime.datetime.fromisoformat(d.pop("created"))

        delivery_attempt = cls(
            id=id,
            destination_id=destination_id,
            destination_name=destination_name,
            kind=kind,
            dataset_id=dataset_id,
            format_=format_,
            build=build,
            outcome=outcome,
            trigger=trigger,
            error_code=error_code,
            error=error,
            bytes_=bytes_,
            duration_ms=duration_ms,
            created=created,
        )

        delivery_attempt.additional_properties = d
        return delivery_attempt

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
