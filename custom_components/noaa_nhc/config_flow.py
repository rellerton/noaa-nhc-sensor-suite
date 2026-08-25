"""Config and options flows for NOAA NHC Sensor Suite."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import NHCClient, NHCClientError
from .const import (
    CONF_BASINS,
    CONF_IMAGE_TYPE,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    DEFAULT_BASINS,
    DEFAULT_IMAGE_TYPE,
    DOMAIN,
    SUPPORTED_BASINS,
    SUPPORTED_IMAGE_TYPES,
)
from .models import Basin
from .parser import NHCParseError, parse_current_storms

_BASIN_OPTIONS = [
    {"value": Basin.ATLANTIC.value, "label": "Atlantic"},
    {"value": Basin.EASTERN_PACIFIC.value, "label": "Eastern Pacific"},
    {"value": Basin.CENTRAL_PACIFIC.value, "label": "Central Pacific"},
]

_IMAGE_OPTIONS = [
    {"value": "forecast_cone", "label": "Forecast cone"},
    {
        "value": "cone_watches_warnings",
        "label": "Cone with watches/warnings",
    },
    {"value": "wind_field", "label": "Current wind field"},
]


def _schema(hass, values: dict[str, Any]) -> vol.Schema:
    location = values.get(CONF_LOCATION) or {
        "latitude": values.get(CONF_LATITUDE, hass.config.latitude),
        "longitude": values.get(CONF_LONGITUDE, hass.config.longitude),
    }
    basins = values.get(CONF_BASINS, DEFAULT_BASINS)
    image_type = values.get(CONF_IMAGE_TYPE, DEFAULT_IMAGE_TYPE)
    return vol.Schema(
        {
            vol.Required(CONF_BASINS, default=basins): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_BASIN_OPTIONS,
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
            vol.Required(CONF_LOCATION, default=location): selector.LocationSelector(),
            vol.Required(CONF_IMAGE_TYPE, default=image_type): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_IMAGE_OPTIONS,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


def _normalize(user_input: dict[str, Any]) -> dict[str, Any]:
    basins = sorted(
        {
            str(value).lower()
            for value in user_input.get(CONF_BASINS, [])
            if str(value).lower() in SUPPORTED_BASINS
        }
    )
    if not basins:
        raise vol.Invalid("At least one basin must be selected")
    location = user_input.get(CONF_LOCATION) or {}
    image_type = str(user_input.get(CONF_IMAGE_TYPE, DEFAULT_IMAGE_TYPE))
    if image_type not in SUPPORTED_IMAGE_TYPES:
        raise vol.Invalid("Unsupported image type")
    return {
        CONF_BASINS: basins,
        CONF_LATITUDE: float(location["latitude"]),
        CONF_LONGITUDE: float(location["longitude"]),
        CONF_IMAGE_TYPE: image_type,
    }


class NOAANHCConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle initial configuration."""

    VERSION = 2
    MINOR_VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the single integration entry."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                normalized = _normalize(user_input)
                payload = await NHCClient(
                    async_get_clientsession(self.hass)
                ).async_fetch_current_storms()
                parse_current_storms(
                    payload,
                    frozenset(Basin(value) for value in normalized[CONF_BASINS]),
                    normalized[CONF_LATITUDE],
                    normalized[CONF_LONGITUDE],
                )
            except (NHCClientError, NHCParseError):
                errors["base"] = "cannot_connect"
            except (KeyError, TypeError, ValueError, vol.Invalid):
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(
                    title="NOAA NHC Sensor Suite", data=normalized
                )
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(self.hass, user_input or {}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow."""
        return NOAANHCOptionsFlow()


class NOAANHCOptionsFlow(OptionsFlowWithReload):
    """Edit basins and distance-reference location."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage integration options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                normalized = _normalize(user_input)
            except (KeyError, TypeError, ValueError, vol.Invalid):
                errors["base"] = "invalid_config"
            else:
                return self.async_create_entry(title="", data=normalized)

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(self.hass, user_input or current),
            errors=errors,
        )
