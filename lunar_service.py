"""Calculate lunar phase and event information for Neon Moon."""

from __future__ import annotations

from datetime import datetime, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    import ephem
except ImportError:
    ephem = None

from models import LocationData, LunarData


class LunarServiceError(RuntimeError):
    """Raised when lunar information cannot be calculated."""


class LunarService:
    """Use PyEphem to calculate lunar details for a location."""

    PHASE_NAMES = {
        "new_moon": "New Moon",
        "waxing_crescent": "Waxing Crescent",
        "first_quarter": "First Quarter",
        "waxing_gibbous": "Waxing Gibbous",
        "full_moon": "Full Moon",
        "waning_gibbous": "Waning Gibbous",
        "last_quarter": "Last Quarter",
        "waning_crescent": "Waning Crescent",
    }

    def calculate_lunar_data(
        self,
        location: LocationData,
        timezone_name: str | None,
        calculation_time_utc: datetime | None = None,
    ) -> LunarData:
        """Calculate phase, illumination, rise/set times, and moon age."""
        if ephem is None:
            raise LunarServiceError(
                "PyEphem is not installed. Install the requirements first."
            )

        current_utc = (
            calculation_time_utc
            if calculation_time_utc is not None
            else datetime.now(timezone.utc)
        )

        if current_utc.tzinfo is None:
            current_utc = current_utc.replace(tzinfo=timezone.utc)
        else:
            current_utc = current_utc.astimezone(timezone.utc)

        local_timezone, stored_timezone_name = self._resolve_timezone(
            timezone_name
        )

        ephem_date = ephem.Date(
            current_utc.replace(tzinfo=None)
        )

        observer = ephem.Observer()
        observer.lat = str(location.latitude)
        observer.lon = str(location.longitude)
        observer.date = ephem_date

        moon = ephem.Moon(observer)

        previous_new_moon = ephem.previous_new_moon(ephem_date)
        next_new_moon = ephem.next_new_moon(ephem_date)
        next_full_moon = ephem.next_full_moon(ephem_date)

        moon_age_days = float(ephem_date - previous_new_moon)
        lunar_cycle_length = float(
            next_new_moon - previous_new_moon
        )

        if lunar_cycle_length <= 0:
            raise LunarServiceError(
                "The lunar cycle length could not be calculated."
            )

        cycle_fraction = moon_age_days / lunar_cycle_length
        phase_key = self.classify_phase(cycle_fraction)

        moonrise_iso = self._calculate_event_iso(
            observer=observer,
            event_type="rising",
            event_start=ephem_date,
            local_timezone=local_timezone,
        )
        moonset_iso = self._calculate_event_iso(
            observer=observer,
            event_type="setting",
            event_start=ephem_date,
            local_timezone=local_timezone,
        )

        next_full_moon_iso = self._ephem_date_to_local_iso(
            next_full_moon,
            local_timezone,
        )
        calculated_at_iso = current_utc.astimezone(
            local_timezone
        ).isoformat()

        return LunarData(
            phase_key=phase_key,
            phase_name=self.PHASE_NAMES[phase_key],
            illumination_percent=float(moon.phase),
            moon_age_days=moon_age_days,
            moonrise_iso=moonrise_iso,
            moonset_iso=moonset_iso,
            next_full_moon_iso=next_full_moon_iso,
            timezone_name=stored_timezone_name,
            calculated_at_iso=calculated_at_iso,
        )

    @staticmethod
    def classify_phase(cycle_fraction: float) -> str:
        """Map a normalized lunar-cycle position to one of eight phases."""
        normalized_fraction = cycle_fraction % 1.0

        if (
            normalized_fraction < 0.0625
            or normalized_fraction >= 0.9375
        ):
            return "new_moon"

        if normalized_fraction < 0.1875:
            return "waxing_crescent"

        if normalized_fraction < 0.3125:
            return "first_quarter"

        if normalized_fraction < 0.4375:
            return "waxing_gibbous"

        if normalized_fraction < 0.5625:
            return "full_moon"

        if normalized_fraction < 0.6875:
            return "waning_gibbous"

        if normalized_fraction < 0.8125:
            return "last_quarter"

        return "waning_crescent"

    @staticmethod
    def _resolve_timezone(
        timezone_name: str | None,
    ) -> tuple[tzinfo, str]:
        """Return an IANA timezone or a safe local/UTC fallback."""
        if timezone_name:
            try:
                return ZoneInfo(timezone_name), timezone_name
            except ZoneInfoNotFoundError:
                pass

        local_timezone = datetime.now().astimezone().tzinfo

        if local_timezone is not None:
            return local_timezone, str(local_timezone)

        return timezone.utc, "UTC"

    def _calculate_event_iso(
        self,
        observer,
        event_type: str,
        event_start,
        local_timezone: tzinfo,
    ) -> str | None:
        """Calculate the next rise or set time, handling polar exceptions."""
        observer.date = event_start
        moon = ephem.Moon()

        try:
            if event_type == "rising":
                event_date = observer.next_rising(moon)
            else:
                event_date = observer.next_setting(moon)
        except (ephem.AlwaysUpError, ephem.NeverUpError):
            return None
        except Exception as error:
            raise LunarServiceError(
                f"The next moon {event_type} time "
                f"could not be calculated."
            ) from error

        return self._ephem_date_to_local_iso(
            event_date,
            local_timezone,
        )

    @staticmethod
    def _ephem_date_to_local_iso(
        ephem_date,
        local_timezone: tzinfo,
    ) -> str:
        """Convert a PyEphem UTC date into a timezone-aware ISO string."""
        utc_datetime = ephem_date.datetime().replace(
            tzinfo=timezone.utc
        )
        return utc_datetime.astimezone(local_timezone).isoformat()
