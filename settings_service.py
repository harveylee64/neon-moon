"""Read and write the user's saved Neon Moon settings and cache."""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path
from typing import Any

from models import LocationData, LunarData, WeatherData


class SettingsService:
    """Manage the JSON file used for location settings and cached data."""

    def __init__(self) -> None:
        """Create the service and determine the settings directory."""
        self.settings_directory = self._get_settings_directory()
        self.settings_path = self.settings_directory / "settings.json"

    def _get_settings_directory(self) -> Path:
        """Return a conventional per-user settings directory for the OS."""
        operating_system = platform.system()

        if operating_system == "Windows":
            base_directory = Path(
                os.getenv(
                    "APPDATA",
                    Path.home() / "AppData" / "Roaming",
                )
            )
            return base_directory / "NeonMoon"

        if operating_system == "Darwin":
            return (
                Path.home()
                / "Library"
                / "Application Support"
                / "NeonMoon"
            )

        base_directory = Path(
            os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")
        )
        return base_directory / "neon_moon"

    def load_settings(self) -> dict[str, Any]:
        """Load settings, returning an empty dictionary on failure."""
        if not self.settings_path.exists():
            return {}

        try:
            with self.settings_path.open(
                "r",
                encoding="utf-8",
            ) as settings_file:
                loaded_settings = json.load(settings_file)

            if isinstance(loaded_settings, dict):
                return loaded_settings

        except (OSError, json.JSONDecodeError):
            return {}

        return {}

    def get_saved_zip_code(self) -> str | None:
        """Return a saved five-digit ZIP code when one is available."""
        saved_zip_code = self.load_settings().get("zip_code")

        if (
            isinstance(saved_zip_code, str)
            and len(saved_zip_code) == 5
            and saved_zip_code.isdigit()
        ):
            return saved_zip_code

        return None

    def get_saved_location(self) -> LocationData | None:
        """Return cached geocoding data when it is complete and valid."""
        saved_location = self.load_settings().get("location")

        if not isinstance(saved_location, dict):
            return None

        try:
            location = LocationData.from_dict(saved_location)
        except (KeyError, TypeError, ValueError):
            return None

        if len(location.zip_code) != 5 or not location.zip_code.isdigit():
            return None

        return location

    def get_cached_weather(
        self,
        location: LocationData | None,
    ) -> WeatherData | None:
        """Return cached weather only when it matches the current ZIP code."""
        if location is None:
            return None

        cache_record = self.load_settings().get("weather_cache")

        if not isinstance(cache_record, dict):
            return None

        if cache_record.get("zip_code") != location.zip_code:
            return None

        cached_data = cache_record.get("data")

        if not isinstance(cached_data, dict):
            return None

        try:
            return WeatherData.from_dict(cached_data)
        except (KeyError, TypeError, ValueError):
            return None

    def get_cached_lunar(
        self,
        location: LocationData | None,
    ) -> LunarData | None:
        """Return cached lunar data only for the current ZIP code."""
        if location is None:
            return None

        cache_record = self.load_settings().get("lunar_cache")

        if not isinstance(cache_record, dict):
            return None

        if cache_record.get("zip_code") != location.zip_code:
            return None

        cached_data = cache_record.get("data")

        if not isinstance(cached_data, dict):
            return None

        try:
            return LunarData.from_dict(cached_data)
        except (KeyError, TypeError, ValueError):
            return None

    def save_zip_code(self, zip_code: str) -> None:
        """Save only a ZIP code for compatibility with earlier versions."""
        settings = self.load_settings()
        settings["zip_code"] = zip_code
        self._write_settings(settings)

    def save_location(self, location: LocationData) -> None:
        """Save a verified location and clear cache from another ZIP code."""
        settings = self.load_settings()
        previous_zip_code = settings.get("zip_code")

        if previous_zip_code != location.zip_code:
            settings.pop("weather_cache", None)
            settings.pop("lunar_cache", None)

        settings["zip_code"] = location.zip_code
        settings["location"] = location.to_dict()
        self._write_settings(settings)

    def save_weather(
        self,
        location: LocationData,
        weather_data: WeatherData,
    ) -> None:
        """Cache the latest successful weather response."""
        settings = self.load_settings()
        settings["weather_cache"] = {
            "zip_code": location.zip_code,
            "data": weather_data.to_dict(),
        }
        self._write_settings(settings)

    def save_lunar(
        self,
        location: LocationData,
        lunar_data: LunarData,
    ) -> None:
        """Cache the latest successful lunar calculation."""
        settings = self.load_settings()
        settings["lunar_cache"] = {
            "zip_code": location.zip_code,
            "data": lunar_data.to_dict(),
        }
        self._write_settings(settings)

    def _write_settings(self, settings: dict[str, Any]) -> None:
        """Write settings atomically to reduce corruption risk."""
        self.settings_directory.mkdir(parents=True, exist_ok=True)
        temporary_path = self.settings_path.with_suffix(".tmp")

        with temporary_path.open(
            "w",
            encoding="utf-8",
        ) as settings_file:
            json.dump(settings, settings_file, indent=2)

        temporary_path.replace(self.settings_path)
