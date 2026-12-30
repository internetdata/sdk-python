from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DeliveryFile")


@_attrs_define
class DeliveryFile:
    """A selected database and its last delivery.

    Attributes:
        dataset_id (str): The database ID.
        format_ (str): The format, or `*` for a webhook.
        build (None | str): The build last delivered, or null if none has been.
        sha256 (None | str): The SHA-256 of the delivered file.
        path (None | str): The file's path within the destination.
        delivered (datetime.datetime | None): When it was delivered.
    """

    dataset_id: str
    format_: str
    build: None | str
    sha256: None | str
    path: None | str
    delivered: datetime.datetime | None
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        dataset_id = self.dataset_id

        format_ = self.format_

        build: None | str
        build = self.build

        sha256: None | str
        sha256 = self.sha256

        path: None | str
        path = self.path

        delivered: None | str
        if isinstance(self.delivered, datetime.datetime):
            delivered = self.delivered.isoformat()
        else:
            delivered = self.delivered

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "dataset_id": dataset_id,
                "format": format_,
                "build": build,
                "sha256": sha256,
                "path": path,
                "delivered": delivered,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        dataset_id = d.pop("dataset_id")

        format_ = d.pop("format")

        def _parse_build(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        build = _parse_build(d.pop("build"))

        def _parse_sha256(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        sha256 = _parse_sha256(d.pop("sha256"))

        def _parse_path(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        path = _parse_path(d.pop("path"))

        def _parse_delivered(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                delivered_type_0 = datetime.datetime.fromisoformat(data)

                return delivered_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        delivered = _parse_delivered(d.pop("delivered"))

        delivery_file = cls(
            dataset_id=dataset_id,
            format_=format_,
            build=build,
            sha256=sha256,
            path=path,
            delivered=delivered,
        )

        delivery_file.additional_properties = d
        return delivery_file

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
