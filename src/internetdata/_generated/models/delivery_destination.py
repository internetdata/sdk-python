from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Self, TypeVar, cast
from uuid import UUID

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.delivery_destination_config import DeliveryDestinationConfig
    from ..models.delivery_file import DeliveryFile
    from ..models.delivery_set_up_by import DeliverySetUpBy


T = TypeVar("T", bound="DeliveryDestination")


@_attrs_define
class DeliveryDestination:
    """A webhook or storage that new builds are delivered to.

    Attributes:
        id (UUID): The destination's ID.
        kind (str): One of `webhook`, `s3`, `s3_compatible`, `gcs`, `azure_blob`, `sftp`,
            `ftps`.
        name (str): Your label for it.
        state (str): `draft`, `active` or `paused`.
        next_ (None | str): The next step for a draft: `configure`, `choose_files`, `test` or
            `activate`. Null for any other state.
        target (str): The location as a single string, empty until it is configured.
        config (DeliveryDestinationConfig): The location's fields. Credentials are never included.
        mode (None | str): `mirror` or `archive`, or null for a webhook.
        retention_days (int | None): The days `archive` keeps a build, or null to keep every build.
        files (list[DeliveryFile]): The selected databases, with the build of each that was last delivered.
        host_key_fingerprints (list[str]): The pinned host key fingerprints of an `sftp` server.
        paused_reason (None | str): Who or what paused it: `user`, `failing` after three days of failures, or
            `admin` for InternetData.
        failing_since (datetime.datetime | None): The first failure since the last success, or null.
        last_error (None | str): The most recent failure, led by its code.
        last_success (datetime.datetime | None): The last time a delivery completed.
        verified (datetime.datetime | None): The last time Test passed on the present settings.
        set_up_by (DeliverySetUpBy): The API key or app behind a destination.
        created (datetime.datetime): When it was created.
        updated (datetime.datetime): When it was last changed.
    """

    id: UUID
    kind: str
    name: str
    state: str
    next_: None | str
    target: str
    config: DeliveryDestinationConfig
    mode: None | str
    retention_days: int | None
    files: list[DeliveryFile]
    host_key_fingerprints: list[str]
    paused_reason: None | str
    failing_since: datetime.datetime | None
    last_error: None | str
    last_success: datetime.datetime | None
    verified: datetime.datetime | None
    set_up_by: DeliverySetUpBy
    created: datetime.datetime
    updated: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = str(self.id)

        kind = self.kind

        name = self.name

        state = self.state

        next_: None | str
        next_ = self.next_

        target = self.target

        config = self.config.to_dict()

        mode: None | str
        mode = self.mode

        retention_days: int | None
        retention_days = self.retention_days

        files = []
        for files_item_data in self.files:
            files_item = files_item_data.to_dict()
            files.append(files_item)

        host_key_fingerprints = self.host_key_fingerprints

        paused_reason: None | str
        paused_reason = self.paused_reason

        failing_since: None | str
        if isinstance(self.failing_since, datetime.datetime):
            failing_since = self.failing_since.isoformat()
        else:
            failing_since = self.failing_since

        last_error: None | str
        last_error = self.last_error

        last_success: None | str
        if isinstance(self.last_success, datetime.datetime):
            last_success = self.last_success.isoformat()
        else:
            last_success = self.last_success

        verified: None | str
        if isinstance(self.verified, datetime.datetime):
            verified = self.verified.isoformat()
        else:
            verified = self.verified

        set_up_by = self.set_up_by.to_dict()

        created = self.created.isoformat()

        updated = self.updated.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "kind": kind,
                "name": name,
                "state": state,
                "next": next_,
                "target": target,
                "config": config,
                "mode": mode,
                "retention_days": retention_days,
                "files": files,
                "host_key_fingerprints": host_key_fingerprints,
                "paused_reason": paused_reason,
                "failing_since": failing_since,
                "last_error": last_error,
                "last_success": last_success,
                "verified": verified,
                "set_up_by": set_up_by,
                "created": created,
                "updated": updated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        from ..models.delivery_destination_config import DeliveryDestinationConfig
        from ..models.delivery_file import DeliveryFile
        from ..models.delivery_set_up_by import DeliverySetUpBy

        d = dict(src_dict)
        id = UUID(d.pop("id"))

        kind = d.pop("kind")

        name = d.pop("name")

        state = d.pop("state")

        def _parse_next_(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        next_ = _parse_next_(d.pop("next"))

        target = d.pop("target")

        config = DeliveryDestinationConfig.from_dict(d.pop("config"))

        def _parse_mode(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        mode = _parse_mode(d.pop("mode"))

        def _parse_retention_days(data: object) -> int | None:
            if data is None:
                return data
            return cast(int | None, data)

        retention_days = _parse_retention_days(d.pop("retention_days"))

        files = []
        _files = d.pop("files")
        for files_item_data in _files:
            files_item = DeliveryFile.from_dict(files_item_data)

            files.append(files_item)

        host_key_fingerprints = cast(list[str], d.pop("host_key_fingerprints"))

        def _parse_paused_reason(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        paused_reason = _parse_paused_reason(d.pop("paused_reason"))

        def _parse_failing_since(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                failing_since_type_0 = datetime.datetime.fromisoformat(data)

                return failing_since_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        failing_since = _parse_failing_since(d.pop("failing_since"))

        def _parse_last_error(data: object) -> None | str:
            if data is None:
                return data
            return cast(None | str, data)

        last_error = _parse_last_error(d.pop("last_error"))

        def _parse_last_success(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_success_type_0 = datetime.datetime.fromisoformat(data)

                return last_success_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        last_success = _parse_last_success(d.pop("last_success"))

        def _parse_verified(data: object) -> datetime.datetime | None:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                verified_type_0 = datetime.datetime.fromisoformat(data)

                return verified_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(datetime.datetime | None, data)

        verified = _parse_verified(d.pop("verified"))

        set_up_by = DeliverySetUpBy.from_dict(d.pop("set_up_by"))

        created = datetime.datetime.fromisoformat(d.pop("created"))

        updated = datetime.datetime.fromisoformat(d.pop("updated"))

        delivery_destination = cls(
            id=id,
            kind=kind,
            name=name,
            state=state,
            next_=next_,
            target=target,
            config=config,
            mode=mode,
            retention_days=retention_days,
            files=files,
            host_key_fingerprints=host_key_fingerprints,
            paused_reason=paused_reason,
            failing_since=failing_since,
            last_error=last_error,
            last_success=last_success,
            verified=verified,
            set_up_by=set_up_by,
            created=created,
            updated=updated,
        )

        delivery_destination.additional_properties = d
        return delivery_destination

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
