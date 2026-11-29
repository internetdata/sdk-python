from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AccountOrgMember")


@_attrs_define
class AccountOrgMember:
    """
    Attributes:
        member_id (UUID): The membership itself, distinct from the person's account.
        user_id (UUID): The member's account.
        roles (list[str]): The member's roles in this organization.
        created (datetime.datetime): When they joined the organization.
        fullname (None | str | Unset):
        email (None | str | Unset): The member's primary address.
        is_owner (bool | Unset): Whether they own the organization.
    """

    member_id: UUID
    user_id: UUID
    roles: list[str]
    created: datetime.datetime
    fullname: None | str | Unset = UNSET
    email: None | str | Unset = UNSET
    is_owner: bool | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        member_id = str(self.member_id)

        user_id = str(self.user_id)

        roles = self.roles

        created = self.created.isoformat()

        fullname: None | str | Unset
        if isinstance(self.fullname, Unset):
            fullname = UNSET
        else:
            fullname = self.fullname

        email: None | str | Unset
        if isinstance(self.email, Unset):
            email = UNSET
        else:
            email = self.email

        is_owner = self.is_owner

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "member_id": member_id,
                "user_id": user_id,
                "roles": roles,
                "created": created,
            }
        )
        if fullname is not UNSET:
            field_dict["fullname"] = fullname
        if email is not UNSET:
            field_dict["email"] = email
        if is_owner is not UNSET:
            field_dict["is_owner"] = is_owner

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        member_id = UUID(d.pop("member_id"))

        user_id = UUID(d.pop("user_id"))

        roles = cast(list[str], d.pop("roles"))

        created = datetime.datetime.fromisoformat(d.pop("created"))

        def _parse_fullname(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        fullname = _parse_fullname(d.pop("fullname", UNSET))

        def _parse_email(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        email = _parse_email(d.pop("email", UNSET))

        is_owner = d.pop("is_owner", UNSET)

        account_org_member = cls(
            member_id=member_id,
            user_id=user_id,
            roles=roles,
            created=created,
            fullname=fullname,
            email=email,
            is_owner=is_owner,
        )

        account_org_member.additional_properties = d
        return account_org_member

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
