from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="UsageAlertCreateRequest")


@_attrs_define
class UsageAlertCreateRequest:
    """The usage alert to create.

    Attributes:
        threshold_pct (int): The threshold, as a percentage of the quota.
        name (str | Unset): A name for the alert.
    """

    threshold_pct: int
    name: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        threshold_pct = self.threshold_pct

        name = self.name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "threshold_pct": threshold_pct,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        threshold_pct = d.pop("threshold_pct")

        name = d.pop("name", UNSET)

        usage_alert_create_request = cls(
            threshold_pct=threshold_pct,
            name=name,
        )

        usage_alert_create_request.additional_properties = d
        return usage_alert_create_request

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
