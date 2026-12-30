from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.delivery_test_step import DeliveryTestStep


T = TypeVar("T", bound="DeliveryTestResult")


@_attrs_define
class DeliveryTestResult:
    """The outcome of a test.

    Attributes:
        rc (str): `SUCCESS` if the test ran, including when it failed.
        ok (bool): True if every required step passed.
        steps (list[DeliveryTestStep]): Each step, in the order it ran.
        fingerprints (list[str] | Unset): The host key fingerprints an `sftp` server presented.
    """

    rc: str
    ok: bool
    steps: list[DeliveryTestStep]
    fingerprints: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        ok = self.ok

        steps = []
        for steps_item_data in self.steps:
            steps_item = steps_item_data.to_dict()
            steps.append(steps_item)

        fingerprints: list[str] | Unset = UNSET
        if not isinstance(self.fingerprints, Unset):
            fingerprints = self.fingerprints

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "ok": ok,
                "steps": steps,
            }
        )
        if fingerprints is not UNSET:
            field_dict["fingerprints"] = fingerprints

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_test_step import DeliveryTestStep

        d = dict(src_dict)
        rc = d.pop("rc")

        ok = d.pop("ok")

        steps = []
        _steps = d.pop("steps")
        for steps_item_data in _steps:
            steps_item = DeliveryTestStep.from_dict(steps_item_data)

            steps.append(steps_item)

        fingerprints = cast(list[str], d.pop("fingerprints", UNSET))

        delivery_test_result = cls(
            rc=rc,
            ok=ok,
            steps=steps,
            fingerprints=fingerprints,
        )

        delivery_test_result.additional_properties = d
        return delivery_test_result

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
