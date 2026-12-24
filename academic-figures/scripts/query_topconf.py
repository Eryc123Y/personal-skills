#!/usr/bin/env python3
"""Query topconf-paper-figure-gallery metadata and optionally build one contact sheet.

Uses only Python stdlib for metadata lookup/filtering (caching figures.json outside Git).
Requires Pillow only when --contact-sheet is passed (run via `uv run --no-project --with pillow`).

Data source: https://topconf-paper-figure-gallery.cn/data/figures.json
Code license in upstream repo: MIT. Paper images remain copyright of original authors/publishers
and are fetched strictly as ephemeral layout/structure references (never vendored or copied).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

INDEX_URL = "https://topconf-paper-figure-gallery.cn/data/figures.json"
IMAGE_BASE = "https://topconf-paper-figure-gallery.cn/"
DEFAULT_CACHE = Path(os.environ.get("TOPCONF_CACHE", Path.home() / ".cache" / "academic-figures" / "topconf_figures.json"))
DEFAULT_TTL_DAYS = 7.0
USER_AGENT = "academic-figures-query-topconf/1.0"


def parse_csv(values: list[str] | None) -> list[str]:
    if not values:
        return []
    out: list[str] = []
    for raw in values:
        for part in raw.split(","):
            s = part.strip().lower()
            if s:
                out.append(s)
    return out


def fetch_index(cache_path: Path, ttl_days: float, refresh: bool) -> list[dict[str, Any]]:
    now = time.time()
    use_cache = (
        not refresh
        and cache_path.is_file()
        and cache_path.stat().st_size > 1000
        and (now - cache_path.stat().st_mtime) < ttl_days * 86400.0
    )
    if use_cache:
        return json.loads(cache_path.read_text(encoding="utf-8"))

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(INDEX_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = resp.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        if cache_path.is_file() and cache_path.stat().st_size > 1000:
            print(f"[warn] fetch failed ({exc}); using stale cache {cache_path}", file=sys.stderr)
            return json.loads(cache_path.read_text(encoding="utf-8"))
        raise SystemExit(f"error: failed to fetch {INDEX_URL}: {exc}")

    parsed = json.loads(payload.decode("utf-8"))
    if not isinstance(parsed, list):
        raise SystemExit("error: unexpected JSON root (expected list)")
    tmp_path = cache_path.with_suffix(".json.tmp")
    tmp_path.write_bytes(payload)
    tmp_path.replace(cache_path)
    return parsed


def score_entry(
    entry: dict[str, Any],
    terms: list[str],
    venues: set[str],
    patterns: set[str],
    tiers: set[str],
    year_min: int | None,
    year_max: int | None,
    ar_min: float,
    ar_max: float,
    min_hits: int,
) -> dict[str, Any] | None:
    venue = str(entry.get("venue") or "").lower()
    if venues and venue not in venues:
        return None
    pattern = str(entry.get("pattern") or "").lower()
    if patterns and pattern not in patterns:
        return None
    tier = str(entry.get("tier") or "").lower()
    if tiers and tier not in tiers:
        return None
    year = entry.get("year")
    if year_min is not None and (not isinstance(year, int) or year < year_min):
        return None
    if year_max is not None and (not isinstance(year, int) or year > year_max):
        return None

    w_px = float(entry.get("w") or 0)
    h_px = float(entry.get("h") or 0)
    if w_px <= 0 or h_px <= 0:
        return None
    ar = round(w_px / h_px, 2)
    if ar < ar_min or ar > ar_max:
        return None

    title = str(entry.get("title") or "")
    title_l = title.lower()
    hits: list[str] = []
    score = 0.0
    for term in terms:
        if " " in term or "-" in term:
            matched = term in title_l
        else:
            matched = re.search(r"\b" + re.escape(term) + r"\b", title_l) is not None
        if matched:
            hits.append(term)
            score += 3.0 if len(term) >= 5 else 2.0
    if terms and len(hits) < min_hits:
        return None

    # Prefer well-proportioned double-column figures (AR 2.0-2.6) and curated oral/spotlight tiers.
    # Intentionally ignore upstream score_gallery (missing on most newer records and biased to AR > 3.4).
    if 2.0 <= ar <= 2.6:
        score += 1.0
    if tier in ("best", "oral"):
        score += 1.2
    elif tier == "spotlight":
        score += 0.7
    if pattern in ("framework", "architecture", "pipeline"):
        score += 0.4

    image_rel = str(entry.get("image") or "").lstrip("/")
    if not image_rel:
        return None

    return {
        "id": entry.get("id"),
        "venue": venue,
        "year": year,
        "tier": tier or None,
        "pattern": pattern,
        "title": title,
        "figure_number": entry.get("figure_number"),
        "w": int(w_px),
        "h": int(h_px),
        "aspect_ratio": ar,
        "matched_terms": hits,
        "rank_score": round(score, 2),
        "paper_url": entry.get("paper"),
        "image_url": IMAGE_BASE + image_rel,
    }


def download_image(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def build_contact_sheet(items: list[dict[str, Any]], out_path: Path, max_panels: int) -> Path:
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        raise SystemExit(
            f"error: Pillow is required for --contact-sheet ({exc}). "
            "Run via: uv run --no-project --with pillow python scripts/query_topconf.py ..."
        )

    selected = items[:max_panels]
    if not selected:
        raise SystemExit("error: no matching items to render into contact sheet")

    loaded: list[tuple[dict[str, Any], Image.Image]] = []
    for item in selected:
        try:
            raw = download_image(item["image_url"])
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            loaded.append((item, img))
        except Exception as exc:
            print(f"[warn] skipped {item['id']}: {exc}", file=sys.stderr)

    if not loaded:
        raise SystemExit("error: failed to download any reference images")

    cols = 1 if len(loaded) == 1 else 2
    rows = (len(loaded) + cols - 1) // cols
    cell_w, cell_h, pad, hdr = 1100, 480, 20, 34
    canvas = Image.new("RGB", (cols * cell_w + (cols + 1) * pad, rows * (cell_h + hdr) + (rows + 1) * pad), (248, 249, 251))
    draw = ImageDraw.Draw(canvas)

    for idx, (item, img) in enumerate(loaded):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = pad + r * (cell_h + hdr + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h + hdr], outline=(180, 188, 198), width=2, fill=(255, 255, 255))
        tier_s = f" {item['tier']}" if item.get("tier") else ""
        label = f"{idx + 1}. {item['venue'].upper()} {item['year']}{tier_s} [{item['pattern']}] AR={item['aspect_ratio']} - {item['title'][:72]}"
        draw.text((x0 + 10, y0 + 10), label, fill=(20, 30, 45))
        img.thumbnail((cell_w - 16, cell_h - 16), Image.Resampling.LANCZOS)
        ix = x0 + (cell_w - img.width) // 2
        iy = y0 + hdr + (cell_h - img.height) // 2
        canvas.paste(img, (ix, iy))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Filter topconf-paper-figure-gallery metadata and optionally build a single contact sheet.")
    parser.add_argument("--query", "-q", action="append", help="Comma-separated title keyword(s) (repeatable)")
    parser.add_argument("--venue", action="append", help="Filter venues (iclr,icml,neurips,cvpr,acl,aaai)")
    parser.add_argument("--pattern", action="append", help="Filter patterns (framework,architecture,pipeline,conceptual,teaser,taxonomy)")
    parser.add_argument("--tier", action="append", help="Filter tiers (oral,spotlight,best,honorable)")
    parser.add_argument("--year-min", type=int, default=None, help="Minimum publication year")
    parser.add_argument("--year-max", type=int, default=None, help="Maximum publication year")
    parser.add_argument("--ar-min", type=float, default=1.6, help="Minimum width/height aspect ratio (default: 1.6)")
    parser.add_argument("--ar-max", type=float, default=2.8, help="Maximum width/height aspect ratio (default: 2.8; skips wide poster banners)")
    parser.add_argument("--min-hits", type=int, default=1, help="Minimum matched keywords when --query is given (default: 1)")
    parser.add_argument("--top", type=int, default=8, help="Number of results to return (default: 8)")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE, help=f"Cache path (default: {DEFAULT_CACHE})")
    parser.add_argument("--ttl-days", type=float, default=DEFAULT_TTL_DAYS, help="Cache TTL in days (default: 7)")
    parser.add_argument("--refresh", action="store_true", help="Force re-download of figures.json")
    parser.add_argument("--json", action="store_true", help="Print results as JSON")
    parser.add_argument("--contact-sheet", type=Path, default=None, help="Download top N images (max 4) and tile into one JPEG contact sheet")
    parser.add_argument("--sheet-panels", type=int, default=4, help="Max panels in contact sheet (1-4, default: 4)")
    args = parser.parse_args()

    terms = parse_csv(args.query)
    venues = set(parse_csv(args.venue))
    patterns = set(parse_csv(args.pattern))
    tiers = set(parse_csv(args.tier))

    if args.sheet_panels < 1 or args.sheet_panels > 4:
        raise SystemExit("error: --sheet-panels must be between 1 and 4")

    data = fetch_index(args.cache, args.ttl_days, args.refresh)
    scored: list[dict[str, Any]] = []
    for entry in data:
        res = score_entry(
            entry=entry,
            terms=terms,
            venues=venues,
            patterns=patterns,
            tiers=tiers,
            year_min=args.year_min,
            year_max=args.year_max,
            ar_min=args.ar_min,
            ar_max=args.ar_max,
            min_hits=args.min_hits,
        )
        if res is not None:
            scored.append(res)

    scored.sort(key=lambda x: (-x["rank_score"], -(x["year"] or 0), str(x["id"])))
    top = scored[: max(1, args.top)]

    sheet_path_str: str | None = None
    if args.contact_sheet is not None:
        sheet_path = build_contact_sheet(top, args.contact_sheet, args.sheet_panels)
        sheet_path_str = str(sheet_path)

    if args.json:
        payload: dict[str, Any] = {
            "total_indexed": len(data),
            "matched": len(scored),
            "results": top,
        }
        if sheet_path_str is not None:
            payload["contact_sheet"] = sheet_path_str
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"Indexed: {len(data)} | Matched: {len(scored)} | Showing top {len(top)} (AR {args.ar_min}-{args.ar_max})")
    for i, item in enumerate(top, 1):
        tier_s = f" {item['tier']}" if item.get("tier") else ""
        fig_s = f" fig={item['figure_number']}" if item.get("figure_number") else ""
        hits_s = f" hits={','.join(item['matched_terms'])}" if item["matched_terms"] else ""
        print(f"{i:2d}. [{item['venue'].upper()} {item['year']}{tier_s}] ({item['pattern']}, AR={item['aspect_ratio']}{fig_s}) {item['title']}{hits_s}")
        print(f"    img: {item['image_url']}")
    if sheet_path_str is not None:
        print(f"Contact sheet: {sheet_path_str}")
    print("Note: borrow layout skeleton only; reject drop shadows, clip-art icons, and rainbow palettes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
