from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DeliveryNowResult")


@_attrs_define
class DeliveryNowResult:
    """The delivery that was requested.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        due (int | Unset): The number of files to be delivered; 0 means the destination is up to date.
            Absent if it could not be determined.
    """

    rc: str
    due: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        due = self.due

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
            }
        )
        if due is not UNSET:
            field_dict["due"] = due

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        rc = d.pop("rc")

        due = d.pop("due", UNSET)

        delivery_now_result = cls(
            rc=rc,
            due=due,
        )

        delivery_now_result.additional_properties = d
        return delivery_now_result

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
