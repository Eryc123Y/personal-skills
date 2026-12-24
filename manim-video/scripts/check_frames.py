#!/usr/bin/env python3
"""Pull review frames at segment boundaries or explicit visual timestamps, with optional post-render QC.

    check_frames.py media/videos/film/480p15/Taylor.mp4 timings/taylor.json -o check/taylor
    check_frames.py clip.mp4 timings.json -o check/ --at 12.4 30.1    # extra moments
    check_frames.py silent.mp4 -o check/silent --at 0 1.5 3          # no timing file
    check_frames.py final.mp4 -o check/final --qc --qc-strict        # automated post-render QC gate

For every segment it extracts two frames:
  <id>_in.png   0.4 s after the segment starts  (nothing that is said later may be visible)
  <id>_out.png  0.1 s before the segment ends   (everything said so far must be visible)
then tiles all frames into contact.png and compares the clip and timings durations.
With --qc, it also checks integrated loudness (LUFS), post-encode true peak (dBTP),
mid-video black gaps, first-frame non-black luma, and optional long frozen stretches.
Read the frames; a passing run of this script is not a visual review.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def ffprobe(path: Path, entries: str, stream: str | None = None) -> str:
    cmd = ["ffprobe", "-v", "error"]
    if stream:
        cmd += ["-select_streams", stream]
    cmd += ["-show_entries", entries, "-of", "csv=p=0", str(path)]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()


def grab(video: Path, t: float, out: Path, width: int) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(t, 0):.3f}", "-i", str(video),
                    "-frames:v", "1", "-vf", f"scale={width}:-2", str(out)], check=True)


def measure_loudness(video: Path) -> dict[str, float | None]:
    """Measure integrated loudness (LUFS) and true peak (dBTP) via ffmpeg loudnorm."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-vn", "-i", str(video),
            "-af", "loudnorm=I=-16:TP=-1.0:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    matches = list(re.finditer(r"\{[^{}]*\"input_i\"[^{}]*\}", proc.stderr, re.DOTALL))
    if not matches:
        return {"integrated_lufs": None, "true_peak_dbtp": None, "lra": None}
    raw = json.loads(matches[-1].group(0))

    def _flt(key: str) -> float | None:
        val = raw.get(key)
        try:
            f = float(val)
            return f if math.isfinite(f) else None
        except (TypeError, ValueError):
            return None

    return {
        "integrated_lufs": _flt("input_i"),
        "true_peak_dbtp": _flt("input_tp"),
        "lra": _flt("input_lra"),
    }


def detect_black_gaps(video: Path, min_duration: float) -> list[dict[str, float]]:
    """Detect pitch-black intervals of at least min_duration seconds (fast downscaled scan)."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-an", "-i", str(video),
            "-vf", f"fps=4,scale=160:-2,blackdetect=d={min_duration:.3f}:pix_th=0.02:pic_th=0.995",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    gaps: list[dict[str, float]] = []
    for m in re.finditer(
        r"black_start:([0-9.]+)\s+black_end:([0-9.]+)\s+black_duration:([0-9.]+)",
        proc.stderr,
    ):
        gaps.append({
            "start": float(m.group(1)),
            "end": float(m.group(2)),
            "duration": float(m.group(3)),
        })
    return gaps


def detect_freezes(video: Path, min_duration: float) -> list[dict[str, float]]:
    """Detect frozen stretches of at least min_duration seconds."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-an", "-i", str(video),
            "-vf", f"fps=4,scale=160:-2,freezedetect=n=0.003:d={min_duration:.3f}",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    freezes: list[dict[str, float]] = []
    cur_start: float | None = None
    for line in proc.stderr.splitlines():
        m_start = re.search(r"freeze_start:\s*([0-9.]+)", line)
        if m_start:
            cur_start = float(m_start.group(1))
        m_dur = re.search(r"freeze_duration:\s*([0-9.]+)", line)
        if m_dur and cur_start is not None:
            dur = float(m_dur.group(1))
            freezes.append({"start": cur_start, "end": round(cur_start + dur, 3), "duration": dur})
            cur_start = None
    return freezes


def measure_frame_stats(video: Path, t: float) -> dict[str, float] | None:
    """Return luma mean, max, and std (0..255) of a downscaled grayscale frame at timestamp t (or exact frame 0 if t <= 0)."""
    cmd = ["ffmpeg", "-v", "error"]
    if t > 0:
        cmd += ["-ss", f"{t:.3f}"]
    cmd += ["-i", str(video), "-frames:v", "1", "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    raw = subprocess.check_output(cmd)
    if not raw:
        return None
    n = len(raw)
    mean = sum(raw) / n
    var = sum((b - mean) ** 2 for b in raw) / n
    return {
        "mean": round(mean, 2),
        "max": float(max(raw)),
        "std": round(math.sqrt(var), 2),
    }


_SRT_TS_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")


def _srt_sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + int(ms) / 1000.0


def audit_srt(srt_path: Path, video: Path | None = None, duration: float | None = None, cc_safe_px: int = 160) -> dict[str, Any]:
    """Audit SRT cue monotonicity, overlaps, reading speed (CPS), em-dashes, and bottom CC safe zone."""
    raw_text = srt_path.read_text(encoding="utf-8-sig", errors="replace")
    blocks = re.split(r"\r?\n\s*\r?\n", raw_text.strip())
    errors: list[str] = []
    warnings: list[str] = []
    cues: list[dict[str, Any]] = []

    for idx, blk in enumerate(blocks, start=1):
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = 1 if (len(lines) >= 2 and _SRT_TS_RE.match(lines[1])) else (0 if _SRT_TS_RE.match(lines[0]) else -1)
        if ts_idx == -1:
            errors.append(f"srt_malformed_timestamp: block #{idx}")
            continue
        m = _SRT_TS_RE.match(lines[ts_idx])
        assert m is not None
        st = _srt_sec(m.group(1), m.group(2), m.group(3), m.group(4))
        en = _srt_sec(m.group(5), m.group(6), m.group(7), m.group(8))
        txt_lines = lines[ts_idx + 1 :]
        txt = "\n".join(txt_lines)
        if en <= st:
            errors.append(f"srt_non_positive_duration: cue #{idx} ({st:.2f}s..{en:.2f}s)")
        if cues and st < cues[-1]["end"] - 0.02:
            errors.append(f"srt_overlap: cue #{idx} starts at {st:.2f}s before prior end {cues[-1]['end']:.2f}s")
        if "\u2014" in txt:
            errors.append(f"srt_em_dash_forbidden: cue #{idx} contains U+2014")
        if len(txt_lines) > 2:
            warnings.append(f"srt_multiline_gt2: cue #{idx} has {len(txt_lines)} lines")

        dur = max(0.1, en - st)
        clean_txt = re.sub(r"<[^>]+>|\s+", "", txt)
        cjk_chars = sum(1 for ch in clean_txt if ord(ch) >= 0x2E80)
        cps = len(clean_txt) / dur
        max_cps = 13.5 if cjk_chars > len(clean_txt) / 2 else 21.0
        if len(clean_txt) >= 8 and cps > max_cps:
            warnings.append(f"srt_high_cps: cue #{idx} ({cps:.1f} chars/s > {max_cps:.1f} at {st:.2f}s)")
        if duration is not None and en > duration + 0.5:
            warnings.append(f"srt_past_video_end: cue #{idx} ends at {en:.2f}s > video {duration:.2f}s")
        cues.append({"index": idx, "start": round(st, 3), "end": round(en, 3), "cps": round(cps, 2)})

    if not cues:
        errors.append("srt_empty: no valid subtitle cues found")

    cc_clutter_hits: list[dict[str, float]] = []
    if video is not None and cues and cc_safe_px > 0:
        dims_s = ffprobe(video, "stream=width,height", "v:0")
        parts = [p for p in dims_s.replace(",", "x").splitlines()[0].split("x") if p.strip()]
        if len(parts) >= 2:
            orig_w, orig_h = int(parts[0]), int(parts[1])
            band_frac = min(0.35, max(0.08, cc_safe_px / max(1, orig_h)))
            sw, sh = 160, 90
            band_y0 = max(0, int(round(sh * (1.0 - band_frac))))
            sample_n = min(12, len(cues))
            step = max(1, len(cues) // sample_n)
            for cue in cues[::step][:sample_n]:
                mid_t = 0.5 * (cue["start"] + cue["end"])
                if duration is not None and mid_t >= duration:
                    continue
                buf = subprocess.check_output(
                    [
                        "ffmpeg", "-v", "error", "-ss", f"{max(0.0, mid_t):.3f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"scale={sw}:{sh}", "-f", "rawvideo", "-pix_fmt", "gray", "-",
                    ]
                )
                if len(buf) == sw * sh:
                    grad_sum, cnt = 0.0, 0
                    for y in range(band_y0, sh - 1):
                        r0, r1 = y * sw, (y + 1) * sw
                        for x in range(0, sw - 1):
                            grad_sum += abs(buf[r0 + x + 1] - buf[r0 + x]) + abs(buf[r1 + x] - buf[r0 + x])
                            cnt += 1
                    grad_avg = grad_sum / max(1, cnt)
                    if grad_avg > 34.0:
                        cc_clutter_hits.append({"t": round(mid_t, 2), "bottom_band_grad": round(grad_avg, 2)})
            if cc_clutter_hits:
                warnings.append(
                    f"srt_cc_safe_zone_clutter: high visual detail in bottom {cc_safe_px}px band at {[h['t'] for h in cc_clutter_hits]}"
                )

    return {
        "srt": str(srt_path),
        "cue_count": len(cues),
        "cc_safe_zone_clutter": cc_clutter_hits,
        "errors": errors,
        "warnings": warnings,
        "ok": not errors,
    }


def run_qc(
    video: Path,
    duration: float,
    has_audio: bool,
    args: argparse.Namespace,
    expected_duration: float | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    report: dict[str, Any] = {
        "video": str(video),
        "duration_s": round(duration, 3),
        "has_audio": has_audio,
    }

    if expected_duration is not None and expected_duration > 0:
        report["expected_duration_s"] = round(expected_duration, 3)
        dur_tol = float(getattr(args, "duration_tol", 2.0))
        if abs(duration - expected_duration) > dur_tol:
            errors.append(
                f"duration_mismatch: video {duration:.2f}s vs expected {expected_duration:.2f}s (tol +/-{dur_tol:.2f}s)"
            )

    # Decode true opening Frame 0 (t=0.0, no seek offset) so 1-frame black openings never slip past
    sample_t = 0.0
    first_stats = measure_frame_stats(video, sample_t)
    report["first_frame"] = first_stats
    report["first_frame_luma"] = first_stats["mean"] if first_stats is not None else None
    if first_stats is None:
        errors.append("first_frame_unreadable: could not decode opening frame")
    elif first_stats["max"] < args.first_frame_min_luma:
        errors.append(
            f"black_first_frame: opening frame max luma {first_stats['max']:.1f} < {args.first_frame_min_luma:.1f}"
        )
    elif args.first_frame_min_std > 0 and first_stats["std"] < args.first_frame_min_std:
        if args.strict_opening:
            errors.append(
                f"blank_first_frame: opening frame luma std {first_stats['std']:.2f} < {args.first_frame_min_std:.2f} (uniform empty frame)"
            )
        elif duration >= 2.0:
            follow_t = min(2.0, max(0.0, duration - 0.1))
            follow_stats = measure_frame_stats(video, follow_t)
            report["opening_followup_frame"] = {"t": round(follow_t, 2), "stats": follow_stats}
            if follow_stats is None or follow_stats["std"] < args.first_frame_min_std:
                follow_std = follow_stats["std"] if follow_stats is not None else 0.0
                errors.append(
                    f"blank_opening: uniform frame from {sample_t:.2f}s through {follow_t:.2f}s "
                    f"(std {first_stats['std']:.2f} -> {follow_std:.2f} < {args.first_frame_min_std:.2f})"
                )
            else:
                warnings.append(
                    f"blank_first_frame: uniform background at {sample_t:.2f}s "
                    f"(std {first_stats['std']:.2f} < {args.first_frame_min_std:.2f}); "
                    f"content visible by {follow_t:.2f}s (std {follow_stats['std']:.2f})"
                )
        else:
            warnings.append(
                f"blank_first_frame: opening frame luma std {first_stats['std']:.2f} < {args.first_frame_min_std:.2f} (uniform empty frame)"
            )

    black_gaps = detect_black_gaps(video, args.max_black_gap)
    report["black_gaps"] = black_gaps
    for gap in black_gaps:
        errors.append(
            f"black_gap: {gap['start']:.2f}s..{gap['end']:.2f}s ({gap['duration']:.2f}s)"
        )

    if args.max_freeze > 0:
        freezes = detect_freezes(video, args.max_freeze)
        report["freezes"] = freezes
        for fr in freezes:
            if fr["end"] < max(0.0, duration - 3.0):
                warnings.append(
                    f"frozen_stretch: {fr['start']:.2f}s..{fr['end']:.2f}s ({fr['duration']:.2f}s)"
                )

    if not has_audio:
        if args.allow_silent:
            report["loudness"] = None
        else:
            errors.append("missing_audio_stream: no audio track found (pass --allow-silent for silent clips)")
            report["loudness"] = None
    else:
        loud = measure_loudness(video)
        report["loudness"] = loud
        lufs = loud["integrated_lufs"]
        tp = loud["true_peak_dbtp"]
        if lufs is None:
            errors.append("silent_audio_track: integrated loudness could not be measured (track may be silent)")
        elif abs(lufs - args.target_lufs) > args.lufs_tol:
            warnings.append(
                f"loudness_out_of_band: {lufs:.2f} LUFS (target {args.target_lufs:.1f} +/- {args.lufs_tol:.1f} LUFS)"
            )
        if tp is not None and tp > args.max_true_peak:
            errors.append(
                f"true_peak_over_ceiling: {tp:.2f} dBTP > {args.max_true_peak:.2f} dBTP"
            )

    if args.srt is not None:
        srt_res = audit_srt(args.srt, video=video, duration=duration, cc_safe_px=args.cc_safe_px)
        report["srt_qc"] = srt_res
        errors.extend(srt_res["errors"])
        warnings.extend(srt_res["warnings"])

    report["errors"] = errors
    report["warnings"] = warnings
    fail_on_warn = bool(getattr(args, "fail_on_warnings", False))
    report["ok"] = (not errors) and (not fail_on_warn or not warnings)
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("timings", type=Path, nargs="?", help="optional segment timeline JSON")
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--at", type=float, nargs="+", default=[], help="timestamps in seconds relative to the clip (plus --offset)")
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--offset", type=float, default=0.0, help="clip start inside the video")
    ap.add_argument("--qc", action="store_true", help="run post-render QC (loudness, true peak, black gaps, opening frame)")
    ap.add_argument("--qc-strict", action="store_true", help="exit 1 when --qc reports any errors")
    ap.add_argument("--fail-on-warnings", action="store_true", help="delivery zero-warning mode: treat warnings (CPS, loudness drift, freezes) as fatal in --qc")
    ap.add_argument("--expected-duration", type=float, default=None, help="expected final duration in seconds (verified within --duration-tol)")
    ap.add_argument("--duration-tol", type=float, default=2.0, help="allowed duration drift in seconds when expected duration is known (default 2.0)")
    ap.add_argument("--allow-silent", action="store_true", help="treat missing audio track as allowed during --qc")
    ap.add_argument("--target-lufs", type=float, default=-16.0, help="target integrated loudness in LUFS (default -16.0)")
    ap.add_argument("--lufs-tol", type=float, default=2.5, help="allowed LUFS deviation before warning (default 2.5)")
    ap.add_argument("--max-true-peak", type=float, default=-1.0, help="max allowed true peak in dBTP (default -1.0)")
    ap.add_argument("--max-black-gap", type=float, default=0.5, help="flag black gaps of at least N seconds (default 0.5)")
    ap.add_argument("--first-frame-min-luma", type=float, default=15.0, help="min max-pixel luma (0..255) for opening frame (default 15.0)")
    ap.add_argument("--first-frame-min-std", type=float, default=1.5, help="min luma std for opening frame to catch blank solid frames (default 1.5; 0 disables)")
    ap.add_argument("--strict-opening", action="store_true", help="treat a uniform non-black opening frame at t=0.05s as an error instead of checking t=2.0s")
    ap.add_argument("--max-freeze", type=float, default=0.0, help="if >0, warn on frozen mid-video stretches of at least N seconds")
    ap.add_argument("--srt", type=Path, default=None, help="optional SRT subtitle file to audit overlaps, CPS, em-dashes, and CC safe zone")
    ap.add_argument("--cc-safe-px", type=int, default=160, help="bottom CC safe-zone height in 1080p pixels when --srt is passed (default 160)")
    ap.add_argument("--json-report", type=Path, default=None, help="write --qc JSON report to this path (default <out>/qc.json)")
    args = ap.parse_args()

    if args.srt is not None and not args.qc:
        args.qc = True

    if args.timings is None and not args.at and not args.qc:
        ap.error("provide a timing file, at least one --at timestamp, or --qc")
    if any(not math.isfinite(t) or t < 0 for t in [args.offset, *args.at]):
        ap.error("timestamps and offset must be finite and non-negative")
    if args.width < 2:
        ap.error("width must be at least 2 pixels")
    if args.max_black_gap <= 0 or args.max_freeze < 0:
        ap.error("--max-black-gap must be > 0 and --max-freeze must be >= 0")

    timings = json.loads(args.timings.read_text(encoding="utf-8")) if args.timings else None
    duration = float(ffprobe(args.video, "format=duration"))
    args.out.mkdir(parents=True, exist_ok=True)

    shots: list[tuple[str, float]] = []
    segments = timings["segments"] if timings is not None else []
    for seg in segments:
        start, end = float(seg["start"]), float(seg["end"])
        if not all(math.isfinite(t) for t in [start, end]) or start < 0 or end <= start:
            ap.error(f"invalid segment interval: {seg['id']}")
        shots.append((f"{seg['id']}_in", start + min(0.4, (end - start) / 2)))
        shots.append((f"{seg['id']}_out", max(start, end - 0.1)))
    shots += [(f"at_{t:07.2f}", t) for t in args.at]

    contact = args.out / "contact.png"
    frames, cols = [], 4
    if shots:
        contact.unlink(missing_ok=True)
        for name, t in shots:
            t += args.offset
            if t >= duration:
                print(f"skip {name}: {t:.2f}s is past the video end ({duration:.2f}s)")
                continue
            frame = args.out / f"{name}.png"
            frame.unlink(missing_ok=True)
            grab(args.video, t, frame, args.width)
            if not frame.is_file() or not frame.stat().st_size:
                print(f"skip {name}: no frame decoded at {t:.2f}s")
                continue
            frames.append(frame)

        if not frames:
            ap.error("no review frames were extracted; choose timestamps inside the clip")
        if len(frames) == 1:
            shutil.copyfile(frames[0], contact)
        else:
            inputs = sum((["-i", str(f)] for f in frames), [])
            pads = "".join(f"[{i}:v]" for i in range(len(frames)))
            layout = "|".join(f"{'+'.join(['w0'] * (i % cols)) or '0'}_{'+'.join(['h0'] * (i // cols)) or '0'}"
                              for i in range(len(frames)))
            subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex",
                            f"{pads}xstack=inputs={len(frames)}:layout={layout}:fill=black",
                            "-frames:v", "1", str(contact)], check=True)

    expected = None
    if timings is not None:
        if "duration" in timings:
            expected = float(timings["duration"])
        elif segments:
            expected = float(segments[-1]["end"])
    has_audio = bool(ffprobe(args.video, "stream=codec_type", "a"))
    if frames:
        print(f"frames: {len(frames)} in {args.out} (contact.png, {cols} columns)")
    if args.offset:   # a chapter inside a longer film: the totals are not comparable
        print(f"clip at {args.offset:.2f}s inside a {duration:.2f}s video; audio stream: {'yes' if has_audio else 'no'}")
    elif expected is not None:
        print(f"video {duration:.2f}s vs timings {expected:.2f}s (diff {duration - expected:+.2f}s); "
              f"audio stream: {'yes' if has_audio else 'no'}")
    else:
        print(f"video {duration:.2f}s; no expected timing duration supplied; "
              f"audio stream: {'yes' if has_audio else 'no'}")

    if args.qc:
        exp_dur = args.expected_duration if args.expected_duration is not None else (expected if not args.offset else None)
        qc_report = run_qc(args.video, duration, has_audio, args, expected_duration=exp_dur)
        report_path = args.json_report or (args.out / "qc.json")
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(qc_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        loud = qc_report.get("loudness") or {}
        lufs_str = f"{loud['integrated_lufs']:.2f} LUFS" if loud.get("integrated_lufs") is not None else "n/a"
        tp_str = f"{loud['true_peak_dbtp']:.2f} dBTP" if loud.get("true_peak_dbtp") is not None else "n/a"
        print(
            f"qc: {'PASS' if qc_report['ok'] else 'FAIL'} | "
            f"first_luma={qc_report['first_frame_luma']} | "
            f"black_gaps={len(qc_report['black_gaps'])} | "
            f"loudness={lufs_str} | true_peak={tp_str} | "
            f"errors={len(qc_report['errors'])} warnings={len(qc_report['warnings'])} "
            f"({report_path})"
        )
        for err in qc_report["errors"]:
            print(f"  [ERROR] {err}")
        for warn in qc_report["warnings"]:
            print(f"  [WARN]  {warn}")
        if args.qc_strict and not qc_report["ok"]:
            sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"ffmpeg/ffprobe failed: {exc}")
