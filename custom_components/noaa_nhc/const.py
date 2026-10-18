"""Constants for the NOAA NHC Sensor Suite integration."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Final

from homeassistant.const import Platform

DOMAIN = "noaa_nhc"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

PRESENTATION_CONTRACT_VERSION = 1
_MANIFEST_PATH = Path(__file__).with_name("manifest.json")
INTEGRATION_VERSION: Final = str(
    json.loads(_MANIFEST_PATH.read_text(encoding="utf-8"))["version"]
)

CONF_BASINS = "basins"
CONF_LOCATION = "location"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_IMAGE_TYPE = "image_type"

DEFAULT_BASINS = ["al"]
SUPPORTED_BASINS = ("al", "ep", "cp")

CURRENT_STORMS_URL = "https://www.nhc.noaa.gov/CurrentStorms.json"
NWS_ALERTS_URL = "https://api.weather.gov/alerts/active"
OUTLOOK_URLS = {
    "al": "https://www.nhc.noaa.gov/xgtwo/xgtwo_atl.json",
    "ep": "https://www.nhc.noaa.gov/xgtwo/xgtwo_pac.json",
    "cp": "https://www.nhc.noaa.gov/xgtwo/xgtwo_cpac.json",
}
OUTLOOK_IMAGE_URLS = {
    "al": "https://www.nhc.noaa.gov/xgtwo/xgtwo_atl_7d0.png",
    "ep": "https://www.nhc.noaa.gov/xgtwo/xgtwo_pac_7d0.png",
    "cp": "https://www.nhc.noaa.gov/xgtwo/xgtwo_cpac_7d0.png",
}
OUTLOOK_PAGE_URLS = {
    "al": "https://www.nhc.noaa.gov/gtwo.php?basin=atlc&fdays=7",
    "ep": "https://www.nhc.noaa.gov/gtwo.php?basin=epac&fdays=7",
    "cp": "https://www.nhc.noaa.gov/gtwo.php?basin=cpac&fdays=7",
}
HURRICANE_SEASON_SOURCE_URL = "https://www.nhc.noaa.gov/aboutgloss.shtml"
REQUEST_TIMEOUT_SECONDS = 20
UPDATE_INTERVAL = timedelta(minutes=30)
USER_AGENT = f"NOAA-NHC-Sensor-Suite/{INTEGRATION_VERSION} Home-Assistant"

FRONTEND_URL_BASE = f"/api/{DOMAIN}/frontend"
FRONTEND_CARD_FILENAME = "noaa-nhc-card.js"
FRONTEND_RESOURCE_URL = f"{FRONTEND_URL_BASE}/{FRONTEND_CARD_FILENAME}"
LEGACY_FRONTEND_RESOURCE_PREFIXES = (
    "/hacsfiles/lovelace-noaa-nhc-card/noaa-nhc-card.js",
    "/local/noaa-nhc-card.js",
)

IMAGE_TYPE_FORECAST_CONE = "forecast_cone"
IMAGE_TYPE_CONE_WATCHES_WARNINGS = "cone_watches_warnings"
IMAGE_TYPE_WIND_FIELD = "wind_field"
DEFAULT_IMAGE_TYPE = IMAGE_TYPE_FORECAST_CONE
SUPPORTED_IMAGE_TYPES = (
    IMAGE_TYPE_FORECAST_CONE,
    IMAGE_TYPE_CONE_WATCHES_WARNINGS,
    IMAGE_TYPE_WIND_FIELD,
)
IMAGE_CACHE_TTL = timedelta(minutes=30)
IMAGE_SIGNED_URL_TTL = timedelta(minutes=10)
MAX_IMAGE_BYTES = 6 * 1024 * 1024

ATTR_OFFICIAL_ID = "official_id"
ATTR_ADVISORY_NUMBER = "advisory_number"
ATTR_STORM_LATITUDE = "storm_latitude"
ATTR_STORM_LONGITUDE = "storm_longitude"
ATTR_MOVEMENT_DIRECTION = "movement_direction"
ATTR_PUBLIC_ADVISORY_URL = "public_advisory_url"
ATTR_FORECAST_DISCUSSION_URL = "forecast_discussion_url"
ATTR_FORECAST_GRAPHICS_URL = "forecast_graphics_url"
