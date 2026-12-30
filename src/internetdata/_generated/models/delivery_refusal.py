from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DeliveryRefusal")


@_attrs_define
class DeliveryRefusal:
    """A refused request.

    Attributes:
        rc (str): The reason the request was refused.
        errors (list[str] | Unset): The invalid fields, each with a code. Present for `INVALID`.
        limit (int | Unset): The organization's limit. Present for `LIMIT_REACHED`.
        retry_after (datetime.datetime | Unset): When the request will be accepted. Present for `TOO_SOON`.
    """

    rc: str
    errors: list[str] | Unset = UNSET
    limit: int | Unset = UNSET
    retry_after: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        errors: list[str] | Unset = UNSET
        if not isinstance(self.errors, Unset):
            errors = self.errors

        limit = self.limit

        retry_after: str | Unset = UNSET
        if not isinstance(self.retry_after, Unset):
            retry_after = self.retry_after.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
            }
        )
        if errors is not UNSET:
            field_dict["errors"] = errors
        if limit is not UNSET:
            field_dict["limit"] = limit
        if retry_after is not UNSET:
            field_dict["retry_after"] = retry_after

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        rc = d.pop("rc")

        errors = cast(list[str], d.pop("errors", UNSET))

        limit = d.pop("limit", UNSET)

        _retry_after = d.pop("retry_after", UNSET)
        retry_after: datetime.datetime | Unset
        if isinstance(_retry_after, Unset):
            retry_after = UNSET
        else:
            retry_after = datetime.datetime.fromisoformat(_retry_after)

        delivery_refusal = cls(
            rc=rc,
            errors=errors,
            limit=limit,
            retry_after=retry_after,
        )

        delivery_refusal.additional_properties = d
        return delivery_refusal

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
