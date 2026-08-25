"""HTTP client for official NOAA/NHC products."""

from __future__ import annotations

from typing import Any

import aiohttp

from .const import (
    CURRENT_STORMS_URL,
    NWS_ALERTS_URL,
    OUTLOOK_URLS,
    REQUEST_TIMEOUT_SECONDS,
    USER_AGENT,
)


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

    async def async_fetch_point_alerts(
        self, latitude: float, longitude: float
    ) -> dict[str, Any]:
        """Fetch NWS active alerts already filtered to the reference point."""
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
        try:
            async with self._session.get(
                NWS_ALERTS_URL,
                params={"point": f"{latitude:.4f},{longitude:.4f}"},
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/geo+json",
                },
                timeout=timeout,
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise NHCClientError(f"Unable to retrieve NWS point alerts: {err}") from err
        if not isinstance(data, dict):
            raise NHCClientError("NWS point-alert response was not an object")
        return data

    async def async_fetch_outlook(self, basin: str) -> dict[str, Any]:
        """Fetch one official basin Graphical Tropical Weather Outlook JSON."""
        url = OUTLOOK_URLS[basin]
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
        try:
            async with self._session.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                timeout=timeout,
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise NHCClientError(
                f"Unable to retrieve NHC {basin} outlook: {err}"
            ) from err
        if not isinstance(data, dict):
            raise NHCClientError("NHC basin-outlook response was not an object")
        return data

    async def async_fetch_text(self, url: str) -> str:
        """Fetch a small official NHC HTML page for image discovery."""
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
        try:
            async with self._session.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
                timeout=timeout,
            ) as response:
                response.raise_for_status()
                return await response.text()
        except (aiohttp.ClientError, TimeoutError, UnicodeError) as err:
            raise NHCClientError(
                f"Unable to retrieve NHC graphics page: {err}"
            ) from err

    async def async_fetch_image(self, url: str, max_bytes: int) -> tuple[bytes, str]:
        """Fetch one bounded official image."""
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
        try:
            async with self._session.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "image/*"},
                timeout=timeout,
            ) as response:
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").split(";", 1)[0]
                if content_type not in {"image/png", "image/jpeg", "image/gif"}:
                    raise NHCClientError(
                        "NHC graphics response was not a supported image"
                    )
                if response.content_length and response.content_length > max_bytes:
                    raise NHCClientError(
                        "NHC graphics response exceeded the size limit"
                    )
                content = await response.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise NHCClientError(f"Unable to retrieve NHC graphic: {err}") from err
        if len(content) > max_bytes:
            raise NHCClientError("NHC graphics response exceeded the size limit")
        return content, content_type
