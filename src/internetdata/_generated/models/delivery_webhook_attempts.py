from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.delivery_webhook_attempt import DeliveryWebhookAttempt


T = TypeVar("T", bound="DeliveryWebhookAttempts")


@_attrs_define
class DeliveryWebhookAttempts:
    """Webhook events with their responses.

    Attributes:
        rc (str): The outcome. `SUCCESS` on success; otherwise the reason.
        attempts (list[DeliveryWebhookAttempt]): The events, most recent first.
        next_ (None | str): Pass this as `iterator` to get older events. Null when there are none.
    """

    rc: str
    attempts: list[DeliveryWebhookAttempt]
    next_: None | str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        attempts = []
        for attempts_item_data in self.attempts:
            attempts_item = attempts_item_data.to_dict()
            attempts.append(attempts_item)

        next_: None | str
        next_ = self.next_

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "attempts": attempts,
                "next": next_,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_webhook_attempt import DeliveryWebhookAttempt

        d = dict(src_dict)
        rc = d.pop("rc")

        attempts = []
        _attempts = d.pop("attempts")
        for attempts_item_data in _attempts:
            attempts_item = DeliveryWebhookAttempt.from_dict(attempts_item_data)

            attempts.append(attempts_item)

        def _parse_next_(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        next_ = _parse_next_(d.pop("next"))

        delivery_webhook_attempts = cls(
            rc=rc,
            attempts=attempts,
            next_=next_,
        )

        delivery_webhook_attempts.additional_properties = d
        return delivery_webhook_attempts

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
