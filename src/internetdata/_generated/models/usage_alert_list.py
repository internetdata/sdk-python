from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.usage_alert import UsageAlert


T = TypeVar("T", bound="UsageAlertList")


@_attrs_define
class UsageAlertList:
    """The usage alerts of an organization.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        alerts (list[UsageAlert]): The usage alerts of an organization.
        max_ (int): The maximum number of alerts.
    """

    rc: str
    alerts: list[UsageAlert]
    max_: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        alerts = []
        for alerts_item_data in self.alerts:
            alerts_item = alerts_item_data.to_dict()
            alerts.append(alerts_item)

        max_ = self.max_

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "alerts": alerts,
                "max": max_,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.usage_alert import UsageAlert

        d = dict(src_dict)
        rc = d.pop("rc")

        alerts = []
        _alerts = d.pop("alerts")
        for alerts_item_data in _alerts:
            alerts_item = UsageAlert.from_dict(alerts_item_data)

            alerts.append(alerts_item)

        max_ = d.pop("max")

        usage_alert_list = cls(
            rc=rc,
            alerts=alerts,
            max_=max_,
        )

        usage_alert_list.additional_properties = d
        return usage_alert_list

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
