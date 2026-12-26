#!/usr/bin/env python3
"""figcheck: deterministic PDF print-fault auditor for academic figures.

Adapted from xzx34/PaperDraw (Apache-2.0) as a standalone zero-coupling CLI.
Reads the compiled PDF directly, so it audits Matplotlib, HTML/Chrome, Typst,
and LaTeX/TikZ outputs identically.

Checks:
  page        matches target slot width (--width or --venue), single page only
  fonts       every face embedded; flags Type 3 glyph programs and serif/sans clashes
  type        enforces --floor (default 6.5 pt) on labels while allowing short
              adjacent optical sub/superscripts down to --script-floor (4.5 pt)
  jargon      warns on snake_case code identifiers or raw data/checkpoint filenames
  density     warns when total word count exceeds slot budget (85 single / 145 double)
  collisions  text on text, text clipped by page edge; warns on text over mark
              or line segment slicing through text (Liang-Barsky)
  strokes     flags vector strokes thinner than 0.4 pt (fade in print)

Run with uv:
  uv run --no-project --with pymupdf python figcheck.py figure.pdf --venue icml-single
  uv run --no-project --with pymupdf python figcheck.py figure.pdf --width 486 --floor 6.5
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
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
    r"(?:[-,](?:BoldItalic|BoldOblique|Bold|Italic|Oblique|Regular|Roman|Medium|Light|Semibold))?(?:PS)?(?:MT)?$",
    re.IGNORECASE,
)
SNAKE_JARGON_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b")
FILE_JARGON_RE = re.compile(
    r"\b[\w.-]+\.(?:json|jsonl|csv|tsv|pt|pth|ckpt|safetensors|npy|npz|pkl|py|sh|yaml|yml)\b",
    re.IGNORECASE,
)
SERIF_FAMILIES = frozenset({"ComputerModern", "STIXSerif", "TimesNewRoman", "Times", "LibertinusSerif", "NewCM10", "DejaVuSerif", "NotoSerif"})
SANS_FAMILIES = frozenset({"Arial/Helvetica", "DejaVuSans", "NotoSans", "Lexend", "Inter", "Roboto"})


def _classify_font_family(base_name: str) -> str:
    """Normalize PDF font base name into a canonical family or '<math-companion>'."""
    clean = SUBSET_PREFIX_RE.sub("", base_name or "").strip()
    if not clean:
        return "Unknown"
    low = clean.lower()
    if low.startswith(("stixgeneral", "stixtwo")) and "sans" not in low:
        return "STIXSerif"
    if low.startswith(("stix", "newcmmath", "cambriamath", "latinmodernmath")):
        return "<math-companion>"
    if re.match(r"^cm(?:r|mi|sy|ex|bx|ti)\d*$", low):
        return "ComputerModern"
    fam = STYLE_SUFFIX_RE.sub("", clean).replace("-", "").replace(" ", "")
    if fam.lower() in ("arial", "helvetica", "helveticaneue", "liberationsans"):
        return "Arial/Helvetica"
    return fam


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


def check(
    pdf: pathlib.Path,
    width: float | None = None,
    floor: float = DEFAULT_FLOOR,
    width_tol: float = 0.75,
    script_floor: float = DEFAULT_SCRIPT_FLOOR,
    max_words: int | None = None,
) -> tuple[dict[str, Any], list[str], list[tuple[str, str, str]]]:
    """Audit a PDF figure and return structured metadata, fact lines, and findings."""
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        W, H = float(page.rect.width), float(page.rect.height)
        page_count = len(doc)
        facts = [f"page       {W:.1f} x {H:.1f} pt, {page_count} page(s)"]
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
        for sp in spans:
            if sp["size"] < floor - 0.05:
                if _is_optical_script(sp, spans, floor=floor, script_floor=script_floor):
                    optical_scripts += 1
                    continue
                found.add(("ERROR", "type", f"{sp['size']:.1f} pt < {floor:g} pt floor: '{sp['text'].strip()[:40]}'"))

        if sizes:
            size_str = ", ".join(f"{s:g} pt x{n}" for s, n in sorted(sizes.items()))
        else:
            size_str = "(no vector text spans)"
        script_note = f", {optical_scripts} optical script(s)" if optical_scripts else ""
        facts.append(f"type       {size_str}  ({word_count} words{script_note})")

        # Code-jargon & raw filename scan across line texts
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
        for d in page.get_drawings():
            r = d["rect"]
            if d.get("fill") is not None and 1.5 <= r.width <= 12 and 1.5 <= r.height <= 12:
                marks.append(r)
            if d.get("color") is not None and d.get("width"):
                widths[round(float(d["width"]), 2)] += 1
                segs += [(it[1], it[2]) for it in d["items"] if it[0] == "l"]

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

    sorted_findings = sorted(found)
    errors = sum(level == "ERROR" for level, _, _ in sorted_findings)
    warnings = len(sorted_findings) - errors
    meta = {
        "pdf": str(pdf),
        "width_pt": round(W, 2),
        "height_pt": round(H, 2),
        "pages": page_count,
        "fonts": fonts_info,
        "text_families": sorted(text_families),
        "type3_count": type3,
        "font_sizes_pt": {str(k): v for k, v in sorted(sizes.items())},
        "optical_script_count": optical_scripts,
        "word_count": word_count,
        "jargon_hits": jargon_hits,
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
    ap.add_argument(
        "--width",
        type=float,
        default=None,
        help="Expected width in pt (pass 0 to skip width check)",
    )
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
    ap.add_argument("--json", action="store_true", help="Output structured JSON report")
    args = ap.parse_args()

    target_width = args.width
    if args.venue:
        target_width = VENUE_WIDTHS_PT[args.venue]

    meta, facts, found = check(
        args.pdf,
        width=target_width,
        floor=args.floor,
        width_tol=args.width_tol,
        script_floor=args.script_floor,
        max_words=args.max_words,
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
