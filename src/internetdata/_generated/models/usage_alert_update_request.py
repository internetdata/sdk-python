from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="UsageAlertUpdateRequest")


@_attrs_define
class UsageAlertUpdateRequest:
    """The fields to update.

    Attributes:
        name (str | Unset): The new name. An empty string removes the name.
        threshold_pct (int | Unset): The threshold, as a percentage of the quota.
    """

    name: str | Unset = UNSET
    threshold_pct: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        threshold_pct = self.threshold_pct

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if name is not UNSET:
            field_dict["name"] = name
        if threshold_pct is not UNSET:
            field_dict["threshold_pct"] = threshold_pct

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name", UNSET)

        threshold_pct = d.pop("threshold_pct", UNSET)

        usage_alert_update_request = cls(
            name=name,
            threshold_pct=threshold_pct,
        )

        usage_alert_update_request.additional_properties = d
        return usage_alert_update_request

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
