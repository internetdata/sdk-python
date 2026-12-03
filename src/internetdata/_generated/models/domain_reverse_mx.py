from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DomainReverseMx")


@_attrs_define
class DomainReverseMx:
    """From Reverse MX: the registered domains using the domain as their mail server, how many and the 10 most popular. On
    a paid plan or a free key's full answers.

        Attributes:
            total (int): How many other registered domains name this one in their own MX records.
            domains (list[str]): Up to 10 of them, the most popular first, the domain itself left out; `[]` when none does.
    """

    total: int
    domains: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        total = self.total

        domains = self.domains

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "total": total,
                "domains": domains,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        total = d.pop("total")

        domains = cast(list[str], d.pop("domains"))

        domain_reverse_mx = cls(
            total=total,
            domains=domains,
        )

        domain_reverse_mx.additional_properties = d
        return domain_reverse_mx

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
