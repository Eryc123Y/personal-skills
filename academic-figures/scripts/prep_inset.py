#!/usr/bin/env python3
"""Prepare a white-background AI-generated inset for Typst/CeTZ or HTML/SVG composition.

Purifies near-white JPEG compression haze to pure #FFFFFF, trims excess white
margins with uniform padding, writes a lossless PNG, and optionally measures
horizontal center fractions of distinct subjects inside a vertical band (for
example, a row of cameras along the bottom of an inset) so vector labels and
ticks can align deterministically.

Run with uv:
  uv run --no-project --with pillow --with numpy python prep_inset.py in.jpg out.png --json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def parse_band(spec: str) -> tuple[float, float]:
    parts = spec.split(":")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("anchor band must use start:end format, e.g. 0.78:1.0")
    start, end = float(parts[0]), float(parts[1])
    if not (0.0 <= start < end <= 1.0):
        raise argparse.ArgumentTypeError("anchor band values must satisfy 0.0 <= start < end <= 1.0")
    return start, end


def detect_anchors(
    arr: np.ndarray,
    band: tuple[float, float],
    dark_threshold: int,
    min_pixels_per_col: int,
    min_span_px: int,
) -> list[dict[str, float | int]]:
    h, w, _ = arr.shape
    y0 = int(round(h * band[0]))
    y1 = int(round(h * band[1]))
    slab = arr[y0:y1, :, :]
    dark = np.any(slab < dark_threshold, axis=2)
    active = dark.sum(axis=0) >= min_pixels_per_col

    anchors: list[dict[str, float | int]] = []
    start: int | None = None
    for x, flag in enumerate(active):
        if flag and start is None:
            start = x
        elif not flag and start is not None:
            if x - start >= min_span_px:
                anchors.append(
                    {
                        "x0": start,
                        "x1": x,
                        "center_frac": round(((start + x) / 2.0) / w, 4),
                    }
                )
            start = None
    if start is not None and (w - start) >= min_span_px:
        anchors.append(
            {
                "x0": start,
                "x1": w,
                "center_frac": round(((start + w) / 2.0) / w, 4),
            }
        )
    return anchors


def prep_inset(
    src: Path,
    dst: Path,
    bg_threshold: int = 246,
    content_threshold: int = 245,
    pad: int = 12,
    anchor_band: tuple[float, float] | None = None,
    dark_threshold: int = 180,
    min_pixels_per_col: int = 5,
    min_span_px: int = 15,
) -> dict[str, object]:
    im = Image.open(src).convert("RGB")
    arr = np.array(im)

    bg_mask = (
        (arr[:, :, 0] > bg_threshold)
        & (arr[:, :, 1] > bg_threshold)
        & (arr[:, :, 2] > bg_threshold)
    )
    clean = arr.copy()
    clean[bg_mask] = [255, 255, 255]

    non_white = np.any(clean < content_threshold, axis=2)
    ys, xs = np.where(non_white)
    if len(xs) == 0 or len(ys) == 0:
        raise ValueError(f"No foreground pixels detected below threshold {content_threshold} in {src}")

    y0 = max(0, int(ys.min()) - pad)
    y1 = min(arr.shape[0], int(ys.max()) + pad + 1)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(arr.shape[1], int(xs.max()) + pad + 1)

    cropped = clean[y0:y1, x0:x1]
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cropped).save(dst, "PNG")

    h, w, _ = cropped.shape
    result: dict[str, object] = {
        "input": str(src),
        "output": str(dst),
        "crop_box": [x0, y0, x1, y1],
        "width": w,
        "height": h,
        "aspect": round(w / h, 4),
    }
    if anchor_band is not None:
        result["anchors"] = detect_anchors(
            cropped,
            band=anchor_band,
            dark_threshold=dark_threshold,
            min_pixels_per_col=min_pixels_per_col,
            min_span_px=min_span_px,
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Input raster image (JPG/PNG/WebP)")
    parser.add_argument("output", type=Path, help="Output cleaned PNG path")
    parser.add_argument("--bg-threshold", type=int, default=246, help="Near-white RGB cutoff pushed to #FFFFFF")
    parser.add_argument("--content-threshold", type=int, default=245, help="Foreground detection RGB cutoff")
    parser.add_argument("--pad", type=int, default=12, help="Uniform white margin around trimmed content (px)")
    parser.add_argument(
        "--anchor-band",
        type=parse_band,
        default=None,
        help="Optional vertical fraction slice start:end (e.g. 0.78:1.0) to measure subject x-centers",
    )
    parser.add_argument("--dark-threshold", type=int, default=180, help="RGB cutoff for anchor subject pixels")
    parser.add_argument("--min-span", type=int, default=15, help="Minimum horizontal subject span (px)")
    parser.add_argument("--json", action="store_true", help="Print metadata as JSON")
    args = parser.parse_args()

    info = prep_inset(
        src=args.input,
        dst=args.output,
        bg_threshold=args.bg_threshold,
        content_threshold=args.content_threshold,
        pad=args.pad,
        anchor_band=args.anchor_band,
        dark_threshold=args.dark_threshold,
        min_span_px=args.min_span,
    )
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print(f"Saved {info['output']} ({info['width']}x{info['height']}, aspect={info['aspect']})")
        if "anchors" in info:
            print("Anchors:", info["anchors"])


if __name__ == "__main__":
    main()
