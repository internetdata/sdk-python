from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.proxy_detail_match import ProxyDetailMatch
from ..types import UNSET, Unset

T = TypeVar("T", bound="ProxyDetail")


@_attrs_define
class ProxyDetail:
    """A proxy pool's sightings of the address in the last 90 days or, where `match` is `block`, of its IPv6 /64
    in the last 7.

        Attributes:
            match (ProxyDetailMatch | Unset): What was seen: `address`, this address itself, or `block`, another address in
                its /64, the IPv6 block
                one home or one phone holds. On a `block` match every other field is the /64's, over its 7 days. An
                address that matches both ways reads `address`, and IPv4 always does. In `resproxy` and `mobproxy`
                only: a datacenter proxy matches by the address alone.
            provider (str | Unset): The proxy pool's ID in its catalog, empty where unattributed.
            provider_name (str | Unset): The name the catalog gives it.
            first_seen (str | Unset): The first day of the window the address, or on a `block` match its /64, was seen as an
                exit.
            last_seen (str | Unset): The last day it was.
            hits (int | Unset): How many times it was seen in the window.
            hits_days_pct (int | Unset): The highest share of the window's days, in percent, on which any one proxy pool saw
                it: an address several pools share reads its busiest pool's share, not the days they
                saw it on together. The window is 90 days, or 7 on a `block` match, where one day is `14`.
            providers_num (int | Unset): How many pools it was seen in.
    """

    match: ProxyDetailMatch | Unset = UNSET
    provider: str | Unset = UNSET
    provider_name: str | Unset = UNSET
    first_seen: str | Unset = UNSET
    last_seen: str | Unset = UNSET
    hits: int | Unset = UNSET
    hits_days_pct: int | Unset = UNSET
    providers_num: int | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        match: str | Unset = UNSET
        if not isinstance(self.match, Unset):
            match = self.match.value

        provider = self.provider

        provider_name = self.provider_name

        first_seen = self.first_seen

        last_seen = self.last_seen

        hits = self.hits

        hits_days_pct = self.hits_days_pct

        providers_num = self.providers_num

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if match is not UNSET:
            field_dict["match"] = match
        if provider is not UNSET:
            field_dict["provider"] = provider
        if provider_name is not UNSET:
            field_dict["provider_name"] = provider_name
        if first_seen is not UNSET:
            field_dict["first_seen"] = first_seen
        if last_seen is not UNSET:
            field_dict["last_seen"] = last_seen
        if hits is not UNSET:
            field_dict["hits"] = hits
        if hits_days_pct is not UNSET:
            field_dict["hits_days_pct"] = hits_days_pct
        if providers_num is not UNSET:
            field_dict["providers_num"] = providers_num

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        _match = d.pop("match", UNSET)
        match: ProxyDetailMatch | Unset
        if isinstance(_match, Unset):
            match = UNSET
        else:
            match = ProxyDetailMatch(_match)

        provider = d.pop("provider", UNSET)

        provider_name = d.pop("provider_name", UNSET)

        first_seen = d.pop("first_seen", UNSET)

        last_seen = d.pop("last_seen", UNSET)

        hits = d.pop("hits", UNSET)

        hits_days_pct = d.pop("hits_days_pct", UNSET)

        providers_num = d.pop("providers_num", UNSET)

        proxy_detail = cls(
            match=match,
            provider=provider,
            provider_name=provider_name,
            first_seen=first_seen,
            last_seen=last_seen,
            hits=hits,
            hits_days_pct=hits_days_pct,
            providers_num=providers_num,
        )

        proxy_detail.additional_properties = d
        return proxy_detail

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
