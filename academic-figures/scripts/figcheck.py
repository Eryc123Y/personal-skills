#!/usr/bin/env python3
"""figcheck: deterministic PDF print-fault & provenance auditor for academic figures.

Adapted from xzx34/PaperDraw (Apache-2.0) and extended with SciFig / PaperVizAgent
layout checks as a standalone zero-coupling CLI. Reads the compiled PDF directly,
so it audits Matplotlib, Typst, standalone LaTeX/TikZ, and HTML/Chrome outputs
identically.

Checks:
  page        matches target slot width (--width or --venue), single page only
  fonts       every face embedded; flags Type 3 glyph programs and serif/sans clashes
  ink         enforces pure-black/neutral label discipline; errors on multi-color text abuse
  slop        errors on web/Notion border-left callout stripes and chromatic sidebar brackets
  type        enforces --floor (default 6.5 pt) while allowing adjacent optical
              sub/superscripts down to --script-floor (4.5 pt); flags tilted text
              and global bold overuse
  jargon      warns on snake_case code identifiers or raw data/checkpoint filenames
  density     warns when total word count exceeds slot budget (85 single / 145 double)
  canvas      warns on dead margins / protruding-legend bounding-box waste (< 60%)
  collisions  text on text, text clipped by page edge; warns on text over mark
              or line segment slicing through text (Liang-Barsky)
  strokes     flags hairlines (< 0.4 pt) and poster-heavy box outlines (> 2.2 pt)
  coverage    optional --expect-terms check for planned Step-0 labels
  provenance  optional --data Decimal scientific-notation numeric proofreader

Run with uv:
  uv run --no-project --with pymupdf python figcheck.py figure.pdf --venue icml-double
  uv run --no-project --with pymupdf python figcheck.py figure.pdf --width 486 --data results.json
"""

from __future__ import annotations

import argparse
import collections
import decimal
import json
import pathlib
import re
import sys
from decimal import Decimal, InvalidOperation
from typing import Any

sys.dont_write_bytecode = True

import pymupdf

DEFAULT_FLOOR = 6.5
DEFAULT_SCRIPT_FLOOR = 4.5
SINGLE_COL_MAX_WORDS = 85
DOUBLE_COL_MAX_WORDS = 145

VENUE_WIDTHS_PT: dict[str, float] = {
    "icml-single": 234.0,
    "icml-double": 486.0,
    "cvpr-single": 234.0,
    "cvpr-double": 495.0,
    "iccv-single": 234.0,
    "iccv-double": 495.0,
    "neurips": 396.0,
    "iclr": 396.0,
    "ieee-single": 252.0,
    "ieee-double": 515.5,
    "acm-single": 239.76,
    "acm-double": 504.0,
}

SUBSET_PREFIX_RE = re.compile(r"^[A-Z]{6}\+")
STYLE_SUFFIX_RE = re.compile(
    r"(?:[-,](?:BoldItalic|BoldOblique|Bold|Italic|Oblique|Regular|Roman|Medium|Light|Semibold|Regu|Bol|Ita))?(?:PS)?(?:MT)?$",
    re.IGNORECASE,
)
SNAKE_JARGON_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b")
FILE_JARGON_RE = re.compile(
    r"\b[\w.-]+\.(?:json|jsonl|csv|tsv|pt|pth|ckpt|safetensors|npy|npz|pkl|py|sh|yaml|yml)\b",
    re.IGNORECASE,
)
RAW_NUM_RE = re.compile(r"(?<![A-Za-z0-9_])[+-]?(?:\d+\.\d+|\d+)(?:[eE][+-]?\d+)?(?![A-Za-z0-9_])")
PDF_DEC_RE = re.compile(
    r"(?<![A-Za-z0-9_.])[+\-\u2212]?(?:\d+\.\d+(?:[eE][+\-\u2212]?\d+)?|\d+[eE][+\-\u2212]\d+)(?![A-Za-z0-9_])"
)

SERIF_FAMILIES = frozenset({
    "ComputerModern",
    "STIXSerif",
    "TimesNewRoman",
    "Times",
    "LibertinusSerif",
    "NewCM10",
    "DejaVuSerif",
    "NotoSerif",
})
SANS_FAMILIES = frozenset({
    "Arial/Helvetica",
    "DejaVuSans",
    "NotoSans",
    "Lexend",
    "Inter",
    "Roboto",
})
SANS_MATH_PREFIXES = (
    "newcmmath",
    "cambriamath",
    "latinmodernmath",
    "firamath",
    "zsfmi",
    "txsys",
    "txexs",
    "txsya",
    "txsyb",
    "txsyc",
    "ntxsy",
    "ntxex",
    "sfmath",
    "mathkerncmssi",
)


def _classify_font_family(base_name: str) -> str:
    """Normalize PDF font base name into a canonical family or '<math-companion>'."""
    clean = SUBSET_PREFIX_RE.sub("", base_name or "").strip()
    if not clean:
        return "Unknown"
    low = clean.lower()
    if low.startswith(("stixgeneral", "stixtwo")) and "sans" not in low:
        return "STIXSerif"
    if low.startswith("stix") or low.startswith(SANS_MATH_PREFIXES):
        return "<math-companion>"
    if re.match(r"^cm(?:r|mi|sy|ex|bx|ti)\d*$", low):
        return "ComputerModern"
    if re.match(r"^cmss(?:i|bx)?\d*$", low):
        return "Arial/Helvetica"
    fam = STYLE_SUFFIX_RE.sub("", clean).replace("-", "").replace(" ", "")
    if fam.lower() in (
        "arial",
        "helvetica",
        "helveticaneue",
        "liberationsans",
        "nimbussanl",
        "texgyreheros",
    ):
        return "Arial/Helvetica"
    return fam


def _is_bold_span(sp: dict[str, Any]) -> bool:
    font_name = str(sp.get("font", "")).lower()
    flags = int(sp.get("flags", 0))
    return bool(flags & 16) or ("bold" in font_name) or font_name.endswith(("-bol", "bx"))


def _is_chromatic_span_color(color_int: int) -> bool:
    """Return True if a 24-bit RGB text color is noticeably chromatic (non-black/gray/white)."""
    r = (color_int >> 16) & 255
    g = (color_int >> 8) & 255
    b = color_int & 255
    return (max(r, g, b) - min(r, g, b)) > 40


def _is_chromatic_stroke(rgb: Any) -> bool:
    """Return True if a PyMuPDF stroke tuple (r, g, b) in [0, 1] is chromatic."""
    if not isinstance(rgb, (tuple, list)) or len(rgb) != 3:
        return False
    vals = [float(c) for c in rgb]
    return (max(vals) - min(vals)) > 0.15


def _is_optical_script(
    sp: dict[str, Any],
    all_spans: list[dict[str, Any]],
    floor: float,
    script_floor: float,
) -> bool:
    """Return True if sp is a short sub/superscript sitting immediately beside a >=floor base glyph."""
    sz = float(sp["size"])
    if sz < script_floor - 0.05 or sz >= floor - 0.05:
        return False
    txt = sp["text"].strip()
    if not (1 <= len(txt) <= 4) or any(ch.isspace() for ch in txt):
        return False
    sx0, sy0, sx1, sy1 = sp["bbox"]
    sy_mid = 0.5 * (sy0 + sy1)
    for parent in all_spans:
        if parent is sp:
            continue
        psz = float(parent["size"])
        if psz < floor - 0.05 or psz < sz * 1.15:
            continue
        px0, py0, px1, py1 = parent["bbox"]
        ph = max(4.0, py1 - py0)
        horiz_right = -2.0 <= (sx0 - px1) <= 4.5
        horiz_left = -2.0 <= (px0 - sx1) <= 3.0
        vert_near = (py0 - 0.45 * ph) <= sy_mid <= (py1 + 0.45 * ph)
        if (horiz_right or horiz_left) and vert_near:
            return True
    return False


def ink_box(span: dict[str, Any]) -> pymupdf.Rect:
    """Estimate a text span's tight ink box by trimming ascender/descender slack."""
    x0, y0, x1, y1 = span["bbox"]
    dx, dy = span["dir"]
    if abs(dx) >= abs(dy):
        h = y1 - y0
        return pymupdf.Rect(x0 + 0.3, y0 + 0.22 * h, x1 - 0.3, y1 - 0.20 * h)
    w = x1 - x0
    return pymupdf.Rect(x0 + 0.21 * w, y0 + 0.3, x1 - 0.21 * w, y1 - 0.3)


def seg_hits(p: pymupdf.Point, q: pymupdf.Point, r: pymupdf.Rect) -> bool:
    """Liang-Barsky segment-rectangle intersection test."""
    t0, t1 = 0.0, 1.0
    for d, lo, hi, s in ((q.x - p.x, r.x0, r.x1, p.x), (q.y - p.y, r.y0, r.y1, p.y)):
        if abs(d) < 1e-9:
            if s < lo or s > hi:
                return False
            continue
        a, b = sorted(((lo - s) / d, (hi - s) / d))
        t0, t1 = max(t0, a), min(t1, b)
        if t0 > t1:
            return False
    return True


def _load_source_decimals(data_paths: list[pathlib.Path]) -> list[Decimal]:
    """Extract finite Decimal values from reference JSON/CSV/text files."""
    vals: list[Decimal] = []
    seen: set[Decimal] = set()
    for p in data_paths:
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for tok in RAW_NUM_RE.findall(txt):
            if len(tok) > 24:
                continue
            try:
                d = Decimal(tok)
            except InvalidOperation:
                continue
            if not d.is_finite() or abs(d.as_tuple().exponent) > 30:
                continue
            for cand in (d, abs(d)):
                if cand not in seen:
                    seen.add(cand)
                    vals.append(cand)
    return vals


def _find_stray_decimals(full_text: str, source_vals: list[Decimal]) -> list[str]:
    """Return printed decimals/scientific values not matching any source number (or 100*source)."""
    if not source_vals:
        return []
    strays: list[str] = []
    for raw_tok in PDF_DEC_RE.findall(full_text):
        norm = raw_tok.replace("\u2212", "-")
        try:
            v = abs(Decimal(norm))
        except InvalidOperation:
            continue
        exp = v.as_tuple().exponent
        if not isinstance(exp, int) or abs(exp) > 20:
            continue
        # Ignore common round axis tick steps (0.0, 0.2, 0.25, 0.5, 0.75, 1.0, 0.05, 0.1, 0.01)
        if v in {
            Decimal("0"),
            Decimal("0.01"),
            Decimal("0.015"),
            Decimal("0.02"),
            Decimal("0.03"),
            Decimal("0.05"),
            Decimal("0.1"),
            Decimal("0.2"),
            Decimal("0.25"),
            Decimal("0.5"),
            Decimal("0.75"),
            Decimal("1.0"),
        }:
            continue
        tol = Decimal("0.5001").scaleb(exp)
        matched = False
        for src in source_vals:
            if abs(src - v) <= tol or abs(src * Decimal(100) - v) <= tol:
                matched = True
                break
        if not matched and raw_tok not in strays:
            strays.append(raw_tok)
    return strays


def check(
    pdf: pathlib.Path,
    width: float | None = None,
    floor: float = DEFAULT_FLOOR,
    width_tol: float = 0.75,
    script_floor: float = DEFAULT_SCRIPT_FLOOR,
    max_words: int | None = None,
    allow_tex_math: bool = False,
    allow_chromatic_text: bool = False,
    expect_terms: list[str] | None = None,
    data_files: list[pathlib.Path] | None = None,
    scale: float = 1.0,
) -> tuple[dict[str, Any], list[str], list[tuple[str, str, str]]]:
    """Audit a PDF figure and return structured metadata, fact lines, and findings."""
    if scale <= 0:
        raise ValueError(f"scale must be > 0, got {scale}")
    eff_floor = floor / scale
    eff_script_floor = script_floor / scale
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        W, H = float(page.rect.width), float(page.rect.height)
        page_count = len(doc)
        facts = [f"page       {W:.1f} x {H:.1f} pt, {page_count} page(s)"]
        if abs(scale - 1.0) > 1e-6:
            facts.append(f"scale      {scale:g}x rendered ({W * scale:.1f} pt effective width; native floor {eff_floor:.2f} pt)")
        found: set[tuple[str, str, str]] = set()

        if width is not None and width > 0 and abs(W - width) > width_tol:
            found.add(("ERROR", "page", f"width {W:.1f} pt, expected slot {width:g} pt (tol {width_tol:g})"))
        if page_count > 1:
            found.add(("ERROR", "page", f"content overflows onto {page_count} pages"))

        fonts_info: list[dict[str, Any]] = []
        seen_fonts: set[tuple[str, str, bool, str]] = set()
        text_families: set[str] = set()
        type3 = 0
        for _, ext, kind, base, *_ in page.get_fonts(full=True):
            if kind == "Type3":
                type3 += 1
                continue
            embedded = ext != "n/a"
            fkey = (base, kind, embedded, ext)
            if fkey in seen_fonts:
                continue
            seen_fonts.add(fkey)
            fam = _classify_font_family(base)
            if fam == "ComputerModern" and allow_tex_math:
                fam = "<math-companion>"
            if fam != "<math-companion>":
                text_families.add(fam)
            fonts_info.append({"name": base, "family": fam, "kind": kind, "embedded": embedded, "ext": ext})
            facts.append(f"font       {base}  {kind}  {'embedded ' + ext if embedded else 'NOT EMBEDDED'}")
            if not embedded:
                found.add(("ERROR", "fonts", f"{base} is not embedded"))
        if type3:
            found.add(("ERROR", "fonts", f"{type3} Type 3 glyph program(s) detected"))
        has_serif = bool(text_families & SERIF_FAMILIES)
        has_sans = bool(text_families & SANS_FAMILIES)
        serif_math = sorted(text_families & {"ComputerModern", "STIXSerif"})
        if serif_math and has_sans:
            found.add((
                "WARN",
                "fonts",
                f"serif {'/'.join(serif_math)} math mixed with sans-serif text (use paperfig.apply_publication_style() / mathtext.fallback='stixsans')",
            ))
        elif (has_serif and has_sans) or len(text_families) >= 3:
            fam_list = ", ".join(sorted(text_families))
            found.add(("WARN", "fonts", f"mixed font families ({fam_list}); enforce one typeface"))

        spans = [
            dict(sp, dir=line.get("dir", (1.0, 0.0)), line=(block["number"], i))
            for block in page.get_text("dict")["blocks"]
            for i, line in enumerate(block.get("lines", []))
            for sp in line["spans"]
            if sp["text"].strip()
        ]
        sizes = collections.Counter(round(sp["size"] * 2) / 2 for sp in spans)
        word_count = sum(len(sp["text"].split()) for sp in spans)
        optical_scripts = 0
        base_spans: list[dict[str, Any]] = []
        tilted_samples: list[str] = []
        chromatic_lines: dict[tuple[int, int], str] = {}
        for sp in spans:
            dx, dy = sp["dir"]
            if 0.10 < abs(dx) < 0.98 and 0.10 < abs(dy) < 0.98:
                tilted_samples.append(sp["text"].strip()[:24])
            if _is_chromatic_span_color(int(sp.get("color", 0))):
                lkey = sp["line"]
                if lkey not in chromatic_lines:
                    chromatic_lines[lkey] = sp["text"].strip()[:24]
            if sp["size"] < eff_floor - 0.05:
                if _is_optical_script(sp, spans, floor=eff_floor, script_floor=eff_script_floor):
                    optical_scripts += 1
                    continue
                rendered_pt = sp["size"] * scale
                found.add(("ERROR", "type", f"{rendered_pt:.1f} pt < {floor:g} pt floor: '{sp['text'].strip()[:40]}'"))
            else:
                base_spans.append(sp)

        if not allow_chromatic_text and len(chromatic_lines) > 3:
            sample_txt = ", ".join(list(chromatic_lines.values())[:4])
            found.add((
                "ERROR",
                "ink",
                f"colored text abuse ({len(chromatic_lines)} chromatic text lines: {sample_txt}); keep labels/math pure black (#000000) or neutral gray",
            ))

        if tilted_samples:
            found.add((
                "WARN",
                "type",
                f"tilted/diagonal text span(s) ({', '.join(tilted_samples[:3])}); prefer horizontal or 90-deg axis labels",
            ))
        if len(base_spans) >= 10:
            bold_ratio = sum(_is_bold_span(sp) for sp in base_spans) / float(len(base_spans))
            if bold_ratio > 0.55:
                found.add((
                    "WARN",
                    "type",
                    f"bold text overused ({bold_ratio:.0%} of labels); keep regular weight inside boxes and ticks",
                ))

        if sizes:
            size_str = ", ".join(f"{s:g} pt x{n}" for s, n in sorted(sizes.items()))
        else:
            size_str = "(no vector text spans)"
        script_note = f", {optical_scripts} optical script(s)" if optical_scripts else ""
        facts.append(f"type       {size_str}  ({word_count} words{script_note})")

        line_texts = [
            "".join(sp["text"] for sp in line["spans"])
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
        ]
        full_text = "\n".join(line_texts)
        jargon_hits = sorted(set(SNAKE_JARGON_RE.findall(full_text)) | set(FILE_JARGON_RE.findall(full_text)))
        if jargon_hits:
            preview = ", ".join(jargon_hits[:5])
            found.add((
                "WARN",
                "jargon",
                f"internal code/file identifier(s) in figure labels: {preview} (translate to reader terms)",
            ))

        eff_max_words = (
            (SINGLE_COL_MAX_WORDS if W <= 270.0 else DOUBLE_COL_MAX_WORDS)
            if max_words is None
            else max_words
        )
        if eff_max_words > 0 and word_count > eff_max_words:
            found.add((
                "WARN",
                "density",
                f"{word_count} words exceeds {eff_max_words}-word budget for {W:.0f} pt width; prune clutter",
            ))

        boxes = [(ink_box(sp), sp) for sp in spans]
        for i, (a, sa) in enumerate(boxes):
            if a.x0 < -0.2 or a.y0 < -0.2 or a.x1 > W + 0.2 or a.y1 > H + 0.2:
                found.add(("ERROR", "collisions", f"text clipped by page edge: '{sa['text'].strip()[:40]}'"))
            for b, sb in boxes[i + 1 :]:
                over = a & b
                s, r = sa["text"].strip(), sb["text"].strip()
                if (
                    sa["line"] != sb["line"]
                    and s not in r
                    and r not in s
                    and not over.is_empty
                    and over.get_area() > 0.5
                ):
                    found.add(("ERROR", "collisions", f"text on text: '{s[:28]}' / '{r[:28]}'"))

        widths: collections.Counter[float] = collections.Counter()
        marks: list[pymupdf.Rect] = []
        segs: list[tuple[pymupdf.Point, pymupdf.Point]] = []
        content_rects: list[pymupdf.Rect] = [pymupdf.Rect(sp["bbox"]) for sp in spans]
        for img in page.get_images(full=True):
            for ir in page.get_image_rects(img[0]):
                if not ir.is_empty:
                    content_rects.append(ir)

        heavy_box_max = 0.0
        callout_stripes = 0
        chromatic_brackets = 0
        span_rects = [pymupdf.Rect(sp["bbox"]) for sp in spans]
        for d in page.get_drawings():
            r = d["rect"]
            is_bg = (
                r.width >= 0.97 * W
                and r.height >= 0.97 * H
                and d.get("color") is None
            )
            if not is_bg and not r.is_empty:
                content_rects.append(r)
            if d.get("fill") is not None and 1.5 <= r.width <= 12 and 1.5 <= r.height <= 12:
                marks.append(r)
            if d.get("color") is not None and d.get("width"):
                sw = round(float(d["width"]), 2)
                widths[sw] += 1
                items = d["items"]
                segs += [(it[1], it[2]) for it in items if it[0] == "l"]
                if any(it[0] == "re" for it in items) and r.width > 18 and r.height > 10:
                    heavy_box_max = max(heavy_box_max, sw)
                if d.get("fill") is None and _is_chromatic_stroke(d.get("color")):
                    op_codes = [it[0] for it in items]
                    # 1. Web/Notion border-left callout vertical stripe adjacent to left-aligned text
                    if op_codes == ["l"] and sw >= 1.35 and r.width <= 0.7 and 6.0 <= r.height <= 60.0:
                        if any(
                            0.5 <= (sr.x0 - r.x1) <= 10.0
                            and min(sr.y1, r.y1) - max(sr.y0, r.y0) >= -2.0
                            for sr in span_rects
                        ):
                            callout_stripes += 1
                    # 2. Chromatic 3-segment sidebar U-bracket ('[' or ']')
                    if op_codes == ["l", "l", "l"] and not d.get("closePath") and 1.2 <= r.width <= 9.0 and r.height >= 9.0:
                        chromatic_brackets += 1

        if callout_stripes:
            found.add((
                "ERROR",
                "slop",
                f"{callout_stripes} web-style border-left colored callout stripe(s) detected; use 0.7 pt black boxes or plain black text",
            ))
        if chromatic_brackets:
            found.add((
                "ERROR",
                "slop",
                f"{chromatic_brackets} colored sidebar bracket(s) detected; use plain black category labels and subtle neutral dividers",
            ))

        canvas_util = 1.0
        if content_rects and W > 0 and H > 0:
            union_r = pymupdf.Rect(content_rects[0])
            for cr in content_rects[1:]:
                union_r |= cr
            union_r &= page.rect
            canvas_util = max(0.0, min(1.0, union_r.get_area() / (W * H)))
            facts.append(f"canvas     {canvas_util:.0%} bbox utilization ({union_r.width:.1f} x {union_r.height:.1f} pt)")
            if H >= 110.0 and canvas_util < 0.60:
                found.add((
                    "WARN",
                    "canvas",
                    f"content bbox fills only {canvas_util:.0%} of canvas; trim dead margins or protruding legend",
                ))

        for a, sa in boxes:
            t = sa["text"].strip()[:32]
            if any(not (a & m).is_empty and (a & m).get_area() > 0.3 for m in marks):
                found.add(("WARN", "collisions", f"text over mark: '{t}' at ({a.x0:.0f}, {a.y0:.0f}) pt"))
            core = pymupdf.Rect(a.x0 + 0.6, a.y0 + 0.6, a.x1 - 0.6, a.y1 - 0.6)
            if not core.is_empty and any(seg_hits(p, q, core) for p, q in segs):
                found.add(("WARN", "collisions", f"line passes through text: '{t}'"))

        if widths:
            facts.append("strokes    " + ", ".join(f"{w:g} pt x{n}" for w, n in sorted(widths.items())))
            if min(widths) < 0.4:
                found.add(("WARN", "strokes", f"thinnest stroke {min(widths):g} pt; under 0.4 pt fades in print"))
            if heavy_box_max > 2.2:
                found.add((
                    "WARN",
                    "strokes",
                    f"heavy container border {heavy_box_max:g} pt (> 2.2 pt) creates poster-like outline",
                ))

        missing_terms: list[str] = []
        if expect_terms:
            norm_haystack = re.sub(r"\s+", " ", full_text).lower()
            for term in expect_terms:
                clean_term = re.sub(r"\s+", " ", term.strip()).lower()
                if clean_term and clean_term not in norm_haystack:
                    missing_terms.append(term.strip())
            if missing_terms:
                found.add((
                    "WARN",
                    "coverage",
                    f"expected label(s) missing from PDF text: {', '.join(missing_terms[:5])}",
                ))

        stray_numbers: list[str] = []
        if data_files:
            src_vals = _load_source_decimals(data_files)
            stray_numbers = _find_stray_decimals(full_text, src_vals)
            if stray_numbers:
                found.add((
                    "WARN",
                    "provenance",
                    f"printed decimal(s) unmatched in --data source(s): {', '.join(stray_numbers[:6])}",
                ))

    sorted_findings = sorted(found)
    errors = sum(level == "ERROR" for level, _, _ in sorted_findings)
    warnings = len(sorted_findings) - errors
    meta = {
        "pdf": str(pdf),
        "width_pt": round(W, 2),
        "height_pt": round(H, 2),
        "pages": page_count,
        "canvas_utilization": round(canvas_util, 4),
        "fonts": fonts_info,
        "text_families": sorted(text_families),
        "type3_count": type3,
        "font_sizes_pt": {str(k): v for k, v in sorted(sizes.items())},
        "optical_script_count": optical_scripts,
        "chromatic_text_lines": len(chromatic_lines),
        "callout_stripes": callout_stripes,
        "chromatic_brackets": chromatic_brackets,
        "word_count": word_count,
        "jargon_hits": jargon_hits,
        "missing_terms": missing_terms,
        "stray_numbers": stray_numbers,
        "errors": errors,
        "warnings": warnings,
        "findings": [
            {"level": lvl, "group": grp, "message": msg} for lvl, grp, msg in sorted_findings
        ],
    }
    return meta, facts, sorted_findings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", type=pathlib.Path, help="Figure PDF to audit")
    ap.add_argument("--width", type=float, default=None, help="Expected width in pt (pass 0 to skip width check)")
    ap.add_argument(
        "--venue",
        choices=sorted(VENUE_WIDTHS_PT),
        help="Named venue slot width shortcut (overrides --width default)",
    )
    ap.add_argument("--width-tol", type=float, default=0.75, help="Allowed width tolerance in pt (default 0.75)")
    ap.add_argument("--floor", type=float, default=DEFAULT_FLOOR, help=f"Minimum font size in pt (default {DEFAULT_FLOOR})")
    ap.add_argument(
        "--script-floor",
        type=float,
        default=DEFAULT_SCRIPT_FLOOR,
        help=f"Minimum size in pt for short adjacent optical sub/superscripts (default {DEFAULT_SCRIPT_FLOOR})",
    )
    ap.add_argument(
        "--max-words",
        type=int,
        default=None,
        help=f"Word budget warning threshold (default {SINGLE_COL_MAX_WORDS} single-col / {DOUBLE_COL_MAX_WORDS} double-col; 0 disables)",
    )
    ap.add_argument(
        "--allow-tex-math",
        action="store_true",
        help="Allow Computer Modern TeX math alongside sans-serif node labels",
    )
    ap.add_argument(
        "--allow-chromatic-text",
        action="store_true",
        help="Opt out of the <=3 chromatic-text-line pure-black-ink check",
    )
    ap.add_argument(
        "--expect-terms",
        type=str,
        default="",
        help="Comma-separated expected module/axis labels to verify in rendered PDF text",
    )
    ap.add_argument(
        "--data",
        type=pathlib.Path,
        nargs="*",
        default=[],
        help="Reference JSON/CSV/TEX file(s) to proofread printed decimal/scientific values against",
    )
    ap.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help="Rendered LaTeX width scale factor (e.g. 0.92 for width=0.92\\textwidth; default 1.0)",
    )
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = ap.parse_args()

    target_width = VENUE_WIDTHS_PT[args.venue] if args.venue else args.width
    terms = [t for t in args.expect_terms.split(",") if t.strip()] if args.expect_terms else None

    meta, facts, found = check(
        args.pdf,
        width=target_width,
        floor=args.floor,
        width_tol=args.width_tol,
        script_floor=args.script_floor,
        max_words=args.max_words,
        allow_tex_math=args.allow_tex_math,
        allow_chromatic_text=args.allow_chromatic_text,
        expect_terms=terms,
        data_files=args.data or None,
        scale=args.scale,
    )
    if args.json:
        print(json.dumps(meta, indent=2, ensure_ascii=False))
    else:
        print(f"figcheck {args.pdf}")
        for f in facts:
            print("  " + f)
        for level, group, msg in found:
            print(f"  {level:5s} {group}: {msg}")
        print(f"  {meta['errors']} error(s), {meta['warnings']} warning(s)")
    return 1 if meta["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
