#!/usr/bin/env python3
"""Single-command clean LaTeX build, log summary, and full-paper PDF preflight.

Combines out-of-tree isolated compilation (`run_checked_build` discipline),
compact LaTeX log diagnosis (`summarize_latex_log` discipline), full-paper
visual/layout/page-budget/anonymity auditing (`tf_visual_preflight` +
`typst_deck_check` discipline), and optional numbered Contact Sheet rendering.

All conference-year constraints are runtime parameters (`--anonymous`,
`--page-limit`, `--total-page-limit`, or `--rules-json` from
`fetch_venue_rules.py`) so this script never hardcodes stale venue tables.

Usage:
  uv run --no-project --with pymupdf --with pillow python -B latex_pdf_preflight.py main.tex \\
    --anonymous --page-limit 8

  uv run --no-project --with pymupdf --with pillow python -B latex_pdf_preflight.py main.tex \\
    --rules-json cfp_rules.json --contact-sheet /path/to/out_dir --json

  # Strictly read-only mode (for research-critic or custom Makefile repos):
  uv run --no-project --with pymupdf --with pillow python -B latex_pdf_preflight.py main.tex \\
    --skip-compile --pdf build/main.pdf --log build/main.log --anonymous --page-limit 8
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from typing import Any

import pymupdf
from PIL import Image

ALLOWED_ENGINES = frozenset({"latexmk", "pdflatex", "xelatex", "lualatex"})
FORBIDDEN_FLAGS = frozenset({"-shell-escape", "--shell-escape", "-enable-write18", "--enable-write18"})

# Log patterns (adapted from TexAgentBench MIT summarize_latex_log / tf_visual_preflight).
FATAL_MARKERS = ("! ", "LaTeX Error:", "Package pdftex.def Error:", "Emergency stop")
UNDEFINED_REF_RE = re.compile(r"(?:Reference|Hyper reference) `([^']+)' .*undefined")
UNDEFINED_CITE_RE = re.compile(r"Citation `([^']+)' .*undefined")
DUPLICATE_DEST_RE = re.compile(r"destination with the same identifier\s+\(name\{([^}]+)\}\)")
OVERFULL_HBOX_RE = re.compile(
    r"Overfull\s+\\hbox\s+\((?P<points>[0-9]+(?:\.[0-9]+)?)pt too wide\)"
    r"(?:\s+in paragraph at lines\s+(?P<lines>[0-9]+(?:--[0-9]+)?))?",
    re.IGNORECASE,
)
FLOAT_TOO_LARGE_RE = re.compile(
    r"LaTeX Warning:\s+Float too large for page by\s+(?P<points>[0-9]+(?:\.[0-9]+)?)pt(?:\s+on input line\s+(?P<line>[0-9]+))?",
    re.IGNORECASE,
)
RERUN_HINT_RE = re.compile(r"Rerun to get cross-references right|Label\(s\) may have changed")

# PDF structure & anonymity patterns.
ENDMATTER_HEADING_RE = re.compile(
    r"^\s*(?:\d+\.?\s+)?(?:references|bibliography|impact\s+statement|broader\s+impact|"
    r"acknowledg(?:e)?ments?|appendix(?:\s+[A-Z0-9][^\)\]]*)?|neurips\s+paper\s+checklist|"
    r"llm\s+usage\s+statement|ai\s+disclosure(?:\s+statement)?)\s*$",
    re.IGNORECASE,
)
VENUE_SUBJECT_ALLOW_RE = re.compile(
    r"^\s*Proceedings of the (?:International Conference|IEEE|CVF|European|Annual|AAAI|ACM|Conference)\b",
    re.IGNORECASE,
)
PDF_ACK_HEADING_RE = re.compile(
    r"^\s*(?:\d+(?:\.\d+)?\.?\s+)?acknowledg(?:e)?ments?\s*$",
    re.IGNORECASE,
)
CODE_HOST_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:github|gitlab|bitbucket)\.(?:com|org)/[^\s\}\)\]>\"',;]+",
    re.IGNORECASE,
)
ANON_URL_ALLOW_RE = re.compile(r"(?:anonymous|anon[-_]?repo|example\.com|placeholder|4open\.science)", re.IGNORECASE)
TABLE_CAPTION_RE = re.compile(r"\bTable\s+\d+\s*[:.]", re.IGNORECASE)

# Visual preflight thresholds (adapted from TexAgentBench MIT tf_visual_preflight).
INK_THRESHOLD = 230
DARK_THRESHOLD = 70
NEAR_EMPTY_INK_RATIO = 0.003
TRAILING_WHITESPACE_WARN_RATIO = 0.45
MARGIN_MIN_PX = 12
MARGIN_DARK_PIXEL_MIN = 80


@dataclass
class Finding:
    level: str  # FAIL | WARN | INFO
    rule: str
    page: int | None
    message: str
    evidence: str = ""


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_clean_build(
    main_tex: pathlib.Path,
    out_dir: pathlib.Path,
    *,
    engine: str = "latexmk",
    timeout: int = 120,
) -> dict[str, Any]:
    """Compile main_tex in an isolated out-of-tree directory without polluting the source tree."""
    if engine not in ALLOWED_ENGINES:
        raise ValueError(f"Unsupported engine '{engine}'. Allowed: {sorted(ALLOWED_ENGINES)}")

    binary = shutil.which(engine)
    if not binary:
        return {
            "ok": False,
            "engine": engine,
            "exit_code": 127,
            "error": f"LaTeX binary `{engine}` not found on PATH",
            "pdf_path": None,
            "log_path": None,
        }

    main_tex = main_tex.resolve()
    repo_dir = main_tex.parent
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    sep = os.pathsep
    for var in ("TEXINPUTS", "BIBINPUTS", "BSTINPUTS"):
        prev = env.get(var, "")
        env[var] = f"{repo_dir}{sep}{prev}"

    if engine == "latexmk":
        cmd = [
            binary,
            "-pdf",
            "-no-shell-escape",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-outdir={out_dir}",
            main_tex.name,
        ]
    else:
        cmd = [
            binary,
            "-no-shell-escape",
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={out_dir}",
            main_tex.name,
        ]

    for tok in cmd:
        if tok in FORBIDDEN_FLAGS:
            raise ValueError(f"Forbidden LaTeX flag detected: {tok}")

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        exit_code = proc.returncode
        stderr_tail = (proc.stderr or "").strip()[-1200:]
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "engine": engine,
            "exit_code": 124,
            "duration_sec": round(time.monotonic() - t0, 2),
            "error": f"Build timed out after {timeout}s",
            "pdf_path": None,
            "log_path": None,
        }

    duration = round(time.monotonic() - t0, 2)
    pdf_path = out_dir / f"{main_tex.stem}.pdf"
    log_path = out_dir / f"{main_tex.stem}.log"
    pdf_exists = pdf_path.is_file()
    log_exists = log_path.is_file()

    return {
        "ok": exit_code == 0 and pdf_exists,
        "engine": engine,
        "command": cmd,
        "exit_code": exit_code,
        "duration_sec": duration,
        "pdf_path": str(pdf_path) if pdf_exists else None,
        "pdf_sha256": _sha256_file(pdf_path) if pdf_exists else None,
        "log_path": str(log_path) if log_exists else None,
        "stderr_tail": stderr_tail if exit_code != 0 else "",
    }


def summarize_latex_log(
    log_path: pathlib.Path,
    *,
    overfull_warn_pt: float = 10.0,
    overfull_fail_pt: float = 35.0,
) -> tuple[dict[str, Any], list[Finding]]:
    """Extract compact fatal, undefined ref/cite, duplicate dest, and overfull hbox diagnostics."""
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    findings: list[Finding] = []

    first_fatal: dict[str, Any] | None = None
    for idx, line in enumerate(lines):
        if line.startswith(FATAL_MARKERS) or any(marker in line for marker in FATAL_MARKERS[1:]):
            lo = max(0, idx - 2)
            hi = min(len(lines), idx + 7)
            ctx = "\n".join(lines[lo:hi])
            first_fatal = {"line": idx + 1, "summary": line.strip(), "context": ctx}
            findings.append(Finding("FAIL", "BUILD.FATAL", None, f"LaTeX fatal error at log line {idx + 1}: {line.strip()}", ctx[:300]))
            break

    def _uniq(pattern: re.Pattern[str]) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for ln in lines:
            for m in pattern.finditer(ln):
                val = m.group(1)
                if val not in seen:
                    seen.add(val)
                    out.append(val)
        return out

    undef_refs = _uniq(UNDEFINED_REF_RE)
    undef_cites = _uniq(UNDEFINED_CITE_RE)
    dup_dests = _uniq(DUPLICATE_DEST_RE)
    rerun_needed = any(RERUN_HINT_RE.search(ln) for ln in lines)

    for ref in undef_refs:
        findings.append(Finding("FAIL", "LOG.UNDEF_REF", None, f"Undefined reference `{ref}` in build log.", ref))
    for cite in undef_cites:
        findings.append(Finding("FAIL", "LOG.UNDEF_CITE", None, f"Undefined citation `{cite}` in build log.", cite))
    if dup_dests:
        findings.append(
            Finding(
                "WARN",
                "LOG.DUP_DEST",
                None,
                f"{len(dup_dests)} duplicate hyperref destination(s) (e.g. `{dup_dests[0]}`).",
                ", ".join(dup_dests[:5]),
            )
        )
    if rerun_needed:
        findings.append(Finding("WARN", "LOG.RERUN", None, "LaTeX requested another pass to stabilize cross-references."))

    overfull_events: list[dict[str, Any]] = []
    full_text = "\n".join(lines)
    for m in OVERFULL_HBOX_RE.finditer(full_text):
        pts = float(m.group("points"))
        src_lines = m.group("lines") or "unknown"
        if pts >= overfull_warn_pt:
            overfull_events.append({"points": round(pts, 2), "lines": src_lines})
            level = "FAIL" if pts >= overfull_fail_pt else "WARN"
            findings.append(
                Finding(
                    level,
                    "LOG.OVERFULL",
                    None,
                    f"Overfull \\hbox ({pts:.1f}pt too wide) at source lines {src_lines}.",
                    m.group(0),
                )
            )

    float_too_large: list[dict[str, Any]] = []
    for fm in FLOAT_TOO_LARGE_RE.finditer(full_text):
        pts = float(fm.group("points"))
        src_ln = fm.group("line") or "unknown"
        float_too_large.append({"points": round(pts, 2), "line": src_ln})
        findings.append(
            Finding(
                "FAIL",
                "LOG.FLOAT_TOO_LARGE",
                None,
                f"Float too large for page by {pts:.1f}pt (input line {src_ln}); risks overlapping footer page number.",
                fm.group(0),
            )
        )

    summary = {
        "log_file": str(log_path),
        "first_fatal": first_fatal,
        "undefined_refs": undef_refs,
        "undefined_citations": undef_cites,
        "duplicate_destinations": dup_dests,
        "rerun_needed": rerun_needed,
        "overfull_hbox_count": len(overfull_events),
        "overfull_hbox": overfull_events[:25],
        "float_too_large_count": len(float_too_large),
        "float_too_large": float_too_large[:25],
    }
    return summary, findings


def _mask_count(mask: Image.Image) -> int:
    hist = mask.histogram()
    if len(hist) > 255:
        return int(hist[255])
    return int(sum(hist[1:]))


def _column_metrics(ink_mask: Image.Image) -> dict[str, Any]:
    """Detect two-column gutter and measure column balance and intra-column vertical voids."""
    sw, sh = 140, 200
    small = ink_mask.resize((sw, sh))
    px = small.load()

    def density(x0: int, x1: int) -> float:
        total = max(1, (x1 - x0) * sh)
        ink = 0
        for y in range(sh):
            for x in range(x0, x1):
                if px[x, y]:
                    ink += 1
        return ink / total

    lo, hi = int(sw * 0.35), int(sw * 0.65)
    gutter_w = max(5, int(sw * 0.055))
    best_center: int | None = None
    best_d = 1.0
    for c in range(lo, hi):
        d = density(max(0, c - gutter_w // 2), min(sw, c + gutter_w // 2 + 1))
        if d < best_d:
            best_d = d
            best_center = c
    if best_center is None:
        return {"detected_two_column": False}

    left_d = density(0, best_center)
    right_d = density(best_center, sw)
    side_d = max(left_d, right_d, 1e-9)
    if left_d < 0.004 or right_d < 0.004 or best_d > side_d * 0.45:
        return {"detected_two_column": False}

    def row_has_ink(x0: int, x1: int) -> list[bool]:
        return [any(px[x, y] for x in range(x0, x1)) for y in range(sh)]

    def longest_internal_void(rows: list[bool]) -> float:
        first = next((i for i, v in enumerate(rows) if v), None)
        last = next((i for i in range(len(rows) - 1, -1, -1) if rows[i]), None)
        if first is None or last is None or last <= first:
            return 0.0
        longest = cur = 0
        for v in rows[first : last + 1]:
            if v:
                cur = 0
            else:
                cur += 1
                if cur > longest:
                    longest = cur
        return longest / sh

    l_rows = row_has_ink(0, best_center)
    r_rows = row_has_ink(best_center, sw)
    l_h = sum(1 for v in l_rows if v)
    r_h = sum(1 for v in r_rows if v)
    return {
        "detected_two_column": True,
        "gutter_x_ratio": round(best_center / sw, 4),
        "left_height_ratio": round(l_h / sh, 4),
        "right_height_ratio": round(r_h / sh, 4),
        "height_diff_ratio": round(abs(l_h - r_h) / max(l_h, r_h, 1), 4),
        "left_void_ratio": round(longest_internal_void(l_rows), 4),
        "right_void_ratio": round(longest_internal_void(r_rows), 4),
    }


def _detect_endmatter_page(pages_text: list[str]) -> tuple[int | None, int]:
    """Return (first_endmatter_page_1based, estimated_main_body_pages)."""
    total = len(pages_text)
    for idx, txt in enumerate(pages_text):
        pnum = idx + 1
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        seen_chars = 0
        total_chars = max(1, sum(len(ln) for ln in lines))
        for ln in lines:
            if ENDMATTER_HEADING_RE.match(ln):
                # If end-matter heading appears near top of page (<= 20% of page text),
                # main body ended on the previous page.
                if pnum > 1 and (seen_chars / total_chars) <= 0.20:
                    return pnum, pnum - 1
                return pnum, pnum
            seen_chars += len(ln)
    return None, total


def _span_collision_samples(page: pymupdf.Page) -> list[str]:
    """Detect severe non-math text-on-text collisions between distinct lines."""
    spans: list[dict[str, Any]] = []
    for blk in page.get_text("dict").get("blocks", []):
        for li, ln in enumerate(blk.get("lines", [])):
            for sp in ln.get("spans", []):
                txt = sp.get("text", "").strip()
                if len(txt) >= 3 and float(sp.get("size", 0.0)) >= 7.5:
                    x0, y0, x1, y1 = sp["bbox"]
                    h = y1 - y0
                    box = pymupdf.Rect(x0 + 0.5, y0 + 0.24 * h, x1 - 0.5, y1 - 0.22 * h)
                    spans.append({"box": box, "text": txt, "line": (blk["number"], li), "h": h})

    overlaps: list[str] = []
    for i, a in enumerate(spans):
        ba = a["box"]
        for b in spans[i + 1 :]:
            if a["line"] == b["line"]:
                continue
            bb = b["box"]
            if bb.y0 >= ba.y1 or ba.y0 >= bb.y1 or bb.x0 >= ba.x1 or ba.x0 >= bb.x1:
                continue
            inter = ba & bb
            if inter.is_empty:
                continue
            min_h = min(ba.height, bb.height)
            if inter.width >= 6.0 and min_h > 0 and (inter.height / min_h) >= 0.45:
                s1, s2 = a["text"], b["text"]
                if s1 not in s2 and s2 not in s1:
                    overlaps.append(f"'{s1[:20]}' / '{s2[:20]}'")
                    if len(overlaps) >= 5:
                        return overlaps
    return overlaps


def _footer_overlap_samples(page: pymupdf.Page, pnum: int) -> list[str]:
    """Detect body words, table rules, or figures colliding with the bottom page-number footer."""
    H = float(page.rect.height)
    words = page.get_text("words")
    footer_boxes = [
        pymupdf.Rect(w[0], w[1], w[2], w[3])
        for w in words
        if w[4].strip() == str(pnum) and w[1] >= H * 0.88
    ]
    if not footer_boxes:
        return []
    fbox = footer_boxes[0]
    guard = pymupdf.Rect(fbox.x0 - 18.0, fbox.y0 - 2.0, fbox.x1 + 18.0, fbox.y1 + 4.0)
    hits: list[str] = []
    for w in words:
        wb = pymupdf.Rect(w[0], w[1], w[2], w[3])
        if wb == fbox or (w[4].strip() == str(pnum) and abs(wb.y0 - fbox.y0) < 0.5):
            continue
        if not (wb & guard).is_empty:
            hits.append(f"text '{w[4][:20]}' overlaps page number {pnum}")
            if len(hits) >= 3:
                return hits
    for d in page.get_drawings():
        dr = d.get("rect")
        if dr and not (dr & guard).is_empty and dr.width < page.rect.width * 0.95:
            hits.append(f"vector rule/box ({dr.y1:.1f}pt) overlaps page number {pnum}")
            break
    return hits


def audit_paper_pdf(
    pdf_path: pathlib.Path,
    *,
    anonymous: bool = False,
    page_limit: int | None = None,
    total_page_limit: int | None = None,
    margin_ratio: float = 0.025,
    render_dpi: int = 144,
) -> tuple[dict[str, Any], list[Finding]]:
    """Audit full compiled paper PDF for page budget, fonts, anonymity, and visual layout defects."""
    findings: list[Finding] = []
    page_reports: list[dict[str, Any]] = []

    with pymupdf.open(pdf_path) as doc:
        total_pages = len(doc)
        pages_text = [page.get_text("text") for page in doc]
        endmatter_page, main_body_pages = _detect_endmatter_page(pages_text)

        # 1. Page budget checks
        if page_limit is not None and main_body_pages > page_limit:
            findings.append(
                Finding(
                    "FAIL",
                    "PAGE.LIMIT",
                    main_body_pages,
                    f"Estimated main body is {main_body_pages} page(s), exceeding --page-limit {page_limit}.",
                    f"total_pages={total_pages}, endmatter_start={endmatter_page}",
                )
            )
        if total_page_limit is not None and total_pages > total_page_limit:
            findings.append(
                Finding(
                    "FAIL",
                    "PAGE.TOTAL_LIMIT",
                    total_pages,
                    f"Total PDF has {total_pages} page(s), exceeding --total-page-limit {total_page_limit}.",
                )
            )

        # 2. PDF metadata anonymity check
        meta = doc.metadata or {}
        if anonymous:
            for field in ("author", "subject"):
                val = str(meta.get(field) or "").strip()
                if not val or ANON_URL_ALLOW_RE.search(val):
                    continue
                if field == "subject" and VENUE_SUBJECT_ALLOW_RE.search(val):
                    continue
                findings.append(
                    Finding(
                        "FAIL",
                        "PDF.ANON.META",
                        None,
                        f"PDF metadata `{field}` is non-empty in anonymous mode: '{val[:80]}'.",
                        val[:120],
                    )
                )

        boundary_pages = {total_pages}
        if endmatter_page is not None:
            boundary_pages.add(endmatter_page)
            if endmatter_page > 1:
                boundary_pages.add(endmatter_page - 1)

        # 3. Per-page structural + visual audit
        for idx, page in enumerate(doc):
            pnum = idx + 1
            p_errs: list[str] = []
            p_warns: list[str] = []

            # Fonts
            for _, ext, kind, base, *_ in page.get_fonts(full=True):
                if kind == "Type3":
                    msg = f"Type 3 bitmap font detected ({base})"
                    p_errs.append(msg)
                    findings.append(Finding("FAIL", "PDF.FONT", pnum, msg, base))
                elif ext == "n/a":
                    msg = f"Unembedded font detected ({base})"
                    p_errs.append(msg)
                    findings.append(Finding("FAIL", "PDF.FONT", pnum, msg, base))

            # Text-level checks on rendered page
            ptxt = pages_text[idx]
            if anonymous:
                for um in CODE_HOST_URL_RE.finditer(ptxt):
                    u = um.group(0)
                    if not ANON_URL_ALLOW_RE.search(u):
                        msg = f"Non-anonymous repository URL visible on page {pnum}: {u}"
                        p_errs.append(msg)
                        findings.append(Finding("FAIL", "PDF.ANON.URL", pnum, msg, u))
                for ln in ptxt.splitlines():
                    if PDF_ACK_HEADING_RE.match(ln):
                        msg = f"Acknowledgments heading visible on page {pnum} in anonymous mode."
                        p_errs.append(msg)
                        findings.append(Finding("FAIL", "PDF.ANON.ACK", pnum, msg, ln.strip()))
                        break

            # Table caption collision on same line
            for ln in ptxt.splitlines():
                if len(TABLE_CAPTION_RE.findall(ln)) >= 2:
                    msg = "Multiple Table captions appear on one line (possible overlapping tables)."
                    p_warns.append(msg)
                    findings.append(Finding("WARN", "VIS.B2_CAPTION", pnum, msg, ln.strip()[:160]))

            # Span collision & footer overlap check
            collisions = _span_collision_samples(page)
            if collisions:
                msg = f"Text collision ({len(collisions)}x, e.g. {collisions[0]})"
                p_warns.append(msg)
                findings.append(Finding("WARN", "VIS.B2_OVERLAP", pnum, msg, "; ".join(collisions[:3])))

            footer_hits = _footer_overlap_samples(page, pnum)
            if footer_hits:
                msg = f"Oversized float/body overlaps footer page number ({footer_hits[0]})."
                p_errs.append(msg)
                findings.append(Finding("FAIL", "VIS.FOOTER_OVERLAP", pnum, msg, "; ".join(footer_hits)))

            # Pixel-based visual layout check (in-memory grayscale)
            pix = page.get_pixmap(dpi=render_dpi, colorspace=pymupdf.csGRAY, alpha=False)
            gray = Image.frombytes("L", (pix.width, pix.height), pix.samples)
            w, h = gray.size
            ink_mask = gray.point(lambda v: 255 if v < INK_THRESHOLD else 0, mode="1")
            dark_mask = gray.point(lambda v: 255 if v < DARK_THRESHOLD else 0, mode="1")
            ink_ratio = _mask_count(ink_mask) / max(1, w * h)
            # Exclude left review line-number gutter (x < 11.5% width) and header/footer strips when measuring body fill
            body_crop = ink_mask.crop((int(w * 0.115), int(h * 0.08), int(w * 0.92), int(h * 0.905)))
            body_bbox = body_crop.getbbox()
            body_h = max(1, int(h * 0.905) - int(h * 0.08))
            trailing_ratio = ((body_h - body_bbox[3]) / body_h) if body_bbox else 1.0

            margin_px = max(MARGIN_MIN_PX, int(min(w, h) * margin_ratio))
            edge_counts = {
                "top": _mask_count(dark_mask.crop((0, 0, w, margin_px))),
                "bottom": _mask_count(dark_mask.crop((0, max(0, h - margin_px), w, h))),
                "left": _mask_count(dark_mask.crop((0, 0, margin_px, h))),
                "right": _mask_count(dark_mask.crop((max(0, w - margin_px), 0, w, h))),
            }
            for side in ("left", "right"):
                if edge_counts[side] >= MARGIN_DARK_PIXEL_MIN:
                    msg = f"Dark content protrudes into outer {side} page margin ({edge_counts[side]} px in {margin_px}px strip)."
                    p_errs.append(msg)
                    findings.append(Finding("FAIL", "VIS.D1_MARGIN", pnum, msg, f"{side}={edge_counts[side]}px"))
            for side in ("top", "bottom"):
                if edge_counts[side] >= MARGIN_DARK_PIXEL_MIN * 2:
                    msg = f"Dark content very close to {side} page edge ({edge_counts[side]} px in {margin_px}px strip)."
                    p_warns.append(msg)
                    findings.append(Finding("WARN", "VIS.D1_EDGE", pnum, msg, f"{side}={edge_counts[side]}px"))

            if pnum > 1 and ink_ratio < NEAR_EMPTY_INK_RATIO:
                msg = f"Near-empty page (ink ratio {ink_ratio:.4f}; possible accidental spillover)."
                p_warns.append(msg)
                findings.append(Finding("WARN", "VIS.A1_SPARSE", pnum, msg))
            elif pnum not in boundary_pages and trailing_ratio > TRAILING_WHITESPACE_WARN_RATIO:
                msg = f"Large trailing whitespace on interior page ({trailing_ratio * 100:.0f}% blank at bottom)."
                p_warns.append(msg)
                findings.append(Finding("WARN", "VIS.A2_WHITESPACE", pnum, msg))

            cols = _column_metrics(ink_mask)
            if cols.get("detected_two_column"):
                if pnum not in boundary_pages and cols["height_diff_ratio"] > 0.35:
                    msg = f"Two-column height imbalance ({cols['height_diff_ratio'] * 100:.0f}% difference)."
                    p_warns.append(msg)
                    findings.append(Finding("WARN", "VIS.A4_COL_IMBALANCE", pnum, msg))
                if max(cols["left_void_ratio"], cols["right_void_ratio"]) > 0.38:
                    msg = "Large vertical void inside a two-column lane."
                    p_warns.append(msg)
                    findings.append(Finding("WARN", "VIS.A5_COL_VOID", pnum, msg))

            dedup_e = sorted(set(p_errs))
            dedup_w = sorted(set(p_warns))
            page_reports.append(
                {
                    "page": pnum,
                    "ink_ratio": round(ink_ratio, 5),
                    "trailing_whitespace_ratio": round(trailing_ratio, 3),
                    "two_column": bool(cols.get("detected_two_column")),
                    "errors": dedup_e,
                    "warnings": dedup_w,
                    "status": "ERROR" if dedup_e else ("WARN" if dedup_w else "OK"),
                }
            )

    summary = {
        "pdf": str(pdf_path),
        "total_pages": total_pages,
        "estimated_main_body_pages": main_body_pages,
        "endmatter_start_page": endmatter_page,
        "page_limit": page_limit,
        "total_page_limit": total_page_limit,
        "page_reports": page_reports,
    }
    return summary, findings


def render_contact_sheet(
    pdf_path: pathlib.Path,
    page_reports: list[dict[str, Any]],
    out_dir: pathlib.Path,
    *,
    cols: int = 4,
    auto_zoom_errors: int = 3,
) -> tuple[str, list[str]]:
    """Render one vector-composited numbered Contact Sheet PNG plus selective 220-DPI error zooms."""
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    grid_png = out_dir / f"{pdf_path.stem}_grid.png"
    err_pages = {pr["page"] for pr in page_reports if pr["status"] == "ERROR"}
    zoom_targets = sorted(err_pages)[: max(0, auto_zoom_errors)]
    zoom_paths: list[str] = []

    with pymupdf.open(pdf_path) as src:
        n = len(src)
        if n == 0:
            return "", []
        eff_cols = max(1, min(cols, n))
        rows = int(math.ceil(n / eff_cols))
        p0 = src[0].rect
        aspect = float(p0.height) / max(1.0, float(p0.width))
        tile_w = 180.0
        tile_h = tile_w * aspect
        pad = 10.0
        head_h = 15.0
        sheet_w = pad + eff_cols * (tile_w + pad)
        sheet_h = pad + rows * (tile_h + head_h + pad)

        sheet_doc = pymupdf.open()
        canvas = sheet_doc.new_page(width=sheet_w, height=sheet_h)
        canvas.draw_rect(canvas.rect, color=None, fill=(0.96, 0.96, 0.97))

        colors = {
            "OK": (0.16, 0.62, 0.42),
            "WARN": (0.85, 0.55, 0.08),
            "ERROR": (0.84, 0.20, 0.24),
        }

        for idx in range(n):
            pr = page_reports[idx]
            r_i, c_i = divmod(idx, eff_cols)
            x0 = pad + c_i * (tile_w + pad)
            y0 = pad + r_i * (tile_h + head_h + pad)
            st = pr["status"]
            col = colors[st]
            badge = f"p{idx + 1} {st}"
            if pr["errors"]:
                badge += f" ({len(pr['errors'])}E)"
            elif pr["warnings"]:
                badge += f" ({len(pr['warnings'])}W)"
            canvas.insert_text(pymupdf.Point(x0 + 2, y0 + 11), badge, fontsize=9.0, fontname="helv", color=col)
            rect = pymupdf.Rect(x0, y0 + head_h, x0 + tile_w, y0 + head_h + tile_h)
            canvas.draw_rect(rect, color=None, fill=(1.0, 1.0, 1.0))
            canvas.show_pdf_page(rect, src, idx)
            canvas.draw_rect(rect, color=col, width=2.0 if st != "OK" else 0.75)

            if (idx + 1) in zoom_targets:
                zp = out_dir / f"{pdf_path.stem}_p{idx + 1:02d}.png"
                src[idx].get_pixmap(dpi=220, alpha=False).save(str(zp))
                zoom_paths.append(str(zp))

        canvas.get_pixmap(dpi=150, alpha=False).save(str(grid_png))
        sheet_doc.close()

    return str(grid_png), zoom_paths


def _load_rules_json(path: pathlib.Path) -> tuple[bool, int | None, Finding | None]:
    data = json.loads(path.read_text(encoding="utf-8"))
    ext = data.get("extracted", {})
    anon = bool(ext.get("double_blind") is True)
    limit = ext.get("main_page_limit")
    page_limit = int(limit) if isinstance(limit, int) else None
    warn: Finding | None = None
    if data.get("agent_fallback_required"):
        missing = ", ".join(data.get("missing_fields", [])) or "unknown"
        queries = "; ".join(data.get("suggested_search_queries", [])[:2])
        warn = Finding(
            "WARN",
            "CFP.FALLBACK",
            None,
            f"Rules bundle requires live agent search fallback (missing: {missing}).",
            queries,
        )
    return anon, page_limit, warn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manuscript", type=pathlib.Path, help="Main .tex manuscript file (or placeholder path with --skip-compile --pdf)")
    ap.add_argument("--engine", choices=sorted(ALLOWED_ENGINES), default="latexmk", help="Build engine (default latexmk)")
    ap.add_argument("--skip-compile", action="store_true", help="Do not compile; audit an existing --pdf and optional --log read-only")
    ap.add_argument("--pdf", type=pathlib.Path, default=None, help="Existing PDF path (used with --skip-compile)")
    ap.add_argument("--log", type=pathlib.Path, default=None, help="Existing .log path (used with --skip-compile)")
    ap.add_argument("--copy-pdf", type=pathlib.Path, default=None, help="Optional destination to copy cleanly built PDF")
    ap.add_argument("--anonymous", action="store_true", help="Enable PDF metadata and visible double-blind anonymity checks")
    ap.add_argument("--no-anonymous", action="store_true", help="Force-disable anonymity checks even if enabled in --rules-json")
    ap.add_argument("--page-limit", type=int, default=None, help="Maximum allowed main-body pages (optional)")
    ap.add_argument("--total-page-limit", type=int, default=None, help="Maximum allowed total pages including refs/appendix (optional)")
    ap.add_argument("--rules-json", type=pathlib.Path, default=None, help="Optional JSON rules bundle emitted by fetch_venue_rules.py")
    ap.add_argument("--overfull-warn", type=float, default=10.0, help="Overfull hbox warning threshold in pt (default 10.0)")
    ap.add_argument("--overfull-fail", type=float, default=35.0, help="Overfull hbox fail threshold in pt (default 35.0)")
    ap.add_argument("--margin-ratio", type=float, default=0.025, help="Outer page margin strip ratio for protrusion check (default 0.025)")
    ap.add_argument("--contact-sheet", type=pathlib.Path, default=None, help="Optional output directory to render single _grid.png + error zooms")
    ap.add_argument("--timeout", type=int, default=120, help="Build timeout in seconds (default 120)")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON report")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings as well as failures")
    args = ap.parse_args(argv)

    anonymous = args.anonymous
    page_limit = args.page_limit
    findings: list[Finding] = []

    if args.rules_json is not None:
        if not args.rules_json.is_file():
            sys.exit(f"Rules JSON not found: {args.rules_json}")
        r_anon, r_limit, r_warn = _load_rules_json(args.rules_json)
        if r_anon and not args.no_anonymous:
            anonymous = True
        if page_limit is None and r_limit is not None:
            page_limit = r_limit
        if r_warn is not None:
            findings.append(r_warn)
    if args.no_anonymous:
        anonymous = False

    with tempfile.TemporaryDirectory(prefix="latex_preflight_") as tmp_dir_str:
        tmp_dir = pathlib.Path(tmp_dir_str)
        build_info: dict[str, Any]
        pdf_path: pathlib.Path | None
        log_path: pathlib.Path | None

        if args.skip_compile:
            pdf_path = (args.pdf or args.manuscript.with_suffix(".pdf")).resolve()
            log_path = args.log.resolve() if args.log else pdf_path.with_suffix(".log")
            if not pdf_path.is_file():
                sys.exit(f"PDF not found for --skip-compile: {pdf_path}")
            build_info = {
                "ok": True,
                "skipped": True,
                "pdf_path": str(pdf_path),
                "pdf_sha256": _sha256_file(pdf_path),
                "log_path": str(log_path) if log_path.is_file() else None,
            }
        else:
            if not args.manuscript.is_file():
                sys.exit(f"Manuscript file not found: {args.manuscript}")
            build_info = run_clean_build(
                args.manuscript,
                tmp_dir,
                engine=args.engine,
                timeout=args.timeout,
            )
            pdf_path = pathlib.Path(build_info["pdf_path"]) if build_info.get("pdf_path") else None
            log_path = pathlib.Path(build_info["log_path"]) if build_info.get("log_path") else None
            if not build_info["ok"]:
                findings.append(
                    Finding(
                        "FAIL",
                        "BUILD.FAILED",
                        None,
                        f"Clean build exited with code {build_info.get('exit_code')} ({build_info.get('error') or 'see log summary'}).",
                        build_info.get("stderr_tail", "")[:240],
                    )
                )
            elif args.copy_pdf is not None and pdf_path is not None:
                args.copy_pdf.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(pdf_path, args.copy_pdf)
                build_info["copied_pdf"] = str(args.copy_pdf.resolve())

        log_summary: dict[str, Any] | None = None
        if log_path is not None and log_path.is_file():
            log_summary, log_findings = summarize_latex_log(
                log_path,
                overfull_warn_pt=args.overfull_warn,
                overfull_fail_pt=args.overfull_fail,
            )
            findings.extend(log_findings)

        pdf_summary: dict[str, Any] | None = None
        contact_sheet_png = ""
        zoom_pngs: list[str] = []
        if pdf_path is not None and pdf_path.is_file():
            pdf_summary, pdf_findings = audit_paper_pdf(
                pdf_path,
                anonymous=anonymous,
                page_limit=page_limit,
                total_page_limit=args.total_page_limit,
                margin_ratio=args.margin_ratio,
            )
            findings.extend(pdf_findings)
            if args.contact_sheet is not None:
                contact_sheet_png, zoom_pngs = render_contact_sheet(
                    pdf_path,
                    pdf_summary["page_reports"],
                    args.contact_sheet,
                )

    counts = collections.Counter(f.level for f in findings)
    ok = counts["FAIL"] == 0 and (not args.fail_on_warn or counts["WARN"] == 0)
    report: dict[str, Any] = {
        "ok": ok,
        "options": {
            "anonymous": anonymous,
            "page_limit": page_limit,
            "total_page_limit": args.total_page_limit,
            "skip_compile": args.skip_compile,
            "rules_json": str(args.rules_json) if args.rules_json else None,
        },
        "build": build_info,
        "log_summary": log_summary,
        "pdf_summary": pdf_summary,
        "contact_sheet_png": contact_sheet_png,
        "zoom_pngs": zoom_pngs,
        "summary": {
            "FAIL": counts["FAIL"],
            "WARN": counts["WARN"],
            "INFO": counts["INFO"],
        },
        "findings": [asdict(f) for f in findings],
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        verdict = "PASS" if ok else "FAIL"
        pages_desc = (
            f"main={pdf_summary['estimated_main_body_pages']}p / total={pdf_summary['total_pages']}p"
            if pdf_summary
            else "pdf=unavailable"
        )
        print(
            f"latex_pdf_preflight {verdict}: {args.manuscript.name} ({pages_desc}) -> "
            f"FAIL={counts['FAIL']} WARN={counts['WARN']} INFO={counts['INFO']}"
        )
        if contact_sheet_png:
            print(f"  contact_sheet: {contact_sheet_png}")
        if zoom_pngs:
            print(f"  zoom_pngs:     {', '.join(zoom_pngs)}")
        for f in findings:
            p_tag = f"p.{f.page}" if f.page is not None else "global"
            ev = f" | {f.evidence}" if f.evidence else ""
            print(f"  [{f.level:4s}] {f.rule:18s} ({p_tag}) {f.message}{ev}")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
