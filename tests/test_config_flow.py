"""Config and options flow tests."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.data_entry_flow import FlowResultType

from custom_components.noaa_nhc.config_flow import _normalize
from custom_components.noaa_nhc.const import (
    CONF_BASINS,
    CONF_IMAGE_TYPE,
    CONF_LOCATION,
    DEFAULT_IMAGE_TYPE,
    DOMAIN,
    IMAGE_TYPE_WIND_FIELD,
)


async def test_user_flow_multi_basin(hass) -> None:
    with patch(
        "custom_components.noaa_nhc.config_flow.NHCClient.async_fetch_current_storms",
        return_value={"activeStorms": []},
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] is FlowResultType.FORM
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_BASINS: ["al", "ep"],
                CONF_LOCATION: {"latitude": 28.0, "longitude": -81.0},
            },
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        CONF_BASINS: ["al", "ep"],
        CONF_LATITUDE: 28.0,
        CONF_LONGITUDE: -81.0,
        CONF_IMAGE_TYPE: DEFAULT_IMAGE_TYPE,
    }


async def test_user_flow_rejects_connection_failure(hass) -> None:
    from custom_components.noaa_nhc.api import NHCClientError

    with patch(
        "custom_components.noaa_nhc.config_flow.NHCClient.async_fetch_current_storms",
        side_effect=NHCClientError("timeout"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_BASINS: ["al"],
                CONF_LOCATION: {"latitude": 28.0, "longitude": -81.0},
            },
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_user_flow_requires_a_basin(hass) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_BASINS: [],
            CONF_LOCATION: {"latitude": 28.0, "longitude": -81.0},
        },
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_config"}


def test_image_type_is_an_options_contract() -> None:
    normalized = _normalize(
        {
            CONF_BASINS: ["ep"],
            CONF_LOCATION: {"latitude": 20.0, "longitude": -120.0},
            CONF_IMAGE_TYPE: IMAGE_TYPE_WIND_FIELD,
        }
    )
    assert normalized[CONF_IMAGE_TYPE] == IMAGE_TYPE_WIND_FIELD
