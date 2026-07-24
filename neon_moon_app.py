"""CustomTkinter user interface for Neon Moon Version 1.2.1."""

from __future__ import annotations

from datetime import datetime
import threading
import tkinter as tk
from typing import Callable

import customtkinter as ctk
from PIL import Image

from constants import (
    APP_NAME,
    APP_VERSION,
    BACKGROUND_IMAGE_PATH,
    CLOCK_REFRESH_INTERVAL_MILLISECONDS,
    COLOR_BACKGROUND,
    COLOR_BLUE,
    COLOR_CYAN,
    COLOR_ERROR,
    COLOR_MUTED,
    COLOR_PANEL,
    COLOR_PANEL_ALT,
    COLOR_PINK,
    COLOR_PURPLE,
    COLOR_SCROLLBAR,
    COLOR_SCROLLBAR_HOVER,
    COLOR_SUCCESS,
    COLOR_WARNING,
    COLOR_WHITE,
    CONTENT_MAX_WIDTH,
    CONTENT_MIN_SIDE_PADDING,
    FONT_FAMILY,
    FONT_FAMILY_CONDENSED,
    LUNAR_REFRESH_INTERVAL_MILLISECONDS,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    MOON_ASSETS_DIRECTORY,
    PHASE_ASSET_FILENAMES,
    RETRY_REFRESH_INTERVAL_MILLISECONDS,
    WEATHER_REFRESH_INTERVAL_MILLISECONDS,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    ZIP_CODE_LENGTH,
)
from geocoding_service import (
    GeocodingService,
    GeocodingServiceError,
    ZipCodeNotFoundError,
)
from lunar_service import LunarService, LunarServiceError
from models import LocationData, LunarData, WeatherData
from refresh_scheduler import RefreshScheduler
from settings_service import SettingsService
from weather_service import WeatherService, WeatherServiceError


class NeonMoonApp(ctk.CTk):
    """Display live weather and lunar information in a neon dashboard."""

    def __init__(self) -> None:
        """Initialize services, state, widgets, cached data, and timers."""
        super().__init__()

        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.configure(fg_color=COLOR_BACKGROUND)

        self.settings_service = SettingsService()
        self.geocoding_service = GeocodingService()
        self.weather_service = WeatherService()
        self.lunar_service = LunarService()
        self.refresh_scheduler = RefreshScheduler(self)

        self.saved_zip_code = self.settings_service.get_saved_zip_code()
        self.current_location = self.settings_service.get_saved_location()
        self.current_weather = self.settings_service.get_cached_weather(
            self.current_location
        )
        self.current_lunar = self.settings_service.get_cached_lunar(
            self.current_location
        )

        self.location_dialog: ctk.CTkToplevel | None = None
        self.data_refresh_running = False
        self.active_refresh_token = 0

        self.background_source_image = Image.open(
            BACKGROUND_IMAGE_PATH
        ).convert("RGB")
        self.background_ctk_image: ctk.CTkImage | None = None
        self.background_resize_job: str | None = None
        self.previous_background_size: tuple[int, int] | None = None

        self.moon_source_images: dict[str, Image.Image] = {}
        self.moon_ctk_image: ctk.CTkImage | None = None

        self._create_display_variables()
        self._create_background()
        self._create_widgets()
        self._apply_cached_data()
        self._update_clock()

        self.bind("<Configure>", self._handle_window_configure)
        self.main_frame.bind(
            "<Configure>",
            self._update_content_side_padding,
        )
        self.protocol("WM_DELETE_WINDOW", self._close_application)

        if self.saved_zip_code is None:
            self.after(
                300,
                lambda: self._open_zip_dialog(first_run=True),
            )
        elif self.current_location is None:
            self.after(
                500,
                self._refresh_saved_location_after_upgrade,
            )
        else:
            self.after(
                650,
                lambda: self._refresh_all_data(manual=False),
            )

    def _create_display_variables(self) -> None:
        """Create all StringVar objects used by dynamic GUI labels."""
        self.current_time_variable = tk.StringVar()

        self.phase_name_variable = tk.StringVar(
            value="Waiting for Lunar Data"
        )
        self.illumination_variable = tk.StringVar(
            value="--% illuminated"
        )

        self.moonrise_variable = tk.StringVar(value="--")
        self.moonrise_detail_variable = tk.StringVar(value="")
        self.moonset_variable = tk.StringVar(value="--")
        self.moonset_detail_variable = tk.StringVar(value="")
        self.next_full_moon_variable = tk.StringVar(value="--")
        self.next_full_moon_detail_variable = tk.StringVar(value="")
        self.moon_age_variable = tk.StringVar(value="--")

        self.location_variable = tk.StringVar(
            value=self._format_location_text()
        )
        self.location_detail_variable = tk.StringVar(
            value=self._format_location_detail()
        )

        self.temperature_variable = tk.StringVar(value="--")
        self.apparent_temperature_variable = tk.StringVar(
            value="Waiting for weather data"
        )
        self.conditions_variable = tk.StringVar(value="--")
        self.humidity_variable = tk.StringVar(value="")

        self.last_updated_variable = tk.StringVar(
            value="No live update has completed yet"
        )
        self.status_variable = tk.StringVar(
            value=self._get_initial_status_text()
        )

    def _create_background(self) -> None:
        """Create the full-window brick-texture background layer."""
        self.background_label = ctk.CTkLabel(
            self,
            text="",
            fg_color=COLOR_BACKGROUND,
        )
        self.background_label.place(
            x=0,
            y=0,
            relwidth=1,
            relheight=1,
        )
        self._update_background_image()

    def _handle_window_configure(self, _event: tk.Event) -> None:
        """Schedule a background resize after the window size settles."""
        if self.background_resize_job is not None:
            self.after_cancel(self.background_resize_job)

        self.background_resize_job = self.after(
            150,
            self._update_background_image,
        )

    def _update_background_image(self) -> None:
        """Resize the texture only when window dimensions change."""
        current_width = max(self.winfo_width(), WINDOW_WIDTH)
        current_height = max(self.winfo_height(), WINDOW_HEIGHT)
        current_size = (current_width, current_height)

        if current_size == self.previous_background_size:
            self.background_resize_job = None
            return

        resized_background = self.background_source_image.resize(
            current_size,
            Image.Resampling.LANCZOS,
        )

        self.background_ctk_image = ctk.CTkImage(
            light_image=resized_background,
            dark_image=resized_background,
            size=current_size,
        )
        self.background_label.configure(
            image=self.background_ctk_image
        )

        self.previous_background_size = current_size
        self.background_resize_job = None

    def _create_widgets(self) -> None:
        """Build the complete live-data dashboard layout."""
        self.main_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=COLOR_SCROLLBAR,
            scrollbar_button_hover_color=COLOR_SCROLLBAR_HOVER,
        )
        self.main_frame.place(
            x=0,
            y=0,
            relwidth=1,
            relheight=1,
        )
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.content_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent",
        )
        self.content_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=CONTENT_MIN_SIDE_PADDING,
        )
        self.content_frame.grid_columnconfigure(0, weight=1)

        self._create_header()
        self._create_hero_section()
        self._create_lunar_cards()
        self._create_environment_cards()
        self._create_footer()

    def _update_content_side_padding(self, event: tk.Event) -> None:
        """Center the dashboard and cap its width on large displays."""
        available_width = max(event.width, MIN_WINDOW_WIDTH)
        extra_width = max(0, available_width - CONTENT_MAX_WIDTH)
        side_padding = max(
            CONTENT_MIN_SIDE_PADDING,
            extra_width // 2,
        )

        self.content_frame.grid_configure(
            padx=(side_padding, side_padding)
        )

    def _create_header(self) -> None:
        """Create the app title, live clock, and location button."""
        header_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color="#1A2A50",
            corner_radius=18,
        )
        header_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(22, 12),
        )
        header_frame.grid_columnconfigure(1, weight=1)

        title_label = ctk.CTkLabel(
            header_frame,
            text="☾  NEON MOON",
            text_color=COLOR_CYAN,
            font=ctk.CTkFont(
                family=FONT_FAMILY_CONDENSED,
                size=26,
                weight="bold",
            ),
        )
        title_label.grid(
            row=0,
            column=0,
            padx=18,
            pady=14,
            sticky="w",
        )

        clock_label = ctk.CTkLabel(
            header_frame,
            textvariable=self.current_time_variable,
            text_color=COLOR_MUTED,
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=13,
            ),
        )
        clock_label.grid(
            row=0,
            column=1,
            padx=12,
            sticky="e",
        )

        change_location_button = ctk.CTkButton(
            header_frame,
            text="Change Location",
            width=138,
            height=34,
            fg_color="transparent",
            hover_color="#172043",
            border_width=1,
            border_color=COLOR_PURPLE,
            text_color=COLOR_WHITE,
            command=lambda: self._open_zip_dialog(
                first_run=False
            ),
        )
        change_location_button.grid(
            row=0,
            column=2,
            padx=(8, 18),
            pady=14,
        )

    def _create_hero_section(self) -> None:
        """Create the changing neon phase sign and phase summary."""
        hero_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color="transparent",
        )
        hero_frame.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=(0, 10),
        )
        hero_frame.grid_columnconfigure(0, weight=1)

        star_line = ctk.CTkLabel(
            hero_frame,
            text="✦      ✧              ✦           ✧      ✦",
            text_color=COLOR_PURPLE,
            font=ctk.CTkFont(size=20),
        )
        star_line.grid(row=0, column=0, pady=(4, 0))

        self.moon_label = ctk.CTkLabel(
            hero_frame,
            text="",
        )
        self.moon_label.grid(row=1, column=0)
        self._set_moon_phase_image(
            self.current_lunar.phase_key
            if self.current_lunar is not None
            else "new_moon"
        )

        phase_label = ctk.CTkLabel(
            hero_frame,
            textvariable=self.phase_name_variable,
            text_color=COLOR_CYAN,
            font=ctk.CTkFont(
                family=FONT_FAMILY_CONDENSED,
                size=34,
                weight="bold",
            ),
        )
        phase_label.grid(row=2, column=0, pady=(0, 6))

        illumination_label = ctk.CTkLabel(
            hero_frame,
            textvariable=self.illumination_variable,
            text_color=COLOR_PINK,
            fg_color=COLOR_PANEL_ALT,
            corner_radius=16,
            height=34,
            padx=20,
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=15,
                weight="bold",
            ),
        )
        illumination_label.grid(
            row=3,
            column=0,
            pady=(0, 14),
        )

    def _create_lunar_cards(self) -> None:
        """Create cards for moonrise, moonset, full moon, and age."""
        cards_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color="transparent",
        )
        cards_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            pady=8,
        )

        for column_number in range(4):
            cards_frame.grid_columnconfigure(
                column_number,
                weight=1,
            )

        card_data = [
            (
                "☾",
                "MOONRISE",
                self.moonrise_variable,
                self.moonrise_detail_variable,
                COLOR_PINK,
            ),
            (
                "☽",
                "MOONSET",
                self.moonset_variable,
                self.moonset_detail_variable,
                COLOR_BLUE,
            ),
            (
                "▦",
                "NEXT FULL MOON",
                self.next_full_moon_variable,
                self.next_full_moon_detail_variable,
                COLOR_PURPLE,
            ),
            (
                "◌",
                "MOON AGE",
                self.moon_age_variable,
                "Age of Moon",
                COLOR_CYAN,
            ),
        ]

        for column_number, card_information in enumerate(card_data):
            card = self._build_info_card(
                cards_frame,
                *card_information,
            )
            card.grid(
                row=0,
                column=column_number,
                sticky="nsew",
                padx=6,
                pady=4,
            )

    def _build_info_card(
        self,
        parent: ctk.CTkFrame,
        icon_text: str,
        heading_text: str,
        value: str | tk.StringVar,
        detail: str | tk.StringVar,
        accent_color: str,
    ) -> ctk.CTkFrame:
        """Return a reusable neon-bordered lunar information card."""
        card_frame = ctk.CTkFrame(
            parent,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color=accent_color,
            corner_radius=16,
        )
        card_frame.grid_columnconfigure(0, weight=1)

        icon_label = ctk.CTkLabel(
            card_frame,
            text=icon_text,
            text_color=accent_color,
            font=ctk.CTkFont(size=30),
        )
        icon_label.grid(
            row=0,
            column=0,
            pady=(14, 2),
        )

        heading_label = ctk.CTkLabel(
            card_frame,
            text=heading_text,
            text_color=COLOR_MUTED,
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=12,
                weight="bold",
            ),
        )
        heading_label.grid(row=1, column=0, padx=8)

        value_label = self._create_variable_or_text_label(
            parent=card_frame,
            value=value,
            text_color=COLOR_WHITE,
            font_size=18,
            wraplength=180,
            anchor="center",
            justify="center",
        )
        value_label.grid(
            row=2,
            column=0,
            padx=10,
            pady=(8, 2),
        )

        detail_label = self._create_variable_or_text_label(
            parent=card_frame,
            value=detail,
            text_color=accent_color,
            font_size=12,
            wraplength=180,
            anchor="center",
            justify="center",
        )
        detail_label.grid(
            row=3,
            column=0,
            padx=8,
            pady=(0, 14),
        )

        return card_frame

    def _create_environment_cards(self) -> None:
        """Create live location, temperature, and conditions cards."""
        cards_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color="transparent",
        )
        cards_frame.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(8, 8),
        )

        for column_number in range(3):
            cards_frame.grid_columnconfigure(
                column_number,
                weight=1,
            )

        location_card = self._build_wide_card(
            cards_frame,
            "⌖",
            "LOCATION",
            self.location_variable,
            self.location_detail_variable,
            COLOR_PINK,
        )
        location_card.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=6,
        )

        temperature_card = self._build_wide_card(
            cards_frame,
            "♨",
            "TEMPERATURE",
            self.temperature_variable,
            self.apparent_temperature_variable,
            COLOR_CYAN,
        )
        temperature_card.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=6,
        )

        conditions_card = self._build_wide_card(
            cards_frame,
            "☁",
            "CONDITIONS",
            self.conditions_variable,
            self.humidity_variable,
            COLOR_PURPLE,
        )
        conditions_card.grid(
            row=0,
            column=2,
            sticky="nsew",
            padx=6,
        )

    def _build_wide_card(
        self,
        parent: ctk.CTkFrame,
        icon_text: str,
        heading_text: str,
        value: str | tk.StringVar,
        detail: str | tk.StringVar,
        accent_color: str,
    ) -> ctk.CTkFrame:
        """Return a wide card used for environment information."""
        card_frame = ctk.CTkFrame(
            parent,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color="#2A2752",
            corner_radius=16,
        )
        card_frame.grid_columnconfigure(1, weight=1)

        icon_label = ctk.CTkLabel(
            card_frame,
            text=icon_text,
            text_color=accent_color,
            font=ctk.CTkFont(size=34),
            width=56,
        )
        icon_label.grid(
            row=0,
            column=0,
            rowspan=3,
            padx=(12, 4),
            pady=16,
        )

        heading_label = ctk.CTkLabel(
            card_frame,
            text=heading_text,
            text_color=accent_color,
            anchor="w",
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=12,
                weight="bold",
            ),
        )
        heading_label.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(0, 12),
            pady=(14, 0),
        )

        value_label = self._create_variable_or_text_label(
            parent=card_frame,
            value=value,
            text_color=COLOR_WHITE,
            font_size=18,
            wraplength=220,
            anchor="w",
            justify="left",
        )
        value_label.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=(0, 12),
            pady=2,
        )

        detail_label = self._create_variable_or_text_label(
            parent=card_frame,
            value=detail,
            text_color=COLOR_MUTED,
            font_size=12,
            wraplength=230,
            anchor="w",
            justify="left",
        )
        detail_label.grid(
            row=2,
            column=1,
            sticky="ew",
            padx=(0, 12),
            pady=(0, 14),
        )

        return card_frame

    def _create_variable_or_text_label(
        self,
        parent: ctk.CTkFrame,
        value: str | tk.StringVar,
        text_color: str,
        font_size: int,
        wraplength: int,
        anchor: str,
        justify: str,
    ) -> ctk.CTkLabel:
        """Create a label from either literal text or a StringVar."""
        shared_arguments = {
            "master": parent,
            "text_color": text_color,
            "anchor": anchor,
            "wraplength": wraplength,
            "justify": justify,
            "font": ctk.CTkFont(
                family=FONT_FAMILY,
                size=font_size,
            ),
        }

        if isinstance(value, tk.StringVar):
            return ctk.CTkLabel(
                textvariable=value,
                **shared_arguments,
            )

        return ctk.CTkLabel(
            text=value,
            **shared_arguments,
        )

    def _create_footer(self) -> None:
        """Create update status and the manual Refresh button."""
        footer_frame = ctk.CTkFrame(
            self.content_frame,
            fg_color=COLOR_PANEL,
            border_width=1,
            border_color="#1D4670",
            corner_radius=16,
        )
        footer_frame.grid(
            row=4,
            column=0,
            sticky="ew",
            pady=(8, 24),
        )
        footer_frame.grid_columnconfigure(0, weight=1)

        last_updated_label = ctk.CTkLabel(
            footer_frame,
            textvariable=self.last_updated_variable,
            text_color=COLOR_WHITE,
            anchor="w",
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=14,
            ),
        )
        last_updated_label.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=18,
            pady=(14, 2),
        )

        status_label = ctk.CTkLabel(
            footer_frame,
            textvariable=self.status_variable,
            text_color=COLOR_MUTED,
            anchor="w",
            wraplength=700,
            justify="left",
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=12,
            ),
        )
        status_label.grid(
            row=1,
            column=0,
            sticky="ew",
            padx=18,
            pady=(0, 14),
        )

        self.refresh_button = ctk.CTkButton(
            footer_frame,
            text="↻  REFRESH",
            width=190,
            height=46,
            fg_color="#09243C",
            hover_color="#123A5B",
            border_width=2,
            border_color=COLOR_CYAN,
            text_color=COLOR_CYAN,
            font=ctk.CTkFont(
                family=FONT_FAMILY_CONDENSED,
                size=17,
                weight="bold",
            ),
            command=lambda: self._refresh_all_data(manual=True),
        )
        self.refresh_button.grid(
            row=0,
            column=1,
            rowspan=2,
            padx=18,
            pady=14,
        )

    def _update_clock(self) -> None:
        """Update the computer's local date and time every second."""
        current_datetime = datetime.now()
        self.current_time_variable.set(
            current_datetime.strftime(
                "%A, %B %d, %Y  •  %I:%M:%S %p"
            )
        )
        self.after(
            CLOCK_REFRESH_INTERVAL_MILLISECONDS,
            self._update_clock,
        )

    def _apply_cached_data(self) -> None:
        """Display cached values immediately while live updates run."""
        if self.current_weather is not None:
            self._display_weather(self.current_weather)

        if self.current_lunar is not None:
            self._display_lunar(self.current_lunar)

        cached_timestamps = []

        if self.current_weather is not None:
            cached_timestamps.append(
                self.current_weather.fetched_at_iso
            )

        if self.current_lunar is not None:
            cached_timestamps.append(
                self.current_lunar.calculated_at_iso
            )

        if cached_timestamps:
            latest_timestamp = max(cached_timestamps)
            self.last_updated_variable.set(
                self._format_saved_timestamp(
                    latest_timestamp,
                    prefix="Showing saved data from",
                )
            )

    def _display_weather(self, weather_data: WeatherData) -> None:
        """Apply weather model values to the weather cards."""
        self.temperature_variable.set(
            weather_data.temperature_text
        )
        self.apparent_temperature_variable.set(
            weather_data.apparent_temperature_text
        )
        self.conditions_variable.set(
            weather_data.condition_description
        )
        self.humidity_variable.set(
            weather_data.humidity_text
        )

    def _display_lunar(self, lunar_data: LunarData) -> None:
        """Apply lunar model values and the correct moon image."""
        self.phase_name_variable.set(
            lunar_data.phase_name.upper()
        )
        self.illumination_variable.set(
            f"✦  {lunar_data.illumination_text.upper()}  ✦"
        )
        self.moonrise_variable.set(
            lunar_data.moonrise_time_text
        )
        self.moonrise_detail_variable.set(
            lunar_data.moonrise_day_text
        )
        self.moonset_variable.set(
            lunar_data.moonset_time_text
        )
        self.moonset_detail_variable.set(
            lunar_data.moonset_day_text
        )
        self.next_full_moon_variable.set(
            lunar_data.next_full_moon_date_text
        )
        self.next_full_moon_detail_variable.set(
            lunar_data.next_full_moon_time_text
        )
        self.moon_age_variable.set(
            lunar_data.moon_age_text
        )
        self._set_moon_phase_image(lunar_data.phase_key)

    def _set_moon_phase_image(self, phase_key: str) -> None:
        """Load and display the transparent PNG for one moon phase."""
        safe_phase_key = (
            phase_key
            if phase_key in PHASE_ASSET_FILENAMES
            else "new_moon"
        )

        if safe_phase_key not in self.moon_source_images:
            phase_path = (
                MOON_ASSETS_DIRECTORY
                / PHASE_ASSET_FILENAMES[safe_phase_key]
            )
            self.moon_source_images[safe_phase_key] = Image.open(
                phase_path
            ).convert("RGBA")

        source_image = self.moon_source_images[safe_phase_key]
        self.moon_ctk_image = ctk.CTkImage(
            light_image=source_image,
            dark_image=source_image,
            size=(300, 300),
        )
        self.moon_label.configure(image=self.moon_ctk_image)

    def _get_initial_status_text(self) -> str:
        """Return a startup status based on saved information."""
        if self.current_location is not None:
            if (
                self.current_weather is not None
                or self.current_lunar is not None
            ):
                return (
                    "Saved data loaded. Checking for current "
                    "weather and lunar information..."
                )

            return "Saved location loaded. Retrieving live data..."

        if self.saved_zip_code is not None:
            return "A saved ZIP code was found and will be verified."

        return "Enter a ZIP code to configure the application."

    def _format_location_text(self) -> str:
        """Return the most useful available location label."""
        if self.current_location is not None:
            return self.current_location.display_name

        if self.saved_zip_code is not None:
            return f"Saved ZIP {self.saved_zip_code}"

        return "Location not configured"

    def _format_location_detail(self) -> str:
        """Return ZIP and coordinate details for the location card."""
        if self.current_location is not None:
            return (
                f"ZIP {self.current_location.zip_code}  •  "
                f"{self.current_location.coordinate_text}"
            )

        if self.saved_zip_code is not None:
            return "Waiting for geocoding"

        return "Enter a five-digit U.S. ZIP code"

    @staticmethod
    def _is_valid_zip_format(zip_code: str) -> bool:
        """Return True for exactly five numeric characters."""
        return (
            len(zip_code) == ZIP_CODE_LENGTH
            and zip_code.isdigit()
        )

    @staticmethod
    def _format_saved_timestamp(
        iso_timestamp: str,
        prefix: str,
    ) -> str:
        """Format a cached ISO timestamp for the footer."""
        try:
            timestamp = datetime.fromisoformat(iso_timestamp)
        except ValueError:
            return prefix

        return (
            f"{prefix}: "
            f"{timestamp.strftime('%B %d, %Y  •  %I:%M:%S %p')}"
        )

    def _apply_location(
        self,
        location: LocationData,
        save_to_disk: bool,
    ) -> None:
        """Set a verified location and reset data from another ZIP."""
        location_changed = (
            self.current_location is None
            or self.current_location.zip_code != location.zip_code
        )

        if location_changed:
            self._invalidate_active_refresh()
            self.current_weather = None
            self.current_lunar = None
            self._clear_live_data_display()

        self.current_location = location
        self.saved_zip_code = location.zip_code
        self.location_variable.set(self._format_location_text())
        self.location_detail_variable.set(
            self._format_location_detail()
        )

        if save_to_disk:
            self.settings_service.save_location(location)

    def _clear_live_data_display(self) -> None:
        """Clear old weather and lunar values after a location change."""
        self.phase_name_variable.set("Waiting for Lunar Data")
        self.illumination_variable.set("--% illuminated")
        self.moonrise_variable.set("--")
        self.moonrise_detail_variable.set("")
        self.moonset_variable.set("--")
        self.moonset_detail_variable.set("")
        self.next_full_moon_variable.set("--")
        self.next_full_moon_detail_variable.set("")
        self.moon_age_variable.set("--")
        self.temperature_variable.set("--")
        self.apparent_temperature_variable.set(
            "Waiting for weather data"
        )
        self.conditions_variable.set("--")
        self.humidity_variable.set("")
        self._set_moon_phase_image("new_moon")

    def _invalidate_active_refresh(self) -> None:
        """Discard callbacks from older requests and cancel timers."""
        self.active_refresh_token += 1
        self.data_refresh_running = False
        self.refresh_scheduler.cancel_all()

        if hasattr(self, "refresh_button"):
            self.refresh_button.configure(
                state="normal",
                text="↻  REFRESH",
            )

    def _begin_refresh(self, status_message: str) -> int | None:
        """Mark a refresh active and return its callback token."""
        if self.data_refresh_running:
            self.status_variable.set(
                "A data update is already in progress."
            )
            return None

        self.data_refresh_running = True
        self.active_refresh_token += 1
        refresh_token = self.active_refresh_token

        self.refresh_button.configure(
            state="disabled",
            text="REFRESHING...",
        )
        self.status_variable.set(status_message)

        return refresh_token

    def _end_refresh(self, refresh_token: int) -> bool:
        """Finish the current request only if its token is still active."""
        if refresh_token != self.active_refresh_token:
            return False

        self.data_refresh_running = False
        self.refresh_button.configure(
            state="normal",
            text="↻  REFRESH",
        )
        return True

    def _refresh_all_data(self, manual: bool) -> None:
        """Refresh weather and lunar data together in a worker thread."""
        if self.current_location is None:
            self._open_zip_dialog(first_run=True)
            return

        refresh_token = self._begin_refresh(
            "Refreshing live weather and lunar information..."
        )

        if refresh_token is None:
            return

        self.refresh_scheduler.cancel("weather")
        self.refresh_scheduler.cancel("lunar")
        requested_location = self.current_location

        def worker() -> None:
            """Retrieve weather and calculate lunar data off the GUI thread."""
            weather_data: WeatherData | None = None
            lunar_data: LunarData | None = None
            error_messages: list[str] = []

            try:
                weather_data = (
                    self.weather_service.get_current_weather(
                        requested_location
                    )
                )
            except WeatherServiceError as error:
                error_messages.append(f"Weather: {error}")

            timezone_name = self._get_timezone_for_lunar(
                weather_data
            )

            try:
                lunar_data = (
                    self.lunar_service.calculate_lunar_data(
                        requested_location,
                        timezone_name,
                    )
                )
            except LunarServiceError as error:
                error_messages.append(f"Lunar: {error}")

            self.after(
                0,
                self._finish_full_refresh,
                refresh_token,
                requested_location,
                weather_data,
                lunar_data,
                error_messages,
                manual,
            )

        threading.Thread(
            target=worker,
            daemon=True,
            name="neon-moon-full-refresh",
        ).start()

    def _get_timezone_for_lunar(
        self,
        new_weather: WeatherData | None = None,
    ) -> str | None:
        """Return the best available timezone for lunar calculations."""
        if new_weather is not None:
            return new_weather.timezone_name

        if self.current_weather is not None:
            return self.current_weather.timezone_name

        return None

    def _finish_full_refresh(
        self,
        refresh_token: int,
        requested_location: LocationData,
        weather_data: WeatherData | None,
        lunar_data: LunarData | None,
        error_messages: list[str],
        _manual: bool,
    ) -> None:
        """Apply a completed full refresh and report partial failures."""
        if not self._end_refresh(refresh_token):
            return

        if (
            self.current_location is None
            or requested_location.zip_code
            != self.current_location.zip_code
        ):
            return

        updated_sections: list[str] = []

        if weather_data is not None:
            self.current_weather = weather_data
            self._display_weather(weather_data)
            updated_sections.append("weather")

            try:
                self.settings_service.save_weather(
                    requested_location,
                    weather_data,
                )
            except OSError:
                error_messages.append(
                    "Weather updated but could not be cached."
                )

        if lunar_data is not None:
            self.current_lunar = lunar_data
            self._display_lunar(lunar_data)
            updated_sections.append("lunar")

            try:
                self.settings_service.save_lunar(
                    requested_location,
                    lunar_data,
                )
            except OSError:
                error_messages.append(
                    "Lunar data updated but could not be cached."
                )

        if updated_sections:
            self.last_updated_variable.set(
                datetime.now().strftime(
                    "Last updated: %B %d, %Y  •  %I:%M:%S %p"
                )
            )

        if len(updated_sections) == 2 and not error_messages:
            self.status_variable.set(
                "Live weather and lunar information updated successfully."
            )
        elif updated_sections:
            updated_text = " and ".join(updated_sections)
            error_text = " ".join(error_messages)
            self.status_variable.set(
                f"Updated {updated_text}. {error_text}".strip()
            )
        else:
            error_text = " ".join(error_messages)
            self.status_variable.set(
                (
                    "The live update failed. Saved information remains "
                    f"visible when available. {error_text}"
                ).strip()
            )

        self._schedule_standard_refreshes()

    def _refresh_weather_only(self) -> None:
        """Perform the scheduled weather-only update."""
        if self.current_location is None:
            return

        refresh_token = self._begin_refresh(
            "Updating current weather..."
        )

        if refresh_token is None:
            self.refresh_scheduler.schedule(
                "weather",
                RETRY_REFRESH_INTERVAL_MILLISECONDS,
                self._refresh_weather_only,
            )
            return

        requested_location = self.current_location

        def worker() -> None:
            """Retrieve current weather outside the Tkinter thread."""
            weather_data: WeatherData | None = None
            error_message: str | None = None

            try:
                weather_data = (
                    self.weather_service.get_current_weather(
                        requested_location
                    )
                )
            except WeatherServiceError as error:
                error_message = str(error)

            self.after(
                0,
                self._finish_weather_refresh,
                refresh_token,
                requested_location,
                weather_data,
                error_message,
            )

        threading.Thread(
            target=worker,
            daemon=True,
            name="neon-moon-weather-refresh",
        ).start()

    def _finish_weather_refresh(
        self,
        refresh_token: int,
        requested_location: LocationData,
        weather_data: WeatherData | None,
        error_message: str | None,
    ) -> None:
        """Apply one scheduled weather refresh."""
        if not self._end_refresh(refresh_token):
            return

        if (
            self.current_location is None
            or requested_location.zip_code
            != self.current_location.zip_code
        ):
            return

        if weather_data is not None:
            self.current_weather = weather_data
            self._display_weather(weather_data)
            self.last_updated_variable.set(
                datetime.now().strftime(
                    "Weather updated: %B %d, %Y  •  %I:%M:%S %p"
                )
            )
            self.status_variable.set(
                "Current weather updated automatically."
            )

            try:
                self.settings_service.save_weather(
                    requested_location,
                    weather_data,
                )
            except OSError:
                self.status_variable.set(
                    "Weather updated, but it could not be cached."
                )
        else:
            self.status_variable.set(
                (
                    f"Weather update failed: {error_message} "
                    "The last successful weather remains visible."
                )
            )

        self.refresh_scheduler.schedule(
            "weather",
            WEATHER_REFRESH_INTERVAL_MILLISECONDS,
            self._refresh_weather_only,
        )

    def _refresh_lunar_only(self) -> None:
        """Perform the scheduled lunar-only update."""
        if self.current_location is None:
            return

        refresh_token = self._begin_refresh(
            "Updating lunar information..."
        )

        if refresh_token is None:
            self.refresh_scheduler.schedule(
                "lunar",
                RETRY_REFRESH_INTERVAL_MILLISECONDS,
                self._refresh_lunar_only,
            )
            return

        requested_location = self.current_location
        timezone_name = self._get_timezone_for_lunar()

        def worker() -> None:
            """Calculate lunar information outside the Tkinter thread."""
            lunar_data: LunarData | None = None
            error_message: str | None = None

            try:
                lunar_data = (
                    self.lunar_service.calculate_lunar_data(
                        requested_location,
                        timezone_name,
                    )
                )
            except LunarServiceError as error:
                error_message = str(error)

            self.after(
                0,
                self._finish_lunar_refresh,
                refresh_token,
                requested_location,
                lunar_data,
                error_message,
            )

        threading.Thread(
            target=worker,
            daemon=True,
            name="neon-moon-lunar-refresh",
        ).start()

    def _finish_lunar_refresh(
        self,
        refresh_token: int,
        requested_location: LocationData,
        lunar_data: LunarData | None,
        error_message: str | None,
    ) -> None:
        """Apply one scheduled lunar refresh."""
        if not self._end_refresh(refresh_token):
            return

        if (
            self.current_location is None
            or requested_location.zip_code
            != self.current_location.zip_code
        ):
            return

        if lunar_data is not None:
            self.current_lunar = lunar_data
            self._display_lunar(lunar_data)
            self.last_updated_variable.set(
                datetime.now().strftime(
                    "Lunar data updated: %B %d, %Y  •  %I:%M:%S %p"
                )
            )
            self.status_variable.set(
                "Lunar information updated automatically."
            )

            try:
                self.settings_service.save_lunar(
                    requested_location,
                    lunar_data,
                )
            except OSError:
                self.status_variable.set(
                    "Lunar data updated, but it could not be cached."
                )
        else:
            self.status_variable.set(
                (
                    f"Lunar update failed: {error_message} "
                    "The last successful lunar data remains visible."
                )
            )

        self.refresh_scheduler.schedule(
            "lunar",
            LUNAR_REFRESH_INTERVAL_MILLISECONDS,
            self._refresh_lunar_only,
        )

    def _schedule_standard_refreshes(self) -> None:
        """Schedule one future weather job and one lunar job."""
        self.refresh_scheduler.schedule(
            "weather",
            WEATHER_REFRESH_INTERVAL_MILLISECONDS,
            self._refresh_weather_only,
        )
        self.refresh_scheduler.schedule(
            "lunar",
            LUNAR_REFRESH_INTERVAL_MILLISECONDS,
            self._refresh_lunar_only,
        )

    def _lookup_location_async(
        self,
        zip_code: str,
        success_callback: Callable[[LocationData], None],
        not_found_callback: Callable[[str], None],
        error_callback: Callable[[str], None],
    ) -> None:
        """Run geocoding in a worker thread to keep the GUI responsive."""
        def worker() -> None:
            """Perform one location lookup and return the result to Tkinter."""
            try:
                location = self.geocoding_service.lookup_zip_code(
                    zip_code
                )
            except ZipCodeNotFoundError as error:
                self.after(
                    0,
                    not_found_callback,
                    str(error),
                )
            except GeocodingServiceError as error:
                self.after(
                    0,
                    error_callback,
                    str(error),
                )
            else:
                self.after(
                    0,
                    success_callback,
                    location,
                )

        threading.Thread(
            target=worker,
            daemon=True,
            name="neon-moon-geocoding",
        ).start()

    def _refresh_saved_location_after_upgrade(self) -> None:
        """Retrieve full location data for an older saved ZIP code."""
        if self.saved_zip_code is None:
            return

        self.status_variable.set(
            f"Verifying saved ZIP {self.saved_zip_code}..."
        )

        def handle_success(location: LocationData) -> None:
            """Save the migrated location and begin a full refresh."""
            try:
                self._apply_location(
                    location,
                    save_to_disk=True,
                )
            except OSError:
                self.status_variable.set(
                    "Location was found but could not be saved."
                )
                return

            self._refresh_all_data(manual=False)

        def handle_not_found(error_message: str) -> None:
            """Ask the user to replace an unrecognized saved ZIP."""
            self.status_variable.set(
                f"{error_message} Use Change Location."
            )

        def handle_error(error_message: str) -> None:
            """Explain why automatic migration could not finish."""
            self.status_variable.set(
                f"{error_message} The saved ZIP remains available."
            )

        self._lookup_location_async(
            zip_code=self.saved_zip_code,
            success_callback=handle_success,
            not_found_callback=handle_not_found,
            error_callback=handle_error,
        )

    def _open_zip_dialog(self, first_run: bool) -> None:
        """Open the first-run or Change Location ZIP-code dialog."""
        if (
            self.location_dialog is not None
            and self.location_dialog.winfo_exists()
        ):
            self.location_dialog.focus_force()
            return

        dialog = ctk.CTkToplevel(self)
        self.location_dialog = dialog

        dialog.title("Set Location")
        dialog.geometry("440x330")
        dialog.resizable(False, False)
        dialog.configure(fg_color=COLOR_BACKGROUND)
        dialog.transient(self)
        dialog.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(
            dialog,
            text="SET YOUR LOCATION",
            text_color=COLOR_CYAN,
            font=ctk.CTkFont(
                family=FONT_FAMILY_CONDENSED,
                size=24,
                weight="bold",
            ),
        )
        title_label.grid(
            row=0,
            column=0,
            padx=24,
            pady=(28, 8),
        )

        message_label = ctk.CTkLabel(
            dialog,
            text=(
                "Enter a five-digit U.S. ZIP code. Neon Moon "
                "will verify it and retrieve live local data."
            ),
            text_color=COLOR_MUTED,
            wraplength=370,
            justify="center",
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=13,
            ),
        )
        message_label.grid(
            row=1,
            column=0,
            padx=24,
            pady=(0, 16),
        )

        zip_entry = ctk.CTkEntry(
            dialog,
            width=220,
            height=42,
            justify="center",
            placeholder_text="Example: 40229",
            fg_color=COLOR_PANEL_ALT,
            border_color=COLOR_PURPLE,
            text_color=COLOR_WHITE,
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=18,
            ),
        )
        zip_entry.grid(row=2, column=0, pady=4)
        zip_entry.focus_set()

        if self.saved_zip_code is not None:
            zip_entry.insert(0, self.saved_zip_code)

        dialog_status_variable = tk.StringVar()

        status_label = ctk.CTkLabel(
            dialog,
            textvariable=dialog_status_variable,
            text_color=COLOR_ERROR,
            wraplength=360,
            justify="center",
            font=ctk.CTkFont(
                family=FONT_FAMILY,
                size=12,
            ),
        )
        status_label.grid(
            row=3,
            column=0,
            pady=(5, 7),
        )

        button_frame = ctk.CTkFrame(
            dialog,
            fg_color="transparent",
        )
        button_frame.grid(row=4, column=0, pady=6)

        save_button = ctk.CTkButton(
            button_frame,
            text="Verify and Save",
            width=145,
            fg_color="#0B3149",
            hover_color="#114961",
            border_width=1,
            border_color=COLOR_CYAN,
            text_color=COLOR_CYAN,
        )
        save_button.grid(row=0, column=0, padx=6)

        cancel_button = ctk.CTkButton(
            button_frame,
            text="Cancel",
            width=110,
            fg_color="transparent",
            hover_color="#2A1632",
            border_width=1,
            border_color=COLOR_PINK,
            text_color=COLOR_PINK,
        )
        cancel_button.grid(row=0, column=1, padx=6)

        def set_dialog_controls_enabled(enabled: bool) -> None:
            """Enable or disable location-dialog controls together."""
            control_state = "normal" if enabled else "disabled"
            zip_entry.configure(state=control_state)
            save_button.configure(state=control_state)
            cancel_button.configure(state=control_state)

        def close_dialog() -> None:
            """Release and destroy the modal location dialog."""
            if dialog.winfo_exists():
                dialog.grab_release()
                dialog.destroy()

            self.location_dialog = None

        def handle_success(location: LocationData) -> None:
            """Save a verified location and start live updates."""
            if not dialog.winfo_exists():
                return

            try:
                self._apply_location(
                    location,
                    save_to_disk=True,
                )
            except OSError:
                dialog_status_variable.set(
                    "The location was found, but it could not be saved."
                )
                set_dialog_controls_enabled(True)
                return

            self.status_variable.set(
                f"Location changed to {location.display_name}."
            )
            close_dialog()
            self.after(
                100,
                lambda: self._refresh_all_data(manual=False),
            )

        def handle_not_found(_error_message: str) -> None:
            """Ask for another ZIP code after an unsuccessful lookup."""
            if not dialog.winfo_exists():
                return

            dialog_status_variable.set(
                "Please enter an accurate five-digit U.S. ZIP code."
            )
            status_label.configure(text_color=COLOR_ERROR)
            set_dialog_controls_enabled(True)
            zip_entry.focus_set()

        def handle_error(error_message: str) -> None:
            """Report a connection or geocoding service problem."""
            if not dialog.winfo_exists():
                return

            dialog_status_variable.set(
                f"{error_message} Check your connection and try again."
            )
            status_label.configure(text_color=COLOR_WARNING)
            set_dialog_controls_enabled(True)

        def verify_and_save_location() -> None:
            """Validate ZIP format, then verify it through geocoding."""
            entered_zip_code = zip_entry.get().strip()

            if not self._is_valid_zip_format(entered_zip_code):
                dialog_status_variable.set(
                    "Please enter an accurate five-digit U.S. ZIP code."
                )
                status_label.configure(text_color=COLOR_ERROR)
                return

            dialog_status_variable.set("Verifying ZIP code...")
            status_label.configure(text_color=COLOR_SUCCESS)
            set_dialog_controls_enabled(False)

            self._lookup_location_async(
                zip_code=entered_zip_code,
                success_callback=handle_success,
                not_found_callback=handle_not_found,
                error_callback=handle_error,
            )

        def cancel_dialog() -> None:
            """Close the app when required setup is canceled."""
            if first_run and self.saved_zip_code is None:
                self.destroy()
            else:
                close_dialog()

        save_button.configure(command=verify_and_save_location)
        cancel_button.configure(command=cancel_dialog)
        zip_entry.bind(
            "<Return>",
            lambda _event: verify_and_save_location(),
        )
        dialog.protocol("WM_DELETE_WINDOW", cancel_dialog)

        # Wait until Ubuntu has displayed the window before making it modal.
        dialog.update_idletasks()
        dialog.wait_visibility()

        try:
            dialog.grab_set()
        except tk.TclError:
            # The dialog can still function even if the window manager
            # temporarily refuses the modal grab.
            pass

        zip_entry.focus_set()

    def _close_application(self) -> None:
        """Cancel scheduled work and close the application safely."""
        self.refresh_scheduler.cancel_all()

        if self.background_resize_job is not None:
            try:
                self.after_cancel(self.background_resize_job)
            except Exception:
                pass

        self.destroy()
