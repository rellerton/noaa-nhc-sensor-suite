"""Constants for the NOAA NHC Sensor Suite integration."""

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "noaa_nhc"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

PRESENTATION_CONTRACT_VERSION = 1
INTEGRATION_VERSION = "0.3.6"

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
USER_AGENT = "NOAA-NHC-Sensor-Suite/0.3.6 Home-Assistant"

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
