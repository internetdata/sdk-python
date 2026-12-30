from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.delivery_limit import DeliveryLimit


T = TypeVar("T", bound="DeliveryDestinationListLimits")


@_attrs_define
class DeliveryDestinationListLimits:
    """The limit for each kind of destination. Contact us to raise one."""

    additional_properties: dict[str, DeliveryLimit] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:

        field_dict: dict[str, Any] = {}
        for prop_name, prop in self.additional_properties.items():
            field_dict[prop_name] = prop.to_dict()

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_limit import DeliveryLimit

        d = dict(src_dict)
        delivery_destination_list_limits = cls()

        additional_properties = {}
        for prop_name, prop_dict in d.items():
            additional_property = DeliveryLimit.from_dict(prop_dict)

            additional_properties[prop_name] = additional_property

        delivery_destination_list_limits.additional_properties = additional_properties
        return delivery_destination_list_limits

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> DeliveryLimit:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: DeliveryLimit) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
