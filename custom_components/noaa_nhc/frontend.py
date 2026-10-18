"""Serve and register the bundled NOAA NHC dashboard card."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant

from .const import (
    FRONTEND_RESOURCE_URL,
    FRONTEND_URL_BASE,
    INTEGRATION_VERSION,
    LEGACY_FRONTEND_RESOURCE_PREFIXES,
)

_LOGGER = logging.getLogger(__name__)
_WWW_PATH = Path(__file__).parent / "www"


def _path_without_query(url: str) -> str:
    """Return a resource URL without its cache-busting query string."""
    return url.partition("?")[0]


def _versioned_resource_url() -> str:
    """Return the canonical cache-busted card resource URL."""
    return f"{FRONTEND_RESOURCE_URL}?v={INTEGRATION_VERSION}"


async def _async_register_resource(hass: HomeAssistant) -> None:
    """Create, update, or migrate the storage-mode Lovelace resource."""
    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    if not isinstance(resources, ResourceStorageCollection):
        _LOGGER.debug(
            "Lovelace resources are not storage-managed; add %s manually",
            _versioned_resource_url(),
        )
        return

    await resources.async_get_info()
    canonical: list[dict[str, Any]] = []
    legacy: list[dict[str, Any]] = []
    for resource in resources.async_items():
        resource_path = _path_without_query(str(resource.get("url", "")))
        if resource_path == FRONTEND_RESOURCE_URL:
            canonical.append(resource)
        elif resource_path in LEGACY_FRONTEND_RESOURCE_PREFIXES:
            legacy.append(resource)

    target_url = _versioned_resource_url()
    retained = canonical[0] if canonical else legacy[0] if legacy else None
    if retained is None:
        await resources.async_create_item(
            {"res_type": "module", "url": target_url}
        )
    elif retained.get("url") != target_url or retained.get("type") != "module":
        await resources.async_update_item(
            retained["id"], {"res_type": "module", "url": target_url}
        )

    for duplicate in [*canonical, *legacy]:
        if retained is not None and duplicate["id"] == retained["id"]:
            continue
        await resources.async_delete_item(duplicate["id"])


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Expose the bundled card and register it for storage-mode dashboards."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL_BASE, str(_WWW_PATH), True)]
    )
    await _async_register_resource(hass)
