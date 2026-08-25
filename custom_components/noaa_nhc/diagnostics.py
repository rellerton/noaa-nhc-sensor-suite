"""Privacy-filtered diagnostics for NOAA NHC Sensor Suite."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE
from .coordinator import NHCDataUpdateCoordinator

_TO_REDACT = {CONF_LATITUDE, CONF_LONGITUDE, CONF_LOCATION}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry[NHCDataUpdateCoordinator],
) -> dict[str, Any]:
    """Return compact diagnostics without private location or raw payloads."""
    coordinator = getattr(entry, "runtime_data", None)
    diagnostics: dict[str, Any] = {
        "entry": {
            "version": entry.version,
            "minor_version": entry.minor_version,
            "data": async_redact_data(dict(entry.data), _TO_REDACT),
            "options": async_redact_data(dict(entry.options), _TO_REDACT),
        }
    }
    if coordinator is None:
        diagnostics["loaded"] = False
        return diagnostics
    diagnostics.update(
        {
            "loaded": True,
            "last_update_success": coordinator.last_update_success,
            "last_attempt": (
                coordinator.last_attempt.isoformat()
                if coordinator.last_attempt
                else None
            ),
            "last_success": (
                coordinator.last_success.isoformat()
                if coordinator.last_success
                else None
            ),
            "data": coordinator.data.as_diagnostics(),
        }
    )
    return diagnostics

