from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="BillingPrice")


@_attrs_define
class BillingPrice:
    """A price and its payment link.

    Attributes:
        interval (str): `month` or `year`.
        amount_cents (int): Price in cents for one interval, before any sales tax.
        payment_url (None | str): Console page where a member reviews the charge and pays. `null` when there is nothing
            to buy at this price, as for the current plan.
    """

    interval: str
    amount_cents: int
    payment_url: None | str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        interval = self.interval

        amount_cents = self.amount_cents

        payment_url: None | str
        payment_url = self.payment_url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "interval": interval,
                "amount_cents": amount_cents,
                "payment_url": payment_url,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        interval = d.pop("interval")

        amount_cents = d.pop("amount_cents")

        def _parse_payment_url(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        payment_url = _parse_payment_url(d.pop("payment_url"))

        billing_price = cls(
            interval=interval,
            amount_cents=amount_cents,
            payment_url=payment_url,
        )

        billing_price.additional_properties = d
        return billing_price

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
