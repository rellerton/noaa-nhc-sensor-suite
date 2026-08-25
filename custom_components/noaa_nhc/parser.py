"""Tolerant parser for the NHC CurrentStorms JSON product."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from .models import (
    CLASSIFICATION_NAMES,
    Basin,
    CoordinatorData,
    ProductLinks,
    StormRecord,
)

_STORM_ID = re.compile(r"^(al|ep|cp)\d{6}$", re.IGNORECASE)
_EARTH_RADIUS_KM = 6371.0088


class NHCParseError(ValueError):
    """Raised when the root NHC product is not usable."""


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _coordinate(value: Any, positive: str, negative: str) -> float | None:
    """Parse a signed number or NHC coordinate string such as 20.7N."""
    numeric = _number(value)
    if numeric is not None:
        return numeric
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([NSEW])\s*", value.upper())
    if not match:
        return None
    amount = float(match.group(1))
    hemisphere = match.group(2)
    if hemisphere not in (positive, negative):
        return None
    return amount if hemisphere == positive else -amount


def _datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _nested(record: dict[str, Any], key: str) -> dict[str, Any]:
    value = record.get(key)
    return value if isinstance(value, dict) else {}


def _https_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value)
    return value if parsed.scheme == "https" and bool(parsed.netloc) else None


def _haversine_and_bearing(
    home_lat: float,
    home_lon: float,
    storm_lat: float | None,
    storm_lon: float | None,
) -> tuple[float | None, float | None]:
    if storm_lat is None or storm_lon is None:
        return None, None
    phi1, phi2 = math.radians(home_lat), math.radians(storm_lat)
    d_phi = math.radians(storm_lat - home_lat)
    d_lambda = math.radians(storm_lon - home_lon)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    distance = _EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    y = math.sin(d_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(
        phi2
    ) * math.cos(d_lambda)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    return round(distance, 1), round(bearing, 1)


def _storm_record(
    raw: dict[str, Any], home_lat: float, home_lon: float
) -> StormRecord | None:
    raw_id = raw.get("id")
    if not isinstance(raw_id, str):
        return None
    storm_id = raw_id.strip().lower()
    match = _STORM_ID.fullmatch(storm_id)
    if not match:
        return None
    basin = Basin(match.group(1).lower())

    latitude = _number(raw.get("latitudeNumeric"))
    if latitude is None:
        latitude = _number(raw.get("latitude_numeric"))
    if latitude is None:
        latitude = _coordinate(raw.get("latitude"), "N", "S")

    longitude = _number(raw.get("longitudeNumeric"))
    if longitude is None:
        longitude = _number(raw.get("longitude_numeric"))
    if longitude is None:
        longitude = _coordinate(raw.get("longitude"), "E", "W")

    if latitude is not None and not -90 <= latitude <= 90:
        latitude = None
    if longitude is not None and not -180 <= longitude <= 180:
        longitude = None

    public = _nested(raw, "publicAdvisory")
    discussion = _nested(raw, "forecastDiscussion")
    graphics = _nested(raw, "forecastGraphics")
    classification = str(raw.get("classification") or "UNKNOWN").strip().upper()
    distance, bearing = _haversine_and_bearing(
        home_lat, home_lon, latitude, longitude
    )
    movement_direction = _number(raw.get("movementDir"))
    if movement_direction is not None:
        movement_direction %= 360

    return StormRecord(
        storm_id=storm_id,
        basin=basin,
        name=str(raw.get("name") or storm_id.upper()).strip(),
        classification=classification,
        classification_name=CLASSIFICATION_NAMES.get(
            classification, classification.replace("_", " ").title()
        ),
        wind_kt=_number(raw.get("intensity")),
        pressure_hpa=_number(raw.get("pressure")),
        latitude=latitude,
        longitude=longitude,
        movement_direction=movement_direction,
        movement_speed_mph=_number(raw.get("movementSpeed")),
        advisory_time=_datetime(public.get("issuance"))
        or _datetime(raw.get("lastUpdate")),
        advisory_number=(
            str(public["advNum"]).strip() if public.get("advNum") is not None else None
        ),
        distance_km=distance,
        bearing_degrees=bearing,
        links=ProductLinks(
            public_advisory=_https_url(public.get("url")),
            forecast_discussion=_https_url(discussion.get("url")),
            forecast_graphics=_https_url(graphics.get("url")),
        ),
    )


def parse_current_storms(
    payload: Any,
    selected_basins: frozenset[Basin],
    home_lat: float,
    home_lon: float,
    *,
    fetched_at: datetime | None = None,
) -> CoordinatorData:
    """Normalize an authoritative CurrentStorms response."""
    if not isinstance(payload, dict):
        raise NHCParseError("NHC response root is not an object")
    raw_storms = payload.get("activeStorms")
    if not isinstance(raw_storms, list):
        raise NHCParseError("NHC response does not contain an activeStorms array")

    by_id: dict[str, StormRecord] = {}
    source_updates: list[datetime] = []
    for raw in raw_storms:
        if not isinstance(raw, dict):
            continue
        storm = _storm_record(raw, home_lat, home_lon)
        if storm is None or storm.basin not in selected_basins:
            continue
        by_id[storm.storm_id] = storm
        source_update = _datetime(raw.get("lastUpdate"))
        if source_update:
            source_updates.append(source_update)

    grouped = {
        basin: tuple(
            sorted(
                (storm for storm in by_id.values() if storm.basin is basin),
                key=lambda storm: storm.storm_id,
            )
        )
        for basin in selected_basins
    }
    return CoordinatorData(
        fetched_at=(fetched_at or datetime.now(UTC)).astimezone(UTC),
        source_updated_at=max(source_updates, default=None),
        selected_basins=selected_basins,
        storms_by_basin=grouped,
    )

