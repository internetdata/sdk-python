from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.account_credential import AccountCredential
    from ..models.account_org_ref import AccountOrgRef
    from ..models.account_user import AccountUser


T = TypeVar("T", bound="Identity")


@_attrs_define
class Identity:
    """
    Attributes:
        rc (str):
        user (AccountUser):
        org (AccountOrgRef):
        scopes (list[str]): What this credential may do right now.
        credential (AccountCredential | Unset): The kind of credential that made the call.
    """

    rc: str
    user: AccountUser
    org: AccountOrgRef
    scopes: list[str]
    credential: AccountCredential | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        rc = self.rc

        user = self.user.to_dict()

        org = self.org.to_dict()

        scopes = self.scopes

        credential: dict[str, Any] | Unset = UNSET
        if not isinstance(self.credential, Unset):
            credential = self.credential.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "rc": rc,
                "user": user,
                "org": org,
                "scopes": scopes,
            }
        )
        if credential is not UNSET:
            field_dict["credential"] = credential

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.account_credential import AccountCredential
        from ..models.account_org_ref import AccountOrgRef
        from ..models.account_user import AccountUser

        d = dict(src_dict)
        rc = d.pop("rc")

        user = AccountUser.from_dict(d.pop("user"))

        org = AccountOrgRef.from_dict(d.pop("org"))

        scopes = cast(list[str], d.pop("scopes"))

        _credential = d.pop("credential", UNSET)
        credential: AccountCredential | Unset
        if isinstance(_credential, Unset):
            credential = UNSET
        else:
            credential = AccountCredential.from_dict(_credential)

        identity = cls(
            rc=rc,
            user=user,
            org=org,
            scopes=scopes,
            credential=credential,
        )

        identity.additional_properties = d
        return identity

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
