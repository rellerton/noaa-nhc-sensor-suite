"""Basin summary and stable per-storm sensors."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, ClassVar

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    DEGREE,
    EntityCategory,
    UnitOfLength,
    UnitOfPressure,
    UnitOfSpeed,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTR_ADVISORY_NUMBER,
    ATTR_FORECAST_DISCUSSION_URL,
    ATTR_FORECAST_GRAPHICS_URL,
    ATTR_MOVEMENT_DIRECTION,
    ATTR_OFFICIAL_ID,
    ATTR_PUBLIC_ADVISORY_URL,
    ATTR_STORM_LATITUDE,
    ATTR_STORM_LONGITUDE,
    DOMAIN,
)
from .coordinator import NHCDataUpdateCoordinator
from .entity import NHCBasinEntity, NHCEntity, NHCStormEntity
from .lifecycle import async_reconcile_registries
from .models import Basin, SourceStatus, StormRecord


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[NHCDataUpdateCoordinator],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up basin summaries and dynamically managed storm sensors."""
    coordinator = entry.runtime_data
    basin_entities: list[SensorEntity] = [
        NHCSourceUpdateSensor(coordinator),
        NHCLocalAlertStatusSensor(coordinator),
    ]
    for basin in sorted(coordinator.selected_basins, key=lambda item: item.value):
        basin_entities.extend(
            (
                NHCActiveStormCountSensor(coordinator, basin),
                NHCPotentialDevelopmentAreaCountSensor(coordinator, basin),
                NHCOutlookIssuedSensor(coordinator, basin),
                NHCNearestStormSensor(coordinator, basin),
            )
        )
    async_add_entities(basin_entities)

    storm_entities: dict[str, list[NHCStormEntity]] = {
        storm.storm_id: _storm_entities(coordinator, storm)
        for storm in coordinator.data.storms
    }
    async_add_entities(
        entity for entities in storm_entities.values() for entity in entities
    )

    @callback
    def _handle_update() -> None:
        # Coordinator callbacks also run after failed updates. Never infer a
        # dissipated storm or remove registry entries from a source failure.
        if coordinator.data.storm_source_status is not SourceStatus.FRESH:
            return
        current_ids = coordinator.data.storm_ids
        new_ids = current_ids - storm_entities.keys()
        removed_ids = storm_entities.keys() - current_ids

        additions: list[NHCStormEntity] = []
        for storm_id in sorted(new_ids):
            storm = coordinator.data.storm(storm_id)
            if storm is None:
                continue
            entities = _storm_entities(coordinator, storm)
            storm_entities[storm_id] = entities
            additions.extend(entities)
        if additions:
            async_add_entities(additions)

        removed = {
            storm_id: storm_entities.pop(storm_id)
            for storm_id in sorted(removed_ids)
        }
        if removed:
            hass.async_create_task(
                _async_remove_storm_entities(hass, entry, coordinator, removed),
                "remove inactive NOAA NHC storm entities",
            )

    entry.async_on_unload(coordinator.async_add_listener(_handle_update))


async def _async_remove_storm_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: NHCDataUpdateCoordinator,
    removed: dict[str, list[NHCStormEntity]],
) -> None:
    """Remove inactive entity states, registry rows, and empty storm devices."""
    for entities in removed.values():
        for entity in entities:
            if entity.hass is not None:
                await entity.async_remove()
    async_reconcile_registries(hass, entry, coordinator.data)


class NHCSourceUpdateSensor(NHCEntity, SensorEntity):
    """Diagnostic timestamp for the most recent successful coordinator fetch."""

    _attr_name = "Last successful update"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:update"
    _attr_unique_id = "noaa_nhc_source_last_success"
    _attr_device_info = DeviceInfo(
        identifiers={(DOMAIN, "source")},
        name="NOAA NHC Sensor Suite",
        manufacturer="NOAA/NHC data",
        model="Cloud Data Service",
    )

    @property
    def native_value(self) -> datetime | None:
        """Return the last successful fetch time."""
        return self.coordinator.last_success

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return compact source freshness context."""
        return {
            "source_updated_at": (
                self.coordinator.data.source_updated_at.isoformat()
                if self.coordinator.data.source_updated_at
                else None
            ),
            "selected_basins": sorted(self.coordinator.data.selected_basins),
            "storm_source_status": self.coordinator.data.storm_source_status.value,
            "alert_source_status": self.coordinator.data.alert_source_status.value,
        }


class NHCLocalAlertStatusSensor(NHCEntity, SensorEntity):
    """Distinguish clear, active, stale, and unavailable point-alert states."""

    _attr_name = "Local tropical alert status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options: ClassVar[list[str]] = [
        "clear",
        "active",
        "stale",
        "unavailable",
    ]
    _attr_icon = "mdi:shield-alert-outline"
    _attr_unique_id = "noaa_nhc_local_tropical_alert_status"
    _attr_device_info = DeviceInfo(
        identifiers={(DOMAIN, "source")},
        name="NOAA NHC Sensor Suite",
        manufacturer="NOAA/NHC and NWS data",
        model="Cloud Data Service",
    )

    @property
    def native_value(self) -> str:
        data = self.coordinator.data
        if data.alert_source_status is SourceStatus.FRESH:
            return "active" if data.alerts else "clear"
        return data.alert_source_status.value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        alerts = []
        for alert in self.coordinator.data.alerts:
            alerts.append(
                {
                    "identifier": alert.identifier,
                    "event": alert.event,
                    "severity": alert.severity,
                    "effective": (
                        alert.effective.isoformat() if alert.effective else None
                    ),
                    "expires": alert.expires.isoformat() if alert.expires else None,
                    "official_url": alert.url,
                    "affected_area": alert.area[:300] if alert.area else None,
                }
            )
        return {
            "alerts": alerts,
            "last_success": (
                self.coordinator.data.alerts_last_success.isoformat()
                if self.coordinator.data.alerts_last_success
                else None
            ),
            "location_source": "integration reference location",
        }


class NHCActiveStormCountSensor(NHCBasinEntity, SensorEntity):
    """Count active storms in one selected basin."""

    _attr_name = "Active storms"
    _attr_icon = "mdi:counter"
    _attr_native_unit_of_measurement = "storms"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator, basin)
        self._attr_unique_id = f"noaa_nhc_basin_{basin.value}_active_count"

    @property
    def native_value(self) -> int:
        """Return the basin-specific count."""
        return len(self.coordinator.data.storms_for(self.basin))


class NHCPotentialDevelopmentAreaCountSensor(NHCBasinEntity, SensorEntity):
    """Count official NHC seven-day tropical development areas in one basin."""

    _attr_name = "Potential development areas"
    _attr_icon = "mdi:weather-cloudy-alert"
    _attr_native_unit_of_measurement = "areas"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator, basin)
        self._attr_unique_id = f"noaa_nhc_basin_{basin.value}_potential_areas"

    @property
    def native_value(self) -> int | None:
        """Return a count only when an authoritative or last-good result exists."""
        outlook = self.coordinator.data.outlook_for(self.basin)
        if outlook.source_status is SourceStatus.UNAVAILABLE:
            return None
        return len(outlook.areas)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return compact outlook context without geometry or image bytes."""
        outlook = self.coordinator.data.outlook_for(self.basin)
        return {
            "source_status": outlook.source_status.value,
            "issued_at": outlook.issued_at.isoformat() if outlook.issued_at else None,
            "official_image_url": outlook.image_url,
            "areas": [
                {
                    "id": area.area_id,
                    "probability_7d": area.probability,
                    "risk_level": area.risk_level,
                    "location": area.location,
                }
                for area in outlook.areas
            ],
        }


class NHCOutlookIssuedSensor(NHCBasinEntity, SensorEntity):
    """Expose the authoritative NHC publication time for a basin outlook."""

    _attr_name = "Outlook issued"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator, basin)
        self._attr_unique_id = f"noaa_nhc_basin_{basin.value}_outlook_issued"

    @property
    def available(self) -> bool:
        """Remain readable with last-good data while marking the source stale."""
        outlook = self.coordinator.data.outlook_for(self.basin)
        return self.coordinator.last_update_success and outlook.issued_at is not None

    @property
    def native_value(self) -> datetime | None:
        """Return NOAA/NHC's publication time, not the integration fetch time."""
        return self.coordinator.data.outlook_for(self.basin).issued_at

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return compact provenance and freshness context."""
        outlook = self.coordinator.data.outlook_for(self.basin)
        return {
            "source_status": outlook.source_status.value,
            "official_image_url": outlook.image_url,
        }


class NHCNearestStormSensor(NHCBasinEntity, SensorEntity):
    """Summarize the nearest active storm within one basin."""

    _attr_name = "Nearest storm"
    _attr_icon = "mdi:map-marker-distance"

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator, basin)
        self._attr_unique_id = f"noaa_nhc_basin_{basin.value}_nearest_storm"

    @property
    def _nearest(self) -> StormRecord | None:
        storms = self.coordinator.data.storms_for(self.basin)
        candidates = [storm for storm in storms if storm.distance_km is not None]
        return (
            min(candidates, key=lambda storm: storm.distance_km or 0)
            if candidates
            else None
        )

    @property
    def native_value(self) -> str:
        """Return the nearest name or a clear state."""
        return self._nearest.name if self._nearest else "None"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return small, automation-friendly nearest-storm context."""
        storm = self._nearest
        if storm is None:
            return {}
        return {
            ATTR_OFFICIAL_ID: storm.storm_id,
            "classification": storm.classification_name,
            "distance_km": storm.distance_km,
            "bearing_degrees": storm.bearing_degrees,
        }


class NHCStormStatusSensor(NHCStormEntity, SensorEntity):
    """Primary compact status sensor for one official storm."""

    _attr_name = "Status"
    _attr_icon = "mdi:weather-hurricane"

    def __init__(
        self, coordinator: NHCDataUpdateCoordinator, storm: StormRecord
    ) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_status"

    @property
    def native_value(self) -> str | None:
        """Return the current classification name."""
        return self.storm.classification_name if self.storm else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose identity, position, movement, advisory, and official links."""
        storm = self.storm
        if storm is None:
            return {}
        attributes = {
            ATTR_OFFICIAL_ID: storm.storm_id,
            "name": storm.name,
            "classification_code": storm.classification,
            ATTR_ADVISORY_NUMBER: storm.advisory_number,
            ATTR_STORM_LATITUDE: storm.latitude,
            ATTR_STORM_LONGITUDE: storm.longitude,
            ATTR_MOVEMENT_DIRECTION: storm.movement_direction,
            ATTR_PUBLIC_ADVISORY_URL: storm.links.public_advisory,
            ATTR_FORECAST_DISCUSSION_URL: storm.links.forecast_discussion,
            ATTR_FORECAST_GRAPHICS_URL: storm.links.forecast_graphics,
        }
        return {key: value for key, value in attributes.items() if value is not None}


class _NHCStormNumericSensor(NHCStormEntity, SensorEntity):
    """Base numeric sensor backed by one StormRecord field."""

    field: Callable[[StormRecord], float | None]

    @property
    def native_value(self) -> float | None:
        storm = self.storm
        return self.field(storm) if storm else None


class NHCStormWindSensor(_NHCStormNumericSensor):
    _attr_name = "Maximum sustained wind"
    _attr_device_class = SensorDeviceClass.WIND_SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.KNOTS
    _attr_state_class = SensorStateClass.MEASUREMENT
    field = staticmethod(lambda storm: storm.wind_kt)

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_wind"


class NHCStormPressureSensor(_NHCStormNumericSensor):
    _attr_name = "Central pressure"
    _attr_device_class = SensorDeviceClass.ATMOSPHERIC_PRESSURE
    _attr_native_unit_of_measurement = UnitOfPressure.HPA
    _attr_state_class = SensorStateClass.MEASUREMENT
    field = staticmethod(lambda storm: storm.pressure_hpa)

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_pressure"


class NHCStormDistanceSensor(_NHCStormNumericSensor):
    _attr_name = "Distance"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS
    _attr_state_class = SensorStateClass.MEASUREMENT
    field = staticmethod(lambda storm: storm.distance_km)

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_distance"


class NHCStormBearingSensor(_NHCStormNumericSensor):
    _attr_name = "Bearing"
    _attr_icon = "mdi:compass-outline"
    _attr_native_unit_of_measurement = DEGREE
    _attr_state_class = SensorStateClass.MEASUREMENT
    field = staticmethod(lambda storm: storm.bearing_degrees)

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_bearing"


class NHCStormMovementSpeedSensor(_NHCStormNumericSensor):
    _attr_name = "Movement speed"
    _attr_device_class = SensorDeviceClass.SPEED
    _attr_native_unit_of_measurement = UnitOfSpeed.MILES_PER_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT
    field = staticmethod(lambda storm: storm.movement_speed_mph)

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_movement_speed"


class NHCStormAdvisoryTimeSensor(NHCStormEntity, SensorEntity):
    _attr_name = "Advisory time"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, storm) -> None:
        super().__init__(coordinator, storm)
        self._attr_unique_id = f"noaa_nhc_storm_{storm.storm_id}_advisory_time"

    @property
    def native_value(self) -> datetime | None:
        return self.storm.advisory_time if self.storm else None


def _storm_entities(
    coordinator: NHCDataUpdateCoordinator, storm: StormRecord
) -> list[NHCStormEntity]:
    return [
        NHCStormStatusSensor(coordinator, storm),
        NHCStormWindSensor(coordinator, storm),
        NHCStormPressureSensor(coordinator, storm),
        NHCStormDistanceSensor(coordinator, storm),
        NHCStormBearingSensor(coordinator, storm),
        NHCStormMovementSpeedSensor(coordinator, storm),
        NHCStormAdvisoryTimeSensor(coordinator, storm),
    ]
