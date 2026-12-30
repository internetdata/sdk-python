from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.usage_alert import UsageAlert


T = TypeVar("T", bound="UsageAlertResult")


@_attrs_define
class UsageAlertResult:
    """A usage alert.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        alert (UsageAlert): A usage alert.
    """

    rc: str
    alert: UsageAlert
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        alert = self.alert.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "alert": alert,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.usage_alert import UsageAlert

        d = dict(src_dict)
        rc = d.pop("rc")

        alert = UsageAlert.from_dict(d.pop("alert"))

        usage_alert_result = cls(
            rc=rc,
            alert=alert,
        )

        usage_alert_result.additional_properties = d
        return usage_alert_result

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
