from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.delivery_create_request_kind import DeliveryCreateRequestKind
from ..models.delivery_mode import DeliveryMode
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.delivery_create_request_config import DeliveryCreateRequestConfig
    from ..models.delivery_create_request_secret import DeliveryCreateRequestSecret
    from ..models.delivery_file_choice import DeliveryFileChoice


T = TypeVar("T", bound="DeliveryCreateRequest")


@_attrs_define
class DeliveryCreateRequest:
    """The destination to create.

    Attributes:
        kind (DeliveryCreateRequestKind): The type of destination.
        name (str): A label of your own.
        config (DeliveryCreateRequestConfig | Unset): The location. Its fields depend on `kind`:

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
        secret (DeliveryCreateRequestSecret | Unset): The credential: `accessKeyId` with `secretAccessKey` for
            `s3_compatible`, or
            `password` for `ftps` and password logins over `sftp`. It is stored
            encrypted and no response contains it.
        sas_url (str | Unset): The container SAS URL for `azure_blob`, with read, add, create, write,
            delete and list permissions.
        mode (DeliveryMode | Unset): `mirror` (the default) overwrites each file with the new build. `archive` writes
            each build to a dated folder.
        retention_days (int | None | Unset): The number of days `archive` keeps a build. Null keeps every build.
        files (list[DeliveryFileChoice] | Unset): The databases to deliver and their formats. This replaces the present
            selection.
    """

    kind: DeliveryCreateRequestKind
    name: str
    config: DeliveryCreateRequestConfig | Unset = UNSET
    secret: DeliveryCreateRequestSecret | Unset = UNSET
    sas_url: str | Unset = UNSET
    mode: DeliveryMode | Unset = UNSET
    retention_days: int | None | Unset = UNSET
    files: list[DeliveryFileChoice] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        name = self.name

        config: dict[str, Any] | Unset = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        secret: dict[str, Any] | Unset = UNSET
        if not isinstance(self.secret, Unset):
            secret = self.secret.to_dict()

        sas_url = self.sas_url

        mode: str | Unset = UNSET
        if not isinstance(self.mode, Unset):
            mode = self.mode.value

        retention_days: int | None | Unset
        if isinstance(self.retention_days, Unset):
            retention_days = UNSET
        else:
            retention_days = self.retention_days

        files: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.files, Unset):
            files = []
            for files_item_data in self.files:
                files_item = files_item_data.to_dict()
                files.append(files_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "name": name,
            }
        )
        if config is not UNSET:
            field_dict["config"] = config
        if secret is not UNSET:
            field_dict["secret"] = secret
        if sas_url is not UNSET:
            field_dict["sas_url"] = sas_url
        if mode is not UNSET:
            field_dict["mode"] = mode
        if retention_days is not UNSET:
            field_dict["retention_days"] = retention_days
        if files is not UNSET:
            field_dict["files"] = files

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_create_request_config import DeliveryCreateRequestConfig
        from ..models.delivery_create_request_secret import DeliveryCreateRequestSecret
        from ..models.delivery_file_choice import DeliveryFileChoice

        d = dict(src_dict)
        kind = DeliveryCreateRequestKind(d.pop("kind"))

        name = d.pop("name")

        _config = d.pop("config", UNSET)
        config: DeliveryCreateRequestConfig | Unset
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = DeliveryCreateRequestConfig.from_dict(_config)

        _secret = d.pop("secret", UNSET)
        secret: DeliveryCreateRequestSecret | Unset
        if isinstance(_secret, Unset):
            secret = UNSET
        else:
            secret = DeliveryCreateRequestSecret.from_dict(_secret)

        sas_url = d.pop("sas_url", UNSET)

        _mode = d.pop("mode", UNSET)
        mode: DeliveryMode | Unset
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = DeliveryMode(_mode)

        def _parse_retention_days(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        retention_days = _parse_retention_days(d.pop("retention_days", UNSET))

        _files = d.pop("files", UNSET)
        files: list[DeliveryFileChoice] | Unset = UNSET
        if _files is not UNSET:
            files = []
            for files_item_data in _files:
                files_item = DeliveryFileChoice.from_dict(files_item_data)

                files.append(files_item)

        delivery_create_request = cls(
            kind=kind,
            name=name,
            config=config,
            secret=secret,
            sas_url=sas_url,
            mode=mode,
            retention_days=retention_days,
            files=files,
        )

        delivery_create_request.additional_properties = d
        return delivery_create_request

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
