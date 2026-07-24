# Changelog

## Version 1.2.1

### Fixed

- Corrected the Ubuntu first-run and Change Location modal workflow by waiting until the dialog is visible before calling `grab_set()`.
- Added safe `tk.TclError` handling so a temporary window-manager refusal does not prevent the dialog from functioning.

### Preserved

- Live weather and local lunar calculations from Version 1.2.0.
- Cached startup data and partial-failure handling.
- Correct circular moon artwork and gibbous outlines.

## Version 1.2.0

### Added

- Live weather data.
- Local PyEphem lunar calculations.
- Dynamic moon-phase artwork selection.
- Live phase name and illumination.
- Live moonrise and moonset.
- Live moon age.
- Live next-full-moon date and time.
- Weather refresh every 30 minutes.
- Lunar refresh every 3 hours.
- Cached weather and lunar data.
- Manual full refresh.
- Partial-failure behavior.

### Changed

- The dashboard no longer starts with demonstration weather and lunar values.
- The Refresh button now updates all live information.
- Location changes clear data belonging to the previous ZIP code.

### Preserved

- Corrected circular moon artwork.
- Corrected gibbous outlines.
- ZIP-code validation and geocoding.
- Centered maximum-width layout.
