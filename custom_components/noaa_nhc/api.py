"""HTTP client for official NOAA/NHC products."""

from __future__ import annotations

from typing import Any

import aiohttp

from .const import CURRENT_STORMS_URL, REQUEST_TIMEOUT_SECONDS, USER_AGENT


class NHCClientError(Exception):
    """Raised when an official NHC product cannot be retrieved."""


class NHCClient:
    """Small async client using Home Assistant's shared HTTP session."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def async_fetch_current_storms(self) -> dict[str, Any]:
        """Fetch the current tropical-cyclone summary."""
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
        try:
            async with self._session.get(
                CURRENT_STORMS_URL,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=timeout,
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise NHCClientError(
                f"Unable to retrieve NHC current storms: {err}"
            ) from err
        if not isinstance(data, dict):
            raise NHCClientError("NHC current-storms response was not an object")
        return data
