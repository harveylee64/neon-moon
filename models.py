"""Data models used by Neon Moon."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any


def _read_datetime(iso_value: str | None) -> datetime | None:
    """Convert an ISO timestamp into a datetime when possible."""
    if not iso_value:
        return None

    try:
        return datetime.fromisoformat(iso_value)
    except ValueError:
        return None


def _format_event_time(iso_value: str | None) -> str:
    """Return a user-friendly time for an optional ISO timestamp."""
    event_datetime = _read_datetime(iso_value)

    if event_datetime is None:
        return "Unavailable"

    return event_datetime.strftime("%I:%M %p").lstrip("0")


def _format_event_day(
    event_iso: str | None,
    reference_iso: str,
) -> str:
    """Describe whether an event occurs today, tomorrow, or later."""
    event_datetime = _read_datetime(event_iso)
    reference_datetime = _read_datetime(reference_iso)

    if event_datetime is None or reference_datetime is None:
        return ""

    day_difference = (
        event_datetime.date() - reference_datetime.date()
    ).days

    if day_difference == 0:
        return "Today"

    if day_difference == 1:
        return "Tomorrow"

    return event_datetime.strftime("%A")


@dataclass(frozen=True)
class LocationData:
    """Represent a validated U.S. ZIP-code location."""

    zip_code: str
    city_name: str
    state_name: str
    state_abbreviation: str
    latitude: float
    longitude: float

    @property
    def display_name(self) -> str:
        """Return a compact city-and-state label for the GUI."""
        state_display = self.state_abbreviation or self.state_name
        return f"{self.city_name}, {state_display}"

    @property
    def coordinate_text(self) -> str:
        """Return coordinates formatted for the location information card."""
        return f"{self.latitude:.4f}, {self.longitude:.4f}"

    def to_dict(self) -> dict[str, Any]:
        """Convert this model into JSON-compatible settings data."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LocationData":
        """Create a location model from saved settings data."""
        return cls(
            zip_code=str(data["zip_code"]),
            city_name=str(data["city_name"]),
            state_name=str(data["state_name"]),
            state_abbreviation=str(data["state_abbreviation"]),
            latitude=float(data["latitude"]),
            longitude=float(data["longitude"]),
        )


@dataclass(frozen=True)
class WeatherData:
    """Represent current weather returned by the weather service."""

    temperature_fahrenheit: float
    apparent_temperature_fahrenheit: float
    humidity_percent: int
    weather_code: int
    condition_description: str
    timezone_name: str
    observation_time_iso: str
    fetched_at_iso: str

    @property
    def temperature_text(self) -> str:
        """Return the rounded current temperature."""
        return f"{round(self.temperature_fahrenheit)}°F"

    @property
    def apparent_temperature_text(self) -> str:
        """Return the rounded apparent temperature."""
        return (
            f"Feels like "
            f"{round(self.apparent_temperature_fahrenheit)}°F"
        )

    @property
    def humidity_text(self) -> str:
        """Return the current relative humidity."""
        return f"Humidity: {self.humidity_percent}%"

    def to_dict(self) -> dict[str, Any]:
        """Convert this model into JSON-compatible cache data."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "WeatherData":
        """Create cached weather data from a dictionary."""
        return cls(
            temperature_fahrenheit=float(
                data["temperature_fahrenheit"]
            ),
            apparent_temperature_fahrenheit=float(
                data["apparent_temperature_fahrenheit"]
            ),
            humidity_percent=int(data["humidity_percent"]),
            weather_code=int(data["weather_code"]),
            condition_description=str(
                data["condition_description"]
            ),
            timezone_name=str(data["timezone_name"]),
            observation_time_iso=str(data["observation_time_iso"]),
            fetched_at_iso=str(data["fetched_at_iso"]),
        )


@dataclass(frozen=True)
class LunarData:
    """Represent current lunar calculations for one location."""

    phase_key: str
    phase_name: str
    illumination_percent: float
    moon_age_days: float
    moonrise_iso: str | None
    moonset_iso: str | None
    next_full_moon_iso: str
    timezone_name: str
    calculated_at_iso: str

    @property
    def illumination_text(self) -> str:
        """Return illumination rounded to a whole percentage."""
        return f"{round(self.illumination_percent)}% illuminated"

    @property
    def moon_age_text(self) -> str:
        """Return moon age rounded to one decimal place."""
        return f"{self.moon_age_days:.1f} days"

    @property
    def moonrise_time_text(self) -> str:
        """Return the next moonrise time."""
        return _format_event_time(self.moonrise_iso)

    @property
    def moonrise_day_text(self) -> str:
        """Return the day label for the next moonrise."""
        return _format_event_day(
            self.moonrise_iso,
            self.calculated_at_iso,
        )

    @property
    def moonset_time_text(self) -> str:
        """Return the next moonset time."""
        return _format_event_time(self.moonset_iso)

    @property
    def moonset_day_text(self) -> str:
        """Return the day label for the next moonset."""
        return _format_event_day(
            self.moonset_iso,
            self.calculated_at_iso,
        )

    @property
    def next_full_moon_date_text(self) -> str:
        """Return the date of the next full moon."""
        event_datetime = _read_datetime(self.next_full_moon_iso)

        if event_datetime is None:
            return "Unavailable"

        return event_datetime.strftime("%B %d, %Y").replace(" 0", " ")

    @property
    def next_full_moon_time_text(self) -> str:
        """Return the local time of the next full moon."""
        return _format_event_time(self.next_full_moon_iso)

    def to_dict(self) -> dict[str, Any]:
        """Convert this model into JSON-compatible cache data."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LunarData":
        """Create cached lunar data from a dictionary."""
        return cls(
            phase_key=str(data["phase_key"]),
            phase_name=str(data["phase_name"]),
            illumination_percent=float(
                data["illumination_percent"]
            ),
            moon_age_days=float(data["moon_age_days"]),
            moonrise_iso=(
                None
                if data.get("moonrise_iso") is None
                else str(data["moonrise_iso"])
            ),
            moonset_iso=(
                None
                if data.get("moonset_iso") is None
                else str(data["moonset_iso"])
            ),
            next_full_moon_iso=str(
                data["next_full_moon_iso"]
            ),
            timezone_name=str(data["timezone_name"]),
            calculated_at_iso=str(data["calculated_at_iso"]),
        )
