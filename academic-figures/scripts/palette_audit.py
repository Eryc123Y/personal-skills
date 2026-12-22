#!/usr/bin/env python3
"""Audit sRGB palette contrast (WCAG 2.2) and heuristic grayscale separation (CIE L*).

Adapted from K-Dense-AI/scientific-agent-skills (MIT) into a standalone,
zero-dependency stdlib Python CLI with Eric's validated house palettes built in.

Examples:
    python3 -B palette_audit.py --list-palettes
    python3 -B palette_audit.py --palette zlab
    python3 -B palette_audit.py --color "#483E8C" --color "#1B76D2" --color "#DC8969"
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "1.0"
DEFAULT_BACKGROUND = "#FFFFFF"
DEFAULT_GRAYSCALE_DELTA = 10.0
ROLE_THRESHOLDS = {
    "graphical": 3.0,
    "large-text": 3.0,
    "normal-text": 4.5,
    "enhanced-text": 7.0,
}

BUNDLED_PALETTES: dict[str, list[str]] = {
    "zlab": ["#483E8C", "#1B76D2", "#DC8969"],
    "paperfig": ["#0F4D92", "#8BCF8B", "#B64342", "#42949E", "#9A4D8E", "#767676"],
    "okabe_ito": ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#000000"],
    "soft_pastel_accents": ["#24577C", "#87501B", "#2A7B76", "#9A4D8E"],
    "cns_clean": ["#2B5B84", "#D95F02", "#1B9E77", "#7570B3", "#666666"],
}


class CliError(ValueError):
    """Expected CLI argument or validation error."""


def positive_float(value: str) -> float:
    try:
        parsed = float(value)
    except ValueError as exc:
        raise CliError(f"expected a number, got {value!r}") from exc
    if not (parsed > 0 and math.isfinite(parsed)):
        raise CliError("value must be finite and greater than zero")
    return parsed


def emit_json(document: dict[str, Any], *, output: str | None = None, force: bool = False) -> None:
    payload = (json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    if output is None:
        sys.stdout.write(payload.decode("utf-8"))
        return
    dest = Path(output).expanduser().resolve()
    if dest.exists() and not force:
        raise CliError(f"refusing to overwrite existing output without --force: {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dest.name}.", suffix=".tmp", dir=dest.parent)
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()


def parse_hex_color(value: str) -> tuple[int, int, int]:
    normalized = value.strip().lstrip("#")
    if len(normalized) != 6:
        raise CliError(f"expected six-digit hex color, got {value!r}")
    try:
        return (
            int(normalized[0:2], 16),
            int(normalized[2:4], 16),
            int(normalized[4:6], 16),
        )
    except ValueError as exc:
        raise CliError(f"invalid hex color: {value!r}") from exc


def canonical_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{channel:02X}" for channel in rgb)


def _linear_channel(channel: int) -> float:
    encoded = channel / 255.0
    return encoded / 12.92 if encoded <= 0.04045 else ((encoded + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    red, green, blue = (_linear_channel(channel) for channel in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: tuple[int, int, int], second: tuple[int, int, int]) -> float:
    first_l = relative_luminance(first)
    second_l = relative_luminance(second)
    lighter = max(first_l, second_l)
    darker = min(first_l, second_l)
    return (lighter + 0.05) / (darker + 0.05)


def cie_lstar(rgb: tuple[int, int, int]) -> float:
    luminance = relative_luminance(rgb)
    delta = 6.0 / 29.0
    if luminance > delta**3:
        transformed = luminance ** (1.0 / 3.0)
    else:
        transformed = luminance / (3.0 * delta**2) + 4.0 / 29.0
    return 116.0 * transformed - 16.0


def audit_palette(
    colors: Iterable[str],
    *,
    background: str = DEFAULT_BACKGROUND,
    role: str = "graphical",
    contrast_threshold: float | None = None,
    grayscale_min_delta: float = DEFAULT_GRAYSCALE_DELTA,
    name: str | None = None,
) -> dict[str, Any]:
    if role not in ROLE_THRESHOLDS and contrast_threshold is None:
        raise CliError(f"unknown role {role!r}; provide an explicit --contrast-threshold")
    threshold = float(contrast_threshold) if contrast_threshold is not None else ROLE_THRESHOLDS[role]
    if not math.isfinite(threshold) or threshold <= 1:
        raise CliError("contrast threshold must be finite and greater than 1")
    if not math.isfinite(grayscale_min_delta) or grayscale_min_delta <= 0:
        raise CliError("grayscale delta threshold must be positive and finite")

    canonical = [canonical_hex(parse_hex_color(color)) for color in colors]
    if not canonical:
        raise CliError("at least one color is required")
    if len(canonical) > 32:
        raise CliError("palette is limited to 32 colors")
    background_rgb = parse_hex_color(background)
    background_hex = canonical_hex(background_rgb)

    color_records: list[dict[str, Any]] = []
    parsed: list[tuple[int, int, int]] = []
    for index, color in enumerate(canonical):
        rgb = parse_hex_color(color)
        parsed.append(rgb)
        ratio = contrast_ratio(rgb, background_rgb)
        color_records.append(
            {
                "index": index,
                "hex": color,
                "rgb": list(rgb),
                "relative_luminance": round(relative_luminance(rgb), 6),
                "cie_lstar": round(cie_lstar(rgb), 3),
                "contrast_against_background": round(ratio, 3),
                "background_screen": "pass" if ratio >= threshold else "review",
            }
        )

    pair_records: list[dict[str, Any]] = []
    for first, second in itertools.combinations(range(len(parsed)), 2):
        first_rgb = parsed[first]
        second_rgb = parsed[second]
        delta = abs(cie_lstar(first_rgb) - cie_lstar(second_rgb))
        pair_records.append(
            {
                "first_index": first,
                "second_index": second,
                "first_hex": canonical[first],
                "second_hex": canonical[second],
                "contrast_ratio": round(contrast_ratio(first_rgb, second_rgb), 3),
                "grayscale_delta_lstar": round(delta, 3),
                "grayscale_screen": "pass" if delta >= grayscale_min_delta else "review",
            }
        )

    background_reviews = sum(item["background_screen"] == "review" for item in color_records)
    grayscale_reviews = sum(item["grayscale_screen"] == "review" for item in pair_records)
    return {
        "schema_version": SCHEMA_VERSION,
        "palette": {
            "name": name,
            "colors": color_records,
            "color_count": len(color_records),
        },
        "background": background_hex,
        "contrast_screen": {
            "role": role,
            "threshold": threshold,
            "review_count": background_reviews,
        },
        "grayscale_screen": {
            "minimum_delta_lstar": grayscale_min_delta,
            "review_count": grayscale_reviews,
            "pair_count": len(pair_records),
        },
        "pairs": pair_records,
        "notice": (
            "Pair colors with redundant encodings (markers, line styles, hatches, "
            "or direct labels) whenever grayscale_screen flags close L* pairs."
        ),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--palette", help="Bundled palette name (use --list-palettes)")
    source.add_argument("--color", action="append", default=[], help="Six-digit hex color; repeatable")
    parser.add_argument("--list-palettes", action="store_true", help="Print bundled palette names and exit")
    parser.add_argument("--background", default=DEFAULT_BACKGROUND, help="Background hex color (default #FFFFFF)")
    parser.add_argument("--role", choices=sorted(ROLE_THRESHOLDS), default="graphical")
    parser.add_argument("--contrast-threshold", type=positive_float, help="Override WCAG role threshold")
    parser.add_argument(
        "--grayscale-min-delta",
        type=positive_float,
        default=DEFAULT_GRAYSCALE_DELTA,
        help=f"Minimum CIE L* separation (default: {DEFAULT_GRAYSCALE_DELTA})",
    )
    parser.add_argument("--fail-on", choices=("none", "background", "grayscale", "any"), default="none")
    parser.add_argument("--output", help="Optional JSON report path")
    parser.add_argument("--force", action="store_true", help="Overwrite existing output file")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.list_palettes:
            emit_json(
                {
                    "schema_version": SCHEMA_VERSION,
                    "palettes": {
                        name: {"count": len(colors), "colors": colors}
                        for name, colors in sorted(BUNDLED_PALETTES.items())
                    },
                },
                output=args.output,
                force=args.force,
            )
            return 0
        if args.palette:
            if args.palette not in BUNDLED_PALETTES:
                raise CliError(
                    f"unknown palette {args.palette!r}; available: {', '.join(sorted(BUNDLED_PALETTES))}"
                )
            colors = BUNDLED_PALETTES[args.palette]
            palette_name = args.palette
        else:
            colors = args.color
            palette_name = "custom"
        if not colors:
            raise CliError("provide --palette or at least one --color")

        report = audit_palette(
            colors,
            background=args.background,
            role=args.role,
            contrast_threshold=args.contrast_threshold,
            grayscale_min_delta=args.grayscale_min_delta,
            name=palette_name,
        )
        emit_json(report, output=args.output, force=args.force)
        bg_fail = report["contrast_screen"]["review_count"] > 0
        gs_fail = report["grayscale_screen"]["review_count"] > 0
        should_fail = (
            (args.fail_on in {"background", "any"} and bg_fail)
            or (args.fail_on in {"grayscale", "any"} and gs_fail)
        )
        return 1 if should_fail else 0
    except CliError as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
