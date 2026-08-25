"""Data coordinator for the NOAA NHC Sensor Suite integration."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .alerts import NWSAlertParseError, parse_tropical_alerts
from .api import NHCClient, NHCClientError
from .const import DOMAIN, OUTLOOK_IMAGE_URLS, UPDATE_INTERVAL
from .imagery import NHCImageCache, NHCOutlookImageCache
from .models import AlertRecord, Basin, BasinOutlook, CoordinatorData, SourceStatus
from .outlook import NHCOutlookParseError, parse_basin_outlook
from .parser import NHCParseError, parse_current_storms

_LOGGER = logging.getLogger(__name__)


class NHCDataUpdateCoordinator(DataUpdateCoordinator[CoordinatorData]):
    """Fetch and normalize all configured basin data once per interval."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: NHCClient,
        selected_basins: frozenset[Basin],
        latitude: float,
        longitude: float,
        image_type: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client
        self.selected_basins = selected_basins
        self.latitude = latitude
        self.longitude = longitude
        self.image_cache = NHCImageCache(client, image_type)
        self.outlook_image_cache = NHCOutlookImageCache(client)
        self.last_attempt: datetime | None = None
        self.last_success: datetime | None = None
        self.alerts_last_success: datetime | None = None
        self._last_good_alerts: tuple[AlertRecord, ...] | None = None
        self._last_good_outlooks: dict[Basin, BasinOutlook] = {}

    async def _async_fetch_outlooks(self) -> dict[Basin, BasinOutlook]:
        """Fetch selected basin outlooks with independent last-good semantics."""
        basins = sorted(self.selected_basins, key=lambda item: item.value)
        results = await asyncio.gather(
            *(self.client.async_fetch_outlook(basin.value) for basin in basins),
            return_exceptions=True,
        )
        outlooks: dict[Basin, BasinOutlook] = {}
        for basin, result in zip(basins, results, strict=True):
            try:
                if isinstance(result, BaseException):
                    raise result
                outlook = parse_basin_outlook(result, basin)
            except (NHCClientError, NHCOutlookParseError):
                previous = self._last_good_outlooks.get(basin)
                outlooks[basin] = (
                    replace(previous, source_status=SourceStatus.STALE)
                    if previous
                    else BasinOutlook(
                        image_url=OUTLOOK_IMAGE_URLS[basin.value],
                        source_status=SourceStatus.UNAVAILABLE,
                    )
                )
            else:
                self._last_good_outlooks[basin] = outlook
                outlooks[basin] = outlook
        return outlooks

    async def _async_update_data(self) -> CoordinatorData:
        self.last_attempt = datetime.now(UTC)
        outlooks = await self._async_fetch_outlooks()
        alert_status = SourceStatus.FRESH
        try:
            alert_payload = await self.client.async_fetch_point_alerts(
                self.latitude, self.longitude
            )
            alerts = parse_tropical_alerts(alert_payload)
        except (NHCClientError, NWSAlertParseError):
            if self._last_good_alerts is None:
                alerts = ()
                alert_status = SourceStatus.UNAVAILABLE
            else:
                alerts = self._last_good_alerts
                alert_status = SourceStatus.STALE
        else:
            self._last_good_alerts = alerts
            self.alerts_last_success = self.last_attempt

        try:
            storm_payload = await self.client.async_fetch_current_storms()
            data = parse_current_storms(
                storm_payload,
                self.selected_basins,
                self.latitude,
                self.longitude,
                fetched_at=self.last_attempt,
            )
        except (NHCClientError, NHCParseError) as err:
            if self.data is None:
                raise UpdateFailed(str(err)) from err
            return replace(
                self.data,
                fetched_at=self.last_attempt,
                storm_source_status=SourceStatus.STALE,
                alerts=alerts,
                alert_source_status=alert_status,
                alerts_last_success=self.alerts_last_success,
                outlooks_by_basin=outlooks,
            )
        self.last_success = self.last_attempt
        self.image_cache.prune(data.storm_ids)
        return replace(
            data,
            storm_source_status=SourceStatus.FRESH,
            alerts=alerts,
            alert_source_status=alert_status,
            alerts_last_success=self.alerts_last_success,
            outlooks_by_basin=outlooks,
        )
