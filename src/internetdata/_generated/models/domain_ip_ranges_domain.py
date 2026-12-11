from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DomainIpRangesDomain")


@_attrs_define
class DomainIpRangesDomain:
    """One of the organization's domains, with the ranges listed under it.

    Attributes:
        domain (str): The domain.
        total (int): How many ranges are listed under it.
        ipv4 (int): IPv4 addresses across them.
    """

    domain: str
    total: int
    ipv4: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        domain = self.domain

        total = self.total

        ipv4 = self.ipv4

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "domain": domain,
                "total": total,
                "ipv4": ipv4,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        domain = d.pop("domain")

        total = d.pop("total")

        ipv4 = d.pop("ipv4")

        domain_ip_ranges_domain = cls(
            domain=domain,
            total=total,
            ipv4=ipv4,
        )

        domain_ip_ranges_domain.additional_properties = d
        return domain_ip_ranges_domain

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
