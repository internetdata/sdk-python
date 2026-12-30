from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="DeliveryCreateRequestConfig")


@_attrs_define
class DeliveryCreateRequestConfig:
    """The location. Its fields depend on `kind`:

    | Kind | Fields |
    |---|---|
    | `webhook` | `url` |
    | `s3` | `bucket`, `region`, `roleArn`, `prefix` |
    | `s3_compatible` | `endpoint`, `bucket`, `region`, `prefix`, `pathStyle` |
    | `gcs` | `bucket`, `prefix` |
    | `azure_blob` | `prefix` (account and container are read from `sas_url`) |
    | `sftp` | `host`, `port`, `username`, `path`, and `auth`: `key` or `password` |
    | `ftps` | `host`, `port`, `username`, `path`, `skipCertVerify`, and `tls`: `explicit` or `implicit` |

    The folder (`prefix` or `path`) and the port are optional.

    """

    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        delivery_create_request_config = cls()

        delivery_create_request_config.additional_properties = d
        return delivery_create_request_config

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
