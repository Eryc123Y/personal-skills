#!/usr/bin/env python3
"""Live official CFP / Author Guide requirement fetcher with structured search fallback.

Zero external dependencies (stdlib Python 3.10+). Avoids stale hardcoded yearly
venue tables by fetching the current official CFP / Author Guidelines page live,
extracting evidence-backed submission constraints (main-body page limit,
double-blind anonymity, required statements/sections), and emitting CLI flags
for `check_manuscript.py` and `latex_pdf_preflight.py`.

Exit codes:
  0: ok                Live fetch succeeded with high-confidence page limit and anonymity evidence.
  2: partial           Live fetch succeeded, but one or more key fields were missing or ambiguous;
                       agent MUST run the listed fallback search queries to confirm missing items.
  3: fallback_required Live fetch failed (403/404/timeout/JS-only shell/unknown venue);
                       agent MUST search live (`search_web` / `jina read_url` / browser) itself.

Examples:
    python3 -B fetch_venue_rules.py --venue icml --year 2027 --json
    python3 -B fetch_venue_rules.py --venue cvpr --year 2027 --out cfp_rules.json
    python3 -B fetch_venue_rules.py --url https://icml.cc/Conferences/2027/CallForPapers --json
"""

from __future__ import annotations

import argparse
import html as html_lib
import json
import pathlib
import re
import shlex
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Official URL pattern templates only (NO hardcoded yearly page limits or rules).
VENUE_URL_TEMPLATES: dict[str, list[str]] = {
    "icml": [
        "https://icml.cc/Conferences/{year}/CallForPapers",
        "https://icml.cc/Conferences/{year}/AuthorInstructions",
    ],
    "neurips": [
        "https://neurips.cc/Conferences/{year}/CallForPapers",
        "https://neurips.cc/Conferences/{year}/MainTrackHandbook",
        "https://neurips.cc/Conferences/{year}/PaperInformation/StyleFiles",
    ],
    "iclr": [
        "https://iclr.cc/Conferences/{year}/AuthorGuide",
        "https://iclr.cc/Conferences/{year}/CallForPapers",
    ],
    "cvpr": [
        "https://cvpr.thecvf.com/Conferences/{year}/AuthorGuidelines",
        "https://cvpr.thecvf.com/Conferences/{year}/CallForPapers",
    ],
    "iccv": [
        "https://iccv.thecvf.com/Conferences/{year}/AuthorGuidelines",
        "https://iccv.thecvf.com/Conferences/{year}/CallForPapers",
    ],
    "eccv": [
        "https://eccv.ecva.net/Conferences/{year}/SubmissionPolicies",
        "https://eccv.ecva.net/Conferences/{year}/CallForPapers",
    ],
    "aaai": [
        "https://aaai.org/conference/aaai/aaai-{yy}/submission-instructions/",
        "https://aaai.org/conference/aaai/aaai-{yy}/aaai-{yy}-call/",
    ],
    "acl": [
        "https://aclrollingreview.org/cfp",
    ],
}

WORD_TO_INT: dict[str, int] = {
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
}

NUM_TOKEN = r"(?P<num>\d{1,2}|four|five|six|seven|eight|nine|ten|eleven|twelve|fourteen|fifteen|sixteen)"

# High-precision patterns targeting main-body submission page limits.
PAGE_LIMIT_PATTERNS: list[tuple[int, re.Pattern[str]]] = [
    (
        10,
        re.compile(
            rf"(?:main\s+(?:paper|text|body|submission)|submissions?|papers?)"
            rf"[^.;\n]{{0,70}}?"
            rf"(?:limited\s+to|up\s+to|at\s+most|no\s+more\s+than|should\s+be|must\s+be|maximum\s+of|not\s+exceed)\s+"
            rf"{NUM_TOKEN}\s*(?:\(\d+\)\s*)?(?:content\s+)?pages?",
            re.I,
        ),
    ),
    (
        9,
        re.compile(
            rf"{NUM_TOKEN}\s*(?:\(\d+\)\s*)?(?:content\s+)?pages?\s+"
            rf"(?:for\s+the\s+main\s+(?:paper|text|body)|or\s+fewer|limit\s+for\s+the\s+main)",
            re.I,
        ),
    ),
    (
        8,
        re.compile(
            rf"(?:page\s+limit|length\s+limit)\s*(?:is|of|:)\s*{NUM_TOKEN}\s*(?:\(\d+\)\s*)?(?:content\s+)?pages?",
            re.I,
        ),
    ),
    (
        7,
        re.compile(
            rf"(?:more\s+than|exceed(?:ing)?)\s+{NUM_TOKEN}\s*(?:\(\d+\)\s*)?(?:content\s+)?pages?\s*"
            rf"(?:\([^)]*references[^)]*\)|excluding\s+references)",
            re.I,
        ),
    ),
]

# Sentences matching these describe camera-ready extensions, dual-submission definitions,
# or short/workshop tracks rather than main-paper initial submission limits.
PAGE_LIMIT_NEGATIVE_RE = re.compile(
    r"\b(?:camera[- ]ready|rebuttal|discussion\s+phase|dual\s+submission|"
    r"for\s+the\s+purposes\s+of\s+this\s+policy|extended\s+abstract|"
    r"short\s+papers?|demo\s+papers?|workshop|poster|previously\s+published|"
    r"written\s+work\s+longer\s+than)\b",
    re.I,
)

DOUBLE_BLIND_POS_RE = re.compile(
    r"\b(?:double[- ]blind|must\s+be\s+anonymized|submissions?\s+(?:must|should)\s+be\s+anonymous|"
    r"not\s+properly\s+anonymized|violating\s+(?:the\s+)?double[- ]blind|reviewing\s+is\s+double[- ]blind)\b",
    re.I,
)
SINGLE_BLIND_RE = re.compile(
    r"\b(?:single[- ]blind|non[- ]anonymous\s+review|not\s+double[- ]blind)\b",
    re.I,
)

# Required section / statement detectors: match only explicit requirement statements.
REQUIRED_SECTION_SPECS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "Impact Statement",
        r"Impact Statement|Broader Impact",
        re.compile(
            r"(?:required\s+to\s+include|must\s+include|mandatory|include\s+a\s+statement\s+of)"
            r"[^.\n]{0,120}\b(?:impact\s+statement|broader\s+impact)\b|"
            r"\bimpact\s+statement\b[^.\n]{0,100}\b(?:required|mandatory|must\s+be\s+included|separate\s+section)\b",
            re.I,
        ),
    ),
    (
        "LLM Usage Statement",
        r"LLM Usage|Use of Large Language Models|Large Language Models",
        re.compile(
            r"(?:excluding\s+references\s+and\s+the\s+llm\s+usage\s+statement|"
            r"(?:required|must|mandatory)[^.\n]{0,100}\b(?:llm\s+usage|use\s+of\s+llms?|large\s+language\s+models?)\s+(?:statement|disclosure|section)\b|"
            r"\bllm\s+usage\s+(?:statement|disclosure)\b[^.\n]{0,100}\b(?:required|mandatory|must)\b)",
            re.I,
        ),
    ),
    (
        "Paper Checklist",
        r"Checklist|Paper Checklist",
        re.compile(
            r"\b(?:paper\s+checklist|submission\s+checklist)\b[^.\n]{0,100}\b(?:required|mandatory|must|part\s+of\s+the\s+paper\s+submission)\b|"
            r"\b(?:must|required\s+to)\s+(?:complete|include|submit)[^.\n]{0,80}\bchecklist\b",
            re.I,
        ),
    ),
    (
        "Ethics Statement",
        r"Ethics Statement|Ethical Considerations",
        re.compile(
            r"(?:required\s+to\s+include|must\s+include|mandatory)[^.\n]{0,100}\bethics\s+statement\b",
            re.I,
        ),
    ),
    (
        "Reproducibility Statement",
        r"Reproducibility Statement",
        re.compile(
            r"(?:required\s+to\s+include|must\s+include|mandatory)[^.\n]{0,100}\breproducibility\s+statement\b",
            re.I,
        ),
    ),
]

JS_SHELL_RE = re.compile(
    r"(?:enable\s+javascript|javascript\s+is\s+required|just\s+a\s+moment\.\.\.|"
    r"checking\s+your\s+browser|cf-browser-verification|verify\s+you\s+are\s+human)",
    re.I,
)

SAME_HOST_GUIDE_LINK_RE = re.compile(
    r'href=["\']([^"\']+(?:AuthorGuide|AuthorGuidelines|AuthorInstructions|'
    r'MainTrackHandbook|StyleFiles|SubmissionPolicies|CallForPapers)[^"\']*)["\']',
    re.I,
)


def html_to_clean_text(raw_html: str) -> tuple[str, str]:
    """Return (page_title, clean_plain_text) stripped of scripts, styles, and tags."""
    title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.S | re.I)
    title = re.sub(r"\s+", " ", html_lib.unescape(title_m.group(1))).strip() if title_m else ""
    body = re.sub(r"<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    body = re.sub(r"<(?:br|p|div|li|tr|h[1-6]|section|article)[^>]*>", "\n", body, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", body)
    text = html_lib.unescape(text)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    clean = "\n".join(ln for ln in lines if ln)
    return title, clean


def _parse_num_token(tok: str) -> int | None:
    low = tok.strip().lower()
    if low.isdigit():
        val = int(low)
        return val if 2 <= val <= 30 else None
    return WORD_TO_INT.get(low)


def _split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for line in text.splitlines():
        for sent in re.split(r"(?<=[.!?])\s+", line):
            s = sent.strip()
            if len(s) >= 12:
                out.append(s)
    return out


def extract_requirements_from_text(text: str) -> dict[str, Any]:
    """Extract evidence-backed submission constraints from cleaned CFP text."""
    sentences = _split_sentences(text)

    # 1. Main-body page limit
    page_candidates: list[tuple[int, int, str]] = []
    for sent in sentences:
        if PAGE_LIMIT_NEGATIVE_RE.search(sent):
            continue
        for prio, pat in PAGE_LIMIT_PATTERNS:
            m = pat.search(sent)
            if m:
                n = _parse_num_token(m.group("num"))
                if n is not None:
                    page_candidates.append((prio, n, sent[:260]))
                    break

    page_candidates.sort(key=lambda item: item[0], reverse=True)
    main_page_limit: int | None = None
    page_evidence: str | None = None
    if page_candidates:
        _, main_page_limit, page_evidence = page_candidates[0]

    # 2. Double-blind anonymity
    double_blind: bool | None = None
    anonymity_evidence: str | None = None
    for sent in sentences:
        if DOUBLE_BLIND_POS_RE.search(sent):
            double_blind = True
            anonymity_evidence = sent[:260]
            break
    if double_blind is None:
        for sent in sentences:
            if SINGLE_BLIND_RE.search(sent):
                double_blind = False
                anonymity_evidence = sent[:260]
                break

    # 3. Explicitly required sections / statements
    required_sections: list[dict[str, str]] = []
    seen_labels: set[str] = set()
    for label, pattern, regex in REQUIRED_SECTION_SPECS:
        for sent in sentences:
            if regex.search(sent):
                if label not in seen_labels:
                    seen_labels.add(label)
                    required_sections.append(
                        {
                            "label": label,
                            "pattern": pattern,
                            "evidence": sent[:260],
                        }
                    )
                break

    return {
        "main_page_limit": main_page_limit,
        "page_limit_evidence": page_evidence,
        "double_blind": double_blind,
        "anonymity_evidence": anonymity_evidence,
        "required_sections": required_sections,
    }


def _default_fetcher(url: str, timeout: float) -> tuple[int, str, str]:
    """Fetch URL via stdlib urllib and return (status_code, final_url, html_text)."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(512_000).decode("utf-8", errors="replace")
        return int(getattr(resp, "status", 200)), resp.geturl(), raw


def build_candidate_urls(venue: str | None, year: int | None, url: str | None) -> list[str]:
    urls: list[str] = []
    if url:
        urls.append(url.strip())
    if venue:
        key = venue.strip().lower()
        templates = VENUE_URL_TEMPLATES.get(key, [])
        if templates and year is not None:
            yy = f"{year % 100:02d}"
            for tmpl in templates:
                rendered = tmpl.format(year=year, yy=yy)
                if rendered not in urls:
                    urls.append(rendered)
        elif templates and "{year}" not in templates[0]:
            for tmpl in templates:
                if tmpl not in urls:
                    urls.append(tmpl)
    return urls


def build_search_queries(venue: str | None, year: int | None, url: str | None) -> list[str]:
    label = " ".join(
        part for part in ((venue or "").upper(), str(year) if year else "") if part
    ).strip()
    if label:
        return [
            f"{label} call for papers author guidelines page limit double-blind",
            f"{label} official submission instructions required impact ethics LLM statement",
        ]
    if url:
        host = urllib.parse.urlparse(url).netloc
        return [f"site:{host} call for papers author guidelines page limit"]
    return ["official conference call for papers author guidelines page limit anonymity"]


def build_cli_flags(extracted: dict[str, Any]) -> dict[str, list[str]]:
    manuscript_flags: list[str] = []
    pdf_flags: list[str] = []
    if extracted.get("double_blind") is True:
        manuscript_flags.append("--anonymous")
        pdf_flags.append("--anonymous")
    if extracted.get("main_page_limit") is not None:
        pdf_flags.extend(["--page-limit", str(extracted["main_page_limit"])])
    for sec in extracted.get("required_sections", []):
        manuscript_flags.extend(["--require-section", sec["pattern"]])
    return {
        "check_manuscript": manuscript_flags,
        "latex_pdf_preflight": pdf_flags,
    }


def fetch_venue_requirements(
    *,
    venue: str | None = None,
    year: int | None = None,
    url: str | None = None,
    timeout: float = 10.0,
    max_pages: int = 3,
    fetcher: Callable[[str, float], tuple[int, str, str]] | None = None,
    offline_html: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Fetch and parse live venue CFP requirements, returning a structured fallback plan on gaps."""
    fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    search_queries = build_search_queries(venue, year, url)
    attempts: list[dict[str, Any]] = []
    fetched_sources: list[dict[str, Any]] = []
    combined_texts: list[str] = []

    if offline_html is not None:
        raw_html = offline_html.read_text(encoding="utf-8", errors="replace")
        title, clean = html_to_clean_text(raw_html)
        if len(clean) < 200 or JS_SHELL_RE.search(clean[:1500]):
            attempts.append({"url": str(offline_html), "ok": False, "error": "js_or_empty_shell"})
        else:
            fetched_sources.append({"url": str(offline_html), "title": title, "chars": len(clean)})
            combined_texts.append(clean)
            attempts.append({"url": str(offline_html), "ok": True, "status": 200})
    else:
        do_fetch = fetcher or _default_fetcher
        queue = build_candidate_urls(venue, year, url)
        visited: set[str] = set()
        while queue and len(fetched_sources) < max_pages:
            target = queue.pop(0)
            if target in visited:
                continue
            visited.add(target)
            try:
                status_code, final_url, raw_html = do_fetch(target, timeout)
            except urllib.error.HTTPError as exc:
                err_str = f"HTTP {exc.code}: {exc.reason}"
                exc.close()
                attempts.append({"url": target, "ok": False, "error": err_str})
                continue
            except Exception as exc:  # noqa: BLE001
                attempts.append({"url": target, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
                continue

            title, clean = html_to_clean_text(raw_html)
            if status_code >= 400:
                attempts.append({"url": target, "ok": False, "error": f"HTTP {status_code}"})
                continue

            # Discover same-host Author Guide / Handbook links before deciding if a short landing page is empty.
            base_host = urllib.parse.urlparse(final_url).netloc
            discovered_guides: list[str] = []
            for href in SAME_HOST_GUIDE_LINK_RE.findall(raw_html):
                resolved = urllib.parse.urljoin(final_url, href)
                if urllib.parse.urlparse(resolved).netloc == base_host and resolved not in visited and resolved not in queue:
                    discovered_guides.append(resolved)

            if len(clean) < 2000 and JS_SHELL_RE.search(clean):
                attempts.append({"url": target, "ok": False, "error": "js_or_antibot_shell"})
                continue
            if len(clean) < 200 and not discovered_guides:
                attempts.append({"url": target, "ok": False, "error": "js_or_antibot_shell"})
                continue

            queue.extend(discovered_guides)
            attempts.append({"url": target, "ok": True, "status": status_code, "final_url": final_url})
            fetched_sources.append({"url": final_url, "title": title, "chars": len(clean)})
            combined_texts.append(clean)

            # Stop early once primary page already yielded high-confidence page limit + anonymity.
            partial_check = extract_requirements_from_text("\n\n".join(combined_texts))
            if (
                partial_check["main_page_limit"] is not None
                and partial_check["double_blind"] is not None
            ):
                break

    if not combined_texts:
        extracted: dict[str, Any] = {
            "main_page_limit": None,
            "page_limit_evidence": None,
            "double_blind": None,
            "anonymity_evidence": None,
            "required_sections": [],
        }
        status = "fallback_required"
        missing_fields = ["main_page_limit", "double_blind", "required_sections"]
    else:
        extracted = extract_requirements_from_text("\n\n".join(combined_texts))
        missing_fields = []
        if extracted["main_page_limit"] is None:
            missing_fields.append("main_page_limit")
        if extracted["double_blind"] is None:
            missing_fields.append("double_blind")
        status = "ok" if not missing_fields else "partial"

    agent_fallback_required = status != "ok"
    fallback_instructions = (
        "Live official CFP extraction succeeded with verbatim evidence. Verify any track-specific "
        "exceptions before submission."
        if not agent_fallback_required
        else (
            "Automatic CFP fetch did not resolve all required constraints "
            f"(status={status}, missing={', '.join(missing_fields)}). "
            "Do NOT guess stale page limits or policies. Run a live search yourself using "
            "`search_web` or `jina` `read_url` (or `/browser` if JS-rendered) with the "
            "`suggested_search_queries` below, check any local official `.sty` / project notes, "
            "and pass verified `--page-limit`, `--anonymous`, and `--require-section` flags explicitly."
        )
    )

    return {
        "schema_version": "venue-rules/v1",
        "status": status,
        "agent_fallback_required": agent_fallback_required,
        "venue": venue.lower() if venue else None,
        "year": year,
        "fetched_at": fetched_at,
        "sources": fetched_sources,
        "attempts": attempts,
        "missing_fields": missing_fields,
        "extracted": extracted,
        "recommended_cli_flags": build_cli_flags(extracted),
        "suggested_search_queries": search_queries,
        "fallback_instructions": fallback_instructions,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--venue", default=None, help="Venue short name (e.g. icml, neurips, iclr, cvpr, iccv, eccv, aaai, acl)")
    ap.add_argument("--year", type=int, default=None, help="Target conference year (e.g. 2027)")
    ap.add_argument("--url", default=None, help="Direct official CFP / Author Guide URL (overrides or supplements --venue)")
    ap.add_argument("--offline-html", type=pathlib.Path, default=None, help="Parse a local saved HTML file instead of fetching live")
    ap.add_argument("--timeout", type=float, default=10.0, help="HTTP timeout in seconds per URL (default 10)")
    ap.add_argument("--out", type=pathlib.Path, default=None, help="Optional JSON file path to save the fetched rules bundle")
    ap.add_argument("--json", action="store_true", help="Print JSON output to stdout")
    args = ap.parse_args(argv)

    if not args.venue and not args.url and not args.offline_html:
        ap.error("Provide at least one of --venue, --url, or --offline-html.")

    report = fetch_venue_requirements(
        venue=args.venue,
        year=args.year,
        url=args.url,
        timeout=args.timeout,
        offline_html=args.offline_html,
    )

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        ext = report["extracted"]
        print(
            f"fetch_venue_rules [{report['status'].upper()}]: "
            f"venue={report['venue'] or 'custom'} year={report['year'] or 'n/a'} "
            f"sources={len(report['sources'])}"
        )
        print(f"  main_page_limit:  {ext['main_page_limit']} ({ext['page_limit_evidence'] or 'not found'})")
        print(f"  double_blind:     {ext['double_blind']} ({ext['anonymity_evidence'] or 'not found'})")
        if ext["required_sections"]:
            labels = ", ".join(s["label"] for s in ext["required_sections"])
            print(f"  required_sections: {labels}")
        else:
            print("  required_sections: (none explicitly detected)")
        flags = report["recommended_cli_flags"]
        m_cmd = " ".join(shlex.quote(x) for x in flags["check_manuscript"]) or "(none)"
        p_cmd = " ".join(shlex.quote(x) for x in flags["latex_pdf_preflight"]) or "(none)"
        print(f"  check_manuscript flags:    {m_cmd}")
        print(f"  latex_pdf_preflight flags: {p_cmd}")
        if report["agent_fallback_required"]:
            print(f"  FALLBACK REQUIRED: {report['fallback_instructions']}")
            for q in report["suggested_search_queries"]:
                print(f"    search_query: {q}")
            for att in report["attempts"]:
                if not att.get("ok"):
                    print(f"    failed_url:   {att['url']} -> {att.get('error')}")

    if report["status"] == "ok":
        return 0
    if report["status"] == "partial":
        return 2
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
