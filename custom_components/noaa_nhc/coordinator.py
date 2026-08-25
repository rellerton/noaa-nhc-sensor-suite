"""Data coordinator for the NOAA NHC Sensor Suite integration."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import NHCClient, NHCClientError
from .const import DOMAIN, UPDATE_INTERVAL
from .models import Basin, CoordinatorData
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
        self.last_attempt: datetime | None = None
        self.last_success: datetime | None = None

    async def _async_update_data(self) -> CoordinatorData:
        self.last_attempt = datetime.now(UTC)
        try:
            payload = await self.client.async_fetch_current_storms()
            data = parse_current_storms(
                payload,
                self.selected_basins,
                self.latitude,
                self.longitude,
                fetched_at=self.last_attempt,
            )
        except (NHCClientError, NHCParseError) as err:
            raise UpdateFailed(str(err)) from err
        self.last_success = self.last_attempt
        return data
