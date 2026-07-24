"""Application entry point for Neon Moon Version 1.2.1."""

import customtkinter as ctk

from asset_generator import ensure_assets_exist
from neon_moon_app import NeonMoonApp


def main() -> None:
    """Prepare image assets and start the CustomTkinter event loop."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    ensure_assets_exist()

    application = NeonMoonApp()
    application.mainloop()


if __name__ == "__main__":
    main()
