from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.usage_point import UsagePoint


T = TypeVar("T", bound="UsageSeries")


@_attrs_define
class UsageSeries:
    """Request counts for one value.

    Attributes:
        value (str): The response status or the ID of the API key, or `all` without `by`.
        label (str): The name of the API key. Empty for other series and for deleted keys.
        total (int): The sum of the series.
        points (list[UsagePoint]): Intervals in ascending order. Intervals without requests are omitted.
    """

    value: str
    label: str
    total: int
    points: list[UsagePoint]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        value = self.value

        label = self.label

        total = self.total

        points = []
        for points_item_data in self.points:
            points_item = points_item_data.to_dict()
            points.append(points_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "value": value,
                "label": label,
                "total": total,
                "points": points,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.usage_point import UsagePoint

        d = dict(src_dict)
        value = d.pop("value")

        label = d.pop("label")

        total = d.pop("total")

        points = []
        _points = d.pop("points")
        for points_item_data in _points:
            points_item = UsagePoint.from_dict(points_item_data)

            points.append(points_item)

        usage_series = cls(
            value=value,
            label=label,
            total=total,
            points=points,
        )

        usage_series.additional_properties = d
        return usage_series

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
