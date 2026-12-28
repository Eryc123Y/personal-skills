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
import math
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

# (column_width_bp, text_width_bp) presets for --manuscript mode (PyMuPDF measures in bp = 1/72 in)
VENUE_MANUSCRIPT_SLOTS_PT: dict[str, tuple[float, float]] = {
    "icml": (234.0, 486.0),
    "cvpr": (234.0, 495.0),
    "iccv": (234.0, 495.0),
    "eccv": (345.83, 345.83),
    "neurips": (396.0, 396.0),
    "iclr": (396.0, 396.0),
    "ieee": (252.0, 515.5),
    "acm": (239.76, 504.0),
}
DEFAULT_TEXT_HEIGHT_PT = 648.0
TEX_INPUT_RE = re.compile(r"\\(?:input|include)\s*\{([^}]+)\}")
TEX_GRAPHICSPATH_RE = re.compile(r"\\graphicspath\s*\{((?:\{[^{}]*\}\s*)+)\}")
TEX_DIM_UNIT_BP: dict[str, float] = {
    "bp": 1.0,
    "pt": 72.0 / 72.27,
    "in": 72.0,
    "cm": 72.0 / 2.54,
    "mm": 72.0 / 25.4,
}
TEX_DIM_RE = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))?\s*(?:\\(textwidth|columnwidth|linewidth|hsize|textheight)|(bp|pt|in|cm|mm))\s*$"
)
RASTER_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"})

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
    "rtx",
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


_CVD_DEUTAN: tuple[tuple[float, float, float], ...] = (
    (0.367322, 0.860646, -0.227968),
    (0.280085, 0.672501, 0.047413),
    (-0.011820, 0.042940, 0.968881),
)
_CVD_PROTAN: tuple[tuple[float, float, float], ...] = (
    (0.152286, 1.052583, -0.204868),
    (0.114503, 0.786281, 0.099216),
    (-0.003882, -0.048116, 1.051998),
)


def _srgb01_to_cvd_lab(
    rgb01: tuple[float, float, float],
    mat: tuple[tuple[float, float, float], ...] | None = None,
) -> tuple[float, float, float]:
    def _lin(v: float) -> float:
        v = max(0.0, min(1.0, v))
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    rl, gl, bl = _lin(rgb01[0]), _lin(rgb01[1]), _lin(rgb01[2])
    if mat is not None:
        sr = max(0.0, min(1.0, mat[0][0] * rl + mat[0][1] * gl + mat[0][2] * bl))
        sg = max(0.0, min(1.0, mat[1][0] * rl + mat[1][1] * gl + mat[1][2] * bl))
        sb = max(0.0, min(1.0, mat[2][0] * rl + mat[2][1] * gl + mat[2][2] * bl))
        rl, gl, bl = sr, sg, sb
    x = (0.4124564 * rl + 0.3575761 * gl + 0.1804375 * bl) / 0.95047
    y = (0.2126729 * rl + 0.7151522 * gl + 0.0721750 * bl) / 1.00000
    z = (0.0193339 * rl + 0.1191920 * gl + 0.9503041 * bl) / 1.08883
    delta = 6.0 / 29.0
    d3 = delta**3

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > d3 else t / (3.0 * delta**2) + 4.0 / 29.0

    fx, fy, fz = _f(x), _f(y), _f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def _find_cvd_confusable_pairs(hex_counts: collections.Counter[str]) -> list[str]:
    """Flag distinct vector series hues that collapse under Deuteranopia or Protanopia."""
    if len(hex_counts) < 2 or len(hex_counts) > 18:
        return []
    candidates: list[tuple[str, tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    for hx, _ in hex_counts.most_common(14):
        r8, g8, b8 = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
        rgb01 = (r8 / 255.0, g8 / 255.0, b8 / 255.0)
        lab_n = _srgb01_to_cvd_lab(rgb01, None)
        chroma = math.hypot(lab_n[1], lab_n[2])
        if not (18.0 <= lab_n[0] <= 82.0 and chroma >= 20.0):
            continue
        candidates.append((hx, lab_n, _srgb01_to_cvd_lab(rgb01, _CVD_DEUTAN), _srgb01_to_cvd_lab(rgb01, _CVD_PROTAN)))
    flagged: list[str] = []
    for idx, (h1, ln1, ld1, lp1) in enumerate(candidates):
        for h2, ln2, ld2, lp2 in candidates[idx + 1 :]:
            de_norm = math.sqrt(sum((a - b) ** 2 for a, b in zip(ln1, ln2)))
            ang1 = math.atan2(ln1[2], ln1[1])
            ang2 = math.atan2(ln2[2], ln2[1])
            hue_diff_deg = abs(math.degrees(ang1 - ang2))
            if hue_diff_deg > 180.0:
                hue_diff_deg = 360.0 - hue_diff_deg
            if de_norm < 15.0 or hue_diff_deg < 14.0:
                continue
            de_d = math.sqrt(sum((a - b) ** 2 for a, b in zip(ld1, ld2)))
            de_p = math.sqrt(sum((a - b) ** 2 for a, b in zip(lp1, lp2)))
            if min(de_d, de_p) < 10.5:
                flagged.append(f"{h1} vs {h2} (deutan dE={de_d:.1f}, protan dE={de_p:.1f})")
    return flagged


def _is_optical_script(
    sp: dict[str, Any],
    all_spans: list[dict[str, Any]],
    floor: float,
    script_floor: float,
) -> bool:
    """Return True if sp is a short sub/superscript sitting immediately beside a >=floor base glyph.

    Compares true baseline origins (`origin`) and writing direction (`dir`) so same-baseline
    tiny labels (e.g. 4 pt `fwd` beside 10 pt `Normal`) are never misclassified as scripts.
    """
    sz = float(sp["size"])
    if sz < script_floor - 0.05 or sz >= floor - 0.05:
        return False
    txt = sp["text"].strip()
    if not (1 <= len(txt) <= 4) or any(ch.isspace() for ch in txt):
        return False
    sx0, sy0, sx1, sy1 = sp["bbox"]
    sdir = sp.get("dir", (1.0, 0.0))
    sorig = sp.get("origin") or (sx0, sy1)
    sox, soy = float(sorig[0]), float(sorig[1])
    s_horiz = abs(float(sdir[0])) >= abs(float(sdir[1]))
    s_font = str(sp.get("font") or "")
    is_math_font = bool(re.search(r"(?:CMMI|CMSY|CMEX|CMR[5-8]|STIX|Math|Symbol|NimbusRom)", s_font, re.I))

    for parent in all_spans:
        if parent is sp:
            continue
        psz = float(parent["size"])
        if psz < floor - 0.05 or psz < sz * 1.15:
            continue
        pdir = parent.get("dir", (1.0, 0.0))
        if abs(float(sdir[0]) - float(pdir[0])) > 0.25 or abs(float(sdir[1]) - float(pdir[1])) > 0.25:
            continue
        px0, py0, px1, py1 = parent["bbox"]
        porig = parent.get("origin") or (px0, py1)
        pox, poy = float(porig[0]), float(porig[1])
        if s_horiz:
            ph = max(4.0, py1 - py0)
            horiz_right = -1.5 <= (sx0 - px1) <= 4.5
            horiz_left = -1.5 <= (px0 - sx1) <= 3.0
            if not (horiz_right or horiz_left):
                continue
            vert_overlap = (sy1 >= py0 - 0.20 * ph) and (sy0 <= py1 + 0.20 * ph)
            if not vert_overlap:
                continue
            is_sub = (soy > poy + 0.08 * ph) and (sy1 <= py1 + 0.55 * ph)
            is_sup = (soy < poy - 0.18 * ph) and (sy0 >= py0 - 0.55 * ph)
            if is_sub or is_sup or (is_math_font and abs(soy - poy) >= 0.04 * ph):
                return True
        else:
            pw = max(4.0, px1 - px0)
            vert_adj = (-1.5 <= (py0 - sy1) <= 4.5) or (-1.5 <= (sy0 - py1) <= 4.5)
            horiz_overlap = (sx1 >= px0 - 0.20 * pw) and (sx0 <= px1 + 0.20 * pw)
            if vert_adj and horiz_overlap and abs(sox - pox) >= 0.08 * pw:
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
        line_texts = [
            "".join(sp["text"] for sp in line["spans"])
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
        ]
        sizes = collections.Counter(round(sp["size"] * 2) / 2 for sp in spans)
        word_count = sum(len(lt.split()) for lt in line_texts)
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

        full_text = "\n".join(line_texts)
        jargon_hits = sorted(set(SNAKE_JARGON_RE.findall(full_text)) | set(FILE_JARGON_RE.findall(full_text)))
        if jargon_hits:
            preview = ", ".join(jargon_hits[:5])
            found.add((
                "WARN",
                "jargon",
                f"internal code/file identifier(s) in figure labels: {preview} (translate to reader terms)",
            ))

        eff_W = W * scale
        eff_max_words = (
            (SINGLE_COL_MAX_WORDS if eff_W <= 270.0 else DOUBLE_COL_MAX_WORDS)
            if max_words is None
            else max_words
        )
        if eff_max_words > 0 and word_count > eff_max_words:
            found.add((
                "WARN",
                "density",
                f"{word_count} words exceeds {eff_max_words}-word budget for {eff_W:.0f} pt rendered width; prune clutter",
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
        chromatic_series_hex: collections.Counter[str] = collections.Counter()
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
            for col_val in (d.get("fill"), d.get("color")):
                if col_val and len(col_val) == 3 and _is_chromatic_stroke(col_val) and (r.width >= 1.2 or r.height >= 1.2):
                    hx = "#{:02X}{:02X}{:02X}".format(
                        max(0, min(255, round(float(col_val[0]) * 255.0))),
                        max(0, min(255, round(float(col_val[1]) * 255.0))),
                        max(0, min(255, round(float(col_val[2]) * 255.0))),
                    )
                    chromatic_series_hex[hx] += 1
            if d.get("fill") is not None and 1.5 <= r.width <= 12 and 1.5 <= r.height <= 12:
                marks.append(r)
            if d.get("color") is not None and d.get("width"):
                sw = round(float(d["width"]) * scale, 2)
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

        cvd_pairs = _find_cvd_confusable_pairs(chromatic_series_hex)
        if cvd_pairs:
            found.add((
                "WARN",
                "cvd",
                f"red-green colorblind confusable series colors ({'; '.join(cvd_pairs[:3])}); switch to Okabe-Ito palette",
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


def _strip_tex_comment(line: str) -> str:
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\":
            if line.startswith("\\url", i) and (i + 4 == n or not line[i + 4].isalpha()):
                g = _read_braced(line, i + 4)
                if g:
                    out.append(line[i : g[1]])
                    i = g[1]
                    continue
            if line.startswith("\\href", i) and (i + 5 == n or not line[i + 5].isalpha()):
                g = _read_braced(line, i + 5)
                if g:
                    out.append(line[i : g[1]])
                    i = g[1]
                    continue
        if line[i] == "%":
            bs = 0
            j = i - 1
            while j >= 0 and line[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 0:
                break
        out.append(line[i])
        i += 1
    return "".join(out)


def _strip_inactive_tex_blocks(lines: list[str]) -> list[str]:
    """Blank out verbatim/lstlisting/minted/comment environments and \\iffalse...\\fi inactive branches (preserving active \\else and handling multiple \\iffalse per line, N4 + M26)."""
    out: list[str] = []
    in_env = ""
    iffalse_stack: list[list[Any]] = []  # each frame: [is_inactive: bool, nested_if_depth: int]
    for raw_ln in lines:
        if in_env:
            em = re.search(r"\\end\{" + re.escape(in_env) + r"\}", raw_ln)
            if not em:
                out.append("")
                continue
            in_env = ""
            raw_tail = raw_ln[em.end() :]
        else:
            raw_tail = raw_ln

        kept_parts: list[str] = []
        pos_v = 0
        while pos_v < len(raw_tail):
            sub = raw_tail[pos_v:]
            c_clean = _strip_tex_comment(sub)
            comment_rel = len(c_clean) if len(c_clean) < len(sub) else -1
            bm = re.search(r"\\begin\{(verbatim|lstlisting|minted|comment)\}", sub)
            if bm is None or (comment_rel >= 0 and comment_rel < bm.start()):
                kept_parts.append(c_clean)
                break
            kept_parts.append(sub[: bm.start()])
            env_name = bm.group(1)
            after_b = pos_v + bm.end()
            em = re.search(r"\\end\{" + re.escape(env_name) + r"\}", raw_tail[after_b:])
            if em:
                pos_v = after_b + em.end()
            else:
                in_env = env_name
                break
        ln = "".join(kept_parts)

        cur_out: list[str] = []
        pos = 0
        for m in re.finditer(r"\\(iffalse|if[a-zA-Z]+|else|fi)\b", ln):
            tok = m.group(1)
            active = not any(frame[0] for frame in iffalse_stack)
            if active:
                cur_out.append(ln[pos : m.start()])
            if tok == "iffalse":
                if not iffalse_stack or not iffalse_stack[-1][0]:
                    iffalse_stack.append([True, 0])
                else:
                    iffalse_stack[-1][1] += 1
            elif tok.startswith("if"):
                if iffalse_stack and iffalse_stack[-1][0]:
                    iffalse_stack[-1][1] += 1
                else:
                    if not iffalse_stack:
                        cur_out.append(m.group(0))
                    else:
                        iffalse_stack.append([False, 0])
            elif tok == "else":
                if iffalse_stack:
                    if iffalse_stack[-1][1] == 0:
                        iffalse_stack[-1][0] = not iffalse_stack[-1][0]
                else:
                    cur_out.append(m.group(0))
            elif tok == "fi":
                if iffalse_stack:
                    if iffalse_stack[-1][1] > 0:
                        iffalse_stack[-1][1] -= 1
                    else:
                        iffalse_stack.pop()
                else:
                    cur_out.append(m.group(0))
            pos = m.end()
        if not any(frame[0] for frame in iffalse_stack):
            cur_out.append(ln[pos:])
        out.append("".join(cur_out))
    return out


TEX_DIM_MACRO_DEF_RE = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand)\*?\{\\([A-Za-z@]+)\}\s*(?:\[0\])?\s*\{([^{}]*)\}"
    r"|\\def\\([A-Za-z@]+)\s*\{([^{}]*)\}"
    r"|\\setlength\s*\{\\([A-Za-z@]+)\}\s*\{([^{}]*)\}"
)


def _eval_tex_dim_pt(
    expr: str,
    *,
    col_width: float,
    text_width: float,
    line_width: float,
    text_height: float,
    dim_macros: dict[str, str] | None = None,
) -> float | None:
    s = expr.strip()
    if dim_macros:
        for _ in range(4):
            changed = False
            for mname, mval in dim_macros.items():
                if "\\" + mname in s:
                    ns = re.sub(r"\\" + re.escape(mname) + r"(?:\{\}|(?![A-Za-z@]))", lambda _m, v=mval: v, s)
                    if ns != s:
                        s = ns.strip()
                        changed = True
            if not changed:
                break
    while len(s) >= 2 and s[0] == "{" and s[-1] == "}":
        inner = _read_braced(s, 0)
        if inner and inner[1] == len(s):
            s = inner[0].strip()
        else:
            break
    if not s or s == "!":
        return None
    m = TEX_DIM_RE.match(s)
    if not m:
        return None
    coeff = float(m.group(1)) if m.group(1) not in (None, "") else 1.0
    if coeff <= 0:
        return None
    macro = m.group(2)
    unit = m.group(3)
    if macro:
        macro_map = {
            "textwidth": text_width,
            "columnwidth": col_width,
            "linewidth": line_width,
            "hsize": line_width,
            "textheight": text_height,
        }
        return coeff * macro_map[macro]
    if unit:
        return coeff * TEX_DIM_UNIT_BP[unit]
    return None


def _read_braced(text: str, pos: int) -> tuple[str, int] | None:
    """Read a balanced {...} group starting at or after whitespace from pos."""
    n = len(text)
    while pos < n and text[pos].isspace():
        pos += 1
    if pos >= n or text[pos] != "{":
        return None
    depth = 0
    start = pos + 1
    i = pos
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i], i + 1
        i += 1
    return None


def _read_bracketed(text: str, pos: int) -> tuple[str, int] | None:
    """Read a balanced [...] optional argument starting at or after whitespace from pos."""
    n = len(text)
    while pos < n and text[pos].isspace():
        pos += 1
    if pos >= n or text[pos] != "[":
        return None
    b_depth = 0
    c_depth = 0
    start = pos + 1
    i = pos
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            c_depth += 1
        elif ch == "}":
            c_depth = max(0, c_depth - 1)
        elif ch == "[" and c_depth == 0:
            b_depth += 1
        elif ch == "]" and c_depth == 0:
            b_depth -= 1
            if b_depth == 0:
                return text[start:i], i + 1
        i += 1
    return None


def _parse_includegraphics_opts(opts: str) -> dict[str, str]:
    """Split comma-separated key=value options respecting nested {...} braces."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in opts:
        if ch == "{":
            depth += 1
            buf.append(ch)
        elif ch == "}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))

    parsed: dict[str, str] = {}
    for part in parts:
        p = part.strip()
        if not p:
            continue
        if "=" in p:
            k, v = p.split("=", 1)
            parsed[k.strip().lower()] = v.strip()
        else:
            parsed[p.lower()] = "true"
    return parsed


def _parse_includegraphics_opts_ordered(raw_opts: str) -> list[tuple[str, str]]:
    """Parse \\includegraphics[...] preserving exact left-to-right option evaluation order (M21)."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in raw_opts:
        if ch == "{":
            depth += 1
            buf.append(ch)
        elif ch == "}":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    ordered: list[tuple[str, str]] = []
    for part in parts:
        p = part.strip()
        if not p:
            continue
        if "=" in p:
            k, v = p.split("=", 1)
            ordered.append((k.strip().lower(), v.strip()))
        else:
            ordered.append((p.lower(), "true"))
    return ordered


def _resolve_figure_path(
    raw_ref: str,
    tex_file: pathlib.Path,
    main_dir: pathlib.Path,
    graphics_dirs: list[pathlib.Path],
) -> pathlib.Path | None:
    ref = raw_ref.strip()
    if not ref:
        return None
    search_roots = [main_dir, tex_file.parent] + graphics_dirs
    for root in search_roots:
        cand = root / ref
        if cand.is_file():
            return cand.resolve()
        if cand.suffix == "":
            for ext in (".pdf", ".png", ".jpg", ".jpeg"):
                c2 = cand.with_suffix(ext)
                if c2.is_file():
                    return c2.resolve()
    return None


def _collect_graphics_dirs_and_dim_macros(main_tex: pathlib.Path) -> tuple[list[pathlib.Path], dict[str, str]]:
    main_dir = main_tex.resolve().parent
    seen: set[pathlib.Path] = set()
    gdirs: list[pathlib.Path] = []
    dim_macros: dict[str, str] = {}

    def walk(p: pathlib.Path) -> None:
        rp = p.resolve()
        if rp in seen or not rp.is_file():
            return
        seen.add(rp)
        lines = _strip_inactive_tex_blocks(rp.read_text(encoding="utf-8", errors="replace").splitlines())
        clean_all = "\n".join(lines)
        for gm in TEX_GRAPHICSPATH_RE.finditer(clean_all):
            for inner in re.findall(r"\{([^{}]*)\}", gm.group(1)):
                d = (main_dir / inner.strip()).resolve()
                if d.is_dir() and d not in gdirs:
                    gdirs.append(d)
        for dm in TEX_DIM_MACRO_DEF_RE.finditer(clean_all):
            if dm.group(1):
                dim_macros[dm.group(1)] = dm.group(2).strip()
            elif dm.group(3):
                dim_macros[dm.group(3)] = dm.group(4).strip()
            elif dm.group(5):
                dim_macros[dm.group(5)] = dm.group(6).strip()
        for im in re.finditer(r"\\(?:input|include)(?:\s*\{([^}]+)\}|\s+([^\s%\\{}]+))", clean_all):
            tgt = (im.group(1) or im.group(2) or "").strip()
            for base in (rp.parent, main_dir):
                cand = base / tgt
                if not cand.is_file() and cand.suffix == "":
                    cand = cand.with_suffix(".tex")
                if cand.is_file():
                    walk(cand)
                    break

    walk(main_tex)
    return gdirs, dim_macros


def extract_manuscript_includes(
    main_tex: pathlib.Path,
    *,
    col_width: float,
    text_width: float,
    text_height: float = DEFAULT_TEXT_HEIGHT_PT,
) -> list[dict[str, Any]]:
    """Extract all active \\includegraphics calls preserving inclusion-site width context & repeated \\input."""
    main_dir = main_tex.resolve().parent
    graphics_dirs, dim_macros = _collect_graphics_dirs_and_dim_macros(main_tex)
    includes: list[dict[str, Any]] = []

    token_re = re.compile(
        r"\\begin\{(figure\*?|table\*?|minipage|subfigure|wrapfigure)\}"
        r"|\\end\{(figure\*?|table\*?|minipage|subfigure|wrapfigure)\}"
        r"|\\(?:input|include)(?:\s*\{|\s+([^\s%\\{}]+))"
        r"|\\includegraphics\*?"
    )

    def _walk_file(
        tf: pathlib.Path,
        width_stack: list[tuple[str, float, float, float]],
        outer_transforms: list[dict[str, Any]],
        active_stack: set[pathlib.Path],
        site_id_prefix: str,
    ) -> None:
        rp = tf.resolve()
        if rp in active_stack or not rp.is_file():
            return
        active_stack.add(rp)
        try:
            raw_lines = rp.read_text(encoding="utf-8", errors="replace").splitlines()
            clean_lines = _strip_inactive_tex_blocks(raw_lines)
            clean_text = "\n".join(clean_lines)
            line_starts = [0]
            for ln in clean_lines:
                line_starts.append(line_starts[-1] + len(ln) + 1)

            def _line_of(offset: int) -> int:
                lo, hi = 0, len(line_starts) - 1
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if line_starts[mid] <= offset:
                        lo = mid
                    else:
                        hi = mid - 1
                return lo + 1

            # Collect all \resizebox and \scalebox spans in this file
            local_transforms: list[tuple[int, int, dict[str, Any]]] = []
            rb_idx = 0
            pos = 0
            while True:
                rm = re.search(r"\\(resizebox\*?|scalebox)", clean_text[pos:])
                if not rm:
                    break
                kind = rm.group(1)
                r_end = pos + rm.end()
                rb_idx += 1
                if kind.startswith("resizebox"):
                    g_w = _read_braced(clean_text, r_end)
                    if not g_w:
                        pos = r_end
                        continue
                    g_h = _read_braced(clean_text, g_w[1])
                    if not g_h:
                        pos = g_w[1]
                        continue
                    g_body = _read_braced(clean_text, g_h[1])
                    if not g_body:
                        pos = g_h[1]
                        continue
                    local_transforms.append(
                        (
                            g_h[1],
                            g_body[1],
                            {
                                "kind": "resizebox",
                                "id": f"{site_id_prefix}:{rp.name}:rb{rb_idx}",
                                "w_expr": g_w[0].strip(),
                                "h_expr": g_h[0].strip(),
                                "body_start": g_h[1],
                                "span_len": g_body[1] - g_h[1],
                            },
                        )
                    )
                    pos = g_h[1]
                else:
                    g_sx = _read_braced(clean_text, r_end)
                    if not g_sx:
                        pos = r_end
                        continue
                    scan_sb = g_sx[1]
                    b_sy = _read_bracketed(clean_text, scan_sb)
                    if b_sy:
                        sy_expr = b_sy[0].strip()
                        scan_sb = b_sy[1]
                    else:
                        sy_expr = ""
                    g_body = _read_braced(clean_text, scan_sb)
                    if not g_body:
                        pos = scan_sb
                        continue
                    local_transforms.append(
                        (
                            scan_sb,
                            g_body[1],
                            {
                                "kind": "scalebox",
                                "id": f"{site_id_prefix}:{rp.name}:sb{rb_idx}",
                                "sx_expr": g_sx[0].strip(),
                                "sy_expr": sy_expr,
                                "body_start": scan_sb,
                                "span_len": g_body[1] - scan_sb,
                            },
                        )
                    )
                    pos = scan_sb

            def _enclosing_inside_out(offset: int, c_col: float, c_text: float, c_lw: float) -> list[dict[str, Any]]:
                enc: list[dict[str, Any]] = []
                for r_start, r_end, tr in local_transforms:
                    if r_start <= offset < r_end:
                        row_idx = 0
                        if tr["kind"] == "resizebox":
                            prefix_body = clean_text[r_start:offset]
                            row_idx = len(re.findall(r"(?:\\\\|\\newline\b|\\par\b)", prefix_body))
                        enc.append({**tr, "ctx_col": c_col, "ctx_text": c_text, "ctx_lw": c_lw, "row_idx": row_idx})
                # Sort innermost first (smallest span_len first) so nested transforms compose inside-out!
                enc.sort(key=lambda t: int(t.get("span_len", 0)))
                return enc

            input_counter = 0
            for tm in token_re.finditer(clean_text):
                tok = tm.group(0)
                cur_col, cur_text, cur_lw = width_stack[-1][1], width_stack[-1][2], width_stack[-1][3]
                if tm.group(1):
                    env = tm.group(1)
                    if env in ("figure*", "table*"):
                        width_stack.append((env, cur_col, cur_text, cur_text))
                    elif env in ("figure", "table"):
                        width_stack.append((env, cur_col, cur_text, cur_col))
                    elif env in ("minipage", "subfigure"):
                        scan = tm.end()
                        for _ in range(4):
                            opt_b = _read_bracketed(clean_text, scan)
                            if not opt_b:
                                break
                            scan = opt_b[1]
                        gb = _read_braced(clean_text, scan)
                        sub_w = _eval_tex_dim_pt(
                            gb[0],
                            col_width=cur_col,
                            text_width=cur_text,
                            line_width=cur_lw,
                            text_height=text_height,
                            dim_macros=dim_macros,
                        ) if gb else None
                        if sub_w is not None:
                            width_stack.append((env, sub_w, sub_w, sub_w))
                        else:
                            width_stack.append((env, cur_col, cur_text, cur_lw))
                    elif env == "wrapfigure":
                        scan = tm.end()
                        opt_l = _read_bracketed(clean_text, scan)
                        if opt_l:
                            scan = opt_l[1]
                        g1 = _read_braced(clean_text, scan)
                        scan = g1[1] if g1 else scan
                        opt_o = _read_bracketed(clean_text, scan)
                        if opt_o:
                            scan = opt_o[1]
                        g2 = _read_braced(clean_text, scan)
                        sub_w = _eval_tex_dim_pt(
                            g2[0],
                            col_width=cur_col,
                            text_width=cur_text,
                            line_width=cur_lw,
                            text_height=text_height,
                            dim_macros=dim_macros,
                        ) if g2 else None
                        if sub_w is not None:
                            width_stack.append((env, sub_w, sub_w, sub_w))
                        else:
                            width_stack.append((env, cur_col, cur_text, cur_lw))
                elif tm.group(2):
                    env = tm.group(2)
                    for idx_s in range(len(width_stack) - 1, 0, -1):
                        if width_stack[idx_s][0] == env:
                            width_stack.pop(idx_s)
                            break
                elif tok.startswith("\\includegraphics"):
                    scan = tm.end()
                    opt_b = _read_bracketed(clean_text, scan)
                    raw_opts = ""
                    if opt_b:
                        raw_opts = opt_b[0].strip()
                        scan = opt_b[1]
                    g_path = _read_braced(clean_text, scan)
                    if not g_path:
                        continue
                    raw_ref = g_path[0].strip()
                    enclosing_local = _enclosing_inside_out(tm.start(), cur_col, cur_text, cur_lw)
                    resolved = _resolve_figure_path(raw_ref, rp, main_dir, graphics_dirs)
                    includes.append(
                        {
                            "tex_file": str(rp),
                            "line": _line_of(tm.start()),
                            "raw_ref": raw_ref,
                            "resolved_path": str(resolved) if resolved else None,
                            "raw_opts": raw_opts,
                            "opts": _parse_includegraphics_opts(raw_opts),
                            "col_width_pt": cur_col,
                            "text_width_pt": cur_text,
                            "line_width_pt": cur_lw,
                            "dim_macros": dim_macros,
                            # Inside-out order: innermost local transforms first, then outer file transforms
                            "transforms": enclosing_local + outer_transforms,
                        }
                    )
                elif tok.startswith(("\\input", "\\include")):
                    if tm.group(3):
                        tgt = tm.group(3).strip()
                    else:
                        g_inc = _read_braced(clean_text, tm.end() - 1)
                        if not g_inc:
                            continue
                        tgt = g_inc[0].strip()
                    input_counter += 1
                    enclosing_local = _enclosing_inside_out(tm.start(), cur_col, cur_text, cur_lw)
                    for base in (rp.parent, main_dir):
                        cand = base / tgt
                        if not cand.is_file() and cand.suffix == "":
                            cand = cand.with_suffix(".tex")
                        if cand.is_file():
                            _walk_file(
                                cand,
                                list(width_stack),
                                enclosing_local + outer_transforms,
                                active_stack,
                                f"{site_id_prefix}/in{input_counter}",
                            )
                            break
        finally:
            active_stack.discard(rp)

    _walk_file(main_tex, [("root", col_width, text_width, col_width)], [], set(), "root")
    return includes


def _compute_pre_transform_scales(
    inc: dict[str, Any],
    native_w: float,
    native_h: float,
    *,
    text_height: float = DEFAULT_TEXT_HEIGHT_PT,
) -> tuple[float, float, float, float, list[str], list[str]]:
    """Compute (sx, sy, eff_w, eff_h, scale_errors, scale_warns) using the graphicx viewport before ordered transforms."""
    raw_opts = str(inc.get("raw_opts") or "")
    opts = inc["opts"]
    ordered_opts = _parse_includegraphics_opts_ordered(raw_opts) if raw_opts else list(opts.items())
    cw = float(inc["col_width_pt"])
    tw_ctx = float(inc["text_width_pt"])
    lw = float(inc["line_width_pt"])
    dm = inc.get("dim_macros")
    errs: list[str] = []
    warns: list[str] = []

    eff_w = native_w
    eff_h = native_h
    sx = 1.0
    sy = 1.0
    keep_aspect = opts.get("keepaspectratio", "").lower() in {"true", "1", "yes"}

    # Process options sequentially in exact LaTeX graphicx order (e.g. angle before width vs width before angle!)
    pending_scale_w: float | None = None
    pending_scale_h: float | None = None

    def _flush_wh() -> None:
        nonlocal sx, sy, pending_scale_w, pending_scale_h
        if pending_scale_w is not None and pending_scale_h is not None:
            if keep_aspect:
                s = min(pending_scale_w, pending_scale_h)
                sx *= s
                sy *= s
            else:
                sx *= pending_scale_w
                sy *= pending_scale_h
        elif pending_scale_w is not None:
            sx *= pending_scale_w
            sy *= pending_scale_w
        elif pending_scale_h is not None:
            sx *= pending_scale_h
            sy *= pending_scale_h
        pending_scale_w = None
        pending_scale_h = None

    # graphicx applies the last trim to the native viewport before computing
    # requested sizes, even when width precedes trim. Rotation still respects order.
    if "trim" in opts:
        v = opts["trim"]
        raw_trim = v.strip("{} ").split()
        if len(raw_trim) == 4:
            t_vals: list[float] = []
            for tv in raw_trim:
                tv_dim = tv if re.search(r"[a-zA-Z\\]", tv) else f"{tv}bp"
                magnitude = tv_dim.lstrip("+-")
                pv = _eval_tex_dim_pt(magnitude, col_width=cw, text_width=tw_ctx, line_width=lw, text_height=text_height, dim_macros=dm)
                if pv is None and re.fullmatch(r"0+(?:\.0*)?(?:bp|pt|in|cm|mm)", magnitude):
                    pv = 0.0
                if pv is not None:
                    t_vals.append(-pv if tv_dim.startswith("-") else pv)
            if len(t_vals) == 4:
                new_w = eff_w - (t_vals[0] + t_vals[2])
                new_h = eff_h - (t_vals[1] + t_vals[3])
                if new_w > 0 and new_h > 0:
                    eff_w, eff_h = new_w, new_h
                else:
                    errs.append(f"trim '{v}' exceeds native box ({native_w:.1f}x{native_h:.1f}pt)")
            else:
                errs.append(f"unresolved trim expression '{v}'")
        else:
            errs.append(f"malformed trim expression '{v}'")

    for k, v in ordered_opts:
        if k == "angle":
            _flush_wh()
            try:
                ang_rad = math.radians(float(v.strip("{} ")))
                ca, sa = abs(math.cos(ang_rad)), abs(math.sin(ang_rad))
                cur_w = eff_w * sx
                cur_h = eff_h * sy
                rot_w = cur_w * ca + cur_h * sa
                rot_h = cur_w * sa + cur_h * ca
                if rot_w > 0 and rot_h > 0:
                    eff_w = rot_w / sx if sx > 0 else rot_w
                    eff_h = rot_h / sy if sy > 0 else rot_h
            except ValueError:
                errs.append(f"unresolved angle expression '{v}'")
        elif k == "scale":
            _flush_wh()
            try:
                s_val = float(v.strip("{} "))
                if s_val > 0:
                    sx *= s_val
                    sy *= s_val
                else:
                    errs.append(f"non-positive scale={v}")
            except ValueError:
                errs.append(f"unresolved scale expression '{v}'")
        elif k == "width":
            cur_w = eff_w * sx
            if cur_w > 0:
                tw = _eval_tex_dim_pt(v, col_width=cw, text_width=tw_ctx, line_width=lw, text_height=text_height, dim_macros=dm)
                if tw is not None:
                    pending_scale_w = tw / cur_w
                else:
                    errs.append(f"unresolved width expression '{v}'")
        elif k in ("height", "totalheight"):
            cur_h = eff_h * sy
            if cur_h > 0:
                th = _eval_tex_dim_pt(v, col_width=cw, text_width=tw_ctx, line_width=lw, text_height=text_height, dim_macros=dm)
                if th is not None:
                    pending_scale_h = th / cur_h if pending_scale_h is None else min(pending_scale_h, th / cur_h)
                else:
                    errs.append(f"unresolved {k} expression '{v}'")
    _flush_wh()
    return sx, sy, eff_w, eff_h, errs, warns


def _apply_single_transform(
    tr: dict[str, Any],
    *,
    sx: float,
    sy: float,
    cur_w: float,
    cur_h: float,
    eff_w: float,
    eff_h: float,
    col_width: float,
    text_width: float,
    default_lw: float,
    text_height: float,
    dm: dict[str, str] | None,
    group_box: tuple[float, float] | None,
    errs: list[str],
) -> tuple[float, float, float, float]:
    t_cw = float(tr.get("ctx_col", col_width))
    t_tw = float(tr.get("ctx_text", text_width))
    t_lw = float(tr.get("ctx_lw", default_lw))
    if tr["kind"] == "scalebox":
        try:
            sbx = abs(float(tr["sx_expr"]))
        except ValueError:
            errs.append(f"unresolved \\scalebox factor '{tr['sx_expr']}'")
            return sx, sy, cur_w, cur_h
        if tr.get("sy_expr"):
            try:
                sby = abs(float(tr["sy_expr"]))
            except ValueError:
                errs.append(f"unresolved \\scalebox v-factor '{tr['sy_expr']}'")
                sby = sbx
        else:
            sby = sbx
        if sbx > 0 and sby > 0:
            sx *= sbx
            sy *= sby
            cur_w = eff_w * sx
            cur_h = eff_h * sy
        else:
            errs.append(f"non-positive \\scalebox factor ({tr['sx_expr']})")
    elif tr["kind"] == "resizebox":
        w_expr, h_expr = tr["w_expr"], tr["h_expr"]
        rw = _eval_tex_dim_pt(w_expr, col_width=t_cw, text_width=t_tw, line_width=t_lw, text_height=text_height, dim_macros=dm)
        rh = _eval_tex_dim_pt(h_expr, col_width=t_cw, text_width=t_tw, line_width=t_lw, text_height=text_height, dim_macros=dm)
        if w_expr != "!" and rw is None:
            errs.append(f"unresolved \\resizebox width '{w_expr}'")
        if h_expr != "!" and rh is None:
            errs.append(f"unresolved \\resizebox height '{h_expr}'")
        box_w = group_box[0] if (group_box and group_box[0] > 0) else cur_w
        box_h = group_box[1] if (group_box and group_box[1] > 0) else cur_h
        rsx = (rw / box_w) if (rw is not None and box_w > 0) else None
        rsy = (rh / box_h) if (rh is not None and box_h > 0) else None
        if rsx is not None and rsy is not None:
            sx *= rsx
            sy *= rsy
        elif rsx is not None:
            sx *= rsx
            sy *= rsx
        elif rsy is not None:
            sx *= rsy
            sy *= rsy
        cur_w = eff_w * sx
        cur_h = eff_h * sy
    return sx, sy, cur_w, cur_h


def compute_rendered_scale(
    inc: dict[str, Any],
    native_w: float,
    native_h: float,
    *,
    col_width: float,
    text_width: float,
    text_height: float = DEFAULT_TEXT_HEIGHT_PT,
    resizebox_group_boxes: dict[str, tuple[float, float]] | None = None,
) -> tuple[float, float, list[str], list[str]]:
    """Compute effective rendered (min_scale_for_font, rendered_width_pt, scale_errors, scale_warnings) inside-out."""
    sx, sy, eff_w, eff_h, errs, warns = _compute_pre_transform_scales(inc, native_w, native_h, text_height=text_height)
    cur_w = eff_w * sx
    cur_h = eff_h * sy
    dm = inc.get("dim_macros")

    for tr in inc.get("transforms") or []:
        gbox = resizebox_group_boxes.get(tr["id"]) if (resizebox_group_boxes and tr["kind"] == "resizebox") else None
        sx, sy, cur_w, cur_h = _apply_single_transform(
            tr,
            sx=sx,
            sy=sy,
            cur_w=cur_w,
            cur_h=cur_h,
            eff_w=eff_w,
            eff_h=eff_h,
            col_width=col_width,
            text_width=text_width,
            default_lw=inc["line_width_pt"],
            text_height=text_height,
            dm=dm,
            group_box=gbox,
            errs=errs,
        )

    if max(sx, sy) > 0 and abs(sx - sy) / max(sx, sy) > 0.05:
        warns.append(f"anisotropic scaling detected (scale_x={sx:.3f}x vs scale_y={sy:.3f}x; missing keepaspectratio or '!')")

    return min(sx, sy), eff_w * sx, errs, warns


def audit_manuscript_figures(
    main_tex: pathlib.Path,
    *,
    col_width: float,
    text_width: float,
    text_height: float = DEFAULT_TEXT_HEIGHT_PT,
    floor: float = DEFAULT_FLOOR,
    script_floor: float = DEFAULT_SCRIPT_FLOOR,
    max_words: int | None = None,
    allow_tex_math: bool = False,
    allow_chromatic_text: bool = False,
    data_files: list[pathlib.Path] | None = None,
) -> dict[str, Any]:
    """Batch-audit every PDF figure referenced in a LaTeX manuscript at its true rendered scale."""
    includes = extract_manuscript_includes(
        main_tex,
        col_width=col_width,
        text_width=text_width,
        text_height=text_height,
    )
    audited: list[dict[str, Any]] = []
    skipped_non_pdf: list[dict[str, Any]] = []
    missing_refs: list[dict[str, Any]] = []
    total_errors = 0
    total_warnings = 0

    pdf_dims: dict[int, tuple[pathlib.Path, float, float]] = {}
    img_state: dict[int, dict[str, Any]] = {}
    all_tr_meta: dict[str, dict[str, Any]] = {}
    for idx_i, inc in enumerate(includes):
        rp_str = inc["resolved_path"]
        if not rp_str:
            continue
        rp = pathlib.Path(rp_str)
        if rp.suffix.lower() != ".pdf":
            continue
        with pymupdf.open(rp) as doc:
            nw, nh = float(doc[0].rect.width), float(doc[0].rect.height)
        pdf_dims[idx_i] = (rp, nw, nh)
        sx0, sy0, ew, eh, _, _ = _compute_pre_transform_scales(inc, nw, nh, text_height=text_height)
        img_state[idx_i] = {"sx": sx0, "sy": sy0, "cur_w": ew * sx0, "cur_h": eh * sy0, "eff_w": ew, "eff_h": eh, "step": 0}
        for tr in inc.get("transforms") or []:
            all_tr_meta.setdefault(tr["id"], tr)

    ordered_tr_ids = sorted(all_tr_meta.keys(), key=lambda tid: int(all_tr_meta[tid].get("span_len", 0)))
    resizebox_group_boxes: dict[str, tuple[float, float]] = {}
    for tid in ordered_tr_ids:
        tr_kind = all_tr_meta[tid]["kind"]
        members: list[tuple[int, dict[str, Any]]] = []
        for idx_i, st in img_state.items():
            trs = includes[idx_i].get("transforms") or []
            if st["step"] < len(trs) and trs[st["step"]]["id"] == tid:
                members.append((idx_i, trs[st["step"]]))
        if not members:
            continue
        gbox: tuple[float, float] | None = None
        if tr_kind == "resizebox":
            rows_w: dict[int, list[float]] = collections.defaultdict(list)
            rows_h: dict[int, list[float]] = collections.defaultdict(list)
            for idx_i, tr_m in members:
                r_i = int(tr_m.get("row_idx", 0))
                rows_w[r_i].append(img_state[idx_i]["cur_w"])
                rows_h[r_i].append(img_state[idx_i]["cur_h"])
            total_w = max(sum(ws) for ws in rows_w.values())
            total_h = sum(max(hs) for hs in rows_h.values())
            gbox = (total_w, total_h)
            resizebox_group_boxes[tid] = gbox
        for idx_i, tr_m in members:
            st = img_state[idx_i]
            dummy_errs: list[str] = []
            st["sx"], st["sy"], st["cur_w"], st["cur_h"] = _apply_single_transform(
                tr_m,
                sx=st["sx"],
                sy=st["sy"],
                cur_w=st["cur_w"],
                cur_h=st["cur_h"],
                eff_w=st["eff_w"],
                eff_h=st["eff_h"],
                col_width=col_width,
                text_width=text_width,
                default_lw=includes[idx_i]["line_width_pt"],
                text_height=text_height,
                dm=includes[idx_i].get("dim_macros"),
                group_box=gbox,
                errs=dummy_errs,
            )
            st["step"] += 1

    for idx_i, inc in enumerate(includes):
        rp_str = inc["resolved_path"]
        if not rp_str:
            missing_refs.append({"tex_file": inc["tex_file"], "line": inc["line"], "raw_ref": inc["raw_ref"]})
            total_errors += 1
            continue
        rp = pathlib.Path(rp_str)
        if rp.suffix.lower() in RASTER_SUFFIXES or rp.suffix.lower() != ".pdf":
            skipped_non_pdf.append({"tex_file": inc["tex_file"], "line": inc["line"], "path": rp_str})
            continue

        _, native_w, native_h = pdf_dims[idx_i]
        scale, rendered_w, scale_errs, scale_warns = compute_rendered_scale(
            inc,
            native_w,
            native_h,
            col_width=col_width,
            text_width=text_width,
            text_height=text_height,
            resizebox_group_boxes=resizebox_group_boxes,
        )
        meta, facts, found = check(
            rp,
            width=0,
            floor=floor,
            script_floor=script_floor,
            max_words=max_words,
            allow_tex_math=allow_tex_math,
            allow_chromatic_text=allow_chromatic_text,
            data_files=data_files,
            scale=scale,
        )
        for se_msg in scale_errs:
            meta["findings"].append({"level": "ERROR", "group": "scale", "message": se_msg})
            meta["errors"] += 1
        for sw_msg in scale_warns:
            meta["findings"].append({"level": "WARN", "group": "scale", "message": sw_msg})
            meta["warnings"] += 1
        if scale < 0.70 or scale > 1.25:
            msg = f"severe LaTeX rescaling ({scale:.2f}x; native {native_w:.1f}pt -> rendered {rendered_w:.1f}pt)"
            meta["findings"].append({"level": "WARN", "group": "scale", "message": msg})
            meta["warnings"] += 1
        meta["tex_file"] = inc["tex_file"]
        meta["line"] = inc["line"]
        meta["raw_ref"] = inc["raw_ref"]
        meta["raw_opts"] = inc["raw_opts"]
        meta["computed_scale"] = round(scale, 4)
        meta["rendered_width_pt"] = round(rendered_w, 2)
        total_errors += int(meta["errors"])
        total_warnings += int(meta["warnings"])
        audited.append(meta)

    return {
        "manuscript": str(main_tex.resolve()),
        "col_width_pt": col_width,
        "text_width_pt": text_width,
        "figures_audited": audited,
        "skipped_non_pdf": skipped_non_pdf,
        "missing_figures": missing_refs,
        "total_errors": total_errors,
        "total_warnings": total_warnings,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", nargs="?", type=pathlib.Path, default=None, help="Figure PDF to audit (omit when using --manuscript)")
    ap.add_argument(
        "--manuscript",
        type=pathlib.Path,
        default=None,
        help="Main .tex manuscript file to parse \\includegraphics/\\resizebox and batch-audit all referenced vector PDFs at their true rendered scale",
    )
    ap.add_argument("--width", type=float, default=None, help="Expected width in pt (pass 0 to skip width check)")
    ap.add_argument(
        "--venue",
        choices=sorted(set(VENUE_WIDTHS_PT) | set(VENUE_MANUSCRIPT_SLOTS_PT)),
        help="Named venue slot width shortcut (e.g. icml-double for single PDF, or icml for --manuscript)",
    )
    ap.add_argument("--col-width", type=float, default=None, help="Override \\columnwidth in pt/bp for --manuscript mode")
    ap.add_argument("--text-width", type=float, default=None, help="Override \\textwidth in pt/bp for --manuscript mode")
    ap.add_argument("--text-height", type=float, default=DEFAULT_TEXT_HEIGHT_PT, help="Override \\textheight in pt/bp for --manuscript mode")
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
        help="Rendered scale factor (target_width_pt / native_pdf_width_pt; prefer --manuscript for auto-computation; default 1.0)",
    )
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = ap.parse_args()

    if args.manuscript is not None:
        if not args.manuscript.is_file():
            sys.exit(f"Manuscript file not found: {args.manuscript}")
        v_key = (args.venue or "icml").split("-", 1)[0]
        def_col, def_text = VENUE_MANUSCRIPT_SLOTS_PT.get(v_key, VENUE_MANUSCRIPT_SLOTS_PT["icml"])
        col_w = args.col_width if args.col_width is not None else def_col
        text_w = args.text_width if args.text_width is not None else def_text
        report = audit_manuscript_figures(
            args.manuscript,
            col_width=col_w,
            text_width=text_w,
            text_height=args.text_height,
            floor=args.floor,
            script_floor=args.script_floor,
            max_words=args.max_words,
            allow_tex_math=args.allow_tex_math,
            allow_chromatic_text=args.allow_chromatic_text,
            data_files=args.data or None,
        )
        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(
                f"figcheck --manuscript {args.manuscript.name} (col={col_w:g}pt, text={text_w:g}pt): "
                f"{len(report['figures_audited'])} PDF(s), {len(report['missing_figures'])} missing -> "
                f"{report['total_errors']} error(s), {report['total_warnings']} warning(s)"
            )
            for mf in report["missing_figures"]:
                print(f"  ERROR missing: {mf['raw_ref']} ({pathlib.Path(mf['tex_file']).name}:{mf['line']})")
            for fm in report["figures_audited"]:
                print(
                    f"  {fm['raw_ref']} (scale={fm['computed_scale']:.3f}x, rendered={fm['rendered_width_pt']:.1f}pt): "
                    f"{fm['errors']}E / {fm['warnings']}W"
                )
                for fd in fm["findings"]:
                    print(f"    {fd['level']:5s} {fd['group']}: {fd['message']}")
        return 1 if report["total_errors"] else 0

    if args.pdf is None:
        ap.error("Provide a figure PDF path or --manuscript <main.tex>")

    if args.venue and args.venue in VENUE_WIDTHS_PT:
        target_width = VENUE_WIDTHS_PT[args.venue]
    elif args.venue and args.venue in VENUE_MANUSCRIPT_SLOTS_PT:
        target_width = VENUE_MANUSCRIPT_SLOTS_PT[args.venue][1]
    else:
        target_width = args.width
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
