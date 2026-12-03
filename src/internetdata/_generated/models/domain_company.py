from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DomainCompany")


@_attrs_define
class DomainCompany:
    """The company IP Company names by the domain, else by its registrable domain: the same company an address lookup shows
    for its addresses. On a paid plan or a free key's full answers.

        Attributes:
            name (str): The company, by the name most of its addresses carry in IP Company; `''` when IP Company names none
                by the domain.
            domain (str): Its domain, the registrable one when the domain looked up is a subdomain of it.
            type_ (str): What kind of organization: hosting, isp, business, education, government.
            country (str): ISO 3166 country code, the one most of its addresses carry.
    """

    name: str
    domain: str
    type_: str
    country: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        domain = self.domain

        type_ = self.type_

        country = self.country

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "domain": domain,
                "type": type_,
                "country": country,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        domain = d.pop("domain")

        type_ = d.pop("type")

        country = d.pop("country")

        domain_company = cls(
            name=name,
            domain=domain,
            type_=type_,
            country=country,
        )

        domain_company.additional_properties = d
        return domain_company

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
