from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.usage_grain import UsageGrain

if TYPE_CHECKING:
    from ..models.usage_series import UsageSeries


T = TypeVar("T", bound="Usage")


@_attrs_define
class Usage:
    """Request counts for a period.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        since (datetime.datetime): Start of the period, rounded down to an interval.
        until (datetime.datetime): End of the period, rounded up to an interval.
        grain (UsageGrain): The length of an interval.
        exact (bool): Whether the counts are those used for the quota and invoices.
        total (int): The sum of all series.
        series (list[UsageSeries]): Request counts for one value.
    """

    rc: str
    since: datetime.datetime
    until: datetime.datetime
    grain: UsageGrain
    exact: bool
    total: int
    series: list[UsageSeries]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        since = self.since.isoformat()

        until = self.until.isoformat()

        grain = self.grain.value

        exact = self.exact

        total = self.total

        series = []
        for series_item_data in self.series:
            series_item = series_item_data.to_dict()
            series.append(series_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "since": since,
                "until": until,
                "grain": grain,
                "exact": exact,
                "total": total,
                "series": series,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.usage_series import UsageSeries

        d = dict(src_dict)
        rc = d.pop("rc")

        since = datetime.datetime.fromisoformat(d.pop("since"))

        until = datetime.datetime.fromisoformat(d.pop("until"))

        grain = UsageGrain(d.pop("grain"))

        exact = d.pop("exact")

        total = d.pop("total")

        series = []
        _series = d.pop("series")
        for series_item_data in _series:
            series_item = UsageSeries.from_dict(series_item_data)

            series.append(series_item)

        usage = cls(
            rc=rc,
            since=since,
            until=until,
            grain=grain,
            exact=exact,
            total=total,
            series=series,
        )

        usage.additional_properties = d
        return usage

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
