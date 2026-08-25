"""Typed normalized data models for NOAA/NHC products."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


class Basin(StrEnum):
    """Supported NHC/CPHC basins."""

    ATLANTIC = "al"
    EASTERN_PACIFIC = "ep"
    CENTRAL_PACIFIC = "cp"

    @property
    def title(self) -> str:
        """Return a human-readable basin name."""
        return {
            Basin.ATLANTIC: "Atlantic",
            Basin.EASTERN_PACIFIC: "Eastern Pacific",
            Basin.CENTRAL_PACIFIC: "Central Pacific",
        }[self]


@dataclass(frozen=True, slots=True)
class ProductLinks:
    """Small set of official product links suitable for entity attributes."""

    public_advisory: str | None = None
    forecast_discussion: str | None = None
    forecast_graphics: str | None = None


class SourceStatus(StrEnum):
    """Freshness state for one independently fetched official source."""

    FRESH = "fresh"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class AlertRecord:
    """Compact point-filtered NWS tropical alert."""

    identifier: str
    event: str
    severity: str | None
    effective: datetime | None
    expires: datetime | None
    url: str | None
    area: str | None


@dataclass(frozen=True, slots=True)
class OutlookArea:
    """Compact NHC 7-day tropical development area."""

    area_id: str
    probability: int | None
    risk_level: str | None
    location: str | None


@dataclass(frozen=True, slots=True)
class BasinOutlook:
    """One basin's official seven-day Graphical Tropical Weather Outlook."""

    areas: tuple[OutlookArea, ...] = ()
    issued_at: datetime | None = None
    image_url: str | None = None
    source_status: SourceStatus = SourceStatus.UNAVAILABLE


@dataclass(frozen=True, slots=True)
class StormRecord:
    """Normalized active tropical-cyclone record."""

    storm_id: str
    basin: Basin
    name: str
    classification: str
    classification_name: str
    wind_kt: float | None
    pressure_hpa: float | None
    latitude: float | None
    longitude: float | None
    movement_direction: float | None
    movement_speed_mph: float | None
    advisory_time: datetime | None
    advisory_number: str | None
    distance_km: float | None
    bearing_degrees: float | None
    links: ProductLinks


@dataclass(frozen=True, slots=True)
class CoordinatorData:
    """One successful, normalized coordinator update."""

    fetched_at: datetime
    source_updated_at: datetime | None
    selected_basins: frozenset[Basin]
    storms_by_basin: dict[Basin, tuple[StormRecord, ...]]
    storm_source_status: SourceStatus = SourceStatus.FRESH
    alerts: tuple[AlertRecord, ...] = ()
    alert_source_status: SourceStatus = SourceStatus.UNAVAILABLE
    alerts_last_success: datetime | None = None
    outlooks_by_basin: dict[Basin, BasinOutlook] = field(default_factory=dict)

    @property
    def storms(self) -> tuple[StormRecord, ...]:
        """Return all selected storms in stable basin/ID order."""
        return tuple(
            storm
            for basin in Basin
            for storm in self.storms_by_basin.get(basin, ())
        )

    @property
    def storm_ids(self) -> frozenset[str]:
        """Return all active official storm IDs."""
        return frozenset(storm.storm_id for storm in self.storms)

    def storms_for(self, basin: Basin) -> tuple[StormRecord, ...]:
        """Return active storms for one basin."""
        return self.storms_by_basin.get(basin, ())

    def storm(self, storm_id: str) -> StormRecord | None:
        """Return one active storm by official ID."""
        return next(
            (storm for storm in self.storms if storm.storm_id == storm_id), None
        )

    def outlook_for(self, basin: Basin) -> BasinOutlook:
        """Return one basin outlook, including explicit unavailable state."""
        return self.outlooks_by_basin.get(basin, BasinOutlook())

    def as_diagnostics(self) -> dict[str, Any]:
        """Return a compact, public-data-only diagnostic summary."""
        return {
            "fetched_at": self.fetched_at.isoformat(),
            "source_updated_at": (
                self.source_updated_at.isoformat() if self.source_updated_at else None
            ),
            "selected_basins": sorted(self.selected_basins),
            "storm_source_status": self.storm_source_status,
            "alert_source_status": self.alert_source_status,
            "alerts_last_success": (
                self.alerts_last_success.isoformat()
                if self.alerts_last_success
                else None
            ),
            "alert_count": len(self.alerts),
            "alert_types": sorted({alert.event for alert in self.alerts}),
            "outlooks": {
                basin.value: {
                    "source_status": self.outlook_for(basin).source_status,
                    "area_count": len(self.outlook_for(basin).areas),
                    "issued_at": (
                        self.outlook_for(basin).issued_at.isoformat()
                        if self.outlook_for(basin).issued_at
                        else None
                    ),
                }
                for basin in self.selected_basins
            },
            "storm_ids": sorted(self.storm_ids),
            "counts": {
                basin.value: len(self.storms_for(basin))
                for basin in self.selected_basins
            },
        }


CLASSIFICATION_NAMES: dict[str, str] = {
    "DB": "Disturbance",
    "LO": "Low",
    "TD": "Tropical Depression",
    "STD": "Subtropical Depression",
    "SD": "Subtropical Depression",
    "TS": "Tropical Storm",
    "STS": "Subtropical Storm",
    "SS": "Subtropical Storm",
    "HU": "Hurricane",
    "TY": "Typhoon",
    "PT": "Post-Tropical Cyclone",
    "PTC": "Post-Tropical Cyclone",
    "EX": "Extratropical Cyclone",
    "PC": "Potential Tropical Cyclone",
}
