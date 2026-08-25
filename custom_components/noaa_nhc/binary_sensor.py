"""Basin activity binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import NHCDataUpdateCoordinator
from .entity import NHCBasinEntity
from .models import Basin


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[NHCDataUpdateCoordinator],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one activity entity per configured basin."""
    coordinator = entry.runtime_data
    async_add_entities(
        NHCActivityBinarySensor(coordinator, basin)
        for basin in sorted(coordinator.selected_basins, key=lambda item: item.value)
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

