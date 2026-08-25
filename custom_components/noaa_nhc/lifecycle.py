"""Entity and device registry reconciliation helpers."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .models import CoordinatorData

_BASIN_PREFIX = "noaa_nhc_basin_"
_STORM_PREFIX = "noaa_nhc_storm_"


def _entity_is_desired(unique_id: str, data: CoordinatorData) -> bool:
    if unique_id.startswith(_BASIN_PREFIX):
        remainder = unique_id.removeprefix(_BASIN_PREFIX)
        basin = remainder.split("_", 1)[0]
        return basin in {item.value for item in data.selected_basins}
    if unique_id.startswith(_STORM_PREFIX):
        remainder = unique_id.removeprefix(_STORM_PREFIX)
        storm_id = remainder.split("_", 1)[0]
        return storm_id in data.storm_ids
    return True


def async_reconcile_registries(
    hass: HomeAssistant, entry: ConfigEntry, data: CoordinatorData
) -> None:
    """Remove entities/devices no longer authorized by successful source data."""
    entity_registry = er.async_get(hass)
    for registry_entry in list(
        er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    ):
        if not _entity_is_desired(registry_entry.unique_id, data):
            entity_registry.async_remove(registry_entry.entity_id)

    device_registry = dr.async_get(hass)
    for device in list(
        dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    ):
        owned_identifiers = {
            identifier
            for domain, identifier in device.identifiers
            if domain == DOMAIN
        }
        remove = False
        for identifier in owned_identifiers:
            if identifier.startswith("basin_"):
                remove = identifier.removeprefix("basin_") not in {
                    basin.value for basin in data.selected_basins
                }
            elif identifier.startswith("storm_"):
                remove = identifier.removeprefix("storm_") not in data.storm_ids
            if remove:
                break
        if remove:
            device_registry.async_remove_device(device.id)
