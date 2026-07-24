"""Named constants used throughout Neon Moon."""

from pathlib import Path

APP_NAME = "Neon Moon"
APP_VERSION = "1.2.1"

WINDOW_WIDTH = 980
WINDOW_HEIGHT = 980
MIN_WINDOW_WIDTH = 760
MIN_WINDOW_HEIGHT = 720

# Keep the dashboard from stretching excessively on wide monitors.
CONTENT_MAX_WIDTH = 1180
CONTENT_MIN_SIDE_PADDING = 24

PROJECT_DIRECTORY = Path(__file__).resolve().parent
ASSETS_DIRECTORY = PROJECT_DIRECTORY / "assets"
MOON_ASSETS_DIRECTORY = ASSETS_DIRECTORY / "moon_phases"
BACKGROUND_ASSETS_DIRECTORY = ASSETS_DIRECTORY / "backgrounds"

BACKGROUND_IMAGE_PATH = BACKGROUND_ASSETS_DIRECTORY / "brick_texture.png"
PHASE_PREVIEW_PATH = ASSETS_DIRECTORY / "moon_phase_preview.png"
ASSET_MANIFEST_PATH = ASSETS_DIRECTORY / "asset_version.txt"
ASSET_VERSION = "1.2.0"

DEFAULT_COUNTRY = "US"
ZIP_CODE_LENGTH = 5

# Web services used by the application.
GEOCODING_API_BASE_URL = "https://api.zippopotam.us"
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 12

# Automatic refresh intervals.
WEATHER_REFRESH_INTERVAL_MILLISECONDS = 30 * 60 * 1000
LUNAR_REFRESH_INTERVAL_MILLISECONDS = 3 * 60 * 60 * 1000
RETRY_REFRESH_INTERVAL_MILLISECONDS = 60 * 1000
CLOCK_REFRESH_INTERVAL_MILLISECONDS = 1000

# GUI colors inspired by the approved neon mock-up.
COLOR_BACKGROUND = "#050814"
COLOR_PANEL = "#090D1C"
COLOR_PANEL_ALT = "#0C1224"
COLOR_CYAN = "#39D9FF"
COLOR_BLUE = "#5A86FF"
COLOR_PINK = "#FF66D9"
COLOR_PURPLE = "#B86CFF"
COLOR_WHITE = "#F4F7FF"
COLOR_MUTED = "#9AA7C4"
COLOR_SUCCESS = "#66F2C2"
COLOR_WARNING = "#FFC76A"
COLOR_ERROR = "#FF6F91"
COLOR_SCROLLBAR = "#171C35"
COLOR_SCROLLBAR_HOVER = "#2A3151"

FONT_FAMILY = "DejaVu Sans"
FONT_FAMILY_CONDENSED = "DejaVu Sans Condensed"

# WMO weather interpretation codes returned by Open-Meteo.
WEATHER_DESCRIPTIONS = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime Fog",
    51: "Light Drizzle",
    53: "Drizzle",
    55: "Heavy Drizzle",
    56: "Freezing Drizzle",
    57: "Heavy Freezing Drizzle",
    61: "Light Rain",
    63: "Rain",
    65: "Heavy Rain",
    66: "Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Light Snow",
    73: "Snow",
    75: "Heavy Snow",
    77: "Snow Grains",
    80: "Light Rain Showers",
    81: "Rain Showers",
    82: "Heavy Rain Showers",
    85: "Light Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm with Hail",
    99: "Severe Thunderstorm with Hail",
}

PHASE_ASSET_FILENAMES = {
    "new_moon": "new_moon.png",
    "waxing_crescent": "waxing_crescent.png",
    "first_quarter": "first_quarter.png",
    "waxing_gibbous": "waxing_gibbous.png",
    "full_moon": "full_moon.png",
    "waning_gibbous": "waning_gibbous.png",
    "last_quarter": "last_quarter.png",
    "waning_crescent": "waning_crescent.png",
}
