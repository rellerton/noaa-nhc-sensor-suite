"""Basin activity binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import NHCDataUpdateCoordinator
from .entity import NHCBasinEntity, NHCEntity
from .models import Basin, SourceStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[NHCDataUpdateCoordinator],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one activity entity per configured basin."""
    coordinator = entry.runtime_data
    async_add_entities(
        [NHCPointAlertBinarySensor(coordinator)]
        + [
            NHCActivityBinarySensor(coordinator, basin)
            for basin in sorted(
                coordinator.selected_basins, key=lambda item: item.value
            )
        ]
    )


class NHCActivityBinarySensor(NHCBasinEntity, BinarySensorEntity):
    """Report whether one configured basin has active storms."""

    _attr_name = "Tropical activity"
    _attr_icon = "mdi:weather-hurricane"

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator, basin)
        self._attr_unique_id = f"noaa_nhc_basin_{basin.value}_activity"

    @property
    def is_on(self) -> bool:
        """Return true when the basin has at least one active storm."""
        return bool(self.coordinator.data.storms_for(self.basin))


class NHCPointAlertBinarySensor(NHCEntity, BinarySensorEntity):
    """Indicate an allowlisted NWS tropical alert at the configured point."""

    _attr_name = "Local tropical watch or warning"
    _attr_icon = "mdi:alert"
    _attr_unique_id = "noaa_nhc_local_tropical_alert"
    _attr_device_info = DeviceInfo(
        identifiers={(DOMAIN, "source")},
        name="NOAA NHC Sensor Suite",
        manufacturer="NOAA/NHC and NWS data",
        model="Cloud Data Service",
    )

    @property
    def is_on(self) -> bool:
        """Retain the last-good truth value while explicitly marked stale."""
        return bool(self.coordinator.data.alerts)

    @property
    def available(self) -> bool:
        """Only the never-successful/unavailable state is unavailable."""
        return (
            super().available
            and self.coordinator.data.alert_source_status
            is not SourceStatus.UNAVAILABLE
        )

    @property
    def extra_state_attributes(self):
        """Expose compact source semantics, not private coordinates."""
        return {
            "source_status": self.coordinator.data.alert_source_status.value,
            "alert_types": sorted(
                {alert.event for alert in self.coordinator.data.alerts}
            ),
            "alert_count": len(self.coordinator.data.alerts),
        }
