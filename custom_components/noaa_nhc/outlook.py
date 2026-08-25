"""Normalize official NHC Graphical Tropical Weather Outlook JSON."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .const import OUTLOOK_IMAGE_URLS
from .models import Basin, BasinOutlook, OutlookArea, SourceStatus

MAX_OUTLOOK_AREAS = 10


class NHCOutlookParseError(Exception):
    """Raised when a basin outlook is not structurally usable."""


def _text(value: Any, limit: int = 200) -> str | None:
    if not isinstance(value, str):
        return None
    clean = " ".join(value.split())
    return clean[:limit] or None


def _probability(value: Any) -> int | None:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return None
    return result if 0 <= result <= 100 else None


def _issued_at(metadata: dict[str, Any]) -> datetime | None:
    value = metadata.get("two_issue_date_time_str")
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y%m%d%H%M").replace(tzinfo=UTC)
    except ValueError:
        return None


def parse_basin_outlook(payload: dict[str, Any], basin: Basin) -> BasinOutlook:
    """Parse bounded seven-day development areas without retaining geometry."""
    if not isinstance(payload, dict):
        raise NHCOutlookParseError("NHC outlook response was not an object")
    metadata = payload.get("metadata")
    disturbances = payload.get("disturbances")
    if not isinstance(metadata, dict) or not isinstance(disturbances, dict):
        raise NHCOutlookParseError("NHC outlook omitted metadata or disturbances")
    raw_areas = disturbances.get("7d")
    if not isinstance(raw_areas, list):
        raise NHCOutlookParseError("NHC outlook omitted the seven-day area list")

    areas: list[OutlookArea] = []
    for index, raw in enumerate(raw_areas[:MAX_OUTLOOK_AREAS], start=1):
        if not isinstance(raw, dict):
            continue
        details = raw.get("details_en")
        if not isinstance(details, dict):
            details = {}
        areas.append(
            OutlookArea(
                area_id=_text(raw.get("id"), 30) or str(index),
                probability=_probability(raw.get("probability")),
                risk_level=_text(raw.get("risk_level"), 30),
                location=_text(details.get("location"), 200),
            )
        )
    return BasinOutlook(
        areas=tuple(areas),
        issued_at=_issued_at(metadata),
        image_url=OUTLOOK_IMAGE_URLS[basin.value],
        source_status=SourceStatus.FRESH,
    )
