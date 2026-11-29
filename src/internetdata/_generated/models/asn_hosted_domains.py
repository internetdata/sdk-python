from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AsnHostedDomains")


@_attrs_define
class AsnHostedDomains:
    """From ASN Hosted Domains: how many registered domains the AS hosts, and the 10 most popular. Its database lists up to
    1,000 an AS. On a paid plan or a free key's full answers.

        Attributes:
            total (int): How many registered domains resolve to an address the AS announces.
            domains (list[str] | Unset): Up to 10 of them, the most popular first; `[]` when none does.
    """

    total: int
    domains: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        total = self.total

        domains: list[str] | Unset = UNSET
        if not isinstance(self.domains, Unset):
            domains = self.domains

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "total": total,
            }
        )
        if domains is not UNSET:
            field_dict["domains"] = domains

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        total = d.pop("total")

        domains = cast(list[str], d.pop("domains", UNSET))

        asn_hosted_domains = cls(
            total=total,
            domains=domains,
        )

        asn_hosted_domains.additional_properties = d
        return asn_hosted_domains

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
