"""Convert U.S. ZIP codes into city, state, and coordinate information."""

from __future__ import annotations

from typing import Any

import requests

from constants import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_COUNTRY,
    GEOCODING_API_BASE_URL,
    REQUEST_TIMEOUT_SECONDS,
)
from models import LocationData


class ZipCodeNotFoundError(ValueError):
    """Raised when the geocoding service does not recognize a ZIP code."""


class GeocodingServiceError(RuntimeError):
    """Raised when location data cannot be retrieved or interpreted."""


class GeocodingService:
    """Retrieve location data from a public ZIP-code API."""

    def lookup_zip_code(self, zip_code: str) -> LocationData:
        """Return validated location information for a U.S. ZIP code."""
        request_url = (
            f"{GEOCODING_API_BASE_URL}/"
            f"{DEFAULT_COUNTRY.lower()}/{zip_code}"
        )

        headers = {
            "User-Agent": f"{APP_NAME}/{APP_VERSION}",
            "Accept": "application/json",
        }

        try:
            response = requests.get(
                request_url,
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.exceptions.Timeout as error:
            raise GeocodingServiceError(
                "The location request timed out."
            ) from error
        except requests.exceptions.ConnectionError as error:
            raise GeocodingServiceError(
                "Unable to connect to the location service."
            ) from error
        except requests.exceptions.RequestException as error:
            raise GeocodingServiceError(
                "The location request could not be completed."
            ) from error

        if response.status_code == 404:
            raise ZipCodeNotFoundError(
                "The location service did not recognize that ZIP code."
            )

        try:
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            raise GeocodingServiceError(
                f"The location service returned HTTP {response.status_code}."
            ) from error

        try:
            response_data = response.json()
        except ValueError as error:
            raise GeocodingServiceError(
                "The location service returned invalid data."
            ) from error

        return self.parse_location_response(zip_code, response_data)

    @staticmethod
    def parse_location_response(
        requested_zip_code: str,
        response_data: dict[str, Any],
    ) -> LocationData:
        """Convert an API response dictionary into a LocationData object."""
        try:
            places = response_data["places"]

            if not isinstance(places, list) or not places:
                raise KeyError("places")

            first_place = places[0]

            return LocationData(
                zip_code=requested_zip_code,
                city_name=str(first_place["place name"]),
                state_name=str(first_place["state"]),
                state_abbreviation=str(
                    first_place.get("state abbreviation", "")
                ),
                latitude=float(first_place["latitude"]),
                longitude=float(first_place["longitude"]),
            )

        except (KeyError, TypeError, ValueError, IndexError) as error:
            raise GeocodingServiceError(
                "The location service returned unexpected data."
            ) from error
