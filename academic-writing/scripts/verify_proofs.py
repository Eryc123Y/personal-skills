#!/usr/bin/env python3
r"""Deterministic 3-layer mathematical proof verifier for formal research manuscripts.

Enforces three complementary verification layers across LaTeX (`.tex`) manuscripts
containing formal `\begin{theorem|proposition|lemma|corollary}` claims:
  1. Statement-to-Spec Binding (`proof-spec-v1`): discovers every active formal claim
     in the manuscript (ignoring `%` comments and `\iffalse...\fi` blocks), requires
     100% claim coverage, and locks each claim's normalized LaTeX statement SHA-256
     so any prose/formula edit invalidates stale approvals (`PROOF.STATEMENT_DRIFT`).
  2. Layer 1 CAS / SMT & Assumption-Tightness Script (`SymPy` / `Z3` / `Hypothesis`):
     executes the bound deterministic symbolic & counterexample script and verifies
     `"status": "PASS"` for every `"lean4_and_cas"` and `"cas_and_smt"` claim.
  3. Layer 2 Lean 4 Kernel + Static Anti-Cheat Gate:
     statically strips Lean comments/strings to enforce `set_option autoImplicit false`
     and `set_option relaxedAutoImplicit false`, bans `sorry`, `admit`, `axiom`,
     `constant`, `opaque`, `unsafe`, `@[extern]`, and `native_decide`, requires
     explicit non-vacuity `example` witnesses, resolves pinned `lean-toolchain`
     binaries under `~/.elan/toolchains/` without triggering unpinned network downloads,
     compiles via `lake env lean`, and verifies `#print axioms` uses only standard
     Lean foundational axioms (`propext`, `Classical.choice`, `Quot.sound`).
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from typing import Any

sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

CLAIM_ENVS = ("theorem", "proposition", "lemma", "corollary")
CLAIM_BEGIN_RE = re.compile(
    r"\\begin\{(" + "|".join(CLAIM_ENVS) + r")\}(?:\s*\[([^\]]*)\])?",
    re.S,
)
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
TEX_INPUT_RE = re.compile(r"\\(?:input|include)(?:\s*\{([^}]+)\}|\s+([^\s%\\{}]+))")

VALID_SCHEMAS = frozenset({"proof-spec-v1"})
VALID_TIERS = frozenset({"lean4_and_cas", "lean4_only", "cas_and_smt"})
ALLOWED_TOP_KEYS = frozenset({
    "schema",
    "description",
    "cas_script",
    "cas_packages",
    "cas_timeout_sec",
    "lean_project",
    "lean_timeout_sec",
    "allowed_axioms",
    "claims",
})
ALLOWED_CLAIM_KEYS = frozenset({
    "id",
    "env",
    "title",
    "statement_sha256",
    "tier",
    "tier_reason",
    "assumptions",
    "cas_id",
    "lean_file",
    "lean_namespace",
    "lean_theorems",
    "notes",
})
DEFAULT_ALLOWED_AXIOMS = frozenset({"propext", "Classical.choice", "Quot.sound"})

LEAN_FORBIDDEN_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("sorry", re.compile(r"\bsorry\b")),
    ("sorryAx", re.compile(r"\bsorryAx\b")),
    ("admit", re.compile(r"\badmit\b")),
    ("axiom", re.compile(r"\baxiom\b")),
    ("constant", re.compile(r"\bconstant\b")),
    ("opaque", re.compile(r"\bopaque\b")),
    ("unsafe", re.compile(r"\bunsafe\b")),
    ("@[extern]", re.compile(r"@\s*\[\s*extern\b")),
    ("native_decide", re.compile(r"\bnative_decide\b")),
)
LEAN_AUTO_IMPLICIT_FALSE_RE = re.compile(r"\bset_option\s+autoImplicit\s+false\b")
LEAN_RELAXED_AUTO_FALSE_RE = re.compile(r"\bset_option\s+relaxedAutoImplicit\s+false\b")
LEAN_EXAMPLE_RE = re.compile(r"(?:^|\n)\s*(?:noncomputable\s+|private\s+|protected\s+)*example\b")
LEAN_PRINT_AXIOMS_OUT_RE = re.compile(
    r"'([^']+)'\s+depends\s+on\s+axioms:\s*\[([^\]]*)\]"
    r"|'([^']+)'\s+does\s+not\s+depend\s+on\s+any\s+axioms",
    re.S,
)


@dataclass
class ProofFinding:
    level: str  # FAIL | WARN | INFO
    rule: str
    file: str
    line: int
    snippet: str
    message: str


@dataclass
class DiscoveredClaim:
    claim_id: str
    labeled: bool
    env: str
    title: str
    file: str
    line: int
    search_quote: str
    statement_sha256: str


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _strip_tex_comment(raw_ln: str) -> str:
    idx_c = -1
    for i, ch in enumerate(raw_ln):
        if ch == "%":
            bs = 0
            j = i - 1
            while j >= 0 and raw_ln[j] == "\\":
                bs += 1
                j -= 1
            if bs % 2 == 0:
                idx_c = i
                break
    return raw_ln[:idx_c] if idx_c >= 0 else raw_ln


def _strip_inactive_tex_lines(raw_lines: list[str]) -> list[str]:
    """Strip `%` comments, inactive `\\iffalse...\\fi` blocks, and content past `\\end{document}`."""
    out: list[str] = []
    iffalse_stack: list[list[Any]] = []
    ended = False
    for raw_ln in raw_lines:
        if ended:
            out.append("")
            continue
        ln = _strip_tex_comment(raw_ln)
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
                elif not iffalse_stack:
                    cur_out.append(m.group(0))
                else:
                    iffalse_stack.append([False, 0])
            elif tok == "else":
                if iffalse_stack and iffalse_stack[-1][1] == 0:
                    iffalse_stack[-1][0] = not iffalse_stack[-1][0]
                elif not iffalse_stack:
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


def expand_active_tex_files(main_tex: pathlib.Path) -> list[pathlib.Path]:
    main_res = main_tex.resolve()
    main_dir = main_res.parent
    seen: set[pathlib.Path] = set()
    ordered: list[pathlib.Path] = []

    def walk(p: pathlib.Path) -> None:
        rp = p.resolve()
        if rp in seen or not rp.is_file():
            return
        seen.add(rp)
        ordered.append(rp)
        if rp.suffix.lower() != ".tex":
            return
        clean_all = "\n".join(
            _strip_inactive_tex_lines(rp.read_text(encoding="utf-8", errors="replace").splitlines())
        )
        for m in TEX_INPUT_RE.finditer(clean_all):
            tgt = (m.group(1) or m.group(2) or "").strip()
            if not tgt or "\\" in tgt or "#" in tgt:
                continue
            for base in (rp.parent, main_dir):
                cand = base / tgt
                if not cand.is_file() and cand.suffix == "":
                    cand = cand.with_suffix(".tex")
                if cand.is_file():
                    walk(cand)
                    break

    walk(main_res)
    return ordered


def _normalize_tex_statement(body: str) -> str:
    return re.sub(r"\s+", " ", body).strip()


def discover_tex_claims(tex_files: list[pathlib.Path]) -> list[DiscoveredClaim]:
    """Discover all active `\\begin{theorem|proposition|lemma|corollary}` blocks across `tex_files`."""
    claims: list[DiscoveredClaim] = []
    unlabeled_counter = 0
    for tf in tex_files:
        raw_lines = tf.read_text(encoding="utf-8", errors="replace").splitlines()
        active_lines = _strip_inactive_tex_lines(raw_lines)
        joined = "\n".join(active_lines)
        # Precompute line start offsets for 1-based line lookup
        line_offsets: list[int] = []
        acc = 0
        for ln in active_lines:
            line_offsets.append(acc)
            acc += len(ln) + 1

        def offset_to_line(off: int) -> int:
            lo, hi = 0, len(line_offsets) - 1
            ans = 1
            while lo <= hi:
                mid = (lo + hi) // 2
                if line_offsets[mid] <= off:
                    ans = mid + 1
                    lo = mid + 1
                else:
                    hi = mid - 1
            return ans

        pos = 0
        while True:
            bm = CLAIM_BEGIN_RE.search(joined, pos)
            if bm is None:
                break
            env = bm.group(1)
            title = (bm.group(2) or "").strip()
            end_tag = f"\\end{{{env}}}"
            end_idx = joined.find(end_tag, bm.end())
            if end_idx < 0:
                body_full = joined[bm.start() :]
                pos = len(joined)
            else:
                body_full = joined[bm.start() : end_idx + len(end_tag)]
                pos = end_idx + len(end_tag)

            start_line = offset_to_line(bm.start())
            lm = LABEL_RE.search(body_full)
            if lm:
                cid = lm.group(1).strip()
                labeled = True
                quote = f"\\label{{{cid}}}"
            else:
                unlabeled_counter += 1
                cid = f"{tf.name}:{env}_{unlabeled_counter}"
                labeled = False
                quote = body_full.splitlines()[0].strip()[:70]

            norm_stmt = _normalize_tex_statement(body_full)
            stmt_sha = hashlib.sha256(norm_stmt.encode("utf-8")).hexdigest()
            claims.append(
                DiscoveredClaim(
                    claim_id=cid,
                    labeled=labeled,
                    env=env,
                    title=title,
                    file=tf.name,
                    line=start_line,
                    search_quote=quote,
                    statement_sha256=stmt_sha,
                )
            )
    return claims


def strip_lean_comments_and_strings(src: str) -> str:
    """Strip Lean `--` line comments, nested `/- ... -/` block comments, and string literals, preserving newlines."""
    out: list[str] = []
    i = 0
    n = len(src)
    block_depth = 0
    in_line_comment = False
    in_string = False

    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            i += 1
            continue

        if block_depth > 0:
            if ch == "/" and nxt == "-":
                block_depth += 1
                i += 2
                continue
            if ch == "-" and nxt == "/":
                block_depth -= 1
                out.append(" ")
                i += 2
                continue
            if ch == "\n":
                out.append("\n")
            i += 1
            continue

        if in_string:
            if ch == "\\" and i + 1 < n:
                if nxt == "\n":
                    out.append("\n")
                i += 2
                continue
            if ch == '"':
                in_string = False
                out.append('""')
            elif ch == "\n":
                out.append("\n")
            i += 1
            continue

        if ch == "-" and nxt == "-":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "-":
            block_depth = 1
            i += 2
            continue
        if ch == '"':
            in_string = True
            i += 1
            continue

        out.append(ch)
        i += 1
    return "".join(out)


def audit_lean_source_static(
    lean_path: pathlib.Path,
    required_theorems: list[str],
    min_examples: int,
) -> list[ProofFinding]:
    """Run static anti-cheat checks on a Lean 4 source file before invoking the kernel."""
    findings: list[ProofFinding] = []
    fname = lean_path.name
    try:
        raw = lean_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        findings.append(
            ProofFinding("FAIL", "PROOF.LEAN_FILE", fname, 1, fname, f"Cannot read Lean proof file: {exc}")
        )
        return findings

    cleaned = strip_lean_comments_and_strings(raw)
    cleaned_lines = cleaned.splitlines()

    if not LEAN_AUTO_IMPLICIT_FALSE_RE.search(cleaned):
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.LEAN_AUTO_IMPLICIT",
                fname,
                1,
                "set_option autoImplicit false",
                f"Lean file '{fname}' must set `set_option autoImplicit false` to prevent silent variable quantification.",
            )
        )
    if not LEAN_RELAXED_AUTO_FALSE_RE.search(cleaned):
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.LEAN_AUTO_IMPLICIT",
                fname,
                1,
                "set_option relaxedAutoImplicit false",
                f"Lean file '{fname}' must set `set_option relaxedAutoImplicit false`.",
            )
        )

    for tok_label, rx in LEAN_FORBIDDEN_PATTERNS:
        for lno, cln in enumerate(cleaned_lines, 1):
            if rx.search(cln):
                raw_snip = raw.splitlines()[lno - 1].strip()[:80]
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.LEAN_FORBIDDEN_TOKEN",
                        fname,
                        lno,
                        raw_snip,
                        f"Lean file '{fname}' contains forbidden proof bypass token `{tok_label}`.",
                    )
                )

    for thm in required_theorems:
        short_name = thm.rsplit(".", 1)[-1]
        decl_rx = re.compile(r"\b(?:theorem|lemma)\s+" + re.escape(short_name) + r"\b")
        if not decl_rx.search(cleaned):
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.LEAN_DECL_MISSING",
                    fname,
                    1,
                    short_name,
                    f"Bound Lean theorem/lemma `{thm}` is not declared as a `theorem` or `lemma` in '{fname}'.",
                )
            )

    n_examples = len(LEAN_EXAMPLE_RE.findall(cleaned))
    if n_examples < min_examples:
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.LEAN_MISSING_WITNESS",
                fname,
                1,
                "example",
                f"Lean file '{fname}' declares {n_examples} non-vacuity `example` witness(es), expected >= {min_examples} to rule out vacuous hypotheses.",
            )
        )

    return findings


def resolve_pinned_lake_binary(lean_project: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    """Resolve pinned `lake` binary under `~/.elan/toolchains/` from `lean-toolchain` without triggering network downloads."""
    tc_file = lean_project / "lean-toolchain"
    if not tc_file.is_file():
        return None, f"Lean project '{lean_project}' is missing `lean-toolchain` file."
    raw_tc = tc_file.read_text(encoding="utf-8", errors="replace").strip()
    if not raw_tc:
        return None, f"`{tc_file}` is empty."
    # e.g. "leanprover/lean4:v4.31.0" -> "leanprover--lean4---v4.31.0"
    folder_name = raw_tc.replace("/", "--").replace(":", "---")
    elan_lake = pathlib.Path.home() / ".elan" / "toolchains" / folder_name / "bin" / "lake"
    if elan_lake.is_file() and os.access(elan_lake, os.X_OK):
        return elan_lake, ""
    return (
        None,
        f"Pinned Lean toolchain `{raw_tc}` is not installed at `{elan_lake}` (install explicitly first; auto-download blocked).",
    )


def verify_lean_kernel_and_axioms(
    lean_project: pathlib.Path,
    lean_path: pathlib.Path,
    qualified_theorems: list[str],
    allowed_axioms: set[str],
    timeout_sec: int,
) -> list[ProofFinding]:
    """Compile `lean_path` via pinned `lake env lean` and verify `#print axioms` for every bound theorem."""
    findings: list[ProofFinding] = []
    fname = lean_path.name
    lake_bin, err = resolve_pinned_lake_binary(lean_project)
    if lake_bin is None:
        findings.append(ProofFinding("FAIL", "PROOF.LEAN_TOOLCHAIN", fname, 1, "lean-toolchain", err))
        return findings

    raw_src = lean_path.read_text(encoding="utf-8")
    # Build an ephemeral copy appending `#print axioms <qualified_thm>` for deterministic axiom extraction
    axiom_probes = "\n".join(f"#print axioms {qthm}" for qthm in qualified_theorems)
    ephemeral_src = raw_src.rstrip() + "\n\n" + axiom_probes + "\n"

    with tempfile.NamedTemporaryFile("w", suffix=".lean", encoding="utf-8", delete=False) as tf:
        tf.write(ephemeral_src)
        tmp_lean = pathlib.Path(tf.name)

    try:
        proc = subprocess.run(
            [str(lake_bin), "env", "lean", str(tmp_lean)],
            cwd=str(lean_project),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired:
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.LEAN_KERNEL_FAIL",
                fname,
                1,
                fname,
                f"Lean 4 kernel compilation timed out after {timeout_sec}s on '{fname}'.",
            )
        )
        return findings
    except OSError as exc:
        findings.append(
            ProofFinding("FAIL", "PROOF.LEAN_KERNEL_FAIL", fname, 1, fname, f"Failed to execute `lake env lean`: {exc}")
        )
        return findings
    finally:
        try:
            tmp_lean.unlink(missing_ok=True)
        except OSError:
            pass

    combined_out = (proc.stdout or "") + "\n" + (proc.stderr or "")
    if proc.returncode != 0:
        tail = combined_out.strip()[-600:]
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.LEAN_KERNEL_FAIL",
                fname,
                1,
                fname,
                f"Lean 4 kernel rejected '{fname}' (exit {proc.returncode}): {tail}",
            )
        )
        return findings

    # Parse `#print axioms` output
    observed_axioms: dict[str, set[str]] = {}
    for m in LEAN_PRINT_AXIOMS_OUT_RE.finditer(combined_out):
        if m.group(1) is not None:
            tname = m.group(1).strip()
            axs = {a.strip() for a in m.group(2).split(",") if a.strip()}
            observed_axioms[tname] = axs
        elif m.group(3) is not None:
            observed_axioms[m.group(3).strip()] = set()

    for qthm in qualified_theorems:
        if qthm not in observed_axioms:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.LEAN_AXIOM_VIOLATION",
                    fname,
                    1,
                    qthm,
                    f"Missing `#print axioms` kernel verification record for `{qthm}`.",
                )
            )
            continue
        disallowed = sorted(observed_axioms[qthm] - allowed_axioms)
        if disallowed:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.LEAN_AXIOM_VIOLATION",
                    fname,
                    1,
                    qthm,
                    f"Theorem `{qthm}` depends on disallowed axiom(s): {', '.join(disallowed)} (allowed: {sorted(allowed_axioms)}).",
                )
            )

    return findings


def run_cas_script(
    cas_script: pathlib.Path,
    cas_packages: list[str],
    timeout_sec: int,
) -> tuple[list[ProofFinding], dict[str, str]]:
    """Execute deterministic CAS/SMT script and return (findings, {cas_id: status})."""
    findings: list[ProofFinding] = []
    sname = cas_script.name
    if not cas_script.is_file():
        findings.append(
            ProofFinding("FAIL", "PROOF.CAS_MISSING", sname, 1, sname, f"CAS verification script not found: {cas_script}")
        )
        return findings, {}

    uv_bin = shutil.which("uv")
    if cas_packages and uv_bin:
        cmd = [uv_bin, "run", "--no-project"]
        for pkg in cas_packages:
            cmd.extend(["--with", pkg])
        cmd.extend(["python", "-B", str(cas_script)])
    else:
        cmd = [sys.executable, "-B", str(cas_script)]

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cas_script.parent),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            env=env,
        )
    except subprocess.TimeoutExpired:
        findings.append(
            ProofFinding("FAIL", "PROOF.CAS_FAILED", sname, 1, sname, f"CAS script '{sname}' timed out after {timeout_sec}s.")
        )
        return findings, {}
    except OSError as exc:
        findings.append(ProofFinding("FAIL", "PROOF.CAS_FAILED", sname, 1, sname, f"CAS execution error: {exc}"))
        return findings, {}

    if proc.returncode != 0:
        err_tail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-600:]
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.CAS_FAILED",
                sname,
                1,
                sname,
                f"CAS script '{sname}' failed (exit {proc.returncode}): {err_tail}",
            )
        )
        return findings, {}

    raw_out = (proc.stdout or "").strip()
    brace = raw_out.find("{")
    try:
        payload = json.loads(raw_out[brace:] if brace >= 0 else raw_out)
    except json.JSONDecodeError as exc:
        findings.append(
            ProofFinding("FAIL", "PROOF.CAS_FAILED", sname, 1, sname, f"CAS script '{sname}' emitted invalid JSON: {exc}")
        )
        return findings, {}

    if not isinstance(payload, dict) or payload.get("ok") is not True or not isinstance(payload.get("results"), list):
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.CAS_FAILED",
                sname,
                1,
                sname,
                f"CAS script '{sname}' JSON must contain `{{\"ok\": true, \"results\": [...]}}`.",
            )
        )
        return findings, {}

    statuses: dict[str, str] = {}
    for item in payload["results"]:
        if isinstance(item, dict) and isinstance(item.get("proposition"), str) and isinstance(item.get("status"), str):
            statuses[item["proposition"]] = item["status"]
    return findings, statuses


def collect_proof_bound_files(spec_path: pathlib.Path | None) -> dict[str, str]:
    """Return `{resolved_path: sha256}` for `proof_spec.json` and every bound `.lean` / `cas_script` file."""
    if spec_path is None or not spec_path.is_file():
        return {}
    spec_res = spec_path.resolve()
    spec_dir = spec_res.parent
    bound: dict[str, str] = {str(spec_res): sha256_file(spec_res)}
    try:
        spec = json.loads(spec_res.read_text(encoding="utf-8"))
    except Exception:
        return bound
    if not isinstance(spec, dict):
        return bound

    def _add(rel_or_abs: Any) -> None:
        if isinstance(rel_or_abs, str) and rel_or_abs.strip():
            p = pathlib.Path(rel_or_abs)
            rp = (p if p.is_absolute() else (spec_dir / p)).resolve()
            if rp.is_file():
                bound[str(rp)] = sha256_file(rp)

    _add(spec.get("cas_script"))
    lean_proj_raw = spec.get("lean_project")
    if isinstance(lean_proj_raw, str) and lean_proj_raw.strip():
        lp = pathlib.Path(lean_proj_raw)
        lp_res = (lp if lp.is_absolute() else (spec_dir / lp)).resolve()
        for meta in ("lean-toolchain", "lakefile.toml", "lakefile.lean"):
            mp = lp_res / meta
            if mp.is_file():
                bound[str(mp.resolve())] = sha256_file(mp.resolve())

    if isinstance(spec.get("claims"), list):
        for cl in spec["claims"]:
            if isinstance(cl, dict):
                _add(cl.get("lean_file"))
    return dict(sorted(bound.items()))


def verify_manuscript_proofs(
    manuscript: pathlib.Path,
    spec_path: pathlib.Path,
    *,
    skip_exec: bool = False,
) -> tuple[list[ProofFinding], dict[str, Any]]:
    """Verify all formal claims in `manuscript` against `spec_path` (`proof-spec-v1`)."""
    findings: list[ProofFinding] = []
    tex_files = expand_active_tex_files(manuscript)
    discovered = discover_tex_claims(tex_files)
    spec_name = spec_path.name
    spec_dir = spec_path.resolve().parent

    for dc in discovered:
        if not dc.labeled:
            findings.append(
                ProofFinding(
                    "WARN",
                    "PROOF.UNLABELED_CLAIM",
                    dc.file,
                    dc.line,
                    dc.search_quote,
                    f"Formal `{dc.env}` environment has no `\\label{{...}}`; assign an explicit label for stable proof binding.",
                )
            )

    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, spec_name, f"Invalid proof spec JSON: {exc}"))
        return findings, {"formal_claims_found": len(discovered), "claims_verified": 0}

    if not isinstance(spec, dict):
        findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, spec_name, "Proof spec root must be a JSON object."))
        return findings, {"formal_claims_found": len(discovered), "claims_verified": 0}

    unknown_top = sorted(set(spec.keys()) - ALLOWED_TOP_KEYS)
    if unknown_top:
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.SCHEMA",
                spec_name,
                1,
                unknown_top[0],
                f"Unknown top-level key(s) in proof spec: {', '.join(unknown_top)}.",
            )
        )
    if spec.get("schema") not in VALID_SCHEMAS:
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.SCHEMA",
                spec_name,
                1,
                str(spec.get("schema"))[:40],
                f"Unsupported proof spec `schema` ({spec.get('schema')!r}); expected 'proof-spec-v1'.",
            )
        )

    allowed_axioms = set(DEFAULT_ALLOWED_AXIOMS)
    if "allowed_axioms" in spec:
        raw_ax = spec["allowed_axioms"]
        if not isinstance(raw_ax, list) or not all(isinstance(a, str) and a.strip() for a in raw_ax):
            findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, "allowed_axioms", "`allowed_axioms` must be a list of strings."))
        elif any("sorry" in a.lower() for a in raw_ax):
            findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, "sorryAx", "`allowed_axioms` cannot permit `sorryAx`."))
        else:
            allowed_axioms = {a.strip() for a in raw_ax}

    raw_claims = spec.get("claims")
    if not isinstance(raw_claims, list):
        findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, "claims", "`claims` must be a list of claim binding objects."))
        return findings, {"formal_claims_found": len(discovered), "claims_verified": 0}

    spec_by_id: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(raw_claims):
        if not isinstance(item, dict):
            findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, f"claims[{idx}]", "Each claim entry must be a JSON object."))
            continue
        unk_cl = sorted(set(item.keys()) - ALLOWED_CLAIM_KEYS)
        if unk_cl:
            findings.append(
                ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, unk_cl[0], f"Unknown key(s) in claims[{idx}]: {', '.join(unk_cl)}.")
            )
        cid = item.get("id")
        if not isinstance(cid, str) or not cid.strip():
            findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, f"claims[{idx}]", "Claim entry missing non-empty `id`."))
            continue
        if cid in spec_by_id:
            findings.append(ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, cid, f"Duplicate claim `id` '{cid}' in proof spec."))
            continue
        spec_by_id[cid] = item

    disc_by_id = {dc.claim_id: dc for dc in discovered}
    for dc in discovered:
        if dc.claim_id not in spec_by_id:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.UNBOUND_CLAIM",
                    dc.file,
                    dc.line,
                    dc.search_quote,
                    f"Formal `{dc.env}` '{dc.claim_id}' is not bound in `{spec_name}`.",
                )
            )

    for cid in sorted(set(spec_by_id.keys()) - set(disc_by_id.keys())):
        findings.append(
            ProofFinding(
                "FAIL",
                "PROOF.STALE_CLAIM",
                spec_name,
                1,
                cid,
                f"Proof spec binds '{cid}', which does not exist in active manuscript TeX.",
            )
        )

    need_cas = False
    lean_files_to_check: dict[pathlib.Path, list[tuple[str, list[str], str]]] = collections.defaultdict(list)
    tier_counts: dict[str, int] = collections.Counter()
    claim_structural_ok: set[str] = set()

    for dc in discovered:
        entry = spec_by_id.get(dc.claim_id)
        if entry is None:
            continue
        ok_here = True
        if entry.get("env") and entry.get("env") != dc.env:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.SCHEMA",
                    dc.file,
                    dc.line,
                    dc.search_quote,
                    f"Claim '{dc.claim_id}' environment mismatch: TeX has `{dc.env}`, spec has `{entry.get('env')}`.",
                )
            )
            ok_here = False

        if entry.get("statement_sha256") != dc.statement_sha256:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.STATEMENT_DRIFT",
                    dc.file,
                    dc.line,
                    dc.search_quote,
                    f"LaTeX statement of '{dc.claim_id}' drifted from verified SHA-256 (got {dc.statement_sha256[:12]}, spec has {str(entry.get('statement_sha256'))[:12]}). Re-verify proof before updating hash.",
                )
            )
            ok_here = False

        tier = entry.get("tier")
        if tier not in VALID_TIERS:
            findings.append(
                ProofFinding(
                    "FAIL",
                    "PROOF.SCHEMA",
                    spec_name,
                    1,
                    dc.claim_id,
                    f"Claim '{dc.claim_id}' has invalid `tier` ({tier!r}); expected one of {sorted(VALID_TIERS)}.",
                )
            )
            continue
        tier_counts[tier] += 1

        if tier == "cas_and_smt":
            reason = entry.get("tier_reason")
            assumps = entry.get("assumptions")
            if not isinstance(reason, str) or len(reason.strip()) < 10:
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.SCHEMA",
                        spec_name,
                        1,
                        dc.claim_id,
                        f"`cas_and_smt` claim '{dc.claim_id}' requires an explicit `tier_reason` (>= 10 chars).",
                    )
                )
                ok_here = False
            if not isinstance(assumps, list) or not assumps or not all(isinstance(a, str) and a.strip() for a in assumps):
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.SCHEMA",
                        spec_name,
                        1,
                        dc.claim_id,
                        f"`cas_and_smt` claim '{dc.claim_id}' must list explicit analytical `assumptions`.",
                    )
                )
                ok_here = False

        if tier in ("lean4_and_cas", "cas_and_smt"):
            need_cas = True
            cas_id = entry.get("cas_id")
            if not isinstance(cas_id, str) or not cas_id.strip():
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.SCHEMA",
                        spec_name,
                        1,
                        dc.claim_id,
                        f"Claim '{dc.claim_id}' (`tier={tier}`) requires a non-empty `cas_id`.",
                    )
                )
                ok_here = False

        if tier in ("lean4_and_cas", "lean4_only"):
            lf_raw = entry.get("lean_file")
            lthms = entry.get("lean_theorems")
            lns = entry.get("lean_namespace", "")
            if not isinstance(lf_raw, str) or not lf_raw.strip():
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.SCHEMA",
                        spec_name,
                        1,
                        dc.claim_id,
                        f"Claim '{dc.claim_id}' (`tier={tier}`) requires `lean_file`.",
                    )
                )
                ok_here = False
            elif not isinstance(lthms, list) or not lthms or not all(isinstance(t, str) and t.strip() for t in lthms):
                findings.append(
                    ProofFinding(
                        "FAIL",
                        "PROOF.SCHEMA",
                        spec_name,
                        1,
                        dc.claim_id,
                        f"Claim '{dc.claim_id}' (`tier={tier}`) requires non-empty `lean_theorems` list.",
                    )
                )
                ok_here = False
            else:
                lf_path = pathlib.Path(lf_raw)
                lf_res = (lf_path if lf_path.is_absolute() else (spec_dir / lf_path)).resolve()
                lean_files_to_check[lf_res].append((dc.claim_id, [t.strip() for t in lthms], str(lns or "").strip()))

        if ok_here:
            claim_structural_ok.add(dc.claim_id)

    # Static Lean anti-cheat checks ALWAYS run (even under --skip-exec)
    lean_static_failed_files: set[pathlib.Path] = set()
    for lf_res, claim_bindings in sorted(lean_files_to_check.items(), key=lambda kv: str(kv[0])):
        all_thms = [t for _, thms, _ in claim_bindings for t in thms]
        st_findings = audit_lean_source_static(lf_res, required_theorems=all_thms, min_examples=len(claim_bindings))
        if any(f.level == "FAIL" for f in st_findings):
            lean_static_failed_files.add(lf_res)
        findings.extend(st_findings)

    cas_statuses: dict[str, str] = {}
    if need_cas:
        cas_raw = spec.get("cas_script")
        if not isinstance(cas_raw, str) or not cas_raw.strip():
            findings.append(
                ProofFinding("FAIL", "PROOF.CAS_MISSING", spec_name, 1, "cas_script", "Proof spec requires `cas_script` for CAS-backed claims.")
            )
        else:
            cp = pathlib.Path(cas_raw)
            cp_res = (cp if cp.is_absolute() else (spec_dir / cp)).resolve()
            if not cp_res.is_file():
                findings.append(
                    ProofFinding("FAIL", "PROOF.CAS_MISSING", cp.name, 1, cp.name, f"CAS script not found: {cp_res}")
                )
            elif not skip_exec:
                pkgs = spec.get("cas_packages") or []
                if not isinstance(pkgs, list) or not all(isinstance(x, str) for x in pkgs):
                    pkgs = []
                t_sec = int(spec.get("cas_timeout_sec") or 120)
                c_f, cas_statuses = run_cas_script(cp_res, pkgs, timeout_sec=t_sec)
                findings.extend(c_f)
                for dc in discovered:
                    ent = spec_by_id.get(dc.claim_id)
                    if ent and ent.get("tier") in ("lean4_and_cas", "cas_and_smt"):
                        cid_cas = str(ent.get("cas_id") or "")
                        if cid_cas and cas_statuses.get(cid_cas) != "PASS":
                            findings.append(
                                ProofFinding(
                                    "FAIL",
                                    "PROOF.CAS_FAILED",
                                    dc.file,
                                    dc.line,
                                    dc.search_quote,
                                    f"CAS result for '{dc.claim_id}' (`cas_id={cid_cas!r}`) was {cas_statuses.get(cid_cas)!r}, expected 'PASS'.",
                                )
                            )

    if lean_files_to_check and not skip_exec:
        lp_raw = spec.get("lean_project")
        if not isinstance(lp_raw, str) or not lp_raw.strip():
            findings.append(
                ProofFinding("FAIL", "PROOF.SCHEMA", spec_name, 1, "lean_project", "Proof spec with Lean claims must specify `lean_project`.")
            )
        else:
            lp = pathlib.Path(lp_raw)
            lp_res = (lp if lp.is_absolute() else (spec_dir / lp)).resolve()
            l_timeout = int(spec.get("lean_timeout_sec") or 180)
            for lf_res, claim_bindings in sorted(lean_files_to_check.items(), key=lambda kv: str(kv[0])):
                if lf_res in lean_static_failed_files:
                    continue
                qualified: list[str] = []
                for _, thms, ns in claim_bindings:
                    for t in thms:
                        q = t if ("." in t or not ns) else f"{ns}.{t}"
                        if q not in qualified:
                            qualified.append(q)
                findings.extend(
                    verify_lean_kernel_and_axioms(
                        lean_project=lp_res,
                        lean_path=lf_res,
                        qualified_theorems=qualified,
                        allowed_axioms=allowed_axioms,
                        timeout_sec=l_timeout,
                    )
                )

    has_fail = any(f.level == "FAIL" for f in findings)
    verified_n = len(discovered) if (not has_fail and len(claim_structural_ok) == len(discovered)) else 0
    meta = {
        "formal_claims_found": len(discovered),
        "claims_verified": verified_n,
        "tiers": dict(tier_counts),
        "skip_exec": skip_exec,
        "bound_files": collect_proof_bound_files(spec_path),
    }
    return findings, meta


def write_stub_spec(manuscript: pathlib.Path, out_path: pathlib.Path) -> int:
    tex_files = expand_active_tex_files(manuscript)
    discovered = discover_tex_claims(tex_files)
    stub = {
        "schema": "proof-spec-v1",
        "description": f"Formal mathematical proof bindings for {manuscript.name}",
        "cas_script": "check_proofs_cas.py",
        "cas_packages": ["sympy", "z3-solver", "hypothesis"],
        "lean_project": "",
        "allowed_axioms": sorted(DEFAULT_ALLOWED_AXIOMS),
        "claims": [
            {
                "id": dc.claim_id,
                "env": dc.env,
                "title": dc.title,
                "statement_sha256": dc.statement_sha256,
                "tier": "lean4_and_cas",
                "cas_id": dc.claim_id,
                "lean_file": "",
                "lean_namespace": "",
                "lean_theorems": [],
                "notes": "",
            }
            for dc in discovered
        ],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(stub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote proof-spec-v1 stub with {len(discovered)} formal claim(s) -> {out_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manuscript", type=pathlib.Path, help="Main LaTeX .tex manuscript file")
    ap.add_argument("--proof-spec", type=pathlib.Path, default=None, help="Path to proof_spec.json (proof-spec-v1)")
    ap.add_argument("--extract-stub", type=pathlib.Path, default=None, help="Write an initial proof_spec.json stub with statement SHA-256s and exit")
    ap.add_argument("--skip-exec", action="store_true", help="Run schema, SHA-256, and static Lean anti-cheat checks without executing CAS/Lean")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = ap.parse_args(argv)

    if not args.manuscript.is_file():
        sys.exit(f"Manuscript file not found: {args.manuscript}")

    if args.extract_stub is not None:
        return write_stub_spec(args.manuscript, args.extract_stub)

    if args.proof_spec is None:
        tex_files = expand_active_tex_files(args.manuscript)
        discovered = discover_tex_claims(tex_files)
        rep = {
            "ok": len(discovered) == 0,
            "manuscript": str(args.manuscript.resolve()),
            "formal_claims_found": len(discovered),
            "claims": [asdict(dc) for dc in discovered],
        }
        if args.json:
            print(json.dumps(rep, indent=2, ensure_ascii=False))
        else:
            print(f"discover_tex_claims: found {len(discovered)} formal claim(s) in {args.manuscript.name}")
            for dc in discovered:
                print(f"  - [{dc.env}] {dc.claim_id} ({dc.file}:{dc.line}, sha256={dc.statement_sha256[:12]})")
        return 0 if len(discovered) == 0 else 2

    if not args.proof_spec.is_file():
        sys.exit(f"Proof spec JSON not found: {args.proof_spec}")

    findings, meta = verify_manuscript_proofs(args.manuscript, args.proof_spec, skip_exec=args.skip_exec)
    counts = collections.Counter(f.level for f in findings)
    ok = counts["FAIL"] == 0 and meta["claims_verified"] == meta["formal_claims_found"]
    report = {
        "ok": ok,
        "manuscript": str(args.manuscript.resolve()),
        "proof_spec": str(args.proof_spec.resolve()),
        **meta,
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
        print(
            f"verify_proofs {verdict}: {meta['claims_verified']}/{meta['formal_claims_found']} formal claim(s) verified "
            f"(FAIL={counts['FAIL']} WARN={counts['WARN']} INFO={counts['INFO']})"
        )
        for f in findings:
            print(f"  [{f.level}] {f.rule:<26} {f.file}:{f.line} | Search: \"{f.snippet}\" | {f.message}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
