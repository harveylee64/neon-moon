"""Generate the background and neon moon artwork for Version 1.2.0."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFilter

from constants import (
    ASSET_MANIFEST_PATH,
    ASSET_VERSION,
    BACKGROUND_IMAGE_PATH,
    MOON_ASSETS_DIRECTORY,
    PHASE_ASSET_FILENAMES,
    PHASE_PREVIEW_PATH,
)

MOON_CANVAS_SIZE = 520
MOON_CENTER_X = MOON_CANVAS_SIZE // 2
MOON_CENTER_Y = MOON_CANVAS_SIZE // 2
MOON_RADIUS = 180
MOON_LINE_WIDTH = 13

# Equal horizontal and vertical diameters guarantee a true circle.
MOON_CIRCLE_BOUNDS = (
    MOON_CENTER_X - MOON_RADIUS,
    MOON_CENTER_Y - MOON_RADIUS,
    MOON_CENTER_X + MOON_RADIUS,
    MOON_CENTER_Y + MOON_RADIUS,
)


def ensure_assets_exist() -> None:
    """Generate all assets when they are missing or from an older version."""
    required_paths = [
        BACKGROUND_IMAGE_PATH,
        PHASE_PREVIEW_PATH,
        *[
            MOON_ASSETS_DIRECTORY / filename
            for filename in PHASE_ASSET_FILENAMES.values()
        ],
    ]

    manifest_is_current = (
        ASSET_MANIFEST_PATH.exists()
        and ASSET_MANIFEST_PATH.read_text(encoding="utf-8").strip()
        == ASSET_VERSION
    )

    if manifest_is_current and all(path.exists() for path in required_paths):
        return

    BACKGROUND_IMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    MOON_ASSETS_DIRECTORY.mkdir(parents=True, exist_ok=True)

    generate_brick_background(BACKGROUND_IMAGE_PATH)

    for phase_key, filename in PHASE_ASSET_FILENAMES.items():
        generate_neon_phase(
            output_path=MOON_ASSETS_DIRECTORY / filename,
            phase_key=phase_key,
        )

    generate_phase_preview(PHASE_PREVIEW_PATH)
    ASSET_MANIFEST_PATH.write_text(ASSET_VERSION, encoding="utf-8")


def generate_brick_background(output_path: Path) -> None:
    """Create a visible but restrained dark-blue brick texture."""
    width = 1200
    height = 1600

    background = Image.new("RGB", (width, height), "#050814")
    draw = ImageDraw.Draw(background)

    # A subtle vertical and central blue gradient adds atmosphere.
    for y_coordinate in range(height):
        vertical_ratio = y_coordinate / max(1, height - 1)
        base_blue = int(19 + (8 * (1.0 - vertical_ratio)))
        draw.line(
            [(0, y_coordinate), (width, y_coordinate)],
            fill=(5, 8, base_blue),
        )

    brick_height = 72
    brick_width = 180
    mortar_color = (20, 31, 57)
    highlight_color = (12, 21, 42)

    for y_coordinate in range(0, height, brick_height):
        draw.line(
            [(0, y_coordinate), (width, y_coordinate)],
            fill=mortar_color,
            width=3,
        )
        draw.line(
            [(0, y_coordinate + 4), (width, y_coordinate + 4)],
            fill=highlight_color,
            width=2,
        )

        row_number = y_coordinate // brick_height
        horizontal_offset = 0 if row_number % 2 == 0 else brick_width // 2

        for x_coordinate in range(
            horizontal_offset,
            width,
            brick_width,
        ):
            draw.line(
                [
                    (x_coordinate, y_coordinate),
                    (
                        x_coordinate,
                        min(height, y_coordinate + brick_height),
                    ),
                ],
                fill=mortar_color,
                width=3,
            )

    # A faint noise layer prevents the background from looking flat.
    noise = Image.effect_noise((width, height), 16).convert("L")
    noise_layer = Image.new("RGB", (width, height), (11, 18, 34))
    noise_layer.putalpha(noise.point(lambda value: int(value * 0.09)))
    background = Image.alpha_composite(
        background.convert("RGBA"),
        noise_layer,
    ).convert("RGB")

    background = background.filter(ImageFilter.GaussianBlur(radius=0.45))
    background.save(output_path)


def _sample_circle_arc(
    start_degrees: float,
    end_degrees: float,
    steps: int = 240,
) -> list[tuple[float, float]]:
    """Return points along the moon's true circular outer boundary."""
    points: list[tuple[float, float]] = []

    for step_number in range(steps + 1):
        progress = step_number / steps
        angle_degrees = (
            start_degrees
            + ((end_degrees - start_degrees) * progress)
        )
        angle_radians = math.radians(angle_degrees)

        points.append(
            (
                MOON_CENTER_X
                + (MOON_RADIUS * math.cos(angle_radians)),
                MOON_CENTER_Y
                + (MOON_RADIUS * math.sin(angle_radians)),
            )
        )

    return points


def _sample_quadratic_curve(
    start_point: tuple[float, float],
    control_point: tuple[float, float],
    end_point: tuple[float, float],
    steps: int = 240,
) -> list[tuple[float, float]]:
    """Return points along a smooth quadratic terminator curve."""
    points: list[tuple[float, float]] = []

    for step_number in range(steps + 1):
        progress = step_number / steps
        inverse_progress = 1.0 - progress

        x_coordinate = (
            (inverse_progress ** 2) * start_point[0]
            + 2
            * inverse_progress
            * progress
            * control_point[0]
            + (progress ** 2) * end_point[0]
        )
        y_coordinate = (
            (inverse_progress ** 2) * start_point[1]
            + 2
            * inverse_progress
            * progress
            * control_point[1]
            + (progress ** 2) * end_point[1]
        )

        points.append((x_coordinate, y_coordinate))

    return points


def _create_phase_paths(
    phase_key: str,
) -> tuple[list[list[tuple[float, float]]], bool]:
    """Return line paths and whether the phase should use dim purple neon."""
    top_point = (MOON_CENTER_X, MOON_CENTER_Y - MOON_RADIUS)
    bottom_point = (MOON_CENTER_X, MOON_CENTER_Y + MOON_RADIUS)

    full_circle = _sample_circle_arc(-90, 270)
    right_semicircle = _sample_circle_arc(-90, 90)
    left_semicircle = _sample_circle_arc(90, 270)
    vertical_diameter = [top_point, bottom_point]

    if phase_key == "new_moon":
        return [full_circle], True

    if phase_key == "full_moon":
        return [full_circle], False

    if phase_key == "waxing_crescent":
        inner_curve = _sample_quadratic_curve(
            bottom_point,
            (MOON_CENTER_X + 100, MOON_CENTER_Y),
            top_point,
        )
        return [right_semicircle, inner_curve], False

    if phase_key == "waning_crescent":
        inner_curve = _sample_quadratic_curve(
            top_point,
            (MOON_CENTER_X - 100, MOON_CENTER_Y),
            bottom_point,
        )
        return [left_semicircle, inner_curve], False

    if phase_key == "first_quarter":
        return [right_semicircle, vertical_diameter], False

    if phase_key == "last_quarter":
        return [left_semicircle, vertical_diameter], False

    if phase_key == "waxing_gibbous":
        terminator_curve = _sample_quadratic_curve(
            top_point,
            (MOON_CENTER_X - 150, MOON_CENTER_Y),
            bottom_point,
        )
        # Draw only the illuminated right outer arc and the curved
        # terminator. A complete circle would incorrectly show the
        # unilluminated edge of the moon.
        return [right_semicircle, terminator_curve], False

    if phase_key == "waning_gibbous":
        terminator_curve = _sample_quadratic_curve(
            top_point,
            (MOON_CENTER_X + 150, MOON_CENTER_Y),
            bottom_point,
        )
        # Mirror the waxing-gibbous sign on the left side without
        # drawing an unwanted complete circular outline.
        return [left_semicircle, terminator_curve], False

    raise ValueError(f"Unsupported moon phase key: {phase_key}")


def _draw_paths(
    paths: Iterable[list[tuple[float, float]]],
) -> Image.Image:
    """Draw phase line paths into a monochrome mask."""
    line_mask = Image.new(
        "L",
        (MOON_CANVAS_SIZE, MOON_CANVAS_SIZE),
        0,
    )
    draw = ImageDraw.Draw(line_mask)

    for path_points in paths:
        draw.line(
            path_points,
            fill=255,
            width=MOON_LINE_WIDTH,
            joint="curve",
        )

    return line_mask


def _colorize_alpha(
    alpha_mask: Image.Image,
    rgb_color: tuple[int, int, int],
) -> Image.Image:
    """Create an RGBA layer using a supplied mask and RGB color."""
    layer = Image.new("RGBA", alpha_mask.size, (*rgb_color, 0))
    layer.putalpha(alpha_mask)
    return layer


def _build_neon_image(
    line_mask: Image.Image,
    use_dim_purple: bool,
) -> Image.Image:
    """Layer blurred and sharp copies of a line mask to simulate neon."""
    transparent_canvas = Image.new(
        "RGBA",
        line_mask.size,
        (0, 0, 0, 0),
    )

    if use_dim_purple:
        glow_layers = [
            ((54, 20, 120), 30, 0.50),
            ((120, 55, 220), 15, 0.72),
            ((180, 115, 255), 6, 0.90),
            ((235, 210, 255), 0, 1.00),
        ]
    else:
        glow_layers = [
            ((20, 75, 255), 30, 0.52),
            ((40, 190, 255), 15, 0.74),
            ((90, 235, 255), 6, 0.92),
            ((225, 252, 255), 0, 1.00),
        ]

    for layer_color, blur_radius, opacity in glow_layers:
        alpha_mask = (
            line_mask.filter(ImageFilter.GaussianBlur(blur_radius))
            if blur_radius
            else line_mask
        )

        if opacity < 1.0:
            alpha_mask = alpha_mask.point(
                lambda value, opacity=opacity: int(value * opacity)
            )

        transparent_canvas = Image.alpha_composite(
            transparent_canvas,
            _colorize_alpha(alpha_mask, layer_color),
        )

    return transparent_canvas


def generate_neon_phase(output_path: Path, phase_key: str) -> None:
    """Generate one transparent moon-phase neon sign."""
    phase_paths, use_dim_purple = _create_phase_paths(phase_key)
    line_mask = _draw_paths(phase_paths)
    neon_image = _build_neon_image(line_mask, use_dim_purple)
    neon_image.save(output_path)


def generate_phase_preview(output_path: Path) -> None:
    """Create a reference sheet showing all eight generated phase signs."""
    preview_width = 1040
    preview_height = 620
    preview = Image.new(
        "RGB",
        (preview_width, preview_height),
        "#050814",
    )
    draw = ImageDraw.Draw(preview)

    phase_order = [
        "new_moon",
        "waxing_crescent",
        "first_quarter",
        "waxing_gibbous",
        "full_moon",
        "waning_gibbous",
        "last_quarter",
        "waning_crescent",
    ]

    for phase_index, phase_key in enumerate(phase_order):
        phase_image = Image.open(
            MOON_ASSETS_DIRECTORY / PHASE_ASSET_FILENAMES[phase_key]
        ).convert("RGBA")
        phase_image.thumbnail((220, 220), Image.Resampling.LANCZOS)

        column_number = phase_index % 4
        row_number = phase_index // 4
        x_coordinate = 20 + (column_number * 255)
        y_coordinate = 10 + (row_number * 300)

        preview.paste(
            phase_image,
            (x_coordinate, y_coordinate),
            phase_image,
        )
        draw.text(
            (x_coordinate + 12, y_coordinate + 230),
            phase_key.replace("_", " ").title(),
            fill=(220, 228, 250),
        )

    preview.save(output_path)
