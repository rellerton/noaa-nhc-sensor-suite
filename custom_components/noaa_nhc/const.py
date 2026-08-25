"""Constants for the NOAA NHC Sensor Suite integration."""

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "noaa_nhc"
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

CONF_BASINS = "basins"
CONF_LOCATION = "location"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"

DEFAULT_BASINS = ["al"]
SUPPORTED_BASINS = ("al", "ep", "cp")

CURRENT_STORMS_URL = "https://www.nhc.noaa.gov/CurrentStorms.json"
REQUEST_TIMEOUT_SECONDS = 20
UPDATE_INTERVAL = timedelta(minutes=30)
USER_AGENT = "NOAA-NHC-Sensor-Suite/0.1 Home-Assistant"

ATTR_OFFICIAL_ID = "official_id"
ATTR_ADVISORY_NUMBER = "advisory_number"
ATTR_LATITUDE = "latitude"
ATTR_LONGITUDE = "longitude"
ATTR_MOVEMENT_DIRECTION = "movement_direction"
ATTR_PUBLIC_ADVISORY_URL = "public_advisory_url"
ATTR_FORECAST_DISCUSSION_URL = "forecast_discussion_url"
ATTR_FORECAST_GRAPHICS_URL = "forecast_graphics_url"
