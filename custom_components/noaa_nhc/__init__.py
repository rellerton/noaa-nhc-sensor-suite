"""NOAA NHC Sensor Suite integration setup."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NHCClient
from .const import (
    CONF_BASINS,
    CONF_IMAGE_TYPE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    DEFAULT_BASINS,
    DEFAULT_IMAGE_TYPE,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import NHCDataUpdateCoordinator
from .frontend import async_register_frontend
from .lifecycle import async_reconcile_registries
from .models import Basin
from .presentation import async_register_presentation

type NOAANHCConfigEntry = ConfigEntry[NHCDataUpdateCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register presentation surfaces and the bundled dashboard card."""
    async_register_presentation(hass)
    await async_register_frontend(hass)
    return True


def _effective_config(entry: ConfigEntry) -> dict:
    """Return entry options overlaid on immutable setup data."""
    return {**entry.data, **entry.options}


async def async_setup_entry(hass: HomeAssistant, entry: NOAANHCConfigEntry) -> bool:
    """Set up NOAA NHC Sensor Suite from a config entry."""
    config = _effective_config(entry)
    selected_basins = frozenset(
        Basin(value) for value in config.get(CONF_BASINS, DEFAULT_BASINS)
    )
    coordinator = NHCDataUpdateCoordinator(
        hass,
        entry,
        NHCClient(async_get_clientsession(hass)),
        selected_basins,
        float(config.get(CONF_LATITUDE, hass.config.latitude)),
        float(config.get(CONF_LONGITUDE, hass.config.longitude)),
        str(config.get(CONF_IMAGE_TYPE, DEFAULT_IMAGE_TYPE)),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    # The first refresh was authoritative, so stale entries from old basin
    # options or inactive storms can now be removed safely before platforms load.
    async_reconcile_registries(hass, entry, coordinator.data)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: NOAANHCConfigEntry) -> bool:
    """Unload all platforms."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate pre-multi-select local development entries."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        data = dict(entry.data)
        basin = str(data.pop("basin", "al")).lower()
        data[CONF_BASINS] = [basin if basin in {"al", "ep", "cp"} else "al"]
        location = data.pop("location", None)
        if isinstance(location, dict):
            data.setdefault(CONF_LATITUDE, location.get("latitude"))
            data.setdefault(CONF_LONGITUDE, location.get("longitude"))
        hass.config_entries.async_update_entry(
            entry, data=data, version=2, minor_version=1
        )
    return True
