from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Self, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PlaceDetail")


@_attrs_define
class PlaceDetail:
    """
    Attributes:
        category (str | Unset): The kind of place the range serves, such as `airport`, `hotel`, `stadium` or
            `university`: one of IP Place's categories, which grow over time.
        name (str | Unset): The place's name, empty where it is not known or the place moves.
        brand (str | Unset): The brand or chain the place belongs to, empty where none is known.
        latitude (float | None | Unset): The place's latitude, as exact as `coord_precision` says; `null` for a place
            that moves. On the max tier.
        longitude (float | None | Unset): The place's longitude, as exact as `coord_precision` says; `null` for a place
            that moves. On the max tier.
        coord_precision (str | Unset): What `latitude` and `longitude` point at: `place`, the place itself; `address`,
            its street address; `postal_code` or `city`, the center of either. Empty for a place that moves. On the max
            tier.
        city (str | Unset): The place's city, or the range's where the place's is not known; empty for a place that
            moves.
        region (str | Unset): The region (state or province) that city is in, empty where it has none or the place
            moves.
        country (str | Unset): ISO 3166 country code of the place, or of the range where the place's is not known.
        iata (str | Unset): An airport's three-letter IATA code, empty for any other place.
        confidence (str | Unset): `high` or `medium`: how sure we are that the range serves the place, `medium` less
            sure than `high`.
    """

    category: str | Unset = UNSET
    name: str | Unset = UNSET
    brand: str | Unset = UNSET
    latitude: float | None | Unset = UNSET
    longitude: float | None | Unset = UNSET
    coord_precision: str | Unset = UNSET
    city: str | Unset = UNSET
    region: str | Unset = UNSET
    country: str | Unset = UNSET
    iata: str | Unset = UNSET
    confidence: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        category = self.category

        name = self.name

        brand = self.brand

        latitude: float | None | Unset
        if isinstance(self.latitude, Unset):
            latitude = UNSET
        else:
            latitude = self.latitude

        longitude: float | None | Unset
        if isinstance(self.longitude, Unset):
            longitude = UNSET
        else:
            longitude = self.longitude

        coord_precision = self.coord_precision

        city = self.city

        region = self.region

        country = self.country

        iata = self.iata

        confidence = self.confidence

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if category is not UNSET:
            field_dict["category"] = category
        if name is not UNSET:
            field_dict["name"] = name
        if brand is not UNSET:
            field_dict["brand"] = brand
        if latitude is not UNSET:
            field_dict["latitude"] = latitude
        if longitude is not UNSET:
            field_dict["longitude"] = longitude
        if coord_precision is not UNSET:
            field_dict["coord_precision"] = coord_precision
        if city is not UNSET:
            field_dict["city"] = city
        if region is not UNSET:
            field_dict["region"] = region
        if country is not UNSET:
            field_dict["country"] = country
        if iata is not UNSET:
            field_dict["iata"] = iata
        if confidence is not UNSET:
            field_dict["confidence"] = confidence

        return field_dict

    @classmethod
    def from_dict(cls, src_dict: Mapping[str, Any]) -> Self:
        d = dict(src_dict)
        category = d.pop("category", UNSET)

        name = d.pop("name", UNSET)

        brand = d.pop("brand", UNSET)

        def _parse_latitude(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        latitude = _parse_latitude(d.pop("latitude", UNSET))

        def _parse_longitude(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        longitude = _parse_longitude(d.pop("longitude", UNSET))

        coord_precision = d.pop("coord_precision", UNSET)

        city = d.pop("city", UNSET)

        region = d.pop("region", UNSET)

        country = d.pop("country", UNSET)

        iata = d.pop("iata", UNSET)

        confidence = d.pop("confidence", UNSET)

        place_detail = cls(
            category=category,
            name=name,
            brand=brand,
            latitude=latitude,
            longitude=longitude,
            coord_precision=coord_precision,
            city=city,
            region=region,
            country=country,
            iata=iata,
            confidence=confidence,
        )

        place_detail.additional_properties = d
        return place_detail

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
