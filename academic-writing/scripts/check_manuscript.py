#!/usr/bin/env python3
"""Deterministic pre-submission manuscript checker for LaTeX (.tex), Markdown (.md), and BibTeX (.bib).

Zero external dependencies (stdlib Python 3.10+). Combines deterministic rules from
Zhuang Liu Lab's writing-guide / ai-paper-checking (MIT/CC-BY-4.0), K-Dense's
manuscript lint patterns (MIT), TexAgentBench's anonymity/fact-ledger discipline (MIT),
and Eric's zero-em-dash / claim-hygiene rules.

All venue-specific yearly rules are runtime-parameterized (`--anonymous`,
`--require-section`, or `--rules-json` from `fetch_venue_rules.py`) so this
script never goes stale across conference years.

Every FAIL and WARN finding emits a Ctrl+F searchable string (`Search: "..."`).

Examples:
    python3 -B check_manuscript.py main.tex --bib refs.bib
    python3 -B check_manuscript.py main.tex --bib refs.bib --anonymous --require-section "Impact Statement"
    python3 -B check_manuscript.py main.tex --bib refs.bib --rules-json cfp_rules.json --fact-ledger ledger.json
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
import zipfile
from dataclasses import asdict, dataclass
from typing import Any

# Regex patterns (keep \u2014 escaped so this file itself contains zero literal em-dashes).
EM_DASH_RE = re.compile(r"\u2014|---")
CONTRACTION_RE = re.compile(
    r"\b(?:isn't|aren't|wasn't|weren't|don't|doesn't|didn't|can't|couldn't|"
    r"won't|wouldn't|shouldn't|haven't|hasn't|hadn't|it's|that's|there's|"
    r"we're|they're|you're|let's|we've|they've|you've|we'll|they'll)\b",
    re.IGNORECASE,
)
PLACEHOLDER_RE = re.compile(
    r"(?:\[\[\s*TODO\b|\\answerTODO\b|\\justificationTODO\b|\b(?:TODO|TBD|FIXME|TK)\b|"
    r"\bX{4,}\b|\blorem ipsum\b|\[\s*(?:insert|add|describe|replace|cite)[^\]]*\])",
    re.IGNORECASE,
)
SELF_PRAISE_RE = re.compile(
    r"\b(?:novel|novelty|critical|critically|great|groundbreaking|revolutionary|"
    r"unprecedented|game[- ]changing|superior|remarkable)\b",
    re.IGNORECASE,
)
AI_CLICHE_RE = re.compile(
    r"\b(?:delve[sd]?|delving|underscore[sd]?|underscoring|tapestry|testament|"
    r"pivotal|realm|intricate|foster(?:s|ed|ing)?|seamlessly|unlock(?:s|ed|ing)?|"
    r"myriad|plethora|ever[- ]evolving|yielding)\b",
    re.IGNORECASE,
)
OVERCLAIM_RE = re.compile(
    r"\b(?:proves?|definitively|guarantees?|no limitations|universally|"
    r"always outperforms|completely solves?)\b",
    re.IGNORECASE,
)
UNCITED_ASSUMPTION_RE = re.compile(
    r"\b(?:commonly assumed|widely believed|widely accepted|generally assumed|"
    r"it is well known that|conventional wisdom)\b",
    re.IGNORECASE,
)
IE_EG_NO_COMMA_RE = re.compile(r"\b(?:i\.e\.|e\.g\.)(?!,)(?:\s+[a-zA-Z0-9\\])")
MISSING_CITE_SPACE_RE = re.compile(r"[A-Za-z0-9\)\]\}.,;:]\\cite[tp]?\*?(?:\[[^\]]*\])*\{")
CITEP_SUBJECT_RE = re.compile(
    r"(?:^|[.!?]\s+|,\s+)(?:\\citep\*?(?:\[[^\]]*\])*\{[^}]+\})\s+"
    r"(?:show|shows|showed|demonstrate|demonstrates|demonstrated|propose|proposes|"
    r"proposed|introduce|introduces|introduced|find|finds|found|report|reports|"
    r"reported|argue|argues|argued|observe|observ(?:es|ed)|use|uses|used|train|trains)\b"
)
IN_CITEP_RE = re.compile(r"\b(?:in|of|by|from|following|see|like|as in)\s+\\citep\*?\{")
SUBSUBSECTION_RE = re.compile(r"\\subsubsection\*?\{([^}]+)\}")
SECTION_RE = re.compile(r"\\(section|subsection)\*?\{([^}]+)\}")
HEADING_RE = re.compile(r"\\(?:section|subsection|subsubsection|paragraph)\*?\{([^}]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:c|C|eq|auto|page|v|name)?ref\*?\{([^}]+)\}")
CITE_KEYS_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}")
INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
INCLUDEGRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
ABSTRACT_RE = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.S)
BIB_ENTRY_RE = re.compile(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,")
BIB_FIELD_RE = re.compile(r"^\s*([a-zA-Z0-9_-]+)\s*=\s*(.+)$")

# Anonymity and template-hygiene patterns (inspired by TexAgentBench MIT checks).
CODE_HOST_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:github|gitlab|bitbucket)\.(?:com|org)/[^\s\}\)\]>\"',;]+",
    re.IGNORECASE,
)
ANON_URL_ALLOW_RE = re.compile(r"(?:anonymous|anon[-_]?repo|example\.com|placeholder|4open\.science)", re.IGNORECASE)
ACK_HEADING_RE = re.compile(
    r"(?:\\(?:section|subsection|paragraph)\*?\{\s*acknowledg(?:e)?ments?\s*\}|"
    r"\\begin\{acknowledg(?:e)?ments?\}|\\acknowledg(?:e)?ments?\b)",
    re.IGNORECASE,
)
GRANT_PHRASE_RE = re.compile(
    r"\b(?:supported\s+by\s+(?:the\s+)?(?:grant|nsf|arc|nsfc|nih|erc|darpa)|"
    r"funded\s+by\s+(?:the\s+)?(?:grant|nsf|arc|nsfc|nih|erc)|"
    r"grant\s+(?:no\.?|number)\s*[A-Za-z0-9-]+|"
    r"acknowledges?\s+(?:partial\s+)?funding)\b",
    re.IGNORECASE,
)
COMPAT_SHIM_RE = re.compile(
    r"\\(?:providecommand|newcommand|renewcommand)\s*\{?\s*\\(?:maketitlesupplementary|cvpr|iccv|eccv|icml|neurips)\b",
    re.IGNORECASE,
)

# Quantitative number extractor for optional cross-file fact ledger.
LEDGER_NUM_RE = re.compile(r"(?<![A-Za-z0-9_.\\])[-+]?\d+(?:\.\d+)?(?:\s*\\%|%)?")
CAPTION_START_RE = re.compile(r"\\caption(?:\[[^\]]*\])?\{")
TABLE_START_RE = re.compile(r"\\begin\{(?:tabular\*?|tabularx|longtable|table\*?)\}")
TABLE_END_RE = re.compile(r"\\end\{(?:tabular\*?|tabularx|longtable|table\*?)\}")


@dataclass
class Finding:
    level: str  # FAIL | WARN | INFO
    rule: str
    file: str
    line: int
    search: str
    message: str


def strip_tex_comment(line: str) -> str:
    """Strip unescaped LaTeX % comments while preserving \\%."""
    out: list[str] = []
    i = 0
    while i < len(line):
        if line[i] == "%" and (i == 0 or line[i - 1] != "\\"):
            break
        out.append(line[i])
        i += 1
    return "".join(out)


def snippet(line: str, start: int, end: int, radius: int = 28) -> str:
    lo = max(0, start - radius)
    hi = min(len(line), end + radius)
    return line[lo:hi].strip()


def expand_tex_files(main_path: pathlib.Path) -> list[pathlib.Path]:
    """Return main file plus any local \\input / \\include targets in traversal order."""
    seen: set[pathlib.Path] = set()
    ordered: list[pathlib.Path] = []

    def walk(path: pathlib.Path) -> None:
        resolved = path.resolve()
        if resolved in seen or not resolved.is_file():
            return
        seen.add(resolved)
        ordered.append(resolved)
        if resolved.suffix.lower() != ".tex":
            return
        text = resolved.read_text(encoding="utf-8", errors="replace")
        for raw_line in text.splitlines():
            clean = strip_tex_comment(raw_line)
            for m in INPUT_RE.finditer(clean):
                target = m.group(1).strip()
                cand = resolved.parent / target
                if not cand.is_file() and cand.suffix == "":
                    cand = cand.with_suffix(".tex")
                if cand.is_file():
                    walk(cand)

    walk(main_path)
    return ordered


def _is_meaningful_metric_token(tok: str) -> bool:
    """Keep decimals, percentages, and multi-digit counts; skip trivial indices like 0, 1, 2."""
    raw = tok.replace("\\%", "%").replace(" ", "")
    if "%" in raw or "." in raw:
        return True
    try:
        val = abs(int(raw))
    except ValueError:
        return False
    # Skip years (1990-2035) and single-digit numbering indices.
    if 1990 <= val <= 2035:
        return False
    return val >= 10


def _norm_metric_token(tok: str) -> str:
    return tok.replace("\\%", "%").replace(" ", "")


def extract_fact_ledger(paths: list[pathlib.Path]) -> dict[str, Any]:
    """Extract read-only quantitative entries grouped by zone (abstract/table/caption/body)."""
    entries: list[dict[str, Any]] = []
    zone_numbers: dict[str, set[str]] = {
        "abstract": set(),
        "table": set(),
        "caption": set(),
        "body": set(),
    }

    for path in paths:
        is_tex = path.suffix.lower() == ".tex"
        rel = path.name
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        in_abstract = False
        table_depth = 0
        in_verbatim = False

        for lineno, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if is_tex:
                if re.search(r"\\begin\{(?:verbatim|lstlisting|minted)\}", stripped):
                    in_verbatim = True
                    continue
                if re.search(r"\\end\{(?:verbatim|lstlisting|minted)\}", stripped):
                    in_verbatim = False
                    continue
            if in_verbatim:
                continue

            line = strip_tex_comment(raw_line) if is_tex else raw_line
            if not line.strip():
                continue

            if is_tex:
                if "\\begin{abstract}" in line:
                    in_abstract = True
                if TABLE_START_RE.search(line):
                    table_depth += 1

            # Strip citation keys and labels so BibTeX years / figure numbers are not counted.
            cleaned = re.sub(r"\\(?:cite[a-zA-Z]*|label|[a-zA-Z]*ref)\*?\{[^}]*\}", " ", line)
            nums = [
                _norm_metric_token(m.group(0))
                for m in LEDGER_NUM_RE.finditer(cleaned)
                if _is_meaningful_metric_token(m.group(0))
            ]

            if nums:
                if in_abstract:
                    zone = "abstract"
                elif CAPTION_START_RE.search(line):
                    zone = "caption"
                elif table_depth > 0:
                    zone = "table"
                else:
                    zone = "body"
                zone_numbers[zone].update(nums)
                entries.append(
                    {
                        "file": rel,
                        "line": lineno,
                        "zone": zone,
                        "values": nums,
                        "context": line.strip()[:160],
                    }
                )

            if is_tex:
                if "\\end{abstract}" in line:
                    in_abstract = False
                if TABLE_END_RE.search(line) and table_depth > 0:
                    table_depth -= 1

    table_vals = zone_numbers["table"]
    abstract_unmatched = sorted(zone_numbers["abstract"] - table_vals) if table_vals else []
    caption_unmatched = sorted(zone_numbers["caption"] - table_vals) if table_vals else []

    return {
        "schema_version": "fact-ledger/v1",
        "counts": {z: len(v) for z, v in zone_numbers.items()},
        "abstract_values_not_in_tables": abstract_unmatched,
        "caption_values_not_in_tables": caption_unmatched,
        "entries": entries,
    }


def check_text_files(
    paths: list[pathlib.Path],
    *,
    anonymous: bool = False,
    require_sections: list[str] | None = None,
) -> tuple[list[Finding], set[str], list[str]]:
    findings: list[Finding] = []
    labels: dict[str, tuple[str, int]] = {}
    referenced_labels: set[str] = set()
    cited_keys: set[str] = set()
    included_graphics: list[str] = []
    headings: list[str] = []

    # Track section -> subsection list across the whole document for S.12 lone-subsection check.
    sections: list[tuple[str, str, int, list[tuple[str, int]]]] = []
    current_section: tuple[str, str, int, list[tuple[str, int]]] | None = None

    for path in paths:
        is_tex = path.suffix.lower() == ".tex"
        rel = path.name
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        lines = raw_text.splitlines()

        if is_tex:
            abs_m = ABSTRACT_RE.search(raw_text)
            if abs_m:
                abs_body = re.sub(r"%.*", "", abs_m.group(1))
                words = re.findall(r"[A-Za-z0-9'-]+", abs_body)
                if len(words) > 250:
                    first_line = abs_body.strip().splitlines()[0][:60] if abs_body.strip() else "\\begin{abstract}"
                    findings.append(
                        Finding(
                            "WARN",
                            "S.3",
                            rel,
                            raw_text[: abs_m.start()].count("\n") + 1,
                            first_line,
                            f"Abstract has ~{len(words)} words (likely > 18 single-column lines); consider tightening.",
                        )
                    )

        in_code_fence = False
        in_verbatim = False
        for lineno, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if not is_tex and stripped.startswith(("```", "~~~")):
                in_code_fence = not in_code_fence
                continue
            if is_tex:
                if re.search(r"\\begin\{(?:verbatim|lstlisting|minted)\}", stripped):
                    in_verbatim = True
                    continue
                if re.search(r"\\end\{(?:verbatim|lstlisting|minted)\}", stripped):
                    in_verbatim = False
                    continue
            if in_code_fence or in_verbatim:
                continue

            line = strip_tex_comment(raw_line) if is_tex else raw_line
            if not line.strip():
                continue

            # Placeholders & checklist TODOs (FAIL)
            m = PLACEHOLDER_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "FAIL",
                        "PLACEHOLDER",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Unresolved placeholder '{m.group(0)}'.",
                    )
                )

            # Em-dashes / triple-dashes (FAIL)
            m = EM_DASH_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "FAIL",
                        "F.2",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        "Em-dash or triple-dash detected; replace with comma, colon, parentheses, or shorter sentence.",
                    )
                )

            # Contractions (FAIL)
            m = CONTRACTION_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "FAIL",
                        "L.8",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Contraction '{m.group(0)}' in academic prose; expand to full form.",
                    )
                )

            # Self-praise adjectives (WARN)
            for m in SELF_PRAISE_RE.finditer(line):
                findings.append(
                    Finding(
                        "WARN",
                        "L.2",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Self-praise / promotional adjective '{m.group(0)}'; replace with concrete evidence or neutral phrasing.",
                    )
                )

            # AI clichés (WARN)
            for m in AI_CLICHE_RE.finditer(line):
                findings.append(
                    Finding(
                        "WARN",
                        "L.6",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"AI-sounding cliche '{m.group(0)}'; replace with plain, specific wording.",
                    )
                )

            # Overstatement triggers (WARN)
            for m in OVERCLAIM_RE.finditer(line):
                findings.append(
                    Finding(
                        "WARN",
                        "G.5",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Potential overclaim trigger '{m.group(0)}'; verify scope conditions and rigorous hedging.",
                    )
                )

            # Uncited "widely believed / commonly assumed" (WARN)
            m = UNCITED_ASSUMPTION_RE.search(line)
            if m and "\\cite" not in line:
                findings.append(
                    Finding(
                        "WARN",
                        "L.5",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Uncited assumption claim '{m.group(0)}'; add citations or rephrase.",
                    )
                )

            # i.e. / e.g. missing trailing comma (WARN)
            m = IE_EG_NO_COMMA_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "WARN",
                        "L.10",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        f"Missing comma after '{m.group(0)}' (use 'e.g.,' or 'i.e.,').",
                    )
                )

            # Double-blind anonymity checks (opt-in via --anonymous or --rules-json)
            if anonymous:
                for um in CODE_HOST_URL_RE.finditer(line):
                    url_val = um.group(0)
                    if not ANON_URL_ALLOW_RE.search(url_val):
                        findings.append(
                            Finding(
                                "FAIL",
                                "ANON.URL",
                                rel,
                                lineno,
                                snippet(line, um.start(), um.end()),
                                f"Potentially non-anonymous repository URL '{url_val}' in double-blind mode.",
                            )
                        )
                am = ACK_HEADING_RE.search(line)
                if am:
                    findings.append(
                        Finding(
                            "FAIL",
                            "ANON.ACK",
                            rel,
                            lineno,
                            snippet(line, am.start(), am.end()),
                            "Acknowledgments block is active in double-blind submission mode.",
                        )
                    )
                gm = GRANT_PHRASE_RE.search(line)
                if gm:
                    findings.append(
                        Finding(
                            "WARN",
                            "ANON.GRANT",
                            rel,
                            lineno,
                            snippet(line, gm.start(), gm.end()),
                            f"Potential funding/grant disclosure '{gm.group(0)}' in double-blind mode.",
                        )
                    )

            if not is_tex:
                # Collect Markdown headings too for --require-section support.
                md_h = re.match(r"^#{1,4}\s+(.+)$", stripped)
                if md_h:
                    headings.append(md_h.group(1).strip())
                continue

            # Template compatibility shims masking venue macros (WARN)
            cm_shim = COMPAT_SHIM_RE.search(line)
            if cm_shim:
                findings.append(
                    Finding(
                        "WARN",
                        "TEX.SHIM",
                        rel,
                        lineno,
                        snippet(line, cm_shim.start(), cm_shim.end()),
                        "Template macro shim detected; migrate cleanly to the target official style file instead of masking.",
                    )
                )

            # Missing space before \cite (FAIL)
            m = MISSING_CITE_SPACE_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "FAIL",
                        "C.8",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        "Missing space (or '~') before citation command.",
                    )
                )

            # \citep used as sentence subject or after preposition (WARN)
            m = CITEP_SUBJECT_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "WARN",
                        "C.5",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        "Parenthetical \\citep appears to act as sentence subject; switch to \\citet.",
                    )
                )
            m = IN_CITEP_RE.search(line)
            if m:
                findings.append(
                    Finding(
                        "WARN",
                        "C.5",
                        rel,
                        lineno,
                        snippet(line, m.start(), m.end()),
                        "Parenthetical \\citep directly follows a preposition (e.g., 'in \\citep{...}'); verify if \\citet is needed.",
                    )
                )

            # \subsubsection (WARN, S.12)
            m = SUBSUBSECTION_RE.search(line)
            if m:
                findings.append(
                    Finding("WARN", "S.12", rel, lineno, m.group(0), "Avoid \\subsubsection; use \\paragraph{} instead.")
                )

            # Collect all headings for --require-section checks
            for hm in HEADING_RE.finditer(line):
                headings.append(hm.group(1).strip())

            # Section / subsection tracking for lone subsection (S.12)
            sm = SECTION_RE.search(line)
            if sm:
                kind, title = sm.group(1), sm.group(2)
                if kind == "section":
                    current_section = (rel, title, lineno, [])
                    sections.append(current_section)
                elif kind == "subsection" and current_section is not None:
                    current_section[3].append((title, lineno))

            # Collect labels, refs, citations, graphics
            for lm in LABEL_RE.finditer(line):
                lbl = lm.group(1).strip()
                if lbl in labels:
                    findings.append(
                        Finding(
                            "FAIL",
                            "LABEL",
                            rel,
                            lineno,
                            lm.group(0),
                            f"Duplicate \\label{{{lbl}}} (first defined in {labels[lbl][0]}:{labels[lbl][1]}).",
                        )
                    )
                else:
                    labels[lbl] = (rel, lineno)
            for rm in REF_RE.finditer(line):
                for key in rm.group(1).split(","):
                    k = key.strip()
                    if k:
                        referenced_labels.add(k)
            for cm in CITE_KEYS_RE.finditer(line):
                for key in cm.group(1).split(","):
                    k = key.strip()
                    if k:
                        cited_keys.add(k)
            for gm in INCLUDEGRAPHICS_RE.finditer(line):
                included_graphics.append(gm.group(1).strip())

    # S.12 lone subsection check
    for rel, sec_title, sec_line, subs in sections:
        if len(subs) == 1:
            sub_title, sub_line = subs[0]
            findings.append(
                Finding(
                    "WARN",
                    "S.12",
                    rel,
                    sub_line,
                    f"\\subsection{{{sub_title}}}",
                    f"Section '{sec_title}' (line {sec_line}) has only one lone subsection '{sub_title}'; merge into section or split into >= 2 subsections.",
                )
            )

    # Required section checks (from --require-section or --rules-json)
    for req_pat in require_sections or []:
        rx = re.compile(req_pat, re.IGNORECASE)
        if not any(rx.search(h) for h in headings):
            findings.append(
                Finding(
                    "FAIL",
                    "REQ.SECTION",
                    paths[0].name,
                    1,
                    req_pat,
                    f"Required section/statement matching '{req_pat}' was not found in manuscript headings.",
                )
            )

    # Unreferenced figure/table labels (FAIL/WARN)
    for lbl, (rel, lineno) in labels.items():
        if lbl not in referenced_labels:
            is_fig_tab = lbl.startswith(("fig:", "tab:", "alg:"))
            findings.append(
                Finding(
                    "FAIL" if is_fig_tab else "INFO",
                    "REF",
                    rel,
                    lineno,
                    f"\\label{{{lbl}}}",
                    f"Label '{lbl}' is never referenced in the manuscript.",
                )
            )

    # Undefined refs
    for ref in sorted(referenced_labels - set(labels)):
        findings.append(
            Finding("FAIL", "REF", paths[0].name, 1, ref, f"Referenced label '{ref}' has no matching \\label{{...}}.")
        )

    return findings, cited_keys, included_graphics


def check_bib_files(bib_paths: list[pathlib.Path], cited_keys: set[str]) -> list[Finding]:
    findings: list[Finding] = []
    seen_keys: dict[str, tuple[str, int]] = {}
    seen_titles: dict[str, tuple[str, str, int]] = {}

    for path in bib_paths:
        rel = path.name
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        cur_type: str | None = None
        cur_key: str | None = None
        cur_line = 1
        cur_fields: dict[str, str] = {}

        def flush_entry() -> None:
            if not cur_key or not cur_type:
                return
            etype = cur_type.lower()
            title = cur_fields.get("title", "")
            norm_title = " ".join(re.findall(r"[a-z0-9]+", title.lower()))
            if norm_title and len(norm_title) > 12:
                prev = seen_titles.get(norm_title)
                if prev and prev[0] != cur_key:
                    findings.append(
                        Finding(
                            "FAIL",
                            "C.7",
                            rel,
                            cur_line,
                            cur_key,
                            f"Possible duplicate title with entry '{prev[0]}' ({prev[1]}:{prev[2]}).",
                        )
                    )
                else:
                    seen_titles[norm_title] = (cur_key, rel, cur_line)

            venue = cur_fields.get("booktitle", "") or cur_fields.get("journal", "")
            if etype == "inproceedings" and re.search(
                r"Proceedings of the|Conference on Computer Vision and Pattern Recognition|"
                r"International Conference on Machine Learning|Advances in Neural Information Processing",
                venue,
                re.IGNORECASE,
            ):
                findings.append(
                    Finding(
                        "WARN",
                        "C.6",
                        rel,
                        cur_line,
                        venue[:60],
                        f"Bib entry '{cur_key}' uses long conference title; Princeton C.6 prefers short venue abbreviation (e.g., CVPR, ICML, NeurIPS).",
                    )
                )
            if "pages" in cur_fields or "volume" in cur_fields:
                findings.append(
                    Finding(
                        "INFO",
                        "C.6",
                        rel,
                        cur_line,
                        cur_key,
                        f"Bib entry '{cur_key}' contains pages/volume metadata (optional strip per Princeton C.6).",
                    )
                )
            if re.search(r"arxiv", venue, re.IGNORECASE):
                findings.append(
                    Finding(
                        "WARN",
                        "C.6",
                        rel,
                        cur_line,
                        cur_key,
                        f"Bib entry '{cur_key}' cites arXiv; verify in Phase 5 whether a peer-reviewed conference version exists.",
                    )
                )

        for lineno, line in enumerate(lines, start=1):
            em = BIB_ENTRY_RE.match(line.strip())
            if em:
                flush_entry()
                cur_type, cur_key, cur_line = em.group(1), em.group(2), lineno
                cur_fields = {}
                if cur_key in seen_keys:
                    prev_file, prev_line = seen_keys[cur_key]
                    findings.append(
                        Finding(
                            "FAIL",
                            "C.7",
                            rel,
                            lineno,
                            cur_key,
                            f"Duplicate BibTeX key '{cur_key}' (first seen in {prev_file}:{prev_line}).",
                        )
                    )
                else:
                    seen_keys[cur_key] = (rel, lineno)
                continue
            if cur_key:
                fm = BIB_FIELD_RE.match(line)
                if fm:
                    k = fm.group(1).lower()
                    v = fm.group(2).strip().rstrip(",").strip("{}\"' ")
                    cur_fields[k] = v
        flush_entry()

    if cited_keys and bib_paths:
        missing = sorted(cited_keys - set(seen_keys))
        for k in missing:
            findings.append(
                Finding("FAIL", "C.2", bib_paths[0].name, 1, k, f"Cited key '{k}' not found in supplied .bib file(s).")
            )
    return findings


def _load_rules_json(path: pathlib.Path) -> tuple[bool, list[str], Finding | None]:
    """Load live-fetched CFP rules bundle emitted by fetch_venue_rules.py."""
    data = json.loads(path.read_text(encoding="utf-8"))
    ext = data.get("extracted", {})
    anon = bool(ext.get("double_blind") is True)
    req_secs = [s["pattern"] for s in ext.get("required_sections", []) if s.get("pattern")]
    warn: Finding | None = None
    if data.get("agent_fallback_required"):
        missing = ", ".join(data.get("missing_fields", [])) or "unknown"
        queries = "; ".join(data.get("suggested_search_queries", [])[:2])
        warn = Finding(
            "WARN",
            "CFP.FALLBACK",
            path.name,
            1,
            str(data.get("status", "fallback_required")),
            f"Rules bundle needs live agent search fallback (missing: {missing}). Search: {queries}",
        )
    return anon, req_secs, warn


HOST_PATH_BYTES_RE = re.compile(
    rb"(?:/(?:Us" + rb"ers|home)/[A-Za-z0-9._-]+/|[A-Za-z]:\\\\Us" + rb"ers\\\\[A-Za-z0-9._-]+\\\\|git@(?:github|gitlab|bitbucket)\.)",
)
CACHE_NAME_SET = frozenset({"__pycache__", ".DS_Store", ".git"})


def check_anon_bundle(bundle_path: pathlib.Path) -> list[Finding]:
    """Audit an anonymous code/data directory or .zip archive for bytecode caches and host-path leaks."""
    out: list[Finding] = []
    label = bundle_path.name
    if not bundle_path.exists():
        out.append(Finding("FAIL", "ANON.BUNDLE", str(bundle_path), 1, label, f"Anonymous bundle path not found: {bundle_path}"))
        return out

    entries: list[tuple[str, bytes | None]] = []
    if bundle_path.is_file() and zipfile.is_zipfile(bundle_path):
        with zipfile.ZipFile(bundle_path, "r") as zf:
            for zi in zf.infolist():
                entries.append((zi.filename, None if zi.is_dir() else zf.read(zi.filename)))
    elif bundle_path.is_dir():
        for p in sorted(bundle_path.rglob("*")):
            rel = p.relative_to(bundle_path).as_posix()
            entries.append((rel, p.read_bytes() if p.is_file() else None))
    else:
        entries.append((bundle_path.name, bundle_path.read_bytes()))

    for rel, raw in entries:
        parts = pathlib.PurePosixPath(rel).parts
        if any(seg in CACHE_NAME_SET for seg in parts) or rel.endswith((".pyc", ".pyo")):
            out.append(
                Finding(
                    "FAIL",
                    "ANON.CACHE",
                    f"{label}:{rel}",
                    1,
                    rel,
                    "Anonymous release bundle contains Python bytecode/VCS/OS cache artifact (can leak host paths).",
                )
            )
        if raw is not None:
            m = HOST_PATH_BYTES_RE.search(raw)
            if m:
                hit = m.group(0).decode("utf-8", errors="replace")
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.HOST_PATH",
                        f"{label}:{rel}",
                        1,
                        hit,
                        f"Byte-level host path or SSH remote leak detected inside anonymous bundle ({hit}).",
                    )
                )
    return out


def check_protocol_spec(tex_files: list[pathlib.Path], spec_path: pathlib.Path) -> list[Finding]:
    """Verify code-exported protocol constants/definitions against manuscript prose."""
    out: list[Finding] = []
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    req_list = spec.get("required_patterns", [])
    forbid_list = spec.get("forbidden_patterns", [])

    cleaned_by_file: list[tuple[pathlib.Path, list[str], str]] = []
    for p in tex_files:
        raw_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        clean_lines = [strip_tex_comment(ln) for ln in raw_lines]
        cleaned_by_file.append((p, clean_lines, "\n".join(clean_lines)))

    combined = "\n".join(full for _, _, full in cleaned_by_file)
    for item in req_list:
        pat = item["pattern"] if isinstance(item, dict) else str(item)
        desc = item.get("description", pat) if isinstance(item, dict) else pat
        if not re.search(pat, combined):
            out.append(
                Finding(
                    "FAIL",
                    "PROTO.MISSING",
                    str(spec_path.name),
                    1,
                    pat,
                    f"Required code-exported protocol invariant not found in manuscript: {desc}",
                )
            )

    for item in forbid_list:
        pat = item["pattern"] if isinstance(item, dict) else str(item)
        desc = item.get("description", pat) if isinstance(item, dict) else pat
        rx = re.compile(pat)
        for p, clean_lines, _ in cleaned_by_file:
            for idx, ln in enumerate(clean_lines, 1):
                m = rx.search(ln)
                if m:
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.MISMATCH",
                            p.name,
                            idx,
                            snippet(ln, m.start(), m.end()),
                            f"Prose contradicts code-exported protocol spec ({desc}).",
                        )
                    )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manuscript", type=pathlib.Path, help="Main .tex or .md manuscript file")
    ap.add_argument("--bib", action="append", default=[], type=pathlib.Path, help="BibTeX file(s) to check (repeatable)")
    ap.add_argument("--anonymous", action="store_true", help="Enable double-blind anonymity leak checks")
    ap.add_argument("--no-anonymous", action="store_true", help="Force-disable anonymity checks even if enabled in --rules-json")
    ap.add_argument(
        "--require-section",
        action="append",
        default=[],
        help="Case-insensitive regex for a required manuscript heading (repeatable, e.g. 'Impact Statement')",
    )
    ap.add_argument(
        "--rules-json",
        type=pathlib.Path,
        default=None,
        help="Optional JSON rules bundle emitted by fetch_venue_rules.py",
    )
    ap.add_argument(
        "--fact-ledger",
        type=pathlib.Path,
        default=None,
        help="Optional output JSON path for cross-file quantitative fact ledger",
    )
    ap.add_argument(
        "--anon-bundle",
        action="append",
        default=[],
        type=pathlib.Path,
        help="Anonymous code/data directory or .zip archive to scan for bytecode caches and byte-level host paths (repeatable)",
    )
    ap.add_argument(
        "--protocol-spec",
        type=pathlib.Path,
        default=None,
        help="Optional code-exported JSON protocol spec ({required_patterns, forbidden_patterns}) to verify code-to-prose definition parity",
    )
    ap.add_argument("--json", action="store_true", help="Emit JSON report")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings as well as failures")
    args = ap.parse_args(argv)

    if not args.manuscript.is_file():
        sys.exit(f"Manuscript file not found: {args.manuscript}")

    anonymous = args.anonymous
    require_sections = list(args.require_section)
    preamble_findings: list[Finding] = []

    if args.rules_json is not None:
        if not args.rules_json.is_file():
            sys.exit(f"Rules JSON not found: {args.rules_json}")
        r_anon, r_secs, r_warn = _load_rules_json(args.rules_json)
        if r_anon and not args.no_anonymous:
            anonymous = True
        for pat in r_secs:
            if pat not in require_sections:
                require_sections.append(pat)
        if r_warn is not None:
            preamble_findings.append(r_warn)
    if args.no_anonymous:
        anonymous = False

    tex_files = expand_tex_files(args.manuscript)
    findings, cited_keys, graphics = check_text_files(
        tex_files,
        anonymous=anonymous,
        require_sections=require_sections,
    )
    findings = preamble_findings + findings

    bib_paths = [p.resolve() for p in args.bib]
    if not bib_paths:
        bib_paths = sorted(args.manuscript.resolve().parent.glob("*.bib"))
    findings.extend(check_bib_files(bib_paths, cited_keys))
    for bundle in args.anon_bundle:
        findings.extend(check_anon_bundle(bundle))
    if args.protocol_spec is not None:
        if not args.protocol_spec.is_file():
            sys.exit(f"Protocol spec JSON not found: {args.protocol_spec}")
        findings.extend(check_protocol_spec(tex_files, args.protocol_spec))

    ledger: dict[str, Any] | None = None
    if args.fact_ledger is not None:
        ledger = extract_fact_ledger(tex_files)
        args.fact_ledger.parent.mkdir(parents=True, exist_ok=True)
        args.fact_ledger.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    counts = collections.Counter(f.level for f in findings)
    report: dict[str, Any] = {
        "files_checked": [str(p) for p in tex_files],
        "bib_files_checked": [str(p) for p in bib_paths],
        "graphics_referenced": graphics,
        "options": {
            "anonymous": anonymous,
            "require_sections": require_sections,
            "rules_json": str(args.rules_json) if args.rules_json else None,
        },
        "summary": {
            "FAIL": counts["FAIL"],
            "WARN": counts["WARN"],
            "INFO": counts["INFO"],
        },
        "findings": [asdict(f) for f in findings],
    }
    if ledger is not None:
        report["fact_ledger_summary"] = {
            "path": str(args.fact_ledger),
            "counts": ledger["counts"],
            "abstract_values_not_in_tables": ledger["abstract_values_not_in_tables"],
            "caption_values_not_in_tables": ledger["caption_values_not_in_tables"],
        }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"check_manuscript: {len(tex_files)} doc file(s), {len(bib_paths)} bib file(s), "
            f"{len(graphics)} figure include(s) -> FAIL={counts['FAIL']} WARN={counts['WARN']} INFO={counts['INFO']}"
        )
        for f in findings:
            print(f"  [{f.level:4s}] {f.rule:12s} {f.file}:{f.line} | Search: \"{f.search}\" | {f.message}")
        if ledger is not None:
            print(
                f"  fact_ledger saved: {args.fact_ledger} "
                f"(abstract={ledger['counts']['abstract']}, table={ledger['counts']['table']}, "
                f"caption={ledger['counts']['caption']}, body={ledger['counts']['body']})"
            )

    if counts["FAIL"] > 0 or (args.fail_on_warn and counts["WARN"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
