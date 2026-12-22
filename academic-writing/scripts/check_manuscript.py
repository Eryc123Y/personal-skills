#!/usr/bin/env python3
"""Deterministic pre-submission manuscript checker for LaTeX (.tex), Markdown (.md), and BibTeX (.bib).

Zero external dependencies (stdlib Python 3.10+). Combines deterministic rules from
Zhuang Liu Lab's writing-guide / ai-paper-checking (MIT/CC-BY-4.0), K-Dense's
manuscript lint patterns (MIT), and Eric's zero-em-dash / claim-hygiene rules.

Every FAIL and WARN finding emits a Ctrl+F searchable string (`Search: "..."`).

Examples:
    python3 -B check_manuscript.py main.tex --bib refs.bib
    python3 -B check_manuscript.py paper.tex --bib a.bib --bib b.bib --json
"""

from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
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
    r"(?:\[\[\s*TODO\b|\b(?:TODO|TBD|FIXME|TK)\b|\bX{4,}\b|\blorem ipsum\b|"
    r"\[\s*(?:insert|add|describe|replace|cite)[^\]]*\])",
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
    r"myriad|plethora|ever[- ]evolving)\b",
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
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:c|C|eq|auto|page|v|name)?ref\*?\{([^}]+)\}")
CITE_KEYS_RE = re.compile(r"\\cite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}")
INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
INCLUDEGRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
ABSTRACT_RE = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.S)
BIB_ENTRY_RE = re.compile(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,")
BIB_FIELD_RE = re.compile(r"^\s*([a-zA-Z0-9_-]+)\s*=\s*(.+)$")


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


def check_text_files(paths: list[pathlib.Path]) -> tuple[list[Finding], set[str], list[str]]:
    findings: list[Finding] = []
    labels: dict[str, tuple[str, int]] = {}
    referenced_labels: set[str] = set()
    cited_keys: set[str] = set()
    included_graphics: list[str] = []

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

            # Placeholders (FAIL)
            m = PLACEHOLDER_RE.search(line)
            if m:
                findings.append(
                    Finding("FAIL", "PLACEHOLDER", rel, lineno, snippet(line, m.start(), m.end()), f"Unresolved placeholder '{m.group(0)}'.")
                )

            # Em-dashes / triple-dashes (FAIL)
            m = EM_DASH_RE.search(line)
            if m:
                findings.append(
                    Finding("FAIL", "F.2", rel, lineno, snippet(line, m.start(), m.end()), "Em-dash or triple-dash detected; replace with comma, colon, parentheses, or shorter sentence.")
                )

            # Contractions (FAIL)
            m = CONTRACTION_RE.search(line)
            if m:
                findings.append(
                    Finding("FAIL", "L.8", rel, lineno, snippet(line, m.start(), m.end()), f"Contraction '{m.group(0)}' in academic prose; expand to full form.")
                )

            # Self-praise adjectives (WARN)
            for m in SELF_PRAISE_RE.finditer(line):
                findings.append(
                    Finding("WARN", "L.2", rel, lineno, snippet(line, m.start(), m.end()), f"Self-praise / promotional adjective '{m.group(0)}'; replace with concrete evidence or neutral phrasing.")
                )

            # AI clichés (WARN)
            for m in AI_CLICHE_RE.finditer(line):
                findings.append(
                    Finding("WARN", "L.6", rel, lineno, snippet(line, m.start(), m.end()), f"AI-sounding cliché '{m.group(0)}'; replace with plain, specific wording.")
                )

            # Overstatement triggers (WARN)
            for m in OVERCLAIM_RE.finditer(line):
                findings.append(
                    Finding("WARN", "G.5", rel, lineno, snippet(line, m.start(), m.end()), f"Potential overclaim trigger '{m.group(0)}'; verify scope conditions and rigorous hedging.")
                )

            # Uncited "widely believed / commonly assumed" (WARN)
            m = UNCITED_ASSUMPTION_RE.search(line)
            if m and "\\cite" not in line:
                findings.append(
                    Finding("WARN", "L.5", rel, lineno, snippet(line, m.start(), m.end()), f"Uncited assumption claim '{m.group(0)}'; add citations or rephrase.")
                )

            # i.e. / e.g. missing trailing comma (WARN)
            m = IE_EG_NO_COMMA_RE.search(line)
            if m:
                findings.append(
                    Finding("WARN", "L.10", rel, lineno, snippet(line, m.start(), m.end()), f"Missing comma after '{m.group(0)}' (use 'e.g.,' or 'i.e.,').")
                )

            if not is_tex:
                continue

            # Missing space before \cite (FAIL)
            m = MISSING_CITE_SPACE_RE.search(line)
            if m:
                findings.append(
                    Finding("FAIL", "C.8", rel, lineno, snippet(line, m.start(), m.end()), "Missing space (or '~') before citation command.")
                )

            # \citep used as sentence subject or after preposition (WARN)
            m = CITEP_SUBJECT_RE.search(line)
            if m:
                findings.append(
                    Finding("WARN", "C.5", rel, lineno, snippet(line, m.start(), m.end()), "Parenthetical \\citep appears to act as sentence subject; switch to \\citet.")
                )
            m = IN_CITEP_RE.search(line)
            if m:
                findings.append(
                    Finding("WARN", "C.5", rel, lineno, snippet(line, m.start(), m.end()), "Parenthetical \\citep directly follows a preposition (e.g., 'in \\citep{...}'); verify if \\citet is needed.")
                )

            # \subsubsection (WARN, S.12)
            m = SUBSUBSECTION_RE.search(line)
            if m:
                findings.append(
                    Finding("WARN", "S.12", rel, lineno, m.group(0), "Avoid \\subsubsection; use \\paragraph{} instead.")
                )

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
                        Finding("FAIL", "LABEL", rel, lineno, lm.group(0), f"Duplicate \\label{{{lbl}}} (first defined in {labels[lbl][0]}:{labels[lbl][1]}).")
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manuscript", type=pathlib.Path, help="Main .tex or .md manuscript file")
    ap.add_argument("--bib", action="append", default=[], type=pathlib.Path, help="BibTeX file(s) to check (repeatable)")
    ap.add_argument("--json", action="store_true", help="Emit JSON report")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings as well as failures")
    args = ap.parse_args()

    if not args.manuscript.is_file():
        sys.exit(f"Manuscript file not found: {args.manuscript}")

    tex_files = expand_tex_files(args.manuscript)
    findings, cited_keys, graphics = check_text_files(tex_files)

    bib_paths = [p.resolve() for p in args.bib]
    if not bib_paths:
        bib_paths = sorted(args.manuscript.resolve().parent.glob("*.bib"))
    findings.extend(check_bib_files(bib_paths, cited_keys))

    counts = collections.Counter(f.level for f in findings)
    report: dict[str, Any] = {
        "files_checked": [str(p) for p in tex_files],
        "bib_files_checked": [str(p) for p in bib_paths],
        "graphics_referenced": graphics,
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
        print(
            f"check_manuscript: {len(tex_files)} doc file(s), {len(bib_paths)} bib file(s), "
            f"{len(graphics)} figure include(s) -> FAIL={counts['FAIL']} WARN={counts['WARN']} INFO={counts['INFO']}"
        )
        for f in findings:
            print(f"  [{f.level:4s}] {f.rule:11s} {f.file}:{f.line} | Search: \"{f.search}\" | {f.message}")

    if counts["FAIL"] > 0 or (args.fail_on_warn and counts["WARN"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
