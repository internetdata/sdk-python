from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.billing_price import BillingPrice


T = TypeVar("T", bound="BillingPlan")


@_attrs_define
class BillingPlan:
    """A plan on sale.

    Attributes:
        key (str): Permanent identifier of the plan.
        name (str): Display name of the plan.
        tier (str): The field tier, which sets the fields a lookup returns.
        requests_per_month (int): The quota, in requests per month.
        overage_cents_per_1000 (float | None): Price in cents of 1,000 requests beyond the quota, charged only after a
            member allows them in the console. `null` when the plan has none.
        prices (list[BillingPrice]): The price at each billing interval.
    """

    key: str
    name: str
    tier: str
    requests_per_month: int
    overage_cents_per_1000: float | None
    prices: list[BillingPrice]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        key = self.key

        name = self.name

        tier = self.tier

        requests_per_month = self.requests_per_month

        overage_cents_per_1000: float | None
        overage_cents_per_1000 = self.overage_cents_per_1000

        prices = []
        for prices_item_data in self.prices:
            prices_item = prices_item_data.to_dict()
            prices.append(prices_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "key": key,
                "name": name,
                "tier": tier,
                "requests_per_month": requests_per_month,
                "overage_cents_per_1000": overage_cents_per_1000,
                "prices": prices,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.billing_price import BillingPrice

        d = dict(src_dict)
        key = d.pop("key")

        name = d.pop("name")

        tier = d.pop("tier")

        requests_per_month = d.pop("requests_per_month")

        def _parse_overage_cents_per_1000(data: object) -> float | None:
            if data is None:
                return data
            return cast(float | None, data)

        overage_cents_per_1000 = _parse_overage_cents_per_1000(d.pop("overage_cents_per_1000"))

        prices = []
        _prices = d.pop("prices")
        for prices_item_data in _prices:
            prices_item = BillingPrice.from_dict(prices_item_data)

            prices.append(prices_item)

        billing_plan = cls(
            key=key,
            name=name,
            tier=tier,
            requests_per_month=requests_per_month,
            overage_cents_per_1000=overage_cents_per_1000,
            prices=prices,
        )

        billing_plan.additional_properties = d
        return billing_plan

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
