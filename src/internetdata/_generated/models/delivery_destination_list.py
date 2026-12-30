from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.delivery_destination import DeliveryDestination
    from ..models.delivery_destination_list_limits import DeliveryDestinationListLimits


T = TypeVar("T", bound="DeliveryDestinationList")


@_attrs_define
class DeliveryDestinationList:
    """All of an organization's destinations.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        destinations (list[DeliveryDestination]): The destinations, in the order they were created.
        limits (DeliveryDestinationListLimits): The limit for each kind of destination. Contact us to raise one.
    """

    rc: str
    destinations: list[DeliveryDestination]
    limits: DeliveryDestinationListLimits
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        destinations = []
        for destinations_item_data in self.destinations:
            destinations_item = destinations_item_data.to_dict()
            destinations.append(destinations_item)

        limits = self.limits.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "destinations": destinations,
                "limits": limits,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_destination import DeliveryDestination
        from ..models.delivery_destination_list_limits import DeliveryDestinationListLimits

        d = dict(src_dict)
        rc = d.pop("rc")

        destinations = []
        _destinations = d.pop("destinations")
        for destinations_item_data in _destinations:
            destinations_item = DeliveryDestination.from_dict(destinations_item_data)

            destinations.append(destinations_item)

        limits = DeliveryDestinationListLimits.from_dict(d.pop("limits"))

        delivery_destination_list = cls(
            rc=rc,
            destinations=destinations,
            limits=limits,
        )

        delivery_destination_list.additional_properties = d
        return delivery_destination_list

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
