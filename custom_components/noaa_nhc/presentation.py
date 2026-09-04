"""Versioned, privacy-conscious presentation contract for optional frontends."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .api import NHCClientError
from .const import (
    DOMAIN,
    IMAGE_SIGNED_URL_TTL,
    INTEGRATION_VERSION,
    OUTLOOK_PAGE_URLS,
    PRESENTATION_CONTRACT_VERSION,
)
from .coordinator import NHCDataUpdateCoordinator
from .imagery import NHCImageError
from .models import Basin, SourceStatus, StormRecord
from .season import season_status


def _coordinator(hass: HomeAssistant) -> NHCDataUpdateCoordinator | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        runtime_data = getattr(entry, "runtime_data", None)
        if isinstance(runtime_data, NHCDataUpdateCoordinator):
            return runtime_data
    return None


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _classification_severity(storm: StormRecord) -> str:
    if storm.classification == "HU":
        return "danger"
    if storm.classification in {"TS", "STS", "SS", "TY"}:
        return "warning"
    if storm.classification in {"TD", "STD", "SD", "PC"}:
        return "watch"
    return "neutral"


def _storm_payload(
    hass: HomeAssistant,
    coordinator: NHCDataUpdateCoordinator,
    storm: StormRecord,
    now: datetime,
) -> dict[str, Any]:
    image_path = f"/api/{DOMAIN}/v1/storms/{storm.storm_id}/image"
    image_cache = coordinator.image_cache.info(storm.storm_id)
    return {
        "id": storm.storm_id,
        "basin": storm.basin.value,
        "name": storm.name,
        "classification": {
            "code": storm.classification,
            "label": storm.classification_name,
            "severity": _classification_severity(storm),
        },
        "wind_kt": storm.wind_kt,
        "pressure_hpa": storm.pressure_hpa,
        "distance_km": storm.distance_km,
        "bearing_degrees": storm.bearing_degrees,
        "movement": {
            "direction_degrees": storm.movement_direction,
            "speed_mph": storm.movement_speed_mph,
        },
        "advisory": {
            "number": storm.advisory_number,
            "issued_at": _iso(storm.advisory_time),
            "age_seconds": (
                max(0, int((now - storm.advisory_time).total_seconds()))
                if storm.advisory_time
                else None
            ),
            "links": {
                "public_advisory": storm.links.public_advisory,
                "forecast_discussion": storm.links.forecast_discussion,
                "forecast_graphics": storm.links.forecast_graphics,
            },
        },
        "image": (
            {
                "type": coordinator.image_cache.image_type,
                "url": async_sign_path(hass, image_path, IMAGE_SIGNED_URL_TTL),
                "cached_at": _iso(image_cache.fetched_at) if image_cache else None,
                "stale": image_cache.stale if image_cache else False,
            }
            if storm.links.forecast_graphics
            else None
        ),
    }


def build_presentation_payload(
    hass: HomeAssistant, coordinator: NHCDataUpdateCoordinator
) -> dict[str, Any]:
    """Build bounded contract v1 without entity IDs or private coordinates."""
    now = datetime.now(UTC)
    data = coordinator.data
    storm_age = (
        max(0, int((now - coordinator.last_success).total_seconds()))
        if coordinator.last_success
        else None
    )
    if data.alert_source_status is SourceStatus.FRESH:
        alert_state = "active" if data.alerts else "clear"
    else:
        alert_state = data.alert_source_status.value

    basins = []
    for basin in sorted(data.selected_basins, key=lambda item: item.value):
        storms = data.storms_for(basin)
        outlook = data.outlook_for(basin)
        outlook_image_path = f"/api/{DOMAIN}/v1/basins/{basin.value}/outlook-image"
        outlook_image_cache = coordinator.outlook_image_cache.info(basin)
        with_distance = [storm for storm in storms if storm.distance_km is not None]
        nearest = (
            min(with_distance, key=lambda storm: storm.distance_km or 0)
            if with_distance
            else None
        )
        season = season_status(basin, dt_util.now().date())
        basins.append(
            {
                "id": basin.value,
                "name": basin.title,
                "active_count": len(storms),
                "has_activity": bool(storms),
                "nearest_storm_id": nearest.storm_id if nearest else None,
                "season": {
                    "in_season": season.in_season,
                    "start": season.start.isoformat(),
                    "end": season.end.isoformat(),
                    "next_transition": season.next_transition.isoformat(),
                    "next_transition_type": season.next_transition_type,
                },
                "outlook": {
                    "source_status": outlook.source_status.value,
                    "area_count": len(outlook.areas),
                    "has_potential": bool(outlook.areas),
                    "issued_at": _iso(outlook.issued_at),
                    "official_url": OUTLOOK_PAGE_URLS[basin.value],
                    "image": (
                        {
                            "url": async_sign_path(
                                hass, outlook_image_path, IMAGE_SIGNED_URL_TTL
                            ),
                            "cached_at": (
                                _iso(outlook_image_cache.fetched_at)
                                if outlook_image_cache
                                else None
                            ),
                            "stale": (
                                outlook_image_cache.stale
                                if outlook_image_cache
                                else False
                            ),
                        }
                        if outlook.image_url
                        else None
                    ),
                    "areas": [
                        {
                            "id": area.area_id,
                            "probability_7d": area.probability,
                            "risk_level": area.risk_level,
                            "location": area.location,
                        }
                        for area in outlook.areas
                    ],
                },
            }
        )

    return {
        "contract_version": PRESENTATION_CONTRACT_VERSION,
        "integration_version": INTEGRATION_VERSION,
        "generated_at": now.isoformat(),
        "freshness": {
            "storm_source_status": data.storm_source_status.value,
            "storm_data_age_seconds": storm_age,
            "storm_last_attempt": _iso(coordinator.last_attempt),
            "storm_last_success": _iso(coordinator.last_success),
            "source_updated_at": _iso(data.source_updated_at),
            "alert_source_status": data.alert_source_status.value,
            "alert_last_success": _iso(data.alerts_last_success),
        },
        "basins": basins,
        "storms": [
            _storm_payload(hass, coordinator, storm, now) for storm in data.storms
        ],
        "local_alerts": {
            "state": alert_state,
            "count": len(data.alerts),
            "types": sorted({alert.event for alert in data.alerts}),
            "alerts": [
                {
                    "identifier": alert.identifier,
                    "event": alert.event,
                    "severity": alert.severity,
                    "effective": _iso(alert.effective),
                    "expires": _iso(alert.expires),
                    "url": alert.url,
                    "affected_area": alert.area,
                }
                for alert in data.alerts
            ],
        },
        "semantics": {
            "basin_activity_is_local_alert": False,
            "proximity_is_local_alert": False,
            "potential_area_is_active_storm": False,
            "local_alert_source": (
                "NWS active alerts point-filtered to the configured "
                "reference location"
            ),
        },
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/presentation"}
)
@websocket_api.async_response
async def websocket_presentation(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return presentation contract v1 to an authenticated frontend."""
    coordinator = _coordinator(hass)
    if coordinator is None or coordinator.data is None:
        connection.send_error(msg["id"], "not_loaded", "NOAA NHC is not loaded")
        return
    connection.send_result(msg["id"], build_presentation_payload(hass, coordinator))


class NHCStormImageView(HomeAssistantView):
    """Authenticated, on-demand endpoint for a bounded cached official graphic."""

    url = f"/api/{DOMAIN}/v1/storms/{{storm_id}}/image"
    name = f"api:{DOMAIN}:storm_image"
    requires_auth = True

    async def get(
        self, request: web.Request, storm_id: str
    ) -> web.Response:
        """Serve a current or explicitly last-good official image."""
        hass: HomeAssistant = request.app["hass"]
        coordinator = _coordinator(hass)
        if coordinator is None or coordinator.data is None:
            raise web.HTTPServiceUnavailable()
        storm = coordinator.data.storm(storm_id.lower())
        if storm is None:
            raise web.HTTPNotFound()
        try:
            cached = await coordinator.image_cache.async_get(storm)
        except (NHCClientError, NHCImageError) as err:
            raise web.HTTPNotFound(text=str(err)) from err
        return web.Response(
            body=cached.content,
            content_type=cached.content_type,
            headers={
                "Cache-Control": "private, max-age=300",
                "X-NOAA-NHC-Stale": str(cached.stale).lower(),
            },
        )


class NHCBasinOutlookImageView(HomeAssistantView):
    """Authenticated on-demand endpoint for a cached official outlook graphic."""

    url = f"/api/{DOMAIN}/v1/basins/{{basin_id}}/outlook-image"
    name = f"api:{DOMAIN}:basin_outlook_image"
    requires_auth = True

    async def get(self, request: web.Request, basin_id: str) -> web.Response:
        """Serve the configured basin's current or last-good outlook image."""
        hass: HomeAssistant = request.app["hass"]
        coordinator = _coordinator(hass)
        if coordinator is None or coordinator.data is None:
            raise web.HTTPServiceUnavailable()
        try:
            basin = Basin(basin_id.lower())
        except ValueError as err:
            raise web.HTTPNotFound() from err
        if basin not in coordinator.selected_basins:
            raise web.HTTPNotFound()
        outlook = coordinator.data.outlook_for(basin)
        try:
            cached = await coordinator.outlook_image_cache.async_get(basin, outlook)
        except (NHCClientError, NHCImageError) as err:
            raise web.HTTPNotFound(text=str(err)) from err
        return web.Response(
            body=cached.content,
            content_type=cached.content_type,
            headers={
                "Cache-Control": "private, max-age=300",
                "X-NOAA-NHC-Stale": str(cached.stale).lower(),
            },
        )


def async_register_presentation(hass: HomeAssistant) -> None:
    """Register the versioned command and image endpoint once."""
    websocket_api.async_register_command(hass, websocket_presentation)
    hass.http.register_view(NHCStormImageView)
    hass.http.register_view(NHCBasinOutlookImageView)
