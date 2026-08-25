"""Shared entity helpers for NOAA NHC Sensor Suite."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import NHCDataUpdateCoordinator
from .models import Basin, SourceStatus, StormRecord


class NHCEntity(CoordinatorEntity[NHCDataUpdateCoordinator]):
    """Base coordinator entity."""

    _attr_has_entity_name = True


class NHCBasinEntity(NHCEntity):
    """Base entity attached to one selected basin."""

    def __init__(self, coordinator: NHCDataUpdateCoordinator, basin: Basin) -> None:
        super().__init__(coordinator)
        self.basin = basin
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"basin_{basin.value}")},
            name=f"{basin.title} Tropical Cyclones",
            manufacturer="NOAA/NHC",
            model="Tropical Cyclone Basin",
        )

    @property
    def available(self) -> bool:
        """Mark basin facts unavailable when only stale storm data remains."""
        return (
            super().available
            and self.coordinator.data.storm_source_status is SourceStatus.FRESH
        )


class NHCStormEntity(NHCEntity):
    """Base entity attached to one official active storm."""

    def __init__(
        self, coordinator: NHCDataUpdateCoordinator, storm: StormRecord
    ) -> None:
        super().__init__(coordinator)
        self.storm_id = storm.storm_id
        self.basin = storm.basin

    @property
    def storm(self) -> StormRecord | None:
        """Return the current version of this storm record."""
        return self.coordinator.data.storm(self.storm_id)

    @property
    def available(self) -> bool:
        """Require both a successful coordinator and an active storm."""
        return (
            super().available
            and self.coordinator.data.storm_source_status is SourceStatus.FRESH
            and self.storm is not None
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Return stable storm device identity with a current friendly name."""
        storm = self.storm
        name = storm.name if storm else self.storm_id.upper()
        return DeviceInfo(
            identifiers={(DOMAIN, f"storm_{self.storm_id}")},
            name=f"{name} ({self.storm_id.upper()})",
            manufacturer="NOAA/NHC",
            model="Active Tropical Cyclone",
            via_device=(DOMAIN, f"basin_{self.basin.value}"),
        )
