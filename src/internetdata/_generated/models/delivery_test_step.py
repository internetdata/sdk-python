from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="DeliveryTestStep")


@_attrs_define
class DeliveryTestStep:
    """A single check.

    Attributes:
        step (str): The name of the check.
        ok (bool): True if it passed.
        warning (bool | Unset): True if it failed without preventing delivery.
        code (str | Unset): The failure's code, for example `ACCESS_DENIED`.
        detail (str | Unset): The message from the server or provider.
    """

    step: str
    ok: bool
    warning: bool | Unset = UNSET
    code: str | Unset = UNSET
    detail: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        step = self.step

        ok = self.ok

        warning = self.warning

        code = self.code

        detail = self.detail

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "step": step,
                "ok": ok,
            }
        )
        if warning is not UNSET:
            field_dict["warning"] = warning
        if code is not UNSET:
            field_dict["code"] = code
        if detail is not UNSET:
            field_dict["detail"] = detail

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        step = d.pop("step")

        ok = d.pop("ok")

        warning = d.pop("warning", UNSET)

        code = d.pop("code", UNSET)

        detail = d.pop("detail", UNSET)

        delivery_test_step = cls(
            step=step,
            ok=ok,
            warning=warning,
            code=code,
            detail=detail,
        )

        delivery_test_step.additional_properties = d
        return delivery_test_step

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
