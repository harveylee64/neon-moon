"""Retrieve and validate live weather data for Neon Moon."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from constants import (
    APP_NAME,
    APP_VERSION,
    REQUEST_TIMEOUT_SECONDS,
    WEATHER_API_URL,
    WEATHER_DESCRIPTIONS,
)
from models import LocationData, WeatherData


class WeatherServiceError(RuntimeError):
    """Raised when live weather cannot be retrieved or interpreted."""


class WeatherService:
    """Retrieve current conditions from the Open-Meteo weather endpoint."""

    def get_current_weather(
        self,
        location: LocationData,
    ) -> WeatherData:
        """Return current weather for a verified geographic location."""
        parameters = {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "current": (
                "temperature_2m,"
                "apparent_temperature,"
                "relative_humidity_2m,"
                "weather_code,"
                "is_day"
            ),
            "temperature_unit": "fahrenheit",
            "timezone": "auto",
            "forecast_days": 1,
        }

        headers = {
            "User-Agent": f"{APP_NAME}/{APP_VERSION}",
            "Accept": "application/json",
        }

        try:
            response = requests.get(
                WEATHER_API_URL,
                params=parameters,
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
        except requests.exceptions.Timeout as error:
            raise WeatherServiceError(
                "The weather request timed out."
            ) from error
        except requests.exceptions.ConnectionError as error:
            raise WeatherServiceError(
                "Unable to connect to the weather service."
            ) from error
        except requests.exceptions.HTTPError as error:
            raise WeatherServiceError(
                f"The weather service returned HTTP "
                f"{response.status_code}."
            ) from error
        except requests.exceptions.RequestException as error:
            raise WeatherServiceError(
                "The weather request could not be completed."
            ) from error

        try:
            response_data = response.json()
        except ValueError as error:
            raise WeatherServiceError(
                "The weather service returned invalid JSON."
            ) from error

        return self.parse_weather_response(response_data)

    @staticmethod
    def parse_weather_response(
        response_data: dict[str, Any],
    ) -> WeatherData:
        """Convert an Open-Meteo response into a WeatherData model."""
        try:
            current_data = response_data["current"]
            weather_code = int(current_data["weather_code"])
            timezone_name = str(response_data["timezone"])

            condition_description = WEATHER_DESCRIPTIONS.get(
                weather_code,
                "Unknown Conditions",
            )

            fetched_at = datetime.now(timezone.utc).isoformat()

            return WeatherData(
                temperature_fahrenheit=float(
                    current_data["temperature_2m"]
                ),
                apparent_temperature_fahrenheit=float(
                    current_data["apparent_temperature"]
                ),
                humidity_percent=int(
                    current_data["relative_humidity_2m"]
                ),
                weather_code=weather_code,
                condition_description=condition_description,
                timezone_name=timezone_name,
                observation_time_iso=str(current_data["time"]),
                fetched_at_iso=fetched_at,
            )

        except (KeyError, TypeError, ValueError) as error:
            raise WeatherServiceError(
                "The weather service returned unexpected data."
            ) from error
