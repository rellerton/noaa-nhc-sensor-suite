"""Bundled dashboard-card registration tests."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.noaa_nhc.const import (
    CONF_BASINS,
    CONF_IMAGE_TYPE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    DEFAULT_IMAGE_TYPE,
    DOMAIN,
    FRONTEND_RESOURCE_URL,
    INTEGRATION_VERSION,
    USER_AGENT,
)


async def _resources(hass) -> ResourceStorageCollection:
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data["lovelace"].resources
    assert isinstance(resources, ResourceStorageCollection)
    await resources.async_get_info()
    return resources


async def _setup_integration(hass, load_fixture) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=DOMAIN,
        data={
            CONF_BASINS: ["al"],
            CONF_LATITUDE: 28.0,
            CONF_LONGITUDE: -81.0,
            CONF_IMAGE_TYPE: DEFAULT_IMAGE_TYPE,
        },
        version=2,
        minor_version=1,
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.noaa_nhc.api.NHCClient.async_fetch_current_storms",
        return_value=load_fixture("mixed_basins.json"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


def test_runtime_version_comes_from_manifest() -> None:
    manifest = json.loads(
        (Path(__file__).parents[1] / "custom_components/noaa_nhc/manifest.json")
        .read_text(encoding="utf-8")
    )
    assert manifest["version"] == INTEGRATION_VERSION
    assert f"/{manifest['version']} " in USER_AGENT


async def test_fresh_install_registers_bundled_card(hass, load_fixture) -> None:
    resources = await _resources(hass)
    await _setup_integration(hass, load_fixture)

    matches = [
        item
        for item in resources.async_items()
        if item["url"].partition("?")[0] == FRONTEND_RESOURCE_URL
    ]
    assert matches == [
        {
            "id": matches[0]["id"],
            "type": "module",
            "url": f"{FRONTEND_RESOURCE_URL}?v={INTEGRATION_VERSION}",
        }
    ]


async def test_upgrade_migrates_legacy_hacs_resource(hass, load_fixture) -> None:
    resources = await _resources(hass)
    legacy = await resources.async_create_item(
        {
            "res_type": "module",
            "url": (
                "/hacsfiles/lovelace-noaa-nhc-card/noaa-nhc-card.js"
                "?hacstag=123"
            ),
        }
    )

    await _setup_integration(hass, load_fixture)

    matches = [
        item
        for item in resources.async_items()
        if "noaa-nhc-card.js" in item["url"]
    ]
    assert matches == [
        {
            "id": legacy["id"],
            "type": "module",
            "url": f"{FRONTEND_RESOURCE_URL}?v={INTEGRATION_VERSION}",
        }
    ]
