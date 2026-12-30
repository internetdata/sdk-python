from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AccountCreateApikeyRequest")


@_attrs_define
class AccountCreateApikeyRequest:
    """
    Attributes:
        name (str): A label you will recognize later. Shown wherever the key is listed.
        allowed_scopes (list[str] | Unset): What the new key may do: `ip.lookup` for lookups, `db.download` for database
            downloads. Required when an API key makes the request. For an access token, omit it for a key that carries no
            named scope, which is the safe default.
        allowed_cidrs (list[str] | Unset): The IP addresses and CIDR ranges the key accepts requests from. Defaults to
            any address, or to the list of the calling key.
        expires (datetime.datetime | None | Unset): When the key expires, in RFC 3339 format with an offset, such as
            `2027-04-01T00:00:00Z`. Defaults to never, or to the expiry of the calling key.
    """

    name: str
    allowed_scopes: list[str] | Unset = UNSET
    allowed_cidrs: list[str] | Unset = UNSET
    expires: datetime.datetime | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        allowed_scopes: list[str] | Unset = UNSET
        if not isinstance(self.allowed_scopes, Unset):
            allowed_scopes = self.allowed_scopes

        allowed_cidrs: list[str] | Unset = UNSET
        if not isinstance(self.allowed_cidrs, Unset):
            allowed_cidrs = self.allowed_cidrs

        expires: None | str | Unset
        if isinstance(self.expires, Unset):
            expires = UNSET
        elif isinstance(self.expires, datetime.datetime):
            expires = self.expires.isoformat()
        else:
            expires = self.expires

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if allowed_scopes is not UNSET:
            field_dict["allowed_scopes"] = allowed_scopes
        if allowed_cidrs is not UNSET:
            field_dict["allowed_cidrs"] = allowed_cidrs
        if expires is not UNSET:
            field_dict["expires"] = expires

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        name = d.pop("name")

        allowed_scopes = cast(list[str], d.pop("allowed_scopes", UNSET))

        allowed_cidrs = cast(list[str], d.pop("allowed_cidrs", UNSET))

        def _parse_expires(data: object) -> datetime.datetime | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_type_0 = datetime.datetime.fromisoformat(data)

                return expires_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None | Unset, data)

        expires = _parse_expires(d.pop("expires", UNSET))

        account_create_apikey_request = cls(
            name=name,
            allowed_scopes=allowed_scopes,
            allowed_cidrs=allowed_cidrs,
            expires=expires,
        )

        account_create_apikey_request.additional_properties = d
        return account_create_apikey_request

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
