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
import ast
import bz2
import collections
from decimal import Decimal
import gzip
import io
import json
import lzma
import math
import os
import pathlib
import posixpath
import re
import signal
import struct
import sys
import tarfile
import tokenize
import zipfile
import zlib
from dataclasses import asdict, dataclass
from typing import Any

sys.dont_write_bytecode = True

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
INPUT_RE = re.compile(r"\\(?:input|include)(?:\s*\{([^}]+)\}|\s+([^\s%\\{}]+))")
BIB_REF_RE = re.compile(r"\\(?:bibliography|addbibresource)\s*\{([^}]+)\}")
INCLUDEGRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
ABSTRACT_RE = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.S)
BIB_ENTRY_RE = re.compile(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,")
BIB_FIELD_RE = re.compile(r"^\s*([a-zA-Z0-9_-]+)\s*=\s*(.+)$")

# Anonymity and template-hygiene patterns (inspired by TexAgentBench MIT checks).
CODE_HOST_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:github|gitlab|bitbucket)\.(?:com|org)/[^\s\}\)\]>\"',;]+",
    re.IGNORECASE,
)
ANON_URL_ALLOW_RE = re.compile(
    r"^https?://(?:www\.)?(?:example\.com(?:/|$)|anonymous\.4open\.science(?:/|$)|"
    r"(?:github|gitlab|bitbucket)\.(?:com|org)/(?:anonymous|anon[-_]?repo|placeholder)(?:/|$))",
    re.IGNORECASE,
)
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


def _skip_braced_arg(line: str, pos: int) -> int:
    """Advance past a single balanced {...} group starting at pos (after optional spaces)."""
    n = len(line)
    while pos < n and line[pos].isspace():
        pos += 1
    if pos >= n or line[pos] != "{":
        return pos
    depth = 0
    i = pos
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def strip_tex_comment(line: str) -> str:
    """Strip unescaped LaTeX % comments while preserving \\%, \\\\%, and % inside \\url/\\href URLs."""
    out: list[str] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "\\":
            # Preserve literal % inside \url{...} and the URL argument of \href{...}{...}
            if line.startswith("\\url", i) and (i + 4 == n or not line[i + 4].isalpha()):
                end = _skip_braced_arg(line, i + 4)
                out.append(line[i:end])
                i = end
                continue
            if line.startswith("\\href", i) and (i + 5 == n or not line[i + 5].isalpha()):
                end = _skip_braced_arg(line, i + 5)
                out.append(line[i:end])
                i = end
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


def _line_ends_with_tex_comment(raw_line: str) -> bool:
    """Return True if raw_line contains an unescaped TeX comment % outside \\url/\\href."""
    return len(strip_tex_comment(raw_line)) < len(raw_line)


def snippet(line: str, start: int, end: int, radius: int = 28) -> str:
    lo = max(0, start - radius)
    hi = min(len(line), end + radius)
    return line[lo:hi].strip()


def _strip_inactive_tex_blocks(lines: list[str]) -> list[str]:
    """Blank out \\iffalse ... \\else / \\fi inactive branches (tracking nested \\if... accurately, M15 + Carbon M3) and truncate at active \\end{document}."""
    out: list[str] = []
    iffalse_stack: list[list[Any]] = []  # [is_inactive: bool, nested_if_depth: int]
    ended = False
    for ln in lines:
        if ended:
            out.append("")
            continue
        cur_out: list[str] = []
        pos = 0
        for m in re.finditer(r"\\(iffalse|if[a-zA-Z]+|else|fi|end\{document\})\b", ln):
            tok = m.group(1)
            active = not any(frame[0] for frame in iffalse_stack)
            if active:
                cur_out.append(ln[pos : m.start()])
            if tok == "end{document}":
                if active:
                    ended = True
                    pos = len(ln)
                    break
            elif tok == "iffalse":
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
        if not ended and not any(frame[0] for frame in iffalse_stack):
            cur_out.append(ln[pos:])
        out.append("".join(cur_out))
    return out


def expand_tex_files(
    main_path: pathlib.Path,
    *,
    unresolved_out: list[tuple[str, str]] | None = None,
) -> list[pathlib.Path]:
    """Return main file plus any local \\input / \\include targets in traversal order.

    Supports braced (including multiline `\\input\\n{sec}`) and unbraced `\\input sec` forms,
    dual search roots `(current_dir, main_dir)`, and optional recording of unresolved local includes.
    """
    main_dir = main_path.resolve().parent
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
        raw_lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
        clean_lines = _strip_inactive_tex_blocks([strip_tex_comment(ln) for ln in raw_lines])
        clean_text = "\n".join(clean_lines)
        for m in INPUT_RE.finditer(clean_text):
            target = (m.group(1) or m.group(2) or "").strip()
            if not target or "\\" in target or "#" in target:
                continue
            found = False
            for base in (resolved.parent, main_dir):
                cand = base / target
                if not cand.is_file() and cand.suffix == "":
                    cand = cand.with_suffix(".tex")
                if cand.is_file():
                    found = True
                    walk(cand)
                    break
            if not found and unresolved_out is not None:
                unresolved_out.append((resolved.name, target))

    walk(main_path)
    return ordered


def discover_bib_files(main_path: pathlib.Path, tex_files: list[pathlib.Path]) -> list[pathlib.Path]:
    """Discover local and nested .bib files referenced via \\bibliography or \\addbibresource."""
    main_dir = main_path.resolve().parent
    found: dict[pathlib.Path, None] = {}
    for b in sorted(main_dir.glob("*.bib")):
        found[b.resolve()] = None
    for tf in tex_files:
        if tf.suffix.lower() != ".tex" or not tf.is_file():
            continue
        clean = "\n".join(strip_tex_comment(ln) for ln in tf.read_text(encoding="utf-8", errors="replace").splitlines())
        for m in BIB_REF_RE.finditer(clean):
            for raw_item in m.group(1).split(","):
                item = raw_item.strip()
                if not item or "\\" in item:
                    continue
                for base in (tf.parent, main_dir):
                    cand = base / item
                    if not cand.is_file() and cand.suffix == "":
                        cand = cand.with_suffix(".bib")
                    if cand.is_file():
                        found[cand.resolve()] = None
                        break
    return sorted(found.keys())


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
        in_verbatim_env = ""
        for lineno, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            # Raw-line host-path anonymity check (INCLUDING TeX comments!) so source uploads cannot leak local paths (C6)
            if anonymous:
                raw_bytes = raw_line.encode("utf-8", errors="replace")
                hp_hit = _find_host_path_in_bytes(raw_bytes)
                if hp_hit:
                    findings.append(
                        Finding(
                            "FAIL",
                            "ANON.HOST_PATH",
                            rel,
                            lineno,
                            hp_hit,
                            f"Raw manuscript source contains host path or SSH remote leak ({hp_hit}).",
                        )
                    )
            if not is_tex and stripped.startswith(("```", "~~~")):
                in_code_fence = not in_code_fence
                continue
            if is_tex:
                if in_verbatim_env:
                    # Inside verbatim/lstlisting/minted, `%` is literal, NOT a comment!
                    end_m = re.search(r"\\end\{" + re.escape(in_verbatim_env) + r"\}", raw_line)
                    if not end_m:
                        continue
                    in_verbatim_env = ""
                    raw_tail = raw_line[end_m.end() :]
                else:
                    raw_tail = raw_line
                # Scan left-to-right: honor `%` comments ONLY outside verbatim/lstlisting/minted blocks (M26)
                kept_parts: list[str] = []
                pos_v = 0
                while pos_v < len(raw_tail):
                    sub = raw_tail[pos_v:]
                    # Find first unescaped `%` (outside \url/\href) in sub
                    c_clean = strip_tex_comment(sub)
                    comment_rel = len(c_clean) if len(c_clean) < len(sub) else -1
                    bm = re.search(r"\\begin\{(verbatim|lstlisting|minted)\}", sub)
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
                        in_verbatim_env = env_name
                        break
                line = "".join(kept_parts)
            else:
                if in_code_fence:
                    continue
                line = raw_line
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

            # Vertical spacing compression / floatsep tampering prohibited by ICML/NeurIPS/ICLR style guides (FAIL)
            if is_tex and "\\documentclass[tikz" not in raw_text[:160]:
                m_vs = re.search(
                    r"(?:\\setlength\s*\{\s*\\(?:dbltextfloatsep|textfloatsep|intextsep|floatsep|abovecaptionskip|belowcaptionskip|baselineskip)\s*\}"
                    r"|\\(?:vskip|vspace\*?)\s*\{?\s*-\s*(?:0?\.\d+|\d+(?:\.\d+)?)\s*(?:pt|bp|in|cm|mm|ex|em)\b)",
                    line,
                )
                if m_vs:
                    findings.append(
                        Finding(
                            "FAIL",
                            "FMT.VSPACE_CHEAT",
                            rel,
                            lineno,
                            snippet(line, m_vs.start(), m_vs.end()),
                            f"Prohibited vertical spacing compression '{m_vs.group(0)}' (violates ICML/NeurIPS/ICLR layout rules; cut prose instead).",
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


GEN_AI_FIG_MARKER_RE = re.compile(
    r"(?:nanobanana|nano[_-]?banana|imagen|dall[_-]?e|midjourney|stable[_-]?diffusion|flux[_-]?dev|flux[_-]?pro)",
    re.IGNORECASE,
)
AI_DISCLOSURE_HEADING_RE = re.compile(
    r"\\(?:section|subsection|paragraph)\*?\{[^}]*\b(?:ai\s+disclosure|use\s+of\s+(?:generative\s+)?ai|generative\s+ai)\b[^}]*\}",
    re.IGNORECASE,
)
AI_FIG_DISCLOSURE_BODY_RE = re.compile(
    r"\b(?:illustrat\w*|image[- ]generat\w*|nano\s*banana|imagen|dall[- ]?e|midjourney|"
    r"(?:generat\w*|ai[- ]assisted)\s+(?:[A-Za-z0-9_-]+\s+){0,5}(?:figur\w*|schemat\w*|diagram\w*|inset\w*|visual\w*))\b",
    re.IGNORECASE,
)


def check_ai_illustration_disclosure_and_manifest_sources(
    main_tex: pathlib.Path,
    tex_files: list[pathlib.Path],
    included_graphics: list[str],
    *,
    has_anon_bundle: bool = False,
) -> list[Finding]:
    """Enforce generative-AI figure disclosure and flag prose-scraped or non-standalone manifest builders."""
    out: list[Finding] = []
    ms_dir = main_tex.resolve().parent
    fig_dir = ms_dir / "figures"

    # 1. Detect generative-AI figure assets across main includes and standalone figure .tex sources.
    gen_ai_assets: list[str] = []
    for g in included_graphics:
        if GEN_AI_FIG_MARKER_RE.search(g):
            gen_ai_assets.append(g)
    if fig_dir.is_dir():
        for ftex in sorted(fig_dir.rglob("*.tex")):
            txt = "\n".join(strip_tex_comment(ln) for ln in ftex.read_text(encoding="utf-8", errors="replace").splitlines())
            for gm in INCLUDEGRAPHICS_RE.finditer(txt):
                gpath = gm.group(1).strip()
                if GEN_AI_FIG_MARKER_RE.search(gpath):
                    gen_ai_assets.append(f"{ftex.name}:{gpath}")

    if gen_ai_assets:
        combined_tex = "\n".join(
            "\n".join(strip_tex_comment(ln) for ln in tf.read_text(encoding="utf-8", errors="replace").splitlines())
            for tf in tex_files
        )
        m_head = AI_DISCLOSURE_HEADING_RE.search(combined_tex)
        if m_head is not None:
            after_head = combined_tex[m_head.end() :]
            next_sec = re.search(r"\\(?:section|subsection)\*?\{|\\end\{document\}", after_head)
            disc_body = after_head[: next_sec.start()] if next_sec else after_head
            if not AI_FIG_DISCLOSURE_BODY_RE.search(disc_body):
                out.append(
                    Finding(
                        "FAIL",
                        "AI.FIG_UNDISCLOSED",
                        main_tex.name,
                        1,
                        "AI Disclosure",
                        f"Generative-AI figure asset(s) detected ({gen_ai_assets[0]}), but AI Disclosure section does not mention illustration/figure generation.",
                    )
                )

    # 2. Check manifest/table builders for intermediate Markdown prose scraping and non-standalone external paths.
    for builder in sorted(ms_dir.glob("build_manifest*.py")) + sorted(ms_dir.glob("make_tables*.py")):
        if not builder.is_file():
            continue
        btxt = builder.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\.md[\"']\)", btxt) and re.search(r"\bre\.search\s*\(", btxt):
            out.append(
                Finding(
                    "WARN",
                    "PROTO.PROSE_SYNTHESIS_SOURCE",
                    builder.name,
                    1,
                    ".md",
                    f"{builder.name} parses empirical fields via regex from a .md prose synthesis file; bind directly to primary structured JSON / PROVENANCE.json to prevent semantic mis-binding.",
                )
            )
        if has_anon_bundle and re.search(r"/(?:Users|home)/[A-Za-z0-9_.-]+/", btxt):
            if "frozen_manuscript_records" not in btxt and "anonymous_release/data" not in btxt:
                out.append(
                    Finding(
                        "WARN",
                        "ANON.EXTERNAL_MANIFEST_DEP",
                        builder.name,
                        1,
                        "/Users/",
                        f"{builder.name} references host-local directories without a standalone anonymous_release/data fallback.",
                    )
                )
    return out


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


def _load_venue_conventions_module() -> Any:
    import importlib.util

    fvr_path = pathlib.Path(__file__).resolve().parent / "fetch_venue_rules.py"
    spec = importlib.util.spec_from_file_location("_aw_fetch_venue_rules", fvr_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load sibling module: {fvr_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_rules_json(path: pathlib.Path) -> tuple[bool, list[str], str | None, dict[str, Any] | None, Finding | None]:
    """Load live-fetched CFP rules bundle emitted by fetch_venue_rules.py."""
    data = json.loads(path.read_text(encoding="utf-8"))
    ext = data.get("extracted", {})
    anon = bool(ext.get("double_blind") is True)
    req_secs = [s["pattern"] for s in ext.get("required_sections", []) if s.get("pattern")]
    venue_raw = data.get("venue")
    venue_str = str(venue_raw).strip().lower() if isinstance(venue_raw, str) and venue_raw.strip() else None
    conventions = data.get("venue_conventions") if isinstance(data.get("venue_conventions"), dict) else None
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
    return anon, req_secs, venue_str, conventions, warn


RELATED_WORK_HEADING_RE = re.compile(
    r"\b(?:related\s+works?|prior\s+works?|previous\s+works?|literature\s+review|background\s+and\s+related\s+works?)\b",
    re.IGNORECASE,
)
INTRO_HEADING_RE = re.compile(r"^(?:\d+\.?\s*)?(?:introduction|paper\s+overview)\b", re.IGNORECASE)
PRELIM_HEADING_RE = re.compile(
    r"\b(?:preliminaries|background|notation|problem\s+formulation|problem\s+setup|problem\s+definition)\b",
    re.IGNORECASE,
)
END_MATTER_HEADING_RE = re.compile(
    r"\b(?:conclusions?|concluding\s+remarks|limitations?|discussion|broader\s+impact|impact\s+statement|"
    r"ethics\s+statement|ethical\s+considerations|reproducibility\s+statement|acknowledg(?:e)?ments?|"
    r"references|bibliography|future\s+work)\b",
    re.IGNORECASE,
)
TEX_APPENDIX_CMD_RE = re.compile(r"\\appendix\b")
TEX_SECTION_CMD_RE = re.compile(r"\\section\*?\{([^}]+)\}")
MD_APPENDIX_HEADING_RE = re.compile(r"^(?:appendix|appendices|supplementary(?:\s+material)?)\b", re.IGNORECASE)


def _iter_document_sections_in_order(main_path: pathlib.Path) -> list[tuple[str, str, int, bool]]:
    """Collect top-level (title, filename, lineno, in_appendix) in true reading order (following \\input in-place)."""
    main_dir = main_path.resolve().parent
    sections: list[tuple[str, str, int, bool]] = []
    state = {"in_appendix": False}
    visiting: set[pathlib.Path] = set()

    def walk(path: pathlib.Path) -> None:
        resolved = path.resolve()
        if resolved in visiting or not resolved.is_file():
            return
        visiting.add(resolved)
        try:
            is_tex = resolved.suffix.lower() == ".tex"
            raw_lines = resolved.read_text(encoding="utf-8", errors="replace").splitlines()
            if is_tex:
                cleaned_lines = _strip_inactive_tex_blocks([strip_tex_comment(ln) for ln in raw_lines])
                in_verbatim_env = ""
                for lineno, line in enumerate(cleaned_lines, start=1):
                    if in_verbatim_env:
                        end_m = re.search(r"\\end\{" + re.escape(in_verbatim_env) + r"\}", line)
                        if not end_m:
                            continue
                        in_verbatim_env = ""
                        line = line[end_m.end() :]
                    # Skip inline verbatim/lstlisting/minted blocks before matching headings/inputs.
                    bm = re.search(r"\\begin\{(verbatim|lstlisting|minted)\}", line)
                    if bm:
                        em = re.search(r"\\end\{" + re.escape(bm.group(1)) + r"\}", line[bm.end() :])
                        if em:
                            line = line[: bm.start()] + line[bm.end() + em.end() :]
                        else:
                            in_verbatim_env = bm.group(1)
                            line = line[: bm.start()]
                    if not line.strip():
                        continue
                    # Process events (\appendix, \section, \input) left-to-right within the line.
                    events: list[tuple[int, str, str]] = []
                    for am in TEX_APPENDIX_CMD_RE.finditer(line):
                        events.append((am.start(), "appendix", ""))
                    for sm in TEX_SECTION_CMD_RE.finditer(line):
                        events.append((sm.start(), "section", sm.group(1).strip()))
                    for im in INPUT_RE.finditer(line):
                        tgt = (im.group(1) or im.group(2) or "").strip()
                        if tgt and "\\" not in tgt and "#" not in tgt:
                            events.append((im.start(), "input", tgt))
                    events.sort(key=lambda item: item[0])
                    for _, kind, payload in events:
                        if kind == "appendix":
                            state["in_appendix"] = True
                        elif kind == "section":
                            if re.match(r"^(?:appendix|appendices|supplementary(?:\s+material)?)\b", payload, re.IGNORECASE):
                                state["in_appendix"] = True
                            sections.append((payload, resolved.name, lineno, state["in_appendix"]))
                        elif kind == "input":
                            for base in (resolved.parent, main_dir):
                                cand = base / payload
                                if not cand.is_file() and cand.suffix == "":
                                    cand = cand.with_suffix(".tex")
                                if cand.is_file():
                                    walk(cand)
                                    break
            else:
                in_fence = False
                md_levels: list[tuple[int, str, int]] = []
                for lineno, raw_line in enumerate(raw_lines, start=1):
                    st = raw_line.strip()
                    if st.startswith(("```", "~~~")):
                        in_fence = not in_fence
                        continue
                    if in_fence:
                        continue
                    mh = re.match(r"^(#{1,3})\s+(.+?)\s*$", st)
                    if mh:
                        md_levels.append((len(mh.group(1)), mh.group(2).strip(), lineno))
                # Use ## when present (typical Markdown paper with # Title), else #.
                target_lvl = 2 if any(lvl == 2 for lvl, _, _ in md_levels) else 1
                for lvl, title, lineno in md_levels:
                    if lvl != target_lvl:
                        continue
                    if MD_APPENDIX_HEADING_RE.match(title):
                        state["in_appendix"] = True
                    sections.append((title, resolved.name, lineno, state["in_appendix"]))
        finally:
            visiting.remove(resolved)

    walk(main_path)
    return sections


def check_related_work_placement(
    main_path: pathlib.Path,
    *,
    venue: str | None = None,
    archetype: str | None = None,
    rules_conventions: dict[str, Any] | None = None,
) -> tuple[list[Finding], dict[str, Any]]:
    """Audit Related Work placement dynamically against venue x archetype conventions without false-positive WARNs."""
    fvr = _load_venue_conventions_module()
    if venue or archetype or not rules_conventions:
        conv = fvr.resolve_related_work_convention(venue=venue, archetype=archetype)
    else:
        conv = dict(rules_conventions)

    all_secs = _iter_document_sections_in_order(main_path)
    main_secs = [s for s in all_secs if not s[3]]
    app_secs = [s for s in all_secs if s[3]]

    # Ignore References / Bibliography when locating main-body end anchors.
    body_secs = [s for s in main_secs if not re.match(r"^(?:references|bibliography)\b", s[0], re.IGNORECASE)]
    rw_main_idxs = [i for i, s in enumerate(body_secs) if RELATED_WORK_HEADING_RE.search(s[0])]
    rw_app = [s for s in app_secs if RELATED_WORK_HEADING_RE.search(s[0])]

    detected_position = "integrated_or_absent"
    rw_heading: str | None = None
    rw_file = main_path.name
    rw_line = 1

    if rw_main_idxs:
        idx = rw_main_idxs[0]
        rw_heading, rw_file, rw_line, _ = body_secs[idx]
        preceding = body_secs[:idx]
        following = body_secs[idx + 1 :]
        all_prev_intro_or_prelim = all(
            INTRO_HEADING_RE.search(t) or PRELIM_HEADING_RE.search(t) for t, _, _, _ in preceding
        )
        all_next_end_matter = bool(following) and all(
            END_MATTER_HEADING_RE.search(t) for t, _, _, _ in following
        )
        if idx == 0 or (len(preceding) <= 2 and all_prev_intro_or_prelim):
            detected_position = "after_intro"
        elif not following or all_next_end_matter:
            detected_position = "before_conclusion"
        else:
            detected_position = "middle"
    elif rw_app:
        rw_heading, rw_file, rw_line, _ = rw_app[0]
        detected_position = "appendix_only"

    findings: list[Finding] = []
    preferred = list(conv.get("preferred_positions", ["after_intro", "before_conclusion"]))
    accepted = list(conv.get("accepted_positions", ["after_intro", "before_conclusion"]))
    appendix_policy = str(conv.get("appendix_only_policy", "discouraged"))
    venue_label = (conv.get("venue") or "unspecified").upper()
    arch_label = conv.get("archetype") or "unspecified"

    if detected_position == "appendix_only":
        level = "FAIL" if appendix_policy == "desk_reject" else "WARN"
        msg = (
            f"Related Work ('{rw_heading}') appears only in the appendix, which violates {venue_label} (ARR) desk-rejection policy."
            if appendix_policy == "desk_reject"
            else f"Related Work ('{rw_heading}') appears only in the appendix; keep core prior-art positioning in the main body."
        )
        findings.append(Finding(level, "S.8.APPENDIX_ONLY", rw_file, rw_line, rw_heading or "Related Work", msg))
    elif venue or archetype or rules_conventions:
        if detected_position in accepted:
            if detected_position in preferred:
                findings.append(
                    Finding(
                        "INFO",
                        "S.8",
                        rw_file,
                        rw_line,
                        rw_heading or "Related Work",
                        f"Related Work placement '{detected_position}' aligns with {venue_label} x {arch_label} convention (no hard mandate).",
                    )
                )
            else:
                pref_txt = " or ".join(preferred)
                findings.append(
                    Finding(
                        "INFO",
                        "S.8",
                        rw_file,
                        rw_line,
                        rw_heading or "Related Work",
                        (
                            f"Related Work placement '{detected_position}' is accepted by {venue_label} (no hard mandate). "
                            f"For {arch_label} papers here, '{pref_txt}' is more common; keep current slot if reader prerequisite dependency supports it. "
                            f"({conv.get('rationale', '')})"
                        ),
                    )
                )
        elif detected_position == "middle":
            findings.append(
                Finding(
                    "INFO",
                    "S.8",
                    rw_file,
                    rw_line,
                    rw_heading or "Related Work",
                    f"Related Work ('{rw_heading}') sits between core body sections; reviewers typically expect Section 2 (after_intro) or before Conclusion (before_conclusion).",
                )
            )
        else:
            findings.append(
                Finding(
                    "INFO",
                    "S.8",
                    rw_file,
                    rw_line,
                    "Introduction",
                    (
                        f"No standalone main-body Related Work section detected for {venue_label} x {arch_label}; "
                        "confirm prior-art positioning is clearly integrated in Introduction or Background (permitted when substantive)."
                    ),
                )
            )

    summary = {
        "detected_position": detected_position,
        "heading": rw_heading,
        "file": rw_file,
        "line": rw_line if rw_heading else None,
        "venue": conv.get("venue"),
        "archetype": conv.get("archetype"),
        "is_hard_mandate": False,
        "preferred_positions": preferred,
        "accepted_positions": accepted,
        "appendix_only_policy": appendix_policy,
        "main_body_sections": [s[0] for s in body_secs],
    }
    return findings, summary


HOST_PATH_BYTES_RE = re.compile(
    rb"(?:"
    rb"(?<![A-Za-z0-9._\x80-\xff-])/(?:Us" + rb"ers|home)/[A-Za-z0-9._\x80-\xff-]+(?:/|(?=[^A-Za-z0-9._\x80-\xff-])|$)"
    rb"|/(?:private/)?var/folders/[A-Za-z0-9._-]+/"
    rb"|(?i:[A-Za-z]:(?:\\\\|\\|/)Us" + rb"ers(?:\\\\|\\|/)[A-Za-z0-9._\x80-\xff-]+(?: [A-Za-z0-9._\x80-\xff-]+)*(?:\\\\|\\|/|(?=[^A-Za-z0-9._\x80-\xff-])|$))"
    rb"|git@(?:github|gitlab|bitbucket)\."
    rb")",
)
# UTF-16LE encoded home/host-path detector (catches Windows/binary UTF-16LE leaks in archives)
HOST_PATH_UTF16LE_RE = re.compile(
    rb"(?:"
    rb"/\x00(?:U\x00s\x00e\x00r\x00s\x00|h\x00o\x00m\x00e\x00)/\x00(?:[^\x00/\r\n]\x00){1,64}"
    rb"|[A-Za-z]\x00:\x00(?:\\\x00|/\x00)[Uu]\x00[Ss]\x00[Ee]\x00[Rr]\x00[Ss]\x00(?:\\\x00|/\x00)(?:[^\x00\\/\r\n]\x00){1,64}"
    rb"|g\x00i\x00t\x00@\x00(?:g\x00i\x00t\x00h\x00u\x00b\x00|g\x00i\x00t\x00l\x00a\x00b\x00|b\x00i\x00t\x00b\x00u\x00c\x00k\x00e\x00t\x00)\.\x00"
    rb")"
)


def _find_host_path_in_bytes(raw: bytes) -> str | None:
    m = HOST_PATH_BYTES_RE.search(raw)
    if m:
        return m.group(0).decode("utf-8", errors="replace")
    m16 = HOST_PATH_UTF16LE_RE.search(raw)
    if m16:
        return m16.group(0).decode("utf-16-le", errors="replace")
    return None


def _safe_parse_int(raw: str) -> int | None:
    if not raw or len(raw) > 9 or not raw.isdigit():
        return None
    return int(raw)
CACHE_NAME_SET = frozenset({
    "__pycache__",
    "__MACOSX",
    ".DS_Store",
    ".git",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
})
ARCHIVE_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz", ".npz", ".whl", ".egg", ".gz", ".bz2", ".xz")
MAX_ARCHIVE_DEPTH = 3
MAX_ARCHIVE_FILES = 5000
MAX_ENTRY_BYTES = 25 * 1024 * 1024
MAX_TOTAL_ARCHIVE_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_COMPRESSED_BYTES = 100 * 1024 * 1024
MAX_MACRO_EXPAND_CHARS = 32768
MAX_PROTO_REGEX_LEN = 512
STREAM_CHUNK_BYTES = 65536
STREAM_OVERLAP_BYTES = 256

NEWCOMMAND_RE = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand)\*?\{\\([A-Za-z@]+)\}\s*(?:\[0\])?\s*\{([^{}]*)\}"
)
UNITTEST_SUITE_CLAIM_RE = re.compile(
    r"unittest\s+discover\b[^()\n]{0,120}?-s\s+([A-Za-z0-9_./-]+)[^()\n]{0,140}?\(\s*(\d+)\s*/\s*(\d+)\s*(?:passing|passed|tests?)\b",
    re.IGNORECASE,
)
SUITE_NAMED_CLAIM_RE = re.compile(
    r"(?:"
    r"(\d+)\s*/\s*(\d+)\s+(?:passing\s+|passed\s+|offline\s+|synthetic\s+|core\s+|unit\s+|regression\s+)*?([a-z][a-z0-9_-]*)\s+(?:unit\s+|regression\s+)?tests?\b"
    r"|([a-z][a-z0-9_-]*)\s+(?:unit\s+|regression\s+)?tests?\s*\(\s*(\d+)\s*/\s*(\d+)\s*(?:passing|passed|tests?)?\s*\)"
    r")",
    re.IGNORECASE,
)
EXPANDED_TO_RE = re.compile(r"subsequently\s+expanded\s+to\s+(\d+)\s+tests?", re.IGNORECASE)
README_TEST_BULLET_RE = re.compile(
    r"`((?:[A-Za-z0-9_./-]+/)?(?:test_[A-Za-z0-9_.-]+|[A-Za-z0-9_.-]+_test)\.py)`[^\n]*?`?(\d+)\s*/\s*(\d+)`?\s*(?:passing|passed|tests?)\b",
    re.IGNORECASE,
)
README_PY_CMD_RE = re.compile(
    r"(?:^|[\s`])python3?(?:\.\d+)?(?:\s+-[A-Za-z]+)*\s+([A-Za-z0-9_./-]+\.py)([^\n`]*)"
)
README_CLI_FILE_ARG_RE = re.compile(
    r"(?:^|[\s=])((?:\.{1,2}/)?[A-Za-z0-9_./-]+\.(?:json|csv|tsv|yaml|yml|txt|toml|py|md|sh|cfg|ini|pt|pth|npz))(?=$|[\s`.,;:])"
)
README_PIP_REQ_RE = re.compile(r"\bpip3?\s+install\b[^\n]*?-r\s+([A-Za-z0-9_./-]+\.txt)\b")
README_UNITTEST_DIR_RE = re.compile(r"\bunittest\s+discover\b[^\n]*?-s\s+([A-Za-z0-9_./-]+)\b")
README_LAYOUT_PATH_RE = re.compile(
    r"^\s*[-*]\s+`([A-Za-z0-9_./-]+(?:/[A-Za-z0-9_.-]+)*\.(?:py|json|txt|yaml|yml|toml|sh|md))`"
    r"(?:\s*(?:&|and)\s*`([A-Za-z0-9_./-]+(?:/[A-Za-z0-9_.-]+)*\.(?:py|json|txt|yaml|yml|toml|sh|md))`)?"
)
README_MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)\s]+)\)")


def _norm_archive_rel(raw_name: str) -> str:
    """Canonicalize relative archive path (collapsing `./` and `//`, preserving leading `/` or `..` if unsafe)."""
    s = raw_name.replace("\\", "/").strip()
    if not s:
        return ""
    if s.startswith("/") or re.match(r"^[A-Za-z]:/", s):
        return s.rstrip("/") or "/"
    norm = posixpath.normpath(s)
    if norm == ".":
        return ""
    return norm.rstrip("/")


def _is_unsafe_member_path(raw_name: str) -> bool:
    s = raw_name.replace("\\", "/")
    if s.startswith("/") or re.match(r"^[A-Za-z]:/", s):
        return True
    parts = [p for p in s.split("/") if p]
    return ".." in parts


def _looks_like_archive_bytes(rel: str, raw: bytes) -> str | None:
    """Detect archive/compressed container format by magic bytes (incl. prefixed ZIP) or suffix."""
    low = rel.lower()
    if raw[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return "zip"
    if len(raw) >= 262 and raw[257:262] == b"ustar":
        return "tar"
    if raw[:2] == b"\x1f\x8b":
        return "gz"
    if raw[:3] == b"BZh":
        return "bz2"
    if raw[:6] == b"\xfd7zXZ\x00":
        return "xz"
    # Detect prefixed ZIP containers anywhere in payload (not limited to first 4096 bytes, C8)
    if len(raw) >= 26 and b"PK\x03\x04" in raw and b"PK\x05\x06" in raw[-65560:]:
        try:
            if zipfile.is_zipfile(io.BytesIO(raw)):
                return "zip"
        except Exception:
            pass
    if low.endswith((".zip", ".npz", ".whl", ".egg")):
        return "zip"
    if low.endswith(".tar"):
        return "tar"
    if low.endswith((".tar.gz", ".tgz", ".gz")):
        return "gz"
    if low.endswith((".tar.bz2", ".bz2")):
        return "bz2"
    if low.endswith((".tar.xz", ".xz")):
        return "xz"
    return None


def _strip_single_root_prefix(file_paths: list[str]) -> str:
    """Infer a single wrapper directory strictly from normalized regular file paths."""
    tops: set[str] = set()
    for p in file_paths:
        parts = [seg for seg in pathlib.PurePosixPath(p).parts if seg not in ("", ".")]
        if not parts:
            continue
        if parts[0] == "__MACOSX" or parts[-1].startswith("._"):
            continue
        if len(parts) >= 2:
            tops.add(parts[0])
        else:
            return ""
    if len(tops) == 1:
        return next(iter(tops)) + "/"
    return ""


def _count_ast_test_functions(source_text: str) -> int:
    """Count top-level or class-method `def test_*` functions without executing code."""
    try:
        tree = ast.parse(source_text)
    except SyntaxError:
        return 0
    count = 0
    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test_"):
            count += 1
        elif isinstance(stmt, ast.ClassDef):
            for member in stmt.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)) and member.name.startswith("test_"):
                    count += 1
    return count


def _collect_macros(tex_files: list[pathlib.Path]) -> dict[str, str]:
    macros: dict[str, str] = {}
    for p in tex_files:
        for raw_ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            clean = strip_tex_comment(raw_ln)
            for m in NEWCOMMAND_RE.finditer(clean):
                macros[m.group(1)] = m.group(2).strip()
    return macros


def _detect_macro_cycles(macros: dict[str, str]) -> set[str]:
    """Return macro names participating in OR reaching any direct/mutual dependency cycle."""
    deps: dict[str, set[str]] = {}
    for name, body in macros.items():
        refs = set(re.findall(r"\\([A-Za-z@]+)", body)) & macros.keys()
        deps[name] = refs
    cyclic: set[str] = set()
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs(node: str, path: list[str]) -> bool:
        state[node] = 1
        path.append(node)
        reaches_cycle = False
        for nxt in deps.get(node, ()):
            st = state.get(nxt, 0)
            if st == 1:
                idx = path.index(nxt)
                cyclic.update(path[idx:])
                reaches_cycle = True
            elif st == 0:
                if dfs(nxt, path):
                    reaches_cycle = True
            elif nxt in cyclic:
                reaches_cycle = True
        path.pop()
        state[node] = 2
        if reaches_cycle:
            cyclic.add(node)
        return reaches_cycle

    for k in macros:
        if state.get(k, 0) == 0:
            dfs(k, [])
    return cyclic


def _expand_simple_macros(text: str, macros: dict[str, str]) -> tuple[str, bool]:
    """Expand zero-arg macros safely with transitive cycle detection and pre-allocation size cap."""
    if not macros:
        return text, False
    cyclic = _detect_macro_cycles(macros)
    for cname in cyclic:
        if re.search(r"\\" + re.escape(cname) + r"(?:\{\}|(?![A-Za-z@]))", text):
            return text[:MAX_MACRO_EXPAND_CHARS], True
    safe_macros = {k: v for k, v in macros.items() if k not in cyclic}
    if not safe_macros:
        return text, False
    out = text
    max_passes = 12
    for _ in range(max_passes):
        changed = False
        for name, val in safe_macros.items():
            if "\\" + name not in out:
                continue
            pat = re.compile(r"\\" + re.escape(name) + r"(?:\{\}|(?![A-Za-z@]))")
            matches = list(pat.finditer(out))
            if not matches:
                continue
            est_len = len(out) + sum(len(val) - (m.end() - m.start()) for m in matches)
            if est_len > MAX_MACRO_EXPAND_CHARS:
                return out[:MAX_MACRO_EXPAND_CHARS], True
            out = pat.sub(lambda _m, v=val: v, out)
            changed = True
        if not changed:
            return out, False
    # Still changing after max_passes -> treat as overflow / excessive chain depth (N1)
    for name in safe_macros:
        if re.search(r"\\" + re.escape(name) + r"(?:\{\}|(?![A-Za-z@]))", out):
            return out[:MAX_MACRO_EXPAND_CHARS], True
    return out, False


def _clean_tex_for_claim_scan(text: str, macros: dict[str, str]) -> tuple[str, bool]:
    txt, overflowed = _expand_simple_macros(text, macros)
    txt = txt.replace(r"\_", "_").replace(r"\allowbreak", "")
    for _ in range(3):
        nxt = re.sub(r"\\(?:texttt|textbf|textit|emph|mathrm|text)\{([^{}]*)\}", r"\1", txt)
        if nxt == txt:
            break
        txt = nxt
    return txt, overflowed


def _read_bounded_stream(
    fh: Any,
    *,
    loc: str,
    budget: dict[str, int],
    out_findings: list[Finding],
) -> bytes | None:
    """Read stream incrementally, requesting at most remaining_budget + 1 bytes per read."""
    chunks: list[bytes] = []
    entry_read = 0
    while True:
        rem_entry = MAX_ENTRY_BYTES - entry_read
        rem_total = MAX_TOTAL_ARCHIVE_BYTES - budget["bytes"]
        rem = min(rem_entry, rem_total)
        if rem < 0:
            out_findings.append(
                Finding("FAIL", "ANON.ARCHIVE_LIMIT", loc, 1, loc, "Archive member exceeded safe decompression byte cap; audit incomplete.")
            )
            return None
        to_read = min(STREAM_CHUNK_BYTES, rem + 1)
        chunk = fh.read(to_read)
        if not chunk:
            break
        entry_read += len(chunk)
        budget["bytes"] += len(chunk)
        if entry_read > MAX_ENTRY_BYTES or budget["bytes"] > MAX_TOTAL_ARCHIVE_BYTES:
            out_findings.append(
                Finding("FAIL", "ANON.ARCHIVE_LIMIT", loc, 1, loc, "Archive member exceeded safe decompression byte cap; audit incomplete.")
            )
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _scan_large_file_stream(path: pathlib.Path, full_loc: str, out_findings: list[Finding], budget: dict[str, int] | None = None) -> None:
    """Chunk-scan an oversized raw file with overlap; fail-closed on cache names, budget overflow, oversized README, or archives (M13)."""
    norm_name = _norm_archive_rel(path.name)
    if norm_name in CACHE_NAME_SET or norm_name.startswith("._") or norm_name.endswith((".pyc", ".pyo")):
        out_findings.append(
            Finding("FAIL", "ANON.CACHE", full_loc, 1, path.name, "Anonymous release bundle contains oversized bytecode/cache artifact.")
        )
    if pathlib.PurePosixPath(norm_name).name.lower() == "readme.md":
        out_findings.append(
            Finding("FAIL", "ANON.ARCHIVE_LIMIT", full_loc, 1, path.name, "Oversized README.md exceeds safe scan cap; README path audit incomplete.")
        )
    overlap = b""
    found_host = False
    try:
        fsize = path.stat().st_size
        if budget is not None:
            budget["bytes"] += fsize
            if budget["bytes"] > MAX_TOTAL_ARCHIVE_BYTES:
                out_findings.append(
                    Finding("FAIL", "ANON.ARCHIVE_LIMIT", full_loc, 1, path.name, "Bundle exceeded aggregate scan byte cap; audit incomplete.")
                )
        with path.open("rb") as fh:
            first = fh.read(STREAM_CHUNK_BYTES)
            if _looks_like_archive_bytes(path.name, first[:4096]) is not None:
                out_findings.append(
                    Finding(
                        "FAIL",
                        "ANON.ARCHIVE_LIMIT",
                        full_loc,
                        1,
                        path.name,
                        "Oversized compressed/archive file exceeds safe scan cap; audit incomplete.",
                    )
                )
                return
            chunk = first
            while chunk:
                buf = overlap + chunk
                if not found_host:
                    hit = _find_host_path_in_bytes(buf)
                    if hit:
                        out_findings.append(
                            Finding(
                                "FAIL",
                                "ANON.HOST_PATH",
                                full_loc,
                                1,
                                hit,
                                f"Byte-level host path or SSH remote leak detected inside large file ({hit}).",
                            )
                        )
                        found_host = True
                        break
                overlap = buf[-STREAM_OVERLAP_BYTES:]
                chunk = fh.read(STREAM_CHUNK_BYTES)
    except OSError as exc:
        out_findings.append(
            Finding("FAIL", "ANON.BUNDLE", full_loc, 1, full_loc, f"Failed to read bundle file: {exc}")
        )


def _scan_raw_container_bytes(raw_or_path: pathlib.Path | bytes, label: str, out_findings: list[Finding]) -> None:
    """Stream-scan raw container bytes (prefix, local headers, extra fields, >2MB trailing data) for host-path leaks (C8)."""
    overlap = b""
    try:
        if isinstance(raw_or_path, bytes):
            hit = _find_host_path_in_bytes(raw_or_path)
            if hit:
                out_findings.append(
                    Finding("FAIL", "ANON.HOST_PATH", f"{label}[raw]", 1, hit, f"Host path detected in raw archive container bytes ({hit}).")
                )
            return
        with raw_or_path.open("rb") as fh:
            while True:
                chunk = fh.read(STREAM_CHUNK_BYTES)
                if not chunk:
                    break
                buf = overlap + chunk
                hit = _find_host_path_in_bytes(buf)
                if hit:
                    out_findings.append(
                        Finding("FAIL", "ANON.HOST_PATH", f"{label}[raw]", 1, hit, f"Host path detected in raw archive container bytes ({hit}).")
                    )
                    return
                overlap = buf[-STREAM_OVERLAP_BYTES:]
    except OSError:
        return


def _scan_comment_bytes(label: str, raw: bytes, out_findings: list[Finding]) -> None:
    if not raw:
        return
    hit = _find_host_path_in_bytes(raw)
    if hit:
        out_findings.append(
            Finding("FAIL", "ANON.HOST_PATH", label, 1, hit, f"Host path detected in archive metadata/comment/trailing bytes ({hit}).")
        )


def _zip_eocd_preflight(raw_or_path: pathlib.Path | bytes, label: str, out_findings: list[Finding]) -> bool:
    """Inspect ZIP EOCD + actual Central Directory PK\\x01\\x02 count BEFORE allocating ZipInfo list (M14, C8)."""
    try:
        if isinstance(raw_or_path, pathlib.Path):
            fsize = raw_or_path.stat().st_size
            read_sz = min(fsize, 65536 + 22 + 4096)
            with raw_or_path.open("rb") as fh:
                fh.seek(max(0, fsize - read_sz))
                tail = fh.read(read_sz)
                eocd_file_base = max(0, fsize - read_sz)
        else:
            fsize = len(raw_or_path)
            read_sz = min(fsize, 65536 + 22 + 4096)
            tail = raw_or_path[fsize - read_sz :]
            eocd_file_base = fsize - read_sz
    except OSError:
        return True
    idx = tail.rfind(b"PK\x05\x06")
    if idx < 0 or idx + 22 > len(tail):
        return True
    _, _, _, _, total_entries, cd_size, cd_offset, comment_len = struct.unpack("<4sHHHHIIH", tail[idx : idx + 22])
    eocd_end = idx + 22 + comment_len
    if eocd_end < len(tail):
        _scan_comment_bytes(f"{label}[trailing]", tail[eocd_end:], out_findings)

    # Verify BOTH declared entry count AND actual Central Directory PK\x01\x02 header count (M14)
    actual_cd_count = 0
    if cd_size > 0 and cd_size <= MAX_ARCHIVE_COMPRESSED_BYTES:
        eocd_abs_pos = eocd_file_base + idx
        # Handle prefixed ZIPs where real CD sits at (eocd_abs_pos - cd_size)
        real_cd_start = max(0, eocd_abs_pos - cd_size) if (cd_offset + cd_size < eocd_abs_pos) else cd_offset
        try:
            if isinstance(raw_or_path, pathlib.Path):
                with raw_or_path.open("rb") as fh:
                    fh.seek(real_cd_start)
                    rem = cd_size
                    ov = b""
                    while rem > 0:
                        ch = fh.read(min(STREAM_CHUNK_BYTES, rem))
                        if not ch:
                            break
                        rem -= len(ch)
                        buf = ov + ch
                        actual_cd_count += buf.count(b"PK\x01\x02")
                        ov = buf[-3:]
                        if actual_cd_count > MAX_ARCHIVE_FILES:
                            break
            else:
                cd_slice = raw_or_path[real_cd_start : real_cd_start + cd_size]
                actual_cd_count = cd_slice.count(b"PK\x01\x02")
        except OSError:
            pass

    if total_entries > MAX_ARCHIVE_FILES or actual_cd_count > MAX_ARCHIVE_FILES:
        out_findings.append(
            Finding(
                "FAIL",
                "ANON.ARCHIVE_LIMIT",
                label,
                1,
                label,
                f"ZIP declares/contains {max(total_entries, actual_cd_count)} members exceeding {MAX_ARCHIVE_FILES} cap; rejected before metadata allocation.",
            )
        )
        return False
    return True


def _check_path_identity_conflicts(
    label: str,
    file_norms: set[str],
    dir_norms: set[str],
    out_findings: list[Finding],
) -> None:
    """Flag archive entries where the same normalized path is both a file and a directory (M16)."""
    implied_dirs = set(dir_norms)
    for fn in file_norms:
        parent = pathlib.PurePosixPath(fn).parent.as_posix()
        prev = ""
        while parent and parent not in (".", "/") and parent != prev:
            implied_dirs.add(parent)
            prev = parent
            parent = pathlib.PurePosixPath(parent).parent.as_posix()
    for conflict in sorted(file_norms & implied_dirs):
        out_findings.append(
            Finding(
                "FAIL",
                "ANON.BUNDLE",
                f"{label}:{conflict}",
                1,
                conflict,
                f"Conflicting archive identities: '{conflict}' appears as both a regular file and a directory.",
            )
        )


def _iter_archive_source(
    label: str,
    source: pathlib.Path | bytes,
    *,
    kind: str,
    depth: int,
    budget: dict[str, int],
    out_findings: list[Finding],
) -> list[tuple[str, bytes | None]]:
    """Safely stream-inspect .zip, .tar, or compressed .gz/.bz2/.xz streams with fail-closed error handling."""
    if depth > MAX_ARCHIVE_DEPTH:
        out_findings.append(
            Finding("FAIL", "ANON.ARCHIVE_LIMIT", label, 1, label, f"Nested archive exceeds max recursion depth {MAX_ARCHIVE_DEPTH}; audit incomplete.")
        )
        return []

    if isinstance(source, pathlib.Path):
        try:
            if source.stat().st_size > MAX_ARCHIVE_COMPRESSED_BYTES:
                out_findings.append(
                    Finding("FAIL", "ANON.ARCHIVE_LIMIT", label, 1, label, "Outer archive exceeds safe compressed size cap; audit incomplete.")
                )
                return []
        except OSError as exc:
            out_findings.append(Finding("FAIL", "ANON.BUNDLE", label, 1, label, f"Cannot stat archive: {exc}"))
            return []

    # Scan raw container bytes (prefix, local file-header extra fields, >2MB trailing data) for host-path leaks (C8)
    _scan_raw_container_bytes(source, label, out_findings)

    collected: list[tuple[str, bytes | None]] = []

    if kind in ("gz", "bz2", "xz"):
        try:
            if isinstance(source, pathlib.Path):
                raw_fh: Any = source.open("rb")
                close_raw = True
            else:
                raw_fh = io.BytesIO(source)
                close_raw = True
            try:
                if kind == "gz":
                    dfh: Any = gzip.GzipFile(fileobj=raw_fh, mode="rb")
                elif kind == "bz2":
                    dfh = bz2.BZ2File(raw_fh, mode="rb")
                else:
                    dfh = lzma.LZMAFile(raw_fh, mode="rb")
                with dfh:
                    decompressed = _read_bounded_stream(dfh, loc=label, budget=budget, out_findings=out_findings)
            finally:
                if close_raw:
                    raw_fh.close()
        except (EOFError, OSError, zlib.error, lzma.LZMAError) as exc:
            out_findings.append(
                Finding("FAIL", "ANON.BUNDLE", label, 1, label, f"Corrupt or truncated {kind} stream ({type(exc).__name__}: {exc}).")
            )
            return []
        if decompressed is None:
            return []
        inner_kind = _looks_like_archive_bytes(label, decompressed[:512])
        if inner_kind == "tar" or (len(decompressed) >= 512 and tarfile.is_tarfile(io.BytesIO(decompressed[:4096]))):
            return _iter_archive_source(label, decompressed, kind="tar", depth=depth, budget=budget, out_findings=out_findings)
        if inner_kind == "zip":
            return _iter_archive_source(label, decompressed, kind="zip", depth=depth + 1, budget=budget, out_findings=out_findings)
        # Single compressed data file (e.g., data/provenance.json.gz) -> return decompressed payload for scanning
        inner_name = re.sub(r"\.(?:gz|bz2|xz)$", "", label.split(":")[-1], flags=re.IGNORECASE) or "decompressed"
        return [(inner_name, decompressed)]

    if kind == "zip":
        if not _zip_eocd_preflight(source, label, out_findings):
            return []
        src_obj: Any = source if isinstance(source, pathlib.Path) else io.BytesIO(source)
        try:
            with zipfile.ZipFile(src_obj, "r") as zf:
                _scan_comment_bytes(f"{label}[comment]", zf.comment, out_findings)
                seen_norm: set[str] = set()
                dir_norms: set[str] = set()
                for zi in zf.infolist():
                    budget["files"] += 1
                    if budget["files"] > MAX_ARCHIVE_FILES:
                        out_findings.append(
                            Finding("FAIL", "ANON.ARCHIVE_LIMIT", label, 1, zi.filename, f"Archive exceeded {MAX_ARCHIVE_FILES} member cap; audit incomplete.")
                        )
                        break
                    _scan_comment_bytes(f"{label}:{zi.filename}[comment]", zi.comment, out_findings)
                    _scan_comment_bytes(f"{label}:{zi.filename}[extra]", zi.extra, out_findings)
                    norm_member = _norm_archive_rel(zi.filename)
                    is_symlink = ((zi.external_attr >> 16) & 0o170000) == 0o120000
                    if norm_member:
                        if zi.is_dir():
                            dir_norms.add(norm_member)
                        else:
                            if norm_member in seen_norm:
                                out_findings.append(
                                    Finding(
                                        "FAIL",
                                        "ANON.BUNDLE",
                                        f"{label}:{zi.filename}",
                                        1,
                                        zi.filename,
                                        f"Duplicate canonical ZIP member '{norm_member}' detected (can conceal leaked payloads).",
                                    )
                                )
                            seen_norm.add(norm_member)
                    with zf.open(zi, "r") as mf:
                        data = _read_bounded_stream(
                            mf,
                            loc=f"{label}:{zi.filename}",
                            budget=budget,
                            out_findings=out_findings,
                        )
                    if is_symlink:
                        link_str = (data or b"").decode("utf-8", errors="replace").strip()
                        out_findings.append(
                            Finding(
                                "FAIL",
                                "ANON.HOST_PATH" if _is_unsafe_member_path(link_str) else "ANON.BUNDLE",
                                f"{label}:{zi.filename}",
                                1,
                                link_str or zi.filename,
                                f"ZIP archive contains forbidden symlink entry ({zi.filename} -> {link_str}).",
                            )
                        )
                        if data is not None:
                            collected.append((zi.filename, data))
                        continue
                    if zi.is_dir():
                        if data:
                            out_findings.append(
                                Finding(
                                    "FAIL",
                                    "ANON.BUNDLE",
                                    f"{label}:{zi.filename}",
                                    1,
                                    zi.filename,
                                    f"ZIP directory entry '{zi.filename}' contains non-empty hidden payload ({len(data)} bytes).",
                                )
                            )
                            collected.append((zi.filename, data))
                        else:
                            collected.append((zi.filename, None))
                        continue
                    if data is not None:
                        collected.append((zi.filename, data))
                _check_path_identity_conflicts(label, seen_norm, dir_norms, out_findings)
        except (zipfile.BadZipFile, UnicodeDecodeError, RuntimeError, NotImplementedError, zlib.error, EOFError, OSError) as exc:
            out_findings.append(
                Finding("FAIL", "ANON.BUNDLE", label, 1, label, f"Corrupt, encrypted, or unreadable ZIP archive ({type(exc).__name__}: {exc}).")
            )
            return []
        return collected

    if kind == "tar":
        try:
            tf_ctx = tarfile.open(source, mode="r:*") if isinstance(source, pathlib.Path) else tarfile.open(fileobj=io.BytesIO(source), mode="r:*")
            seen_tar_norm: set[str] = set()
            tar_dir_norms: set[str] = set()
            end_offset = 0
            with tf_ctx as tf:
                if getattr(tf, "pax_headers", None):
                    for pk, pv in tf.pax_headers.items():
                        _scan_comment_bytes(f"{label}[pax:{pk}]", str(pv).encode("utf-8", errors="replace"), out_findings)
                for ti in tf:
                    budget["files"] += 1
                    if budget["files"] > MAX_ARCHIVE_FILES:
                        out_findings.append(
                            Finding("FAIL", "ANON.ARCHIVE_LIMIT", label, 1, ti.name, f"Tar archive exceeded {MAX_ARCHIVE_FILES} member cap; audit incomplete.")
                        )
                        break
                    if getattr(ti, "pax_headers", None):
                        for pk, pv in ti.pax_headers.items():
                            _scan_comment_bytes(f"{label}:{ti.name}[pax:{pk}]", str(pv).encode("utf-8", errors="replace"), out_findings)
                    norm_m = _norm_archive_rel(ti.name)
                    if ti.isdir():
                        if norm_m:
                            tar_dir_norms.add(norm_m)
                        collected.append((ti.name, None))
                        continue
                    if norm_m:
                        if norm_m in seen_tar_norm:
                            out_findings.append(
                                Finding(
                                    "FAIL",
                                    "ANON.BUNDLE",
                                    f"{label}:{ti.name}",
                                    1,
                                    ti.name,
                                    f"Duplicate canonical TAR member '{norm_m}' detected (can conceal leaked payloads).",
                                )
                            )
                        seen_tar_norm.add(norm_m)
                    if ti.issym() or ti.islnk():
                        out_findings.append(
                            Finding(
                                "FAIL",
                                "ANON.HOST_PATH" if _is_unsafe_member_path(ti.linkname) else "ANON.BUNDLE",
                                f"{label}:{ti.name}",
                                1,
                                ti.linkname,
                                f"Tar archive contains symlink/hardlink entry ({ti.name} -> {ti.linkname}).",
                            )
                        )
                        collected.append((ti.name, ti.linkname.encode("utf-8", errors="replace")))
                        continue
                    if not ti.isfile():
                        continue
                    fh = tf.extractfile(ti)
                    if fh is None:
                        collected.append((ti.name, b""))
                        continue
                    data = _read_bounded_stream(fh, loc=f"{label}:{ti.name}", budget=budget, out_findings=out_findings)
                    if data is not None:
                        collected.append((ti.name, data))
                end_offset = int(getattr(tf, "offset", 0) or 0)
            _check_path_identity_conflicts(label, seen_tar_norm, tar_dir_norms, out_findings)
            # Scan any trailing bytes appended after TAR end-of-archive zero blocks (C11)
            if isinstance(source, bytes) and end_offset < len(source):
                _scan_comment_bytes(f"{label}[trailing]", source[end_offset:], out_findings)
            elif isinstance(source, pathlib.Path) and source.suffix.lower() == ".tar":
                try:
                    fsize = source.stat().st_size
                    if end_offset < fsize:
                        with source.open("rb") as tfh:
                            tfh.seek(end_offset)
                            _scan_comment_bytes(f"{label}[trailing]", tfh.read(min(fsize - end_offset, 2 * 1024 * 1024)), out_findings)
                except OSError:
                    pass
        except (tarfile.TarError, UnicodeDecodeError, EOFError, zlib.error, lzma.LZMAError, OSError) as exc:
            out_findings.append(
                Finding("FAIL", "ANON.BUNDLE", label, 1, label, f"Corrupt or truncated TAR archive ({type(exc).__name__}: {exc}).")
            )
            return []
    return collected


def check_anon_bundle(
    bundle_path: pathlib.Path,
    tex_files: list[pathlib.Path] | None = None,
) -> list[Finding]:
    """Audit an anonymous code/data directory or archive for leaks, test-count drift, and README paths."""
    out: list[Finding] = []
    label = bundle_path.name
    if not bundle_path.exists():
        out.append(Finding("FAIL", "ANON.BUNDLE", str(bundle_path), 1, label, f"Anonymous bundle path not found: {bundle_path}"))
        return out

    budget = {"files": 0, "bytes": 0}
    entries: list[tuple[str, bytes | None]] = []
    if bundle_path.is_file():
        head = b""
        try:
            with bundle_path.open("rb") as fh:
                head = fh.read(512)
        except OSError as exc:
            out.append(Finding("FAIL", "ANON.BUNDLE", str(bundle_path), 1, label, f"Cannot read bundle file: {exc}"))
            return out
        kind = _looks_like_archive_bytes(bundle_path.name, head)
        if kind is not None:
            entries = _iter_archive_source(label, bundle_path, kind=kind, depth=0, budget=budget, out_findings=out)
        else:
            fsize = bundle_path.stat().st_size
            if fsize > MAX_ENTRY_BYTES:
                _scan_large_file_stream(bundle_path, label, out, budget)
            else:
                entries.append((bundle_path.name, bundle_path.read_bytes()))
    elif bundle_path.is_dir():
        def _walk_err(exc: OSError) -> None:
            out.append(Finding("FAIL", "ANON.BUNDLE", f"{label}:{getattr(exc, 'filename', '')}", 1, label, f"Unreadable directory during bundle scan: {exc}"))

        for root, dirs, files in os.walk(bundle_path, followlinks=False, onerror=_walk_err):
            dirs.sort()
            files.sort()
            root_p = pathlib.Path(root)
            for dname in list(dirs):
                dp = root_p / dname
                rel = dp.relative_to(bundle_path).as_posix()
                budget["files"] += 1
                if budget["files"] > MAX_ARCHIVE_FILES:
                    out.append(Finding("FAIL", "ANON.ARCHIVE_LIMIT", f"{label}:{rel}", 1, rel, f"Directory exceeded {MAX_ARCHIVE_FILES} entry cap."))
                    dirs.clear()
                    break
                if dp.is_symlink():
                    try:
                        link_target = os.readlink(dp)
                    except OSError:
                        link_target = ""
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.HOST_PATH" if _is_unsafe_member_path(link_target) else "ANON.BUNDLE",
                            f"{label}:{rel}",
                            1,
                            link_target or rel,
                            f"Symlinked directory inside anonymous bundle ({rel} -> {link_target}).",
                        )
                    )
                    entries.append((rel, link_target.encode("utf-8", errors="replace")))
                    dirs.remove(dname)
                else:
                    entries.append((rel, None))
            if budget["files"] > MAX_ARCHIVE_FILES:
                break
            for fn in files:
                fp = root_p / fn
                rel = fp.relative_to(bundle_path).as_posix()
                budget["files"] += 1
                if budget["files"] > MAX_ARCHIVE_FILES:
                    out.append(Finding("FAIL", "ANON.ARCHIVE_LIMIT", f"{label}:{rel}", 1, rel, f"Directory exceeded {MAX_ARCHIVE_FILES} entry cap."))
                    break
                if fp.is_symlink():
                    try:
                        link_target = os.readlink(fp)
                    except OSError:
                        link_target = ""
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.HOST_PATH" if _is_unsafe_member_path(link_target) else "ANON.BUNDLE",
                            f"{label}:{rel}",
                            1,
                            link_target or rel,
                            f"Symlink inside anonymous bundle ({rel} -> {link_target}).",
                        )
                    )
                    entries.append((rel, link_target.encode("utf-8", errors="replace")))
                    continue
                try:
                    fsize = fp.stat().st_size
                except OSError as exc:
                    out.append(Finding("FAIL", "ANON.BUNDLE", f"{label}:{rel}", 1, rel, f"Cannot stat bundle file: {exc}"))
                    continue
                if fsize > MAX_ENTRY_BYTES or (budget["bytes"] + fsize) > MAX_TOTAL_ARCHIVE_BYTES:
                    _scan_large_file_stream(fp, f"{label}:{rel}", out, budget)
                else:
                    try:
                        data = fp.read_bytes()
                    except OSError as exc:
                        out.append(Finding("FAIL", "ANON.BUNDLE", f"{label}:{rel}", 1, rel, f"Cannot read bundle file: {exc}"))
                        continue
                    budget["bytes"] += len(data)
                    entries.append((rel, data))
            if budget["files"] > MAX_ARCHIVE_FILES:
                break

    nested_archives_for_readme: list[tuple[str, list[tuple[str, bytes | None]]]] = []

    # 1. Byte-level cache, name, host-path, and recursive nested archive scan
    def scan_entries(prefix: str, items: list[tuple[str, bytes | None]], depth: int) -> None:
        for rel, raw in items:
            full_loc = f"{prefix}:{rel}" if prefix else rel
            norm_rel = _norm_archive_rel(rel)
            parts = pathlib.PurePosixPath(norm_rel).parts if norm_rel else ()
            base_name = parts[-1] if parts else ""
            if (
                any(seg in CACHE_NAME_SET for seg in parts)
                or base_name.startswith("._")
                or norm_rel.endswith((".pyc", ".pyo"))
            ):
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.CACHE",
                        full_loc,
                        1,
                        rel,
                        "Anonymous release bundle contains Python bytecode/VCS/OS cache artifact (can leak host paths).",
                    )
                )
            if _is_unsafe_member_path(rel):
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.HOST_PATH",
                        full_loc,
                        1,
                        rel,
                        f"Bundle member uses absolute or escaping path ({rel}).",
                    )
                )
            hit_name = _find_host_path_in_bytes(rel.encode("utf-8", errors="replace"))
            if hit_name:
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.HOST_PATH",
                        full_loc,
                        1,
                        hit_name,
                        f"Host path detected in bundle member name ({hit_name}).",
                    )
                )
            if raw is not None:
                hit = _find_host_path_in_bytes(raw)
                if hit:
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.HOST_PATH",
                            full_loc,
                            1,
                            hit,
                            f"Byte-level host path or SSH remote leak detected inside anonymous bundle ({hit}).",
                        )
                    )
                if b"\x00" not in raw[:2048] and len(raw) <= 2 * 1024 * 1024:
                    txt_view = raw.decode("utf-8", errors="ignore")
                    for um in CODE_HOST_URL_RE.finditer(txt_view):
                        u = um.group(0)
                        if not ANON_URL_ALLOW_RE.search(u):
                            out.append(
                                Finding(
                                    "WARN",
                                    "ANON.URL_REVIEW",
                                    full_loc,
                                    1,
                                    u[:80],
                                    f"Code-host URL inside anonymous bundle ({u[:80]}); confirm it is a third-party baseline and not the authors' repo.",
                                )
                            )
                            break
                nested_kind = _looks_like_archive_bytes(norm_rel, raw)
                if nested_kind is not None:
                    nested = _iter_archive_source(
                        full_loc,
                        raw,
                        kind=nested_kind,
                        depth=depth + 1,
                        budget=budget,
                        out_findings=out,
                    )
                    if nested:
                        nested_archives_for_readme.append((full_loc, nested))
                        scan_entries(full_loc, nested, depth + 1)

    scan_entries(label, entries, 0)

    def _build_bundle_index(
        raw_items: list[tuple[str, bytes | None]]
    ) -> tuple[dict[str, bytes], set[str], dict[str, int], dict[str, int]]:
        safe_e = [(rel, raw) for rel, raw in raw_items if not _is_unsafe_member_path(rel)]
        n_rels = [_norm_archive_rel(rel) for rel, raw in safe_e if raw is not None and _norm_archive_rel(rel)]
        s_pref = _strip_single_root_prefix(n_rels)
        n_files: dict[str, bytes] = {}
        n_dirs: set[str] = set()
        for rel, raw in safe_e:
            clean_rel = _norm_archive_rel(rel)
            if s_pref and clean_rel.startswith(s_pref):
                clean_rel = clean_rel[len(s_pref) :]
            if not clean_rel or clean_rel.startswith("/"):
                continue
            if raw is None:
                n_dirs.add(clean_rel)
            else:
                n_files[clean_rel] = raw
                parent = pathlib.PurePosixPath(clean_rel).parent.as_posix()
                prev_parent = ""
                while parent and parent not in (".", "/") and parent != prev_parent:
                    n_dirs.add(parent)
                    prev_parent = parent
                    parent = pathlib.PurePosixPath(parent).parent.as_posix()

        s_counts: dict[str, int] = collections.defaultdict(int)
        l_counts: dict[str, int] = collections.defaultdict(int)
        f_counts: dict[str, int] = {}
        for rel, raw in sorted(n_files.items()):
            p = pathlib.PurePosixPath(rel)
            if p.suffix == ".py" and (p.name.startswith("test_") or p.name.endswith("_test.py")):
                cnt = _count_ast_test_functions(raw.decode("utf-8", errors="replace"))
                f_counts[rel] = cnt
                if len(p.parts) == 1:
                    s_counts["root"] += cnt
                else:
                    dir_parts = p.parts[:-1]
                    for i in range(1, len(dir_parts) + 1):
                        s_counts["/".join(dir_parts[:i])] += cnt
                    if len(dir_parts) > 1:
                        l_counts[dir_parts[-1]] += cnt
        for k, v in l_counts.items():
            s_counts.setdefault(k, v)
        # A single top directory can itself be a named test suite.
        if s_pref and f_counts:
            s_counts.setdefault(s_pref.rstrip("/"), sum(f_counts.values()))
        return n_files, n_dirs, s_counts, f_counts

    norm_files, norm_dirs, suite_counts, file_test_counts = _build_bundle_index(entries)

    def _check_prose_test_claims(text: str, src_label: str, ln_no: int, cur_suite_counts: dict[str, int]) -> None:
        for m in UNITTEST_SUITE_CLAIM_RE.finditer(text):
            suite_key = _norm_archive_rel(m.group(1).strip())
            n_pass, n_tot = _safe_parse_int(m.group(2)), _safe_parse_int(m.group(3))
            if n_pass is None or n_tot is None:
                out.append(Finding("FAIL", "ANON.TEST_COUNT_DRIFT", src_label, ln_no, snippet(text, m.start(), m.end()), f"Implausible test count claim for suite '{suite_key}'."))
                continue
            actual = cur_suite_counts.get(suite_key)
            if actual is None:
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.TEST_COUNT_DRIFT",
                        src_label,
                        ln_no,
                        snippet(text, m.start(), m.end()),
                        f"Claims {n_pass}/{n_tot} tests for suite '{suite_key}', "
                        "but no matching test_*.py files were found in the anonymous bundle.",
                    )
                )
            elif n_pass > n_tot or n_tot != actual:
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.TEST_COUNT_DRIFT",
                        src_label,
                        ln_no,
                        snippet(text, m.start(), m.end()),
                        f"Claims {n_pass}/{n_tot} tests for suite '{suite_key}', "
                        f"but bundle AST contains {actual} `def test_*` method(s).",
                    )
                )
        for m in SUITE_NAMED_CLAIM_RE.finditer(text):
            if m.group(1) is not None:
                n_pass, n_tot, suite_name = _safe_parse_int(m.group(1)), _safe_parse_int(m.group(2)), m.group(3).lower()
            else:
                suite_name, n_pass, n_tot = m.group(4).lower(), _safe_parse_int(m.group(5)), _safe_parse_int(m.group(6))
            if n_pass is None or n_tot is None:
                out.append(Finding("FAIL", "ANON.TEST_COUNT_DRIFT", src_label, ln_no, snippet(text, m.start(), m.end()), f"Implausible test count claim for suite '{suite_name}'."))
                continue
            actual = cur_suite_counts.get(suite_name)
            if actual is None and suite_name in {"unit", "integration", "regression", "automated", "synthetic", "offline", "passing", "passed", "core", "all"}:
                continue  # A generic test description does not identify a suite.
            tail = text[m.end() : m.end() + 180]
            exp_m = EXPANDED_TO_RE.search(tail)
            if actual is None:
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.TEST_COUNT_DRIFT",
                        src_label,
                        ln_no,
                        snippet(text, m.start(), m.end()),
                        f"Claims tests for suite '{suite_name}', "
                        "but no matching test_*.py files were found in the anonymous bundle.",
                    )
                )
            elif exp_m:
                expanded_n = _safe_parse_int(exp_m.group(1))
                if expanded_n is None or expanded_n != actual:
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.TEST_COUNT_DRIFT",
                            src_label,
                            ln_no,
                            snippet(text, m.start(), m.end() + exp_m.end()),
                            f"Notes '{suite_name}' suite expanded to {exp_m.group(1)} tests, "
                            f"but bundle AST contains {actual} `def test_*` method(s).",
                        )
                    )
            elif n_pass > n_tot or n_tot != actual:
                out.append(
                    Finding(
                        "FAIL",
                        "ANON.TEST_COUNT_DRIFT",
                        src_label,
                        ln_no,
                        snippet(text, m.start(), m.end()),
                        f"Claims {n_pass}/{n_tot} tests for suite '{suite_name}', "
                        f"but bundle AST contains {actual} `def test_*` method(s).",
                    )
                )

    # 3. Cross-check manuscript test-count claims (comment-only lines are transparent, M19)
    if tex_files:
        macros = _collect_macros(tex_files)
        for tf in tex_files:
            raw_lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()
            paragraphs: list[tuple[int, str]] = []
            buf: list[str] = []
            start_ln = 1
            for idx, rln in enumerate(raw_lines, 1):
                if not rln.strip():
                    if buf:
                        paragraphs.append((start_ln, " ".join(buf)))
                        buf = []
                    continue
                cln = strip_tex_comment(rln).strip()
                if not cln:
                    # Comment-only line does NOT break a TeX paragraph!
                    continue
                if not buf:
                    start_ln = idx
                buf.append(cln)
            if buf:
                paragraphs.append((start_ln, " ".join(buf)))

            for p_ln, p_raw in paragraphs:
                para, macro_overflow = _clean_tex_for_claim_scan(p_raw, macros)
                if macro_overflow:
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.MACRO_OVERFLOW",
                            tf.name,
                            p_ln,
                            p_raw[:60],
                            f"Macro expansion hit cycle or exceeded safe {MAX_MACRO_EXPAND_CHARS}-char bound.",
                        )
                    )
                    continue
                _check_prose_test_claims(para, tf.name, p_ln, suite_counts)

    # 4. Inspect EVERY README.md inside the bundle AND inside nested archives strictly relative to its containing dir (M18)
    def _audit_readmes_for_tree(
        tree_label: str,
        t_files: dict[str, bytes],
        t_dirs: set[str],
        t_suite_counts: dict[str, int],
        t_file_counts: dict[str, int],
    ) -> None:
        readme_keys = sorted(k for k in t_files if pathlib.PurePosixPath(k).name.lower() == "readme.md")
        for readme_key in readme_keys:
            readme_parent = pathlib.PurePosixPath(readme_key).parent.as_posix()
            base_prefix = "" if readme_parent in ("", ".") else (readme_parent + "/")
            readme_text = t_files[readme_key].decode("utf-8", errors="replace")
            readme_lines = readme_text.splitlines()
            checked_paths: set[str] = set()

            def _resolve_strict_rel(raw_ref: str) -> str:
                s = raw_ref.replace("\\", "/").strip()
                if not s or s.startswith("/") or re.match(r"^[A-Za-z]:/", s):
                    return ""
                joined = (base_prefix + s) if base_prefix else s
                normed = posixpath.normpath(joined)
                return "" if normed == "." else normed.rstrip("/")

            def _check_rel_path(ref_path: str, ln_no: int, *, allow_dir: bool = False) -> None:
                raw_cand = ref_path.strip().rstrip(".,;:")
                if "#" in raw_cand:
                    raw_cand = raw_cand.split("#", 1)[0]
                if not raw_cand or raw_cand.startswith(("/", "http://", "https://", "mailto:")) or "*" in raw_cand:
                    return
                cand = _resolve_strict_rel(raw_cand)
                if not cand or cand in checked_paths:
                    return
                checked_paths.add(cand)
                exists = (cand in t_files) or (allow_dir and cand in t_dirs)
                if not exists:
                    out.append(
                        Finding(
                            "FAIL",
                            "ANON.README_PATH_MISSING",
                            f"{tree_label}:{readme_key}",
                            ln_no,
                            cand,
                            f"Bundle README references '{cand}' which does not exist relative to '{readme_key}'.",
                        )
                    )

            for idx, ln in enumerate(readme_lines, 1):
                _check_prose_test_claims(ln, f"{tree_label}:{readme_key}", idx, t_suite_counts)
                for tm in README_TEST_BULLET_RE.finditer(ln):
                    tf_rel = _resolve_strict_rel(tm.group(1))
                    n_pass, n_tot = _safe_parse_int(tm.group(2)), _safe_parse_int(tm.group(3))
                    actual = t_file_counts.get(tf_rel)
                    if n_pass is None or n_tot is None or actual is None or n_pass > n_tot or n_tot != actual:
                        out.append(
                            Finding(
                                "FAIL",
                                "ANON.TEST_COUNT_DRIFT",
                                f"{tree_label}:{readme_key}",
                                idx,
                                snippet(ln, tm.start(), tm.end()),
                                f"Bundle README claims {tm.group(2)}/{tm.group(3)} tests for '{tf_rel}', "
                                f"but AST contains {actual if actual is not None else 0} `def test_*` method(s).",
                            )
                        )
                for pm in README_PY_CMD_RE.finditer(ln):
                    _check_rel_path(pm.group(1), idx, allow_dir=False)
                    arg_tail = pm.group(2) or ""
                    for am in README_CLI_FILE_ARG_RE.finditer(arg_tail):
                        _check_rel_path(am.group(1), idx, allow_dir=False)
                for rm in README_PIP_REQ_RE.finditer(ln):
                    _check_rel_path(rm.group(1), idx, allow_dir=False)
                for um in README_UNITTEST_DIR_RE.finditer(ln):
                    sdir_rel = _resolve_strict_rel(um.group(1).strip())
                    if sdir_rel and sdir_rel not in t_dirs:
                        out.append(
                            Finding(
                                "FAIL",
                                "ANON.README_PATH_MISSING",
                                f"{tree_label}:{readme_key}",
                                idx,
                                sdir_rel,
                                f"Bundle README `unittest discover -s {um.group(1)}` references a directory missing from the bundle.",
                            )
                        )
                lm = README_LAYOUT_PATH_RE.match(ln)
                if lm:
                    _check_rel_path(lm.group(1), idx, allow_dir=False)
                    if lm.group(2):
                        _check_rel_path(lm.group(2), idx, allow_dir=False)
                for ml in README_MD_LINK_RE.finditer(ln):
                    link_tgt = ml.group(1).strip().split("#", 1)[0]
                    if link_tgt and not link_tgt.startswith(("http://", "https://", "mailto:")):
                        _check_rel_path(link_tgt, idx, allow_dir=True)

    _audit_readmes_for_tree(label, norm_files, norm_dirs, suite_counts, file_test_counts)
    for n_label, n_items in nested_archives_for_readme:
        nf, nd, ns, nfc = _build_bundle_index(n_items)
        _audit_readmes_for_tree(n_label, nf, nd, ns, nfc)

    return out


PROTO_VALID_SCHEMAS = frozenset({"protocol-spec-v1", "protocol-spec-v2"})
PROTO_ALLOWED_TOP_KEYS = frozenset({
    "schema",
    "description",
    "checks",
    "required_patterns",
    "forbidden_patterns",
    "code_bindings",
})
PROTO_ALLOWED_CHECK_KEYS = frozenset({
    "name",
    "description",
    "must_contain",
    "must_contain_regex",
    "must_not_contain",
    "must_not_contain_regex",
})
PROTO_ALLOWED_LEGACY_KEYS = frozenset({"pattern", "description", "name"})
PROTO_ALLOWED_CODE_BINDING_KEYS = frozenset({
    "name",
    "description",
    "file",
    "ast_const",
    "equals",
    "exact",
    "rel_tol",
    "abs_tol",
    "must_contain",
    "must_contain_regex",
    "must_not_contain",
    "must_not_contain_regex",
})


class _AstConstError(Exception):
    pass


class _AstSetValue:
    """Wrapper distinguishing unordered set/frozenset literals from ordered lists (Python hash/eq semantics)."""

    def __init__(self, items: list[Any]) -> None:
        dedup: list[Any] = []
        for it in items:
            # Match Python set deduplication (e.g. {1, True} -> {1}, {0, 0.0} -> {0})
            if not any(it == x and not (isinstance(it, (list, dict)) or isinstance(x, (list, dict))) for x in dedup):
                dedup.append(it)
        self.items = dedup


def _to_json_safe(val: Any) -> Any:
    if isinstance(val, _AstSetValue):
        return [_to_json_safe(x) for x in val.items]
    if isinstance(val, list):
        return [_to_json_safe(x) for x in val]
    if isinstance(val, dict):
        return {k: _to_json_safe(v) for k, v in val.items()}
    return val


def _eval_pure_ast_const(node: ast.AST) -> Any:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str, bool, type(None))):
        if isinstance(node.value, float) and not math.isfinite(node.value):
            raise _AstConstError("Non-finite float literal unsupported")
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        val = _eval_pure_ast_const(node.operand)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise _AstConstError("Unary +/- requires numeric literal")
        res_v = val if isinstance(node.op, ast.UAdd) else -val
        if isinstance(res_v, float) and not math.isfinite(res_v):
            raise _AstConstError("Non-finite float literal unsupported")
        return res_v
    if isinstance(node, (ast.Tuple, ast.List)):
        return [_eval_pure_ast_const(elt) for elt in node.elts]
    if isinstance(node, ast.Set):
        return _AstSetValue([_eval_pure_ast_const(elt) for elt in node.elts])
    if isinstance(node, ast.Dict):
        res: dict[str, Any] = {}
        for k, v in zip(node.keys, node.values):
            if k is None:
                raise _AstConstError("Dict unpacking unsupported")
            kv = _eval_pure_ast_const(k)
            if not isinstance(kv, str):
                raise _AstConstError("Dict keys must be strings")
            res[kv] = _eval_pure_ast_const(v)
        return res
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"frozenset", "set", "tuple", "list"}:
        if node.keywords:
            raise _AstConstError("Keyword args unsupported")
        if not node.args:
            return _AstSetValue([]) if node.func.id in {"frozenset", "set"} else []
        if len(node.args) == 1:
            inner = _eval_pure_ast_const(node.args[0])
            items = inner.items if isinstance(inner, _AstSetValue) else (inner if isinstance(inner, list) else None)
            if items is not None:
                return _AstSetValue(items) if node.func.id in {"frozenset", "set"} else list(items)
        raise _AstConstError("Unsupported collection constructor")
    raise _AstConstError(f"Unsupported AST node {type(node).__name__}")


def _root_name(expr: ast.AST) -> str | None:
    cur = expr
    while isinstance(cur, (ast.Subscript, ast.Attribute)):
        cur = cur.value
    return cur.id if isinstance(cur, ast.Name) else None


def _collect_mutated_names(node: ast.AST) -> set[str]:
    """Conservatively collect any variable written, deleted, nested-subscript-mutated, or called with any method."""
    names: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
            names.add(sub.id)
        elif isinstance(sub, ast.Subscript) and isinstance(sub.ctx, (ast.Store, ast.Del)):
            rn = _root_name(sub.value)
            if rn:
                names.add(rn)
        elif isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
            # Conservative: ANY method call on a module constant or nested subscript (e.g. NUM[0].append(2), NUM.pop())
            rn = _root_name(sub.func.value)
            if rn:
                names.add(rn)
    return names


def _extract_py_module_constants(py_path: pathlib.Path) -> dict[str, Any]:
    """Extract unambiguous module-level constants, invalidating reassigned or mutated names (including via aliases)."""
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    consts: dict[str, Any] = {}
    tainted: set[str] = set()
    # Map alias -> origin constant name(s) so mutating an alias invalidates the origin (N3: creating alias alone does NOT invalidate origin!)
    aliases: dict[str, set[str]] = collections.defaultdict(set)

    def _invalidate(names: set[str]) -> None:
        queue = list(names)
        visited: set[str] = set()
        while queue:
            nm = queue.pop()
            if nm in visited:
                continue
            visited.add(nm)
            tainted.add(nm)
            consts.pop(nm, None)
            for orig in aliases.get(nm, ()):
                if orig not in visited:
                    queue.append(orig)

    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            # Rebinding a module constant via def/class invalidates it (M17)
            _invalidate({stmt.name})
            continue
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            # Rebinding a module constant via import invalidates it (M17)
            for al in stmt.names:
                _invalidate({al.asname or al.name.split(".")[0]})
            continue
        if isinstance(stmt, ast.Assign):
            rhs_muts = _collect_mutated_names(stmt.value)
            if rhs_muts:
                _invalidate(rhs_muts)
            # Track aliases from BOTH `alias = NUM` AND `alias = NUM[0]` / `alias = NUM.attr` (M17)
            rhs_root = _root_name(stmt.value)
            if len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) and rhs_root is not None:
                dst_nm = stmt.targets[0].id
                aliases[dst_nm].add(rhs_root)
                aliases[dst_nm].update(aliases.get(rhs_root, ()))
                tainted.add(dst_nm)
                consts.pop(dst_nm, None)
                continue
            if len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                nm = stmt.targets[0].id
                if nm in consts or nm in tainted:
                    _invalidate({nm})
                    continue
                try:
                    consts[nm] = _eval_pure_ast_const(stmt.value)
                except _AstConstError:
                    _invalidate({nm})
            elif (
                len(stmt.targets) == 1
                and isinstance(stmt.targets[0], (ast.Tuple, ast.List))
                and all(isinstance(t, ast.Name) for t in stmt.targets[0].elts)
            ):
                target_names = [t.id for t in stmt.targets[0].elts if isinstance(t, ast.Name)]
                try:
                    rhs = _eval_pure_ast_const(stmt.value)
                    if isinstance(rhs, list) and len(rhs) == len(target_names):
                        for nm, val in zip(target_names, rhs):
                            if nm in consts or nm in tainted:
                                _invalidate({nm})
                            else:
                                consts[nm] = val
                    else:
                        _invalidate(set(target_names))
                except _AstConstError:
                    _invalidate(set(target_names))
            else:
                _invalidate(_collect_mutated_names(stmt))
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            nm = stmt.target.id
            if stmt.value is None:
                continue
            rhs_muts = _collect_mutated_names(stmt.value)
            if rhs_muts:
                _invalidate(rhs_muts)
            if isinstance(stmt.value, ast.Name):
                aliases[nm].add(stmt.value.id)
                aliases[nm].update(aliases.get(stmt.value.id, ()))
                tainted.add(nm)
                consts.pop(nm, None)
                continue
            if nm in consts or nm in tainted:
                _invalidate({nm})
                continue
            try:
                consts[nm] = _eval_pure_ast_const(stmt.value)
            except _AstConstError:
                _invalidate({nm})
        else:
            _invalidate(_collect_mutated_names(stmt))

    return consts


def _strip_python_comments_and_strings(src_text: str) -> str | None:
    """Strip Python # comments AND string/f-string literal contents so comments/docstrings/note strings cannot satisfy code bindings (M18, M22).

    Returns None on SyntaxError or TokenError (fails closed; never falls back to raw source).
    """
    try:
        ast.parse(src_text)
    except SyntaxError:
        return None
    fstr_toks = {
        getattr(tokenize, name)
        for name in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END")
        if hasattr(tokenize, name)
    }
    try:
        out: list[str] = []
        last_line = 1
        last_col = 0
        for tok in tokenize.generate_tokens(io.StringIO(src_text).readline):
            if tok.type == tokenize.COMMENT:
                continue
            sline, scol = tok.start
            if sline > last_line:
                out.append("\n" * (sline - last_line))
                last_col = 0
            if scol > last_col:
                out.append(" " * (scol - last_col))
            if tok.type == tokenize.STRING or tok.type in fstr_toks:
                out.append('""')
            else:
                out.append(tok.string)
            last_line, last_col = tok.end
        return "".join(out)
    except (tokenize.TokenError, IndentationError):
        return None


def _validate_tolerance(
    raw: Any,
    field: str,
    ctx: str,
    spec_name: str,
    out: list[Finding],
    *,
    max_val: float | None = None,
) -> float | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` must be a finite non-negative number (not bool/str/null)."))
        return None
    try:
        fval = float(raw)
    except OverflowError:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` overflows finite float range."))
        return None
    if not math.isfinite(fval) or fval < 0.0:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` must be finite and >= 0 (got {raw!r})."))
        return None
    if max_val is not None and fval > max_val:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` ({fval}) exceeds safe cap {max_val}."))
        return None
    return fval


def _proto_values_equal(
    actual: Any,
    expected: Any,
    *,
    rel_tol: float = 1e-12,
    abs_tol: float = 0.0,
    exact: bool = False,
) -> bool:
    if isinstance(actual, _AstSetValue):
        if not isinstance(expected, list):
            return False
        exp_dedup: list[Any] = []
        for e in expected:
            if not any(type(e) is type(x) and e == x for x in exp_dedup):
                exp_dedup.append(e)
        if len(actual.items) != len(exp_dedup):
            return False
        used = [False] * len(exp_dedup)
        for a in actual.items:
            matched = False
            for idx_e, e in enumerate(exp_dedup):
                if not used[idx_e] and _proto_values_equal(a, e, rel_tol=rel_tol, abs_tol=abs_tol, exact=exact):
                    used[idx_e] = True
                    matched = True
                    break
            if not matched:
                return False
        return True
    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected
    if type(actual) is int and type(expected) is int:
        # Exact integer equality unless explicit abs_tol > 0
        if exact or abs_tol == 0.0:
            return actual == expected
        return abs(actual - expected) <= abs_tol
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        if exact:
            if type(actual) is float and type(expected) is float:
                if math.isnan(actual) or math.isnan(expected):
                    return False
                return struct.pack(">d", actual) == struct.pack(">d", expected)
            # Mixed int and float in exact mode: compare exact numeric value & preserve signed zero (-0.0 != 0, M23)
            if isinstance(actual, float):
                if math.isnan(actual) or math.isinf(actual):
                    return False
                if actual == 0.0 and math.copysign(1.0, actual) < 0:
                    return False
            if isinstance(expected, float):
                if math.isnan(expected) or math.isinf(expected):
                    return False
                if expected == 0.0 and math.copysign(1.0, expected) < 0:
                    return False
            return Decimal(actual) == Decimal(expected)
        try:
            fa, fe = float(actual), float(expected)
        except OverflowError:
            return False
        if math.isnan(fa) or math.isnan(fe):
            return False
        return math.isclose(fa, fe, rel_tol=rel_tol, abs_tol=abs_tol)
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            _proto_values_equal(a, e, rel_tol=rel_tol, abs_tol=abs_tol, exact=exact) for a, e in zip(actual, expected)
        )
    if isinstance(actual, dict) and isinstance(expected, dict):
        return set(actual.keys()) == set(expected.keys()) and all(
            _proto_values_equal(actual[k], expected[k], rel_tol=rel_tol, abs_tol=abs_tol, exact=exact) for k in actual
        )
    return type(actual) is type(expected) and actual == expected


def _as_nonempty_str_list(val: Any, field: str, ctx: str, spec_name: str, out: list[Finding]) -> list[str] | None:
    if isinstance(val, str):
        if not val.strip():
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` must not be empty."))
            return None
        return [val]
    if isinstance(val, list):
        if not val:
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` list must not be empty."))
            return None
        res: list[str] = []
        for idx, elt in enumerate(val):
            if not isinstance(elt, str) or not elt.strip():
                out.append(
                    Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}[{idx}]` must be a non-empty string.")
                )
                return None
            res.append(elt)
        return res
    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, field, f"{ctx}: `{field}` must be a string or list of strings."))
    return None


def _has_redos_risk(pat: str) -> bool:
    """Detect catastrophic backtracking (nested quantifiers or overlapping alternation under quantifier) while avoiding false positives on escaped literals or delimiter-separated tokens."""
    # Strip escaped characters and [...] char classes cleanly
    cleaned: list[str] = []
    i = 0
    n = len(pat)
    in_cc = False
    while i < n:
        ch = pat[i]
        if ch == "\\" and i + 1 < n:
            cleaned.append("\x01")
            i += 2
            continue
        if in_cc:
            if ch == "]":
                in_cc = False
                cleaned.append("\x02")
            i += 1
            continue
        if ch == "[":
            in_cc = True
            i += 1
            continue
        cleaned.append(ch)
        i += 1
    s = "".join(cleaned)

    # Walk balanced parentheses to inspect any group followed by an unbounded/high quantifier (*, +, {m,})
    stack: list[int] = []
    for idx, ch in enumerate(s):
        if ch == "(":
            stack.append(idx)
        elif ch == ")" and stack:
            start = stack.pop()
            # Check if followed by quantifier
            nxt = s[idx + 1 :]
            has_outer_q = bool(re.match(r"^(?:[+*]|\{\d*,\d*\})", nxt))
            if not has_outer_q:
                continue
            body = s[start + 1 : idx]
            # Strip non-capturing prefix (?:, (?=, etc.
            if body.startswith("?"):
                body = re.sub(r"^\?(?:[:=!]|<[=!])", "", body)
            # 1. Overlapping alternation inside quantified group, e.g. (a|aa)+ or (.|a)+, while allowing linear ^(?:ab|ac)+$ (N2)
            if "|" in body:
                alts = body.split("|")
                if any(a == "" for a in alts):
                    return True
                for ia, a in enumerate(alts):
                    for b in alts[ia + 1 :]:
                        if a == b or a.startswith(b) or b.startswith(a):
                            return True
                        if any(ch in ".\x01\x02+*?" for ch in a) or any(ch in ".\x01\x02+*?" for ch in b):
                            if a[0] == b[0] or a[0] in ".\x01\x02" or b[0] in ".\x01\x02":
                                return True
            # 2. Any unescaped nested quantifier inside a quantified group has backtracking risk (M19 + Carbon M2)
            if re.search(r"[+*]|\{\d*,\d*\}", body):
                return True
    return False


class _RegexTimeoutError(Exception):
    pass


def _bounded_regex_search(rx: re.Pattern[str], text: str, timeout_sec: float = 0.35) -> re.Match[str] | None:
    """Execute regex search with a hard POSIX timer guard so pathological patterns cannot hang (M24)."""
    if hasattr(signal, "setitimer") and hasattr(signal, "SIGALRM"):
        def _handler(_signum: int, _frame: Any) -> None:
            raise _RegexTimeoutError("regex execution timed out")

        try:
            old_handler = signal.signal(signal.SIGALRM, _handler)
            signal.setitimer(signal.ITIMER_REAL, timeout_sec)
            try:
                return rx.search(text)
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0.0)
                signal.signal(signal.SIGALRM, old_handler)
        except ValueError:
            return rx.search(text)
    return rx.search(text)


def _compile_safe_proto_regex(pat: str, ctx: str, spec_name: str, out: list[Finding], *, is_required: bool) -> re.Pattern[str] | None:
    if len(pat) > MAX_PROTO_REGEX_LEN:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, pat[:60], f"{ctx}: regex exceeds {MAX_PROTO_REGEX_LEN}-char cap."))
        return None
    if not is_required and re.fullmatch(r"\(\?![^)]*\)", pat.strip()):
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, pat[:60], f"{ctx}: vacuous impossible forbidden regex '{pat}'."))
        return None
    if _has_redos_risk(pat):
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, pat[:60], f"{ctx}: regex has catastrophic backtracking risk: '{pat[:60]}'."))
        return None
    try:
        rx = re.compile(pat)
    except (re.error, OverflowError) as exc:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, pat[:60], f"{ctx}: invalid regex '{pat[:60]}': {exc}"))
        return None
    if is_required and rx.search("") is not None:
        out.append(
            Finding(
                "FAIL",
                "PROTO.SCHEMA",
                spec_name,
                1,
                pat[:60],
                f"{ctx}: vacuous required regex '{pat}' matches the empty string.",
            )
        )
        return None
    return rx


def _strip_tex_macro_definitions(text: str) -> str:
    """Remove \\newcommand/\\renewcommand/\\providecommand/\\def definitions (including nested braces & params, M15 + Carbon M1)."""
    out: list[str] = []
    pos = 0
    n = len(text)
    pat = re.compile(r"\\(?:newcommand|renewcommand|providecommand)\*?|\\def\b")
    while pos < n:
        m = pat.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        i = m.end()
        if m.group(0).startswith("\\def"):
            # Skip \macro name and parameter text until first `{`, then skip balanced `{...}` body
            while i < n and text[i] != "{":
                i += 1
        else:
            # Skip whitespace + macro name `{ \foo }` or `\foo`
            while i < n and text[i].isspace():
                i += 1
            if i < n and text[i] == "{":
                depth = 1
                i += 1
                while i < n and depth > 0:
                    if text[i] == "{":
                        depth += 1
                    elif text[i] == "}":
                        depth -= 1
                    i += 1
            elif i < n and text[i] == "\\":
                i += 1
                while i < n and (text[i].isalpha() or text[i] == "@"):
                    i += 1
            # Skip up to two optional `[...]` (arg count and default)
            for _ in range(2):
                while i < n and text[i].isspace():
                    i += 1
                if i < n and text[i] == "[":
                    depth_b = 1
                    i += 1
                    while i < n and depth_b > 0:
                        if text[i] == "[":
                            depth_b += 1
                        elif text[i] == "]":
                            depth_b -= 1
                        i += 1
            while i < n and text[i].isspace():
                i += 1
        if i < n and text[i] == "{":
            depth = 1
            i += 1
            while i < n and depth > 0:
                if text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
        # Preserve line count with newlines
        out.append("\n" * text[m.start() : i].count("\n"))
        pos = i
    return "".join(out)


def _fold_tex_comment_continuations(raw_lines: list[str], macros: dict[str, str] | None = None) -> tuple[list[str], str]:
    """Strip TeX comments, inactive \\iffalse branches, \\end{document} tail, and macro definitions; expand zero-arg macros in active prose (M15 + Carbon M1)."""
    clean_lines = _strip_inactive_tex_blocks([strip_tex_comment(ln) for ln in raw_lines])
    no_defs = _strip_tex_macro_definitions("\n".join(clean_lines))
    prose_lines = no_defs.splitlines()
    if len(prose_lines) < len(raw_lines):
        prose_lines.extend([""] * (len(raw_lines) - len(prose_lines)))
    if macros:
        expanded_lines: list[str] = []
        for pln in prose_lines:
            if pln:
                exp_ln, _ = _expand_simple_macros(pln, macros)
                expanded_lines.append(exp_ln)
            else:
                expanded_lines.append("")
        prose_lines = expanded_lines
    folded_parts: list[str] = []
    prev_comment = False
    for raw_ln, cln in zip(raw_lines, prose_lines):
        if prev_comment:
            folded_parts.append(cln.lstrip(" \t"))
        else:
            if folded_parts:
                folded_parts.append("\n")
            folded_parts.append(cln)
        prev_comment = _line_ends_with_tex_comment(raw_ln) and (bool(cln) or prev_comment)
    return prose_lines, "".join(folded_parts)


def check_protocol_spec(
    tex_files: list[pathlib.Path],
    spec_path: pathlib.Path,
    *,
    code_only: bool = False,
) -> tuple[list[Finding], int, int, int]:
    """Strictly validate and enforce code-exported protocol specs against manuscript prose and Python sources.

    Returns (findings, total_assertions, prose_assertions, code_assertions).
    """
    out: list[Finding] = []
    spec_name = spec_path.name
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, spec_name, f"Malformed protocol spec JSON: {exc}"))
        return out, 0, 0, 0

    if not isinstance(spec, dict):
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, spec_name, "Protocol spec root must be a JSON object."))
        return out, 0, 0, 0
    if code_only:
        spec = {k: v for k, v in spec.items() if k not in {"checks", "required_patterns", "forbidden_patterns"}}

    unknown_top = sorted(set(spec.keys()) - PROTO_ALLOWED_TOP_KEYS)
    if unknown_top:
        out.append(
            Finding(
                "FAIL",
                "PROTO.SCHEMA",
                spec_name,
                1,
                unknown_top[0],
                f"Unknown top-level key(s) in protocol spec: {', '.join(unknown_top)}.",
            )
        )
    uses_v1_keys = "checks" in spec or "code_bindings" in spec
    if "schema" in spec:
        if not isinstance(spec["schema"], str) or spec["schema"] not in PROTO_VALID_SCHEMAS:
            out.append(
                Finding(
                    "FAIL",
                    "PROTO.SCHEMA",
                    spec_name,
                    1,
                    str(spec["schema"])[:40],
                    f"Unsupported protocol spec `schema` ({spec['schema']!r}); expected one of {sorted(PROTO_VALID_SCHEMAS)}.",
                )
            )
    elif uses_v1_keys:
        out.append(
            Finding(
                "FAIL",
                "PROTO.SCHEMA",
                spec_name,
                1,
                "schema",
                f"Protocol spec using `checks` or `code_bindings` must declare `schema` in {sorted(PROTO_VALID_SCHEMAS)}.",
            )
        )
    if "description" in spec and not isinstance(spec["description"], str):
        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, "description", "Protocol spec `description` must be a string."))

    proto_macros = _collect_macros(tex_files) if tex_files else {}
    cleaned_by_file: list[tuple[pathlib.Path, list[str], str]] = []
    for p in tex_files:
        raw_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        clean_lines, folded = _fold_tex_comment_continuations(raw_lines, macros=proto_macros)
        cleaned_by_file.append((p, clean_lines, folded))

    combined = "\n".join(folded for _, _, folded in cleaned_by_file)
    combined_norm_ws = re.sub(r"\s+", " ", combined)
    prose_assertions = 0
    code_assertions = 0

    def _literal_present(needle: str) -> bool:
        if needle in combined:
            return True
        if any(ch.isspace() for ch in needle):
            return re.sub(r"\s+", " ", needle) in combined_norm_ws
        return False

    def _consuming_regex_match(rx: re.Pattern[str], text: str) -> bool:
        try:
            m = _bounded_regex_search(rx, text)
        except _RegexTimeoutError:
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, rx.pattern[:60], f"Regex '{rx.pattern[:60]}' exceeded execution time budget."))
            return False
        return m is not None and len(m.group(0)) > 0

    def _find_forbidden_literal(needle: str, desc: str) -> None:
        hit_line = False
        for p, clean_lines, _ in cleaned_by_file:
            for idx, ln in enumerate(clean_lines, 1):
                pos = ln.find(needle)
                if pos >= 0:
                    hit_line = True
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.MISMATCH",
                            p.name,
                            idx,
                            snippet(ln, pos, pos + len(needle)),
                            f"Prose contradicts protocol spec ({desc}).",
                        )
                    )
        if not hit_line:
            if needle in combined or (any(ch.isspace() for ch in needle) and re.sub(r"\s+", " ", needle) in combined_norm_ws):
                out.append(
                    Finding(
                        "FAIL",
                        "PROTO.MISMATCH",
                        tex_files[0].name if tex_files else spec_name,
                        1,
                        needle[:60],
                        f"Prose contradicts protocol spec across line break/continuation ({desc}).",
                    )
                )

    def _find_forbidden_regex(rx: re.Pattern[str], pat: str, desc: str) -> None:
        hit_line = False
        try:
            for p, clean_lines, _ in cleaned_by_file:
                for idx, ln in enumerate(clean_lines, 1):
                    m = _bounded_regex_search(rx, ln)
                    if m:
                        hit_line = True
                        out.append(
                            Finding(
                                "FAIL",
                                "PROTO.MISMATCH",
                                p.name,
                                idx,
                                snippet(ln, m.start(), m.end()),
                                f"Prose contradicts protocol spec ({desc}).",
                            )
                        )
            if not hit_line:
                m_all = _bounded_regex_search(rx, combined) or _bounded_regex_search(rx, combined_norm_ws)
                if m_all:
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.MISMATCH",
                            tex_files[0].name if tex_files else spec_name,
                            1,
                            m_all.group(0)[:60] or pat[:60],
                            f"Prose contradicts protocol spec across lines ({desc}).",
                        )
                    )
        except _RegexTimeoutError:
            out.append(
                Finding(
                    "FAIL",
                    "PROTO.SCHEMA",
                    spec_name,
                    1,
                    pat[:60],
                    f"Forbidden regex '{pat[:60]}' exceeded execution time budget ({desc}).",
                )
            )

    # 1. protocol-spec-v1/v2 `checks` entries
    if "checks" in spec:
        checks = spec["checks"]
        if not isinstance(checks, list):
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, "checks", "`checks` must be a JSON list."))
        else:
            for idx, item in enumerate(checks, 1):
                ctx = f"checks[{idx}]"
                if not isinstance(item, dict):
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, ctx, f"{ctx} must be a JSON object."))
                    continue
                unk = sorted(set(item.keys()) - PROTO_ALLOWED_CHECK_KEYS)
                if unk:
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, unk[0], f"{ctx} has unknown key(s): {', '.join(unk)}."))
                desc = str(item.get("name") or item.get("description") or ctx)
                item_assertions = 0

                if "must_contain" in item:
                    needles = _as_nonempty_str_list(item["must_contain"], "must_contain", ctx, spec_name, out)
                    if needles is not None:
                        for needle in needles:
                            item_assertions += 1
                            if not _literal_present(needle):
                                out.append(
                                    Finding(
                                        "FAIL",
                                        "PROTO.MISSING",
                                        spec_name,
                                        1,
                                        needle[:60],
                                        f"Required protocol invariant not found in manuscript ({desc}).",
                                    )
                                )
                if "must_contain_regex" in item:
                    pats = _as_nonempty_str_list(item["must_contain_regex"], "must_contain_regex", ctx, spec_name, out)
                    if pats is not None:
                        for pat in pats:
                            rx = _compile_safe_proto_regex(pat, ctx, spec_name, out, is_required=True)
                            if rx is None:
                                continue
                            item_assertions += 1
                            if not (_consuming_regex_match(rx, combined) or _consuming_regex_match(rx, combined_norm_ws)):
                                out.append(
                                    Finding(
                                        "FAIL",
                                        "PROTO.MISSING",
                                        spec_name,
                                        1,
                                        pat[:60],
                                        f"Required protocol regex invariant did not match non-empty text in manuscript ({desc}).",
                                    )
                                )
                if "must_not_contain" in item:
                    needles = _as_nonempty_str_list(item["must_not_contain"], "must_not_contain", ctx, spec_name, out)
                    if needles is not None:
                        for needle in needles:
                            item_assertions += 1
                            _find_forbidden_literal(needle, desc)
                if "must_not_contain_regex" in item:
                    pats = _as_nonempty_str_list(item["must_not_contain_regex"], "must_not_contain_regex", ctx, spec_name, out)
                    if pats is not None:
                        for pat in pats:
                            rx = _compile_safe_proto_regex(pat, ctx, spec_name, out, is_required=False)
                            if rx is None:
                                continue
                            item_assertions += 1
                            _find_forbidden_regex(rx, pat, desc)

                if item_assertions == 0:
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.EMPTY",
                            spec_name,
                            1,
                            desc[:60],
                            f"{ctx} ({desc}) evaluated 0 assertions; add must_contain/must_contain_regex/must_not_contain/must_not_contain_regex.",
                        )
                    )
                prose_assertions += item_assertions

    # 2. Legacy `required_patterns` / `forbidden_patterns`
    for list_key, is_required in (("required_patterns", True), ("forbidden_patterns", False)):
        if list_key not in spec:
            continue
        items = spec[list_key]
        if not isinstance(items, list):
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, list_key, f"`{list_key}` must be a JSON list."))
            continue
        for idx, item in enumerate(items, 1):
            ctx = f"{list_key}[{idx}]"
            if isinstance(item, dict):
                unk = sorted(set(item.keys()) - PROTO_ALLOWED_LEGACY_KEYS)
                if unk:
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, unk[0], f"{ctx} has unknown key(s): {', '.join(unk)}."))
                pat = item.get("pattern")
                desc = str(item.get("description") or item.get("name") or pat or ctx)
            elif isinstance(item, str):
                pat = item
                desc = item
            else:
                out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, ctx, f"{ctx} must be a string or object."))
                continue
            if not isinstance(pat, str) or not pat.strip():
                out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, ctx, f"{ctx} has empty or non-string `pattern`."))
                continue
            rx = _compile_safe_proto_regex(pat, ctx, spec_name, out, is_required=is_required)
            if rx is None:
                continue
            prose_assertions += 1
            if is_required:
                if not (_consuming_regex_match(rx, combined) or _consuming_regex_match(rx, combined_norm_ws)):
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.MISSING",
                            spec_name,
                            1,
                            pat[:60],
                            f"Required code-exported protocol invariant not found in manuscript: {desc}",
                        )
                    )
            else:
                _find_forbidden_regex(rx, pat, desc)

    # 3. Code-to-Spec Python source bindings (`code_bindings`, zero code execution)
    if "code_bindings" in spec:
        bindings = spec["code_bindings"]
        if not isinstance(bindings, list):
            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, "code_bindings", "`code_bindings` must be a JSON list."))
        else:
            py_const_cache: dict[pathlib.Path, dict[str, Any] | None] = {}
            py_code_cache: dict[pathlib.Path, str] = {}
            for idx, item in enumerate(bindings, 1):
                ctx = f"code_bindings[{idx}]"
                if not isinstance(item, dict):
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, ctx, f"{ctx} must be a JSON object."))
                    continue
                unk = sorted(set(item.keys()) - PROTO_ALLOWED_CODE_BINDING_KEYS)
                if unk:
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, unk[0], f"{ctx} has unknown key(s): {', '.join(unk)}."))
                file_raw = item.get("file")
                desc = str(item.get("name") or item.get("description") or ctx)
                if not isinstance(file_raw, str) or not file_raw.strip():
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, ctx, f"{ctx} requires a non-empty `file` path."))
                    continue
                if "\x00" in file_raw or file_raw != file_raw.strip():
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, file_raw[:60], f"{ctx}: `file` path must not contain NUL bytes or leading/trailing whitespace."))
                    continue
                if os.path.isabs(file_raw) or re.match(r"^[A-Za-z]:[/\\]", file_raw):
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, file_raw[:60], f"{ctx}: `file` must be a relative path (got absolute '{file_raw}')."))
                    continue
                try:
                    target = (spec_path.parent / file_raw).resolve()
                except (OSError, ValueError) as exc:
                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, file_raw[:60], f"{ctx}: invalid `file` path '{file_raw}': {exc}"))
                    continue
                ALLOWED_CODE_BINDING_EXTS = {
                    ".py", ".sh", ".bash", ".zsh", ".c", ".cc", ".cpp", ".h", ".hpp",
                    ".rs", ".go", ".js", ".ts", ".java", ".kt", ".swift", ".lean", ".cu", ".cuh", ".sql", ".jl", ".r", ".m",
                }
                if target.suffix.lower() not in ALLOWED_CODE_BINDING_EXTS:
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.SCHEMA",
                            spec_name,
                            1,
                            file_raw[:60],
                            f"{ctx}: `code_bindings` must target executable source code (got non-code extension '{target.suffix or '<none>'}').",
                        )
                    )
                    continue
                item_assertions = 0
                if not target.is_file():
                    item_assertions += 1
                    code_assertions += 1
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.CODE_DRIFT",
                            spec_name,
                            1,
                            file_raw,
                            f"Code binding target file not found: {file_raw} ({desc}).",
                        )
                    )
                    continue

                if target not in py_code_cache:
                    try:
                        raw_py = target.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError) as exc:
                        out.append(Finding("FAIL", "PROTO.CODE_DRIFT", target.name, 1, file_raw, f"Failed to decode bound source {file_raw}: {exc}"))
                        py_code_cache[target] = ""
                        code_assertions += 1
                        continue
                    if target.suffix == ".py":
                        stripped_py = _strip_python_comments_and_strings(raw_py)
                        if stripped_py is None:
                            out.append(Finding("FAIL", "PROTO.CODE_DRIFT", target.name, 1, file_raw, f"Bound Python source {file_raw} has syntax/token error (fail-closed)."))
                            py_code_cache[target] = ""
                            code_assertions += 1
                            continue
                        py_code_cache[target] = stripped_py
                    else:
                        py_code_cache[target] = raw_py
                code_text = py_code_cache[target]

                if "ast_const" in item:
                    cname = item["ast_const"]
                    if not isinstance(cname, str) or not cname.strip():
                        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, "ast_const", f"{ctx}: `ast_const` must be a non-empty string."))
                    elif "equals" not in item:
                        out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, cname, f"{ctx}: `ast_const` requires an `equals` field."))
                    else:
                        rel_tol = _validate_tolerance(item.get("rel_tol", 1e-12), "rel_tol", ctx, spec_name, out, max_val=0.5)
                        abs_tol = _validate_tolerance(item.get("abs_tol", 0.0), "abs_tol", ctx, spec_name, out)
                        exact_flag = item.get("exact", False)
                        if not isinstance(exact_flag, bool):
                            out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, "exact", f"{ctx}: `exact` must be a boolean."))
                            exact_flag = False
                        if rel_tol is not None and abs_tol is not None:
                            item_assertions += 1
                            if target not in py_const_cache:
                                try:
                                    py_const_cache[target] = _extract_py_module_constants(target)
                                except SyntaxError as exc:
                                    py_const_cache[target] = None
                                    out.append(
                                        Finding(
                                            "FAIL",
                                            "PROTO.CODE_DRIFT",
                                            target.name,
                                            exc.lineno or 1,
                                            cname,
                                            f"Failed to AST-parse {file_raw}: {exc.msg}",
                                        )
                                    )
                            cmap = py_const_cache[target]
                            if cmap is not None:
                                if cname not in cmap:
                                    out.append(
                                        Finding(
                                            "FAIL",
                                            "PROTO.CODE_DRIFT",
                                            target.name,
                                            1,
                                            cname,
                                            f"Bound Python constant `{cname}` missing or ambiguously reassigned/mutated in {file_raw} ({desc}).",
                                        )
                                    )
                                elif not _proto_values_equal(cmap[cname], item["equals"], rel_tol=rel_tol, abs_tol=abs_tol, exact=exact_flag):
                                    disp_act = _to_json_safe(cmap[cname])
                                    out.append(
                                        Finding(
                                            "FAIL",
                                            "PROTO.CODE_DRIFT",
                                            target.name,
                                            1,
                                            cname,
                                            f"Python constant `{cname}` drifted in {file_raw}: code has {disp_act!r}, spec expects {item['equals']!r} ({desc}).",
                                        )
                                    )

                for field, is_regex, is_req in (
                    ("must_contain", False, True),
                    ("must_contain_regex", True, True),
                    ("must_not_contain", False, False),
                    ("must_not_contain_regex", True, False),
                ):
                    if field not in item:
                        continue
                    vals = _as_nonempty_str_list(item[field], field, ctx, spec_name, out)
                    if vals is None:
                        continue
                    for v in vals:
                        if is_regex:
                            rx = _compile_safe_proto_regex(v, ctx, spec_name, out, is_required=is_req)
                            if rx is None:
                                continue
                            item_assertions += 1
                            if is_req:
                                matched = _consuming_regex_match(rx, code_text)
                            else:
                                try:
                                    matched = bool(_bounded_regex_search(rx, code_text))
                                except _RegexTimeoutError:
                                    out.append(Finding("FAIL", "PROTO.SCHEMA", spec_name, 1, v[:60], f"{ctx}: forbidden code regex exceeded execution time budget."))
                                    matched = False
                        else:
                            item_assertions += 1
                            matched = v in code_text
                        if is_req and not matched:
                            out.append(
                                Finding(
                                    "FAIL",
                                    "PROTO.CODE_DRIFT",
                                    target.name,
                                    1,
                                    v[:60],
                                    f"Bound Python source {file_raw} missing required executable snippet `{v[:60]}` ({desc}).",
                                )
                            )
                        elif not is_req and matched:
                            out.append(
                                Finding(
                                    "FAIL",
                                    "PROTO.CODE_DRIFT",
                                    target.name,
                                    1,
                                    v[:60],
                                    f"Bound Python source {file_raw} contains forbidden executable snippet `{v[:60]}` ({desc}).",
                                )
                            )

                if item_assertions == 0:
                    out.append(
                        Finding(
                            "FAIL",
                            "PROTO.EMPTY",
                            spec_name,
                            1,
                            desc[:60],
                            f"{ctx} ({desc}) evaluated 0 assertions; add ast_const+equals or source snippet assertions.",
                        )
                    )
                code_assertions += item_assertions

    total_assertions = prose_assertions + code_assertions
    if total_assertions == 0:
        out.append(
            Finding(
                "FAIL",
                "PROTO.EMPTY",
                spec_name,
                1,
                spec_name,
                "Protocol spec evaluated 0 assertions (vacuous pass prevented).",
            )
        )
    return out, total_assertions, prose_assertions, code_assertions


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
        "--venue",
        default=None,
        help="Optional target venue for Related Work placement convention check (overrides --rules-json venue)",
    )
    ap.add_argument(
        "--archetype",
        default=None,
        help="Optional paper archetype for Related Work placement convention check (method, theory, mechanism, benchmark, falsification)",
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
    ap.add_argument(
        "--proof-spec",
        type=pathlib.Path,
        default=None,
        help="Optional proof-spec-v1 JSON binding formal theorem/proposition/lemma/corollary statements to CAS/SMT and Lean 4 verifiers",
    )
    ap.add_argument("--json", action="store_true", help="Emit JSON report")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings as well as failures")
    args = ap.parse_args(argv)

    if not args.manuscript.is_file():
        sys.exit(f"Manuscript file not found: {args.manuscript}")

    anonymous = args.anonymous
    require_sections = list(args.require_section)
    preamble_findings: list[Finding] = []
    rules_venue: str | None = None
    rules_conventions: dict[str, Any] | None = None

    if args.rules_json is not None:
        if not args.rules_json.is_file():
            sys.exit(f"Rules JSON not found: {args.rules_json}")
        r_anon, r_secs, rules_venue, rules_conventions, r_warn = _load_rules_json(args.rules_json)
        if r_anon and not args.no_anonymous:
            anonymous = True
        for pat in r_secs:
            if pat not in require_sections:
                require_sections.append(pat)
        if r_warn is not None:
            preamble_findings.append(r_warn)
    if args.no_anonymous:
        anonymous = False
    if args.archetype is not None:
        fvr_mod = _load_venue_conventions_module()
        if fvr_mod.normalize_archetype(args.archetype) is None:
            valid = ", ".join(sorted(fvr_mod.ARCHETYPE_CHOICES))
            ap.error(
                f"Unknown --archetype '{args.archetype}'. Choose one of: {valid} "
                "(or aliases L1-L8, A-D, system, diagnostic, dataset)."
            )
    effective_venue = args.venue or rules_venue

    unresolved_includes: list[tuple[str, str]] = []
    tex_files = expand_tex_files(args.manuscript, unresolved_out=unresolved_includes)
    findings, cited_keys, graphics = check_text_files(
        tex_files,
        anonymous=anonymous,
        require_sections=require_sections,
    )
    rw_findings, rw_summary = check_related_work_placement(
        args.manuscript,
        venue=effective_venue,
        archetype=args.archetype,
        rules_conventions=None if (args.venue or args.archetype) else rules_conventions,
    )
    findings.extend(rw_findings)
    for src_f, missing_inc in unresolved_includes:
        preamble_findings.append(
            Finding(
                "FAIL",
                "TEX.UNRESOLVED_INPUT",
                src_f,
                1,
                missing_inc,
                f"Active \\input/\\include target '{missing_inc}' could not be resolved locally.",
            )
        )
    findings = preamble_findings + findings

    bib_paths = [p.resolve() for p in args.bib]
    if not bib_paths:
        bib_paths = discover_bib_files(args.manuscript, tex_files)
    findings.extend(check_bib_files(bib_paths, cited_keys))
    # C3: In anonymous mode, byte-scan raw .bib and local .sty/.cls/.bst files (including comments!) for host-path leaks
    aux_raw_files: list[pathlib.Path] = []
    if anonymous:
        aux_raw_files = list(bib_paths)
        for ext in ("*.sty", "*.cls", "*.bst"):
            aux_raw_files.extend(sorted(args.manuscript.resolve().parent.glob(ext)))
        for af in aux_raw_files:
            if not af.is_file():
                continue
            for lno, rln in enumerate(af.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                hp = _find_host_path_in_bytes(rln.encode("utf-8", errors="replace"))
                if hp:
                    findings.append(
                        Finding(
                            "FAIL",
                            "ANON.HOST_PATH",
                            af.name,
                            lno,
                            hp,
                            f"Auxiliary manuscript source '{af.name}' contains host path or SSH remote leak ({hp}).",
                        )
                    )
    for bundle in args.anon_bundle:
        findings.extend(check_anon_bundle(bundle, tex_files=tex_files))
    findings.extend(
        check_ai_illustration_disclosure_and_manifest_sources(
            args.manuscript,
            tex_files,
            graphics,
            has_anon_bundle=bool(args.anon_bundle),
        )
    )
    protocol_spec_assertions: int | None = None
    protocol_spec_prose: int | None = None
    protocol_spec_code: int | None = None
    if args.protocol_spec is not None:
        if not args.protocol_spec.is_file():
            sys.exit(f"Protocol spec JSON not found: {args.protocol_spec}")
        proto_findings, protocol_spec_assertions, protocol_spec_prose, protocol_spec_code = check_protocol_spec(
            tex_files, args.protocol_spec
        )
        findings.extend(proto_findings)

    proof_spec_claims_verified: int | None = None
    proof_spec_claims_found: int | None = None
    if args.proof_spec is not None:
        if not args.proof_spec.is_file():
            sys.exit(f"Proof spec JSON not found: {args.proof_spec}")
        import verify_proofs as _vp
        p_findings, p_meta = _vp.verify_manuscript_proofs(args.manuscript, args.proof_spec)
        for pf in p_findings:
            findings.append(Finding(pf.level, pf.rule, pf.file, pf.line, pf.snippet, pf.message))
        proof_spec_claims_found = int(p_meta.get("formal_claims_found", 0))
        proof_spec_claims_verified = int(p_meta.get("claims_verified", 0))

    ledger: dict[str, Any] | None = None
    if args.fact_ledger is not None:
        ledger = extract_fact_ledger(tex_files)
        args.fact_ledger.parent.mkdir(parents=True, exist_ok=True)
        args.fact_ledger.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    counts = collections.Counter(f.level for f in findings)
    report: dict[str, Any] = {
        "files_checked": [str(p) for p in tex_files],
        "bib_files_checked": [str(p) for p in bib_paths],
        "anonymous_aux_files_checked": [str(p.resolve()) for p in aux_raw_files if p.is_file()],
        "graphics_referenced": graphics,
        "options": {
            "anonymous": anonymous,
            "require_sections": require_sections,
            "rules_json": str(args.rules_json) if args.rules_json else None,
            "venue": rw_summary.get("venue"),
            "archetype": rw_summary.get("archetype"),
        },
        "related_work_placement": rw_summary,
        "summary": {
            "FAIL": counts["FAIL"],
            "WARN": counts["WARN"],
            "INFO": counts["INFO"],
        },
        "findings": [asdict(f) for f in findings],
    }
    if protocol_spec_assertions is not None:
        report["protocol_spec_assertions"] = protocol_spec_assertions
        report["protocol_spec_prose_assertions"] = protocol_spec_prose
        report["protocol_spec_code_assertions"] = protocol_spec_code
    if proof_spec_claims_found is not None:
        report["proof_spec_claims_found"] = proof_spec_claims_found
        report["proof_spec_claims_verified"] = proof_spec_claims_verified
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
