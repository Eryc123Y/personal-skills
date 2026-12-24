#!/usr/bin/env python3
"""Deterministic visual asset pixel gate & platform copy pre-flight for 03-content.

Unifies HB-001 (cover/card pixel QC) and HB-006 (.md packaging/caption pre-flight)
into a single zero-token CLI using `ffprobe`/`ffmpeg` rawvideo (zero external pip deps):

1. Image QC (`--image <png/jpg> --kind bilibili-16x9|bilibili-4x3|rednote-card|youtube-thumb`):
   - Aspect ratio & minimum resolution check.
   - Outer 10px border stroke-clipping detector (catches text/boxes cut off at card edges).
   - Bottom-right duration-badge occlusion check on 16:9 covers (`x in [82%,98%], y in [85%,97%]`).
   - Bilibili 16:9 central 4:3 crop safe-zone retention check.
   - 168px downscaled thumbnail dynamic range (`p95 - p05`) & local contrast (`std`) check.

2. Copy / Markdown Pre-flight (`--copy <file.md> --platform rednote|bilibili|youtube`):
   - Zero Unicode U+2014 em-dashes (single or doubled) with exact `line:col` pointers.
   - Zero leaked local paths (`/Users/`, `file://`, `v1_backup`, raw `.mp4`/`.srt` filenames).
   - Platform constraints:
     * `rednote`: title <= 20.0 weighted chars (CJK=1, ASCII=0.5), body+tags <= 900 UTF-16 units.
     * `youtube`: title <= 70 chars, zero `<` or `>` angle brackets in description.
     * `bilibili`: title <= 80 chars, optional `--numerics-golden` non-question title check.
   - Optional `--cover-text "..."` zero-echo complementarity check against title.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

KIND_SPECS: dict[str, dict[str, Any]] = {
    "bilibili-16x9": {"aspect": 16.0 / 9.0, "min_w": 1120, "check_badge": True, "check_4x3_safe": True},
    "youtube-thumb": {"aspect": 16.0 / 9.0, "min_w": 1280, "check_badge": True, "check_4x3_safe": False},
    "bilibili-4x3": {"aspect": 4.0 / 3.0, "min_w": 960, "check_badge": False, "check_4x3_safe": False},
    "rednote-card": {"aspect": 3.0 / 4.0, "min_w": 900, "check_badge": False, "check_4x3_safe": False},
}

LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("local_filesystem_path", re.compile(r"(?:/Users/[A-Za-z0-9._-]+|file:///)")),
    ("internal_pipeline_artifact", re.compile(r"\b(?:v1_backup|slide_times\.json|PROVENANCE\.json|releases\.csv)\b")),
    ("raw_media_filename", re.compile(r"\b[A-Za-z0-9_-]+\.(?:mp4|srt|wav|m4a)\b", re.I)),
]


def _probe_dims(image: Path) -> tuple[int, int]:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0:s=x",
            str(image),
        ],
        text=True,
        timeout=10,
    ).strip()
    parts = [p for p in out.splitlines()[0].split("x") if p.strip()]
    return int(parts[0]), int(parts[1])


def _decode_gray(image: Path, width: int, height: int) -> bytes:
    return subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(image),
            "-frames:v",
            "1",
            "-vf",
            f"scale={width}:{height}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "gray",
            "-",
        ],
        timeout=15,
    )


def _region_grad_energy(buf: bytes, w: int, x0: int, y0: int, x1: int, y1: int) -> float:
    x0, x1 = max(0, x0), min(w - 1, x1)
    h = len(buf) // w
    y0, y1 = max(0, y0), min(h - 1, y1)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    total = 0.0
    cnt = 0
    for y in range(y0, y1):
        row = y * w
        next_row = (y + 1) * w
        for x in range(x0, x1):
            gx = abs(buf[row + x + 1] - buf[row + x])
            gy = abs(buf[next_row + x] - buf[row + x])
            total += gx + gy
            cnt += 1
    return total / max(1, cnt)


def audit_image(image: Path, kind: str) -> dict[str, Any]:
    spec = KIND_SPECS[kind]
    orig_w, orig_h = _probe_dims(image)
    errors: list[str] = []
    warnings: list[str] = []

    aspect = orig_w / max(1, orig_h)
    if abs(aspect - spec["aspect"]) > 0.035:
        errors.append(f"aspect_mismatch: got {orig_w}x{orig_h} ({aspect:.3f}), expected ~{spec['aspect']:.3f} for {kind}")
    if orig_w < spec["min_w"]:
        warnings.append(f"low_resolution: width {orig_w}px < recommended {spec['min_w']}px")

    # Decode normalized working grid preserving aspect (~540px short side) for fast exact spatial checks
    work_w = min(orig_w, 960)
    work_h = max(32, int(round(work_w * orig_h / max(1, orig_w))))
    gray = _decode_gray(image, work_w, work_h)

    # 1. Outer 10px border clipping check (scaled proportionally from original pixel coordinates)
    b_px = max(2, int(round(10.0 * work_w / max(1, orig_w))))
    inner_px = max(b_px + 4, int(round(36.0 * work_w / max(1, orig_w))))
    top_edge = _region_grad_energy(gray, work_w, b_px, 0, work_w - b_px, b_px)
    bot_edge = _region_grad_energy(gray, work_w, b_px, work_h - b_px, work_w - b_px, work_h - 1)
    left_edge = _region_grad_energy(gray, work_w, 0, b_px, b_px, work_h - b_px)
    right_edge = _region_grad_energy(gray, work_w, work_w - b_px, b_px, work_w - 1, work_h - b_px)
    edge_max = max(top_edge, bot_edge, left_edge, right_edge)
    interior_energy = _region_grad_energy(gray, work_w, inner_px, inner_px, work_w - inner_px, work_h - inner_px)

    if edge_max > max(26.0, interior_energy * 1.85):
        errors.append(
            f"border_10px_clipping: high stroke gradient in outer 10px margin (edge_max={edge_max:.1f} vs interior={interior_energy:.1f})"
        )

    # 2. Bottom-right timestamp badge occlusion check on 16:9 covers
    badge_energy = None
    if spec["check_badge"]:
        bx0, bx1 = int(work_w * 0.82), int(work_w * 0.98)
        by0, by1 = int(work_h * 0.85), int(work_h * 0.97)
        badge_energy = round(_region_grad_energy(gray, work_w, bx0, by0, bx1, by1), 2)
        if badge_energy > max(24.0, interior_energy * 1.45):
            warnings.append(
                f"badge_occlusion_risk: high detail in bottom-right timestamp zone (badge_grad={badge_energy:.1f})"
            )

    # 3. Bilibili 16:9 central 4:3 crop safe-zone retention check
    wing_ratio = None
    if spec["check_4x3_safe"]:
        wx = int(work_w * 0.125)
        left_wing = _region_grad_energy(gray, work_w, 0, 0, wx, work_h - 1)
        right_wing = _region_grad_energy(gray, work_w, work_w - wx, 0, work_w - 1, work_h - 1)
        center_4x3 = _region_grad_energy(gray, work_w, wx, 0, work_w - wx, work_h - 1)
        wing_ratio = round(0.5 * (left_wing + right_wing) / max(0.5, center_4x3), 3)
        if wing_ratio > 0.95 and (left_wing > 14.0 or right_wing > 14.0):
            warnings.append(
                f"dual_cover_4x3_crop_risk: outer 16:9 wings carry high stroke density (wing/center={wing_ratio:.2f})"
            )

    # 4. 168px downscaled feed-thumbnail contrast & legibility gate
    th_w = 168
    th_h = max(16, int(round(168.0 * orig_h / max(1, orig_w))))
    thumb = list(_decode_gray(image, th_w, th_h))
    thumb_sorted = sorted(thumb)
    n = len(thumb_sorted)
    p05 = thumb_sorted[int(0.05 * (n - 1))]
    p95 = thumb_sorted[int(0.95 * (n - 1))]
    dyn_range = p95 - p05
    mean_l = sum(thumb) / n
    std_l = math.sqrt(sum((px - mean_l) ** 2 for px in thumb) / n)

    if dyn_range < 50 or std_l < 14.0:
        errors.append(
            f"low_168px_contrast: thumbnail washed out at 168px (p95-p05={dyn_range}, std={std_l:.1f})"
        )

    return {
        "ok": len(errors) == 0,
        "image": str(image),
        "kind": kind,
        "dimensions": f"{orig_w}x{orig_h}",
        "edge_10px_max_grad": round(edge_max, 2),
        "interior_grad": round(interior_energy, 2),
        "badge_grad": badge_energy,
        "wing_to_center_ratio": wing_ratio,
        "thumb_168px": {"dynamic_range_p95_p05": dyn_range, "luma_std": round(std_l, 2)},
        "errors": errors,
        "warnings": warnings,
    }


def weighted_rednote_title_len(title: str) -> float:
    total = 0.0
    for ch in title.strip():
        total += 0.5 if ord(ch) < 128 else 1.0
    return round(total, 1)


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


_SECTION_TITLE_RE = re.compile(r"^#+\s*(?:标题|title)\s*$", re.I)
_SECTION_BODY_RE = re.compile(r"^#+\s*(?:正文|内容|文案|body|caption|tags?|标签|话题)\s*$", re.I)
_INLINE_TITLE_RE = re.compile(r"^(?:标题|title)\s*[:：]\s*(.+)$", re.I)


def _extract_title_and_body(md_text: str) -> tuple[str, str]:
    """Parse both `# Title\\nBody` and sectioned `# 标题\\n<title>\\n# 正文\\n<body>` captions."""
    lines = [ln.rstrip() for ln in md_text.strip().splitlines()]
    if not lines:
        return "", ""

    # 1. Check for sectioned caption format (`# 标题` followed by actual title on next lines)
    for idx, raw in enumerate(lines):
        s = raw.strip()
        if not s:
            continue
        if _SECTION_TITLE_RE.match(s):
            title_parts: list[str] = []
            body_lines: list[str] = []
            in_body = False
            for sub in lines[idx + 1 :]:
                st = sub.strip()
                if not in_body and (_SECTION_BODY_RE.match(st) or st.startswith("#")):
                    in_body = True
                    continue
                if in_body:
                    if _SECTION_BODY_RE.match(st):
                        continue
                    body_lines.append(sub)
                elif st:
                    title_parts.append(st)
            return " ".join(title_parts).strip(), "\n".join(body_lines).strip()
        break

    # 2. Inline `标题：...` or Markdown heading `# <actual title>`
    first = lines[0].strip()
    m_in = _INLINE_TITLE_RE.match(first)
    if m_in:
        body_lines = [ln for ln in lines[1:] if not _SECTION_BODY_RE.match(ln.strip())]
        return m_in.group(1).strip(), "\n".join(body_lines).strip()
    m_h = re.match(r"^#+\s+(.+)$", first)
    if m_h:
        body_lines = [ln for ln in lines[1:] if not _SECTION_BODY_RE.match(ln.strip())]
        return m_h.group(1).strip(), "\n".join(body_lines).strip()
    return first, "\n".join(lines[1:]).strip()


def audit_copy(
    text: str,
    platform: str,
    *,
    cover_text: str = "",
    numerics_golden: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []

    for lineno, ln in enumerate(text.splitlines(), start=1):
        col = ln.find("\u2014")
        if col != -1:
            errors.append(f"em_dash_forbidden: line {lineno}, col {col + 1} contains U+2014")

    for label, pat in LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            errors.append(f"leaked_{label}: `{m.group(0)}` must not appear in audience-facing copy")

    title, body = _extract_title_and_body(text)
    metrics: dict[str, Any] = {"title": title}
    if not title.strip():
        errors.append("missing_title: no title line extracted from copy")

    if platform == "rednote":
        w_len = weighted_rednote_title_len(title)
        u16_body = utf16_units(body)
        tags = re.findall(r"#[^\s#]+", body)
        metrics.update({"weighted_title_len": w_len, "body_utf16_units": u16_body, "hashtag_count": len(tags)})
        if w_len > 20.0:
            errors.append(f"rednote_title_over_budget: weighted length {w_len} > 20.0")
        if u16_body > 900:
            errors.append(f"rednote_body_over_budget: {u16_body} UTF-16 units > 900")
        if tags and not (3 <= len(tags) <= 8):
            warnings.append(f"rednote_hashtag_count: {len(tags)} tags (recommended 3 to 6)")

    elif platform == "youtube":
        t_len = len(title)
        metrics["title_chars"] = t_len
        if t_len > 70:
            errors.append(f"youtube_title_too_long: {t_len} chars > 70 (truncates in feed)")
        elif t_len > 60:
            warnings.append(f"youtube_title_near_clip: {t_len} chars > 60")
        if "<" in body or ">" in body:
            errors.append("youtube_angle_brackets_forbidden: `<` or `>` in description is rejected by YouTube Studio")

    elif platform == "bilibili":
        t_len = len(title)
        metrics["title_chars"] = t_len
        if t_len > 80:
            errors.append(f"bilibili_title_too_long: {t_len} chars > 80")
        if numerics_golden and (title.endswith(("?", "？")) or re.match(r"^(?:为什么|为何|怎么|如何)\b", title)):
            errors.append("numerics_golden_violation: lead with `一次讲清 [核心算法名]：[量化对比]` instead of mystery question")

    if cover_text.strip() and title.strip():
        norm_t = re.sub(r"\W+", "", title.lower())
        norm_c = re.sub(r"\W+", "", cover_text.lower())
        ratio = SequenceMatcher(None, norm_t, norm_c).ratio() if (norm_t and norm_c) else 0.0
        metrics["title_cover_similarity"] = round(ratio, 3)
        if (len(norm_c) >= 6 and norm_c in norm_t) or ratio > 0.72:
            errors.append(f"title_cover_verbatim_echo: cover echoes title (similarity={ratio:.2f}); keep complementary")

    return {"ok": len(errors) == 0, "platform": platform, "metrics": metrics, "errors": errors, "warnings": warnings}


def main() -> int:
    ap = argparse.ArgumentParser(description="Visual asset pixel QC & platform copy pre-flight.")
    ap.add_argument("--image", type=Path, help="Cover/thumbnail/card image path")
    ap.add_argument("--kind", choices=tuple(KIND_SPECS.keys()), default="bilibili-16x9", help="Visual surface kind")
    ap.add_argument("--copy", type=Path, help="Markdown/caption/packaging copy file path")
    ap.add_argument("--platform", choices=("rednote", "bilibili", "youtube"), default="rednote", help="Target copy platform")
    ap.add_argument("--cover-text", default="", help="Optional cover headline for zero-echo check")
    ap.add_argument("--numerics-golden", action="store_true", help="Enforce Bilibili numerics golden title rule")
    ap.add_argument("--strict", action="store_true", help="Exit 1 if any error is reported")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    if not args.image and not args.copy:
        ap.error("Provide --image <path> and/or --copy <path>")

    out: dict[str, Any] = {"ok": True}
    if args.image:
        img_res = audit_image(args.image, args.kind)
        out["image_qc"] = img_res
        out["ok"] = out["ok"] and img_res["ok"]
    if args.copy:
        copy_res = audit_copy(
            args.copy.read_text(encoding="utf-8"),
            args.platform,
            cover_text=args.cover_text,
            numerics_golden=args.numerics_golden,
        )
        out["copy_qc"] = copy_res
        out["ok"] = out["ok"] and copy_res["ok"]

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(f"Visual/Copy QC: {'PASS' if out['ok'] else 'FAIL'}")
        for section in ("image_qc", "copy_qc"):
            sec = out.get(section)
            if not sec:
                continue
            for e in sec["errors"]:
                print(f"  [ERROR] ({section}) {e}")
            for w in sec["warnings"]:
                print(f"  [WARN]  ({section}) {w}")

    if args.strict and not out["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
