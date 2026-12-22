#!/usr/bin/env python3
"""typst_deck_check: single-command multi-page Typst slide/note auditor + Contact Sheet generator.

Replaces sequential per-page PNG reading (`slide-01..N.png` across v1..v5 iterations)
with one deterministic command:
1. Compiles `<input.typ>` once to `<out.pdf>` via `typst compile`.
2. Scans ALL pages via PyMuPDF (`<0.4s`) for:
   - Unembedded or Type 3 fonts;
   - Small text under `--floor` (`10.0 pt` default for `--mode slides`, `7.0 pt` for `--mode notes`);
   - Text-on-text bounding-box collisions and page-edge text clipping;
   - Sparse spillover pages (`<= 30` non-whitespace chars trailing a dense page).
3. Renders ONE vector-composited numbered Contact Sheet PNG (`<stem>_grid.png`) with
   color-coded borders (green=OK, amber=WARN, red=ERROR) so visual review takes 1 image read.
4. Selectively renders high-DPI (`220 DPI`) individual PNGs ONLY for `--zoom 3,9` pages
   or up to `--auto-zoom-errors 3` pages that triggered layout errors.

Usage:
  uv run --no-project --with pymupdf python typst_deck_check.py slides.typ --mode slides
  uv run --no-project --with pymupdf python typst_deck_check.py notes.typ --mode notes --zoom 2,5
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import shutil
import subprocess
import sys
from typing import Any

import pymupdf

MODE_FLOORS = {"slides": 10.0, "notes": 7.0}


def _ink_box(span: dict[str, Any]) -> pymupdf.Rect:
    x0, y0, x1, y1 = span["bbox"]
    dx, dy = span.get("dir", (1.0, 0.0))
    if abs(dx) >= abs(dy):
        h = y1 - y0
        return pymupdf.Rect(x0 + 0.3, y0 + 0.22 * h, x1 - 0.3, y1 - 0.20 * h)
    w = x1 - x0
    return pymupdf.Rect(x0 + 0.21 * w, y0 + 0.3, x1 - 0.21 * w, y1 - 0.3)


def audit_pdf_deck(
    pdf_path: pathlib.Path,
    *,
    mode: str = "slides",
    floor: float | None = None,
) -> dict[str, Any]:
    min_pt = floor if floor is not None else MODE_FLOORS.get(mode, 10.0)
    page_reports: list[dict[str, Any]] = []
    total_errors = 0
    total_warnings = 0

    with pymupdf.open(pdf_path) as doc:
        page_count = len(doc)
        prev_chars = 0
        for idx, page in enumerate(doc):
            pnum = idx + 1
            W, H = float(page.rect.width), float(page.rect.height)
            errs: list[str] = []
            warns: list[str] = []

            for _, ext, kind, base, *_ in page.get_fonts(full=True):
                if kind == "Type3":
                    errs.append("Type 3 bitmap font detected")
                elif ext == "n/a":
                    errs.append(f"font not embedded: {base}")

            spans = [
                dict(sp, dir=ln.get("dir", (1.0, 0.0)), line=(blk["number"], li))
                for blk in page.get_text("dict")["blocks"]
                for li, ln in enumerate(blk.get("lines", []))
                for sp in ln["spans"]
                if sp["text"].strip()
            ]
            char_count = sum(len(sp["text"].strip()) for sp in spans)

            small_samples = [
                f"{sp['size']:.1f}pt '{sp['text'].strip()[:24]}'"
                for sp in spans
                if sp["size"] < min_pt - 0.1
            ]
            if small_samples:
                warns.append(
                    f"{len(small_samples)} span(s) below {min_pt:g}pt floor (e.g. {small_samples[0]})"
                )

            boxes = [(_ink_box(sp), sp) for sp in spans]
            clipped: list[str] = []
            overlaps: list[str] = []
            for i, (a, sa) in enumerate(boxes):
                if a.x0 < -0.5 or a.y0 < -0.5 or a.x1 > W + 0.5 or a.y1 > H + 0.5:
                    clipped.append(sa["text"].strip()[:24])
                for b, sb in boxes[i + 1 :]:
                    over = a & b
                    s1, s2 = sa["text"].strip(), sb["text"].strip()
                    if (
                        sa["line"] != sb["line"]
                        and s1 not in s2
                        and s2 not in s1
                        and not over.is_empty
                        and over.get_area() > 0.6
                    ):
                        overlaps.append(f"'{s1[:18]}' / '{s2[:18]}'")

            if clipped:
                errs.append(f"edge clipping ({len(clipped)}x, e.g. '{clipped[0]}')")
            if overlaps:
                errs.append(f"text collision ({len(overlaps)}x, e.g. {overlaps[0]})")

            # Detect accidental overflow spillover page (tiny fragment right after a full slide/page).
            if pnum > 1 and 0 < char_count <= 28 and prev_chars >= 120:
                warns.append(f"sparse page ({char_count} chars after {prev_chars}-char page; possible overflow spillover)")
            prev_chars = char_count

            dedup_e = sorted(set(errs))
            dedup_w = sorted(set(warns))
            total_errors += len(dedup_e)
            total_warnings += len(dedup_w)
            page_reports.append(
                {
                    "page": pnum,
                    "width_pt": round(W, 1),
                    "height_pt": round(H, 1),
                    "chars": char_count,
                    "errors": dedup_e,
                    "warnings": dedup_w,
                    "status": "ERROR" if dedup_e else ("WARN" if dedup_w else "OK"),
                }
            )

    return {
        "ok": total_errors == 0,
        "pdf": str(pdf_path),
        "mode": mode,
        "floor_pt": min_pt,
        "pages": page_count,
        "errors": total_errors,
        "warnings": total_warnings,
        "page_reports": page_reports,
    }


def render_contact_sheet_and_zooms(
    pdf_path: pathlib.Path,
    report: dict[str, Any],
    *,
    grid_png: pathlib.Path,
    cols: int = 4,
    zoom_pages: set[int] | None = None,
    auto_zoom_errors: int = 3,
) -> tuple[str, list[str]]:
    """Compose a vector-sharp numbered Contact Sheet PNG and selective high-DPI zoom PNGs."""
    zoom_targets: set[int] = set(zoom_pages or set())
    err_pages = [pr["page"] for pr in report["page_reports"] if pr["status"] == "ERROR"]
    for ep in err_pages[: max(0, auto_zoom_errors)]:
        zoom_targets.add(ep)

    zoomed_paths: list[str] = []
    with pymupdf.open(pdf_path) as src:
        n = len(src)
        if n == 0:
            return "", []
        eff_cols = max(1, min(cols, n))
        rows = int(math.ceil(n / eff_cols))
        p0 = src[0].rect
        aspect = float(p0.height) / max(1.0, float(p0.width))
        tile_w = 220.0
        tile_h = tile_w * aspect
        pad = 12.0
        head_h = 16.0
        sheet_w = pad + eff_cols * (tile_w + pad)
        sheet_h = pad + rows * (tile_h + head_h + pad)

        sheet_doc = pymupdf.open()
        canvas = sheet_doc.new_page(width=sheet_w, height=sheet_h)
        canvas.draw_rect(canvas.rect, color=None, fill=(0.96, 0.96, 0.97))

        status_colors = {
            "OK": (0.16, 0.62, 0.42),
            "WARN": (0.85, 0.55, 0.08),
            "ERROR": (0.84, 0.20, 0.24),
        }

        for idx in range(n):
            pr = report["page_reports"][idx]
            r_i, c_i = divmod(idx, eff_cols)
            x0 = pad + c_i * (tile_w + pad)
            y0 = pad + r_i * (tile_h + head_h + pad)
            label_pt = pymupdf.Point(x0 + 2, y0 + 11)
            st = pr["status"]
            col = status_colors[st]
            badge = f"#{idx + 1} {st}"
            if pr["errors"]:
                badge += f" ({len(pr['errors'])}E)"
            elif pr["warnings"]:
                badge += f" ({len(pr['warnings'])}W)"
            canvas.insert_text(label_pt, badge, fontsize=9.5, fontname="helv", color=col)

            target_rect = pymupdf.Rect(x0, y0 + head_h, x0 + tile_w, y0 + head_h + tile_h)
            canvas.draw_rect(target_rect, color=None, fill=(1.0, 1.0, 1.0))
            canvas.show_pdf_page(target_rect, src, idx)
            border_w = 2.0 if st != "OK" else 0.75
            canvas.draw_rect(target_rect, color=col, width=border_w)

            if (idx + 1) in zoom_targets:
                zp = grid_png.with_name(f"{pdf_path.stem}_p{idx + 1:02d}.png")
                src[idx].get_pixmap(dpi=220, alpha=False).save(str(zp))
                zoomed_paths.append(str(zp))

        grid_png.parent.mkdir(parents=True, exist_ok=True)
        canvas.get_pixmap(dpi=160, alpha=False).save(str(grid_png))
        sheet_doc.close()

    return str(grid_png), zoomed_paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", type=pathlib.Path, help="Input .typ source or compiled .pdf deck")
    ap.add_argument("--mode", choices=("slides", "notes"), default="slides", help="Preset font floor (slides=10pt, notes=7pt)")
    ap.add_argument("--floor", type=float, default=None, help="Override minimum font size in pt")
    ap.add_argument("--pdf", type=pathlib.Path, default=None, help="Output PDF path when compiling .typ")
    ap.add_argument("--grid", type=pathlib.Path, default=None, help="Output Contact Sheet PNG path")
    ap.add_argument("--cols", type=int, default=4, help="Columns in Contact Sheet grid (default 4)")
    ap.add_argument("--zoom", default="", help="Comma-separated 1-based page numbers to render at 220 DPI (e.g. 3,9)")
    ap.add_argument("--auto-zoom-errors", type=int, default=3, help="Auto-export 220-DPI PNGs for up to N error pages")
    ap.add_argument("--root", type=pathlib.Path, default=None, help="Optional Typst --root directory")
    ap.add_argument("--font-path", type=pathlib.Path, action="append", default=[], help="Optional Typst --font-path")
    ap.add_argument("--json", action="store_true", help="Emit JSON report")
    args = ap.parse_args(argv)

    src_path = args.target.resolve()
    if not src_path.is_file():
        print(f"typst_deck_check ERROR: file not found: {src_path}", file=sys.stderr)
        return 2

    if src_path.suffix.lower() == ".typ":
        typst_bin = shutil.which("typst")
        if not typst_bin:
            print("typst_deck_check ERROR: `typst` binary not found on PATH", file=sys.stderr)
            return 2
        pdf_path = (args.pdf or src_path.with_suffix(".pdf")).resolve()
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = [typst_bin, "compile"]
        if args.root:
            cmd.extend(["--root", str(args.root.resolve())])
        for fp in args.font_path:
            cmd.extend(["--font-path", str(fp.resolve())])
        cmd.extend([str(src_path), str(pdf_path)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or f"typst exited {proc.returncode}").strip()
            if args.json:
                print(json.dumps({"ok": False, "stage": "compile", "error": err}, indent=2))
            else:
                print(f"typst_deck_check COMPILE FAIL:\n{err}", file=sys.stderr)
            return 2
    else:
        pdf_path = src_path

    grid_png = (args.grid or pdf_path.with_name(f"{pdf_path.stem}_grid.png")).resolve()
    zoom_set: set[int] = set()
    if args.zoom.strip():
        for part in args.zoom.split(","):
            part = part.strip()
            if part.isdigit() and int(part) >= 1:
                zoom_set.add(int(part))

    rep = audit_pdf_deck(pdf_path, mode=args.mode, floor=args.floor)
    grid_out, zooms_out = render_contact_sheet_and_zooms(
        pdf_path,
        rep,
        grid_png=grid_png,
        cols=args.cols,
        zoom_pages=zoom_set,
        auto_zoom_errors=args.auto_zoom_errors,
    )
    rep["contact_sheet_png"] = grid_out
    rep["zoom_pngs"] = zooms_out

    if args.json:
        print(json.dumps(rep, indent=2, ensure_ascii=False))
    else:
        verdict = "PASS" if rep["ok"] else "FAIL"
        print(
            f"typst_deck_check {verdict}: {pdf_path.name} "
            f"({rep['pages']} pages, mode={rep['mode']}, floor={rep['floor_pt']:g}pt, "
            f"errors={rep['errors']}, warnings={rep['warnings']})"
        )
        print(f"  contact_sheet: {grid_out}")
        if zooms_out:
            print(f"  zoom_pngs:     {', '.join(zooms_out)}")
        flagged = [pr for pr in rep["page_reports"] if pr["errors"] or pr["warnings"]]
        for pr in flagged[:20]:
            issues = [f"ERR: {e}" for e in pr["errors"]] + [f"WARN: {w}" for w in pr["warnings"]]
            print(f"  page {pr['page']:02d} [{pr['status']}]: " + "; ".join(issues))
        if not flagged:
            print("  all pages clean (0 collisions, 0 edge clips, 0 font warnings).")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
