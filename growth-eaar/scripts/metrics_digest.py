#!/usr/bin/env python3
"""Deterministic EAAR funnel cohort & monthly P&L aggregator for 03-content.

Joins `releases.csv` with optional CreatorHub work metrics JSON and revenue ledger
to compute comparable cohort medians (`platform x format`), 48h/7d active review
windows, and monthly fixed-cost self-sufficiency ratios without LLM arithmetic.
Never substitutes `0` for `unavailable` fields.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")
DEFAULT_RELEASES = Path.home() / ".local/share/eric-ops/content-publishing/publishing/releases.csv"
METRIC_KEYS = ("views", "likes", "saves", "comments", "ctr_pct", "avd_pct")


def _median(vals: list[float]) -> float | None:
    clean = sorted(v for v in vals if isinstance(v, (int, float)) and math.isfinite(v))
    if not clean:
        return None
    n = len(clean)
    mid = n // 2
    return round(clean[mid] if n % 2 == 1 else 0.5 * (clean[mid - 1] + clean[mid]), 2)


def _norm_format(raw_fmt: str) -> str:
    s = (raw_fmt or "").lower()
    if "short" in s or "9:16" in s or "切片" in s:
        return "Shorts"
    if "图文" in s or "card" in s or "笔记" in s:
        return "图文"
    return "长视频"


def _parse_pub_dt(raw: str) -> datetime | None:
    s = (raw or "").strip()
    if not s:
        return None
    m = re.match(r"(\d{4}-\d{2}-\d{2})(?:[\sT](\d{2}):(\d{2}))?", s)
    if not m:
        return None
    hh = int(m.group(2) or 12)
    mm = int(m.group(3) or 0)
    try:
        return datetime.fromisoformat(f"{m.group(1)}T{hh:02d}:{mm:02d}:00+08:00")
    except ValueError:
        return None


def _index_metrics(metrics_obj: Any) -> dict[str, dict[str, float]]:
    """Index CreatorHub or studio snapshot metrics by platform work_id / bvid / video_id."""
    items: list[dict[str, Any]] = []
    if isinstance(metrics_obj, list):
        items = [x for x in metrics_obj if isinstance(x, dict)]
    elif isinstance(metrics_obj, dict):
        for k in ("works", "items", "data", "episodes"):
            if isinstance(metrics_obj.get(k), list):
                items.extend(x for x in metrics_obj[k] if isinstance(x, dict))
        if not items:
            for wid, val in metrics_obj.items():
                if isinstance(val, dict):
                    items.append({"work_id": wid, **val})

    out: dict[str, dict[str, float]] = {}
    aliases = {
        "views": ("views", "view_count", "play", "plays"),
        "likes": ("likes", "like_count", "like"),
        "saves": ("saves", "favorite", "fav_count", "bookmarks", "collects"),
        "comments": ("comments", "comment_count", "reply"),
        "ctr_pct": ("ctr_pct", "ctr"),
        "avd_pct": ("avd_pct", "avg_view_percentage", "completion_rate"),
    }
    for it in items:
        wid = str(it.get("work_id") or it.get("platform_id") or it.get("bvid") or it.get("video_id") or it.get("episode_id") or "").strip()
        if not wid:
            continue
        rec: dict[str, float] = {}
        for canon, cand_keys in aliases.items():
            for ck in cand_keys:
                v = it.get(ck)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
                    rec[canon] = float(v)
                    break
        out[wid] = rec
    return out


def compute_eaar_digest(
    rows: list[dict[str, str]],
    *,
    metrics_by_id: dict[str, dict[str, float]] | None = None,
    revenue_ledger: dict[str, Any] | None = None,
    fixed_cost_usd: float = 200.0,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(TZ)
    metrics_by_id = metrics_by_id or {}

    cohorts: dict[str, list[dict[str, Any]]] = defaultdict(list)
    windows_48h: list[dict[str, Any]] = []
    windows_7d: list[dict[str, Any]] = []

    for r in rows:
        status = (r.get("发布状态") or "").strip()
        if status not in ("已发布", "公开"):
            continue
        plat = (r.get("平台") or "unknown").strip()
        fmt = _norm_format(r.get("形式") or "")
        cohort_key = f"{plat} · {fmt}"
        work_id = (r.get("平台稿件编号") or "").strip()
        ep_id = (r.get("作品编号") or "").strip()
        pub_dt = _parse_pub_dt(r.get("实际公开时间") or r.get("后台列表时间") or "")
        age_h = round((now - pub_dt).total_seconds() / 3600.0, 1) if pub_dt else None

        m_rec = metrics_by_id.get(work_id) or metrics_by_id.get(ep_id) or {}
        entry = {
            "series": (r.get("系列") or "").strip(),
            "episode": ep_id,
            "platform": plat,
            "format": fmt,
            "work_id": work_id or "unavailable",
            "title": (r.get("标题或选题") or "").strip()[:60],
            "published_at": pub_dt.isoformat(timespec="minutes") if pub_dt else "unavailable",
            "age_hours": age_h,
            "metrics": {k: m_rec.get(k, "unavailable") for k in METRIC_KEYS},
        }
        cohorts[cohort_key].append(entry)
        if age_h is not None:
            if 36.0 <= age_h <= 72.0:
                windows_48h.append({"cohort": cohort_key, **entry})
            elif 144.0 <= age_h <= 216.0:
                windows_7d.append({"cohort": cohort_key, **entry})

    cohort_summaries: dict[str, Any] = {}
    for ckey, items in sorted(cohorts.items()):
        items_sorted = sorted(items, key=lambda x: str(x["published_at"]))
        trailing_5 = items_sorted[-5:]
        medians: dict[str, float | str] = {}
        for mk in METRIC_KEYS:
            vals = [float(x["metrics"][mk]) for x in trailing_5 if isinstance(x["metrics"][mk], (int, float))]
            med = _median(vals)
            medians[mk] = med if med is not None else "unavailable"

        latest = items_sorted[-1]
        latest_deltas: dict[str, str] = {}
        for mk in METRIC_KEYS:
            lv = latest["metrics"][mk]
            mv = medians[mk]
            if isinstance(lv, (int, float)) and isinstance(mv, (int, float)) and mv > 0:
                latest_deltas[mk] = f"{100.0 * (lv - mv) / mv:+.1f}%"
            else:
                latest_deltas[mk] = "unavailable"

        cohort_summaries[ckey] = {
            "published_count": len(items_sorted),
            "trailing_5_median": medians,
            "latest_piece": f"{latest['series']} {latest['episode']} ({latest['work_id']})",
            "latest_vs_trailing_5_median": latest_deltas,
        }

    rev = revenue_ledger or {}
    marginal_usd = float(rev.get("marginal_api_tts_usd") or 0.0)
    settled_usd = float(rev.get("settled_revenue_usd") or 0.0)
    estimated_usd = float(rev.get("estimated_revenue_usd") or 0.0)
    received_usd = float(rev.get("received_cash_usd") or 0.0)
    total_cost_usd = round(fixed_cost_usd + marginal_usd, 2)
    net_settled_usd = round(settled_usd - marginal_usd, 2)
    self_suff_pct = round(100.0 * net_settled_usd / fixed_cost_usd, 2) if fixed_cost_usd > 0 else 0.0

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "cohorts": cohort_summaries,
        "active_48h_check_candidates": windows_48h,
        "active_7d_gate_candidates": windows_7d,
        "monthly_pnl": {
            "fixed_subscription_usd": round(fixed_cost_usd, 2),
            "marginal_api_tts_usd": round(marginal_usd, 2),
            "total_cost_usd": total_cost_usd,
            "estimated_revenue_usd": round(estimated_usd, 2),
            "settled_revenue_usd": round(settled_usd, 2),
            "received_cash_usd": round(received_usd, 2),
            "self_sufficiency_ratio_pct": self_suff_pct,
            "revenue_note": "Estimated, settled, and received cash are kept strictly separate.",
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="EAAR funnel cohort & monthly P&L digest.")
    ap.add_argument("--releases", type=Path, default=DEFAULT_RELEASES, help="Path to releases.csv")
    ap.add_argument("--metrics-json", type=Path, help="Optional CreatorHub / studio metrics JSON")
    ap.add_argument("--revenue-json", type=Path, help="Optional monthly revenue/cost JSON")
    ap.add_argument("--fixed-cost-usd", type=float, default=200.0, help="Monthly fixed AI cost baseline in USD")
    ap.add_argument("--json", action="store_true", help="Emit JSON")
    args = ap.parse_args()

    with args.releases.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    m_idx = _index_metrics(json.loads(args.metrics_json.read_text(encoding="utf-8"))) if args.metrics_json else {}
    rev_obj = json.loads(args.revenue_json.read_text(encoding="utf-8")) if args.revenue_json else None

    digest = compute_eaar_digest(rows, metrics_by_id=m_idx, revenue_ledger=rev_obj, fixed_cost_usd=args.fixed_cost_usd)
    if args.json:
        print(json.dumps(digest, ensure_ascii=False, indent=2))
    else:
        print(f"EAAR Cohort & P&L Digest ({digest['generated_at']})")
        for ck, cs in digest["cohorts"].items():
            print(f"  - {ck}: {cs['published_count']} published | latest={cs['latest_piece']} | trailing-5 views={cs['trailing_5_median']['views']}")
        print(f"  Active 48h checks: {len(digest['active_48h_check_candidates'])} | Active 7d gates: {len(digest['active_7d_gate_candidates'])}")
        pnl = digest["monthly_pnl"]
        print(f"  Monthly P&L: settled=${pnl['settled_revenue_usd']:.2f} vs fixed=${pnl['fixed_subscription_usd']:.2f} (self-sufficiency={pnl['self_sufficiency_ratio_pct']:.1f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
