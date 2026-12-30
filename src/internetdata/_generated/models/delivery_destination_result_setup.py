from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DeliveryDestinationResultSetup")


@_attrs_define
class DeliveryDestinationResultSetup:
    """What to configure outside InternetData. It depends on the kind, and a value
    that needs your bucket's name is null until you send one.

    - `s3`: `trust_policy`, `permissions_policy` and `external_id`
    - `s3_compatible`: `permissions_policy`, if the storage is AWS
    - `gcs`: `service_account`, the `role` to grant it, and `verification_file` (`path`, `contents`)
    - `azure_blob`: `sas_permissions`
    - `sftp`: `public_key`

    """

    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        delivery_destination_result_setup = cls()

        delivery_destination_result_setup.additional_properties = d
        return delivery_destination_result_setup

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
