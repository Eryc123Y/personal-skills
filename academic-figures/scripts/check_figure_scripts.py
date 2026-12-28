#!/usr/bin/env python3
"""Deterministic AST linter for Matplotlib / figure-generation Python scripts (HB-025).

Zero external dependencies (stdlib Python 3.10+). Inspects `make_fig*.py` scripts via
`ast.parse` (zero code execution) to block high-severity figure data-binding bugs:

  FIG.HARDCODED_DIR   Hardcoded directional labels ("fwd", "rev" or an explicit
                      source_to_target data key) passed into
                      plotting text/title/label/tick calls instead of deriving
                      direction tags programmatically from loaded JSON/CSV data.
                      Escape hatch: `# figlint: allow-direction-literal`
  FIG.CROSS_ARM_TEXT  A formatted string (f-string, `.format()`, or `%`) mixes
                      identifiers from distinct candidate-arm namespaces, swaps
                      paired badge-to-variable associations (e.g. `f"F3 {eta_f4} F4 {eta_f3}"`),
                      or pairs a single-arm literal badge (`$F_4$`) with a different
                      arm variable/accessor (`ord_f3`, `row.get('ord_f3')`), without
                      marking `# figlint: allow-cross-arm`.
  FIG.BYTECACHE       Invokes a Python subprocess (including via aliases, `args=`,
                      local `cmd` lists, or `uv run python` / `env python3` wrappers)
                      without `-B` (or bundled `-IB`/`-Bu`) *before* the script/module
                      or a provably active `PYTHONDONTWRITEBYTECODE` env assignment.
                      Escape hatch: `# figlint: allow-bytecache`

Examples:
  python3 -B check_figure_scripts.py figures/make_fig*.py
  python3 -B check_figure_scripts.py figures/ --json
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import pathlib
import re
import shlex
import string
import sys
from dataclasses import asdict, dataclass
from typing import Any

sys.dont_write_bytecode = True

PLOT_TEXT_METHODS = frozenset({
    "text",
    "figtext",
    "annotate",
    "set_title",
    "suptitle",
    "set_xlabel",
    "set_ylabel",
    "xlabel",
    "ylabel",
    "title",
    "set_xticklabels",
    "set_yticklabels",
    "set_xticks",
    "set_yticks",
    "xticks",
    "yticks",
    "set",
    "legend",
})
PLOT_LABEL_METHODS = frozenset({
    "plot",
    "bar",
    "barh",
    "scatter",
    "errorbar",
    "fill_between",
    "hist",
    "step",
    "stem",
    "axvline",
    "axhline",
})
PLOT_TEXT_KEYWORDS = frozenset({"s", "text", "label", "labels", "t", "xlabel", "ylabel", "title"})
SUBPROCESS_FUNCS = frozenset({"run", "Popen", "call", "check_call", "check_output"})
SKIP_DIRS = frozenset({"__pycache__", ".git", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache"})
NON_PLOT_PRINT_FUNCS = frozenset({"print", "debug", "info", "warning", "error", "exception", "critical"})

DIR_FWD_RE = re.compile(r"(?i)\bfwd\b")
DIR_REV_RE = re.compile(r"(?i)\brev\b(?!\.?\s*\d)")  # Exclude revision numbers.
RAW_DIR_SLUG_RE = re.compile(r"(?i)\b[a-z][a-z0-9]*_to_[a-z][a-z0-9]*\b")

# Compare identifiers in the same family without assuming a model, a fixed
# number of arms, or any mapping between layer indices and displayed labels.
ARM_TOKEN_RE = re.compile(r"(?:^|[_-])(?:arm[_-]?([a-z])|([a-z])(\d+))(?=$|[_-])", re.I)
ARM_LITERAL_RE = re.compile(r"(?i:\barm[\s_-]?([a-z])\b)|(?<!\\)\b([A-Z])_?\{?(\d+)\b\}?")


def _arm_id(match: re.Match[str]) -> tuple[str, str]:
    letter, prefix, number = match.groups()
    if letter:
        return "arm", "arm_" + letter.upper()
    return prefix.upper(), prefix.upper() + number


PYTHON_BIN_RE = re.compile(r"(?:^|[/\\])python(?:\d+(?:\.\d+)*)?(?:\.exe)?$", re.IGNORECASE)
SHELL_PYTHON_RE = re.compile(r"(?:^|[;&|\s])(?:/[^\s]+/)?python(?:\d+(?:\.\d+)*)?\b")
BUNDLED_B_FLAG_RE = re.compile(r"^-[A-Za-z]*B[A-Za-z]*$")
PY_OPT_TAKES_ARG = frozenset({"-W", "-X", "-Q"})


@dataclass
class Finding:
    level: str  # FAIL | WARN
    rule: str
    file: str
    line: int
    snippet: str
    message: str


def _has_escape(lines: list[str], start_line: int, end_line: int, tag: str) -> bool:
    """Bind `# figlint: <tag>` strictly to the same statement (inline or immediately preceding comment-only line)."""
    marker = f"figlint: {tag}"
    for ln_no in range(max(1, start_line), min(len(lines), max(start_line, end_line)) + 1):
        if marker in lines[ln_no - 1]:
            return True
    prev_ln = start_line - 1
    if prev_ln >= 1:
        stripped_prev = lines[prev_ln - 1].lstrip()
        if stripped_prev.startswith("#") and marker in stripped_prev:
            return True
    return False


def _line_snippet(lines: list[str], lineno: int) -> str:
    if 1 <= lineno <= len(lines):
        return lines[lineno - 1].strip()[:120]
    return ""


def _resolve_local_str_exprs(node: ast.AST, str_env: dict[str, ast.AST]) -> list[ast.AST]:
    """Expand Name aliases and IfExp branches into constituent expressions (each tick element stays separate)."""
    if isinstance(node, ast.Name) and node.id in str_env:
        return [str_env[node.id]]
    if isinstance(node, ast.IfExp):
        return _resolve_local_str_exprs(node.body, str_env) + _resolve_local_str_exprs(node.orelse, str_env)
    return [node]


def _extract_literal_units(node: ast.AST, str_env: dict[str, ast.AST], _visited: frozenset[str] = frozenset()) -> list[str]:
    """Return independent literal string units (expanding local lists, concat, .format args, Carbon M5)."""
    if isinstance(node, (ast.List, ast.Tuple)):
        units: list[str] = []
        for elt in node.elts:
            units.extend(_extract_literal_units(elt, str_env, _visited))
        return units
    if isinstance(node, ast.IfExp):
        return _extract_literal_units(node.body, str_env, _visited) + _extract_literal_units(node.orelse, str_env, _visited)
    if isinstance(node, ast.Name) and node.id in str_env and node.id not in _visited:
        return _extract_literal_units(str_env[node.id], str_env, _visited | {node.id})
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left_u = _extract_literal_units(node.left, str_env, _visited)
        right_u = _extract_literal_units(node.right, str_env, _visited)
        if len(left_u) == 1 and len(right_u) == 1:
            return [left_u[0] + right_u[0]]
        return left_u + right_u
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        base_u = _extract_literal_units(node.func.value, str_env, _visited)
        arg_u: list[str] = []
        for a in node.args:
            arg_u.extend(_extract_literal_units(a, str_env, _visited))
        for kw in node.keywords:
            arg_u.extend(_extract_literal_units(kw.value, str_env, _visited))
        return base_u + arg_u
    chunks = _extract_literal_chunks(node)
    return [" ".join(chunks)] if chunks else []


def _extract_literal_chunks(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        return [v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _extract_literal_chunks(node.left) + _extract_literal_chunks(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return _extract_literal_chunks(node.left)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return _extract_literal_chunks(node.func.value)
    return []


def _classify_tokens_to_arms(tokens: list[str]) -> dict[str, set[str]]:
    by_fam: dict[str, set[str]] = {}
    for tok in tokens:
        for match in ARM_TOKEN_RE.finditer(tok):
            family, arm = _arm_id(match)
            by_fam.setdefault(family, set()).add(arm)
    return by_fam


def _extract_expr_tokens(expr: ast.AST, arm_env: dict[str, list[str]]) -> list[str]:
    """Collect variable names, attribute names, subscript string keys, and .get()/getattr() string keys."""
    toks: list[str] = []
    for sub in ast.walk(expr):
        if isinstance(sub, ast.Name):
            toks.append(sub.id)
            if sub.id in arm_env:
                toks.extend(arm_env[sub.id])
        elif isinstance(sub, ast.Attribute):
            toks.append(sub.attr)
        elif isinstance(sub, ast.Subscript):
            sl = sub.slice
            if isinstance(sl, ast.Constant) and isinstance(sl.value, str):
                toks.append(sl.value)
            elif isinstance(sl, ast.Tuple):
                for elt in sl.elts:
                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                        toks.append(elt.value)
        elif isinstance(sub, ast.Call):
            if isinstance(sub.func, ast.Attribute) and sub.func.attr in {"get", "pop", "setdefault"}:
                if sub.args and isinstance(sub.args[0], ast.Constant) and isinstance(sub.args[0].value, str):
                    toks.append(sub.args[0].value)
            elif isinstance(sub.func, ast.Name) and sub.func.id == "getattr":
                if len(sub.args) >= 2 and isinstance(sub.args[1], ast.Constant) and isinstance(sub.args[1].value, str):
                    toks.append(sub.args[1].value)
    return toks


def _is_contrast_binop(expr: ast.AST, arm_env: dict[str, list[str]]) -> bool:
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Sub, ast.Div, ast.Add)):
        l_fam = _classify_tokens_to_arms(_extract_expr_tokens(expr.left, arm_env))
        r_fam = _classify_tokens_to_arms(_extract_expr_tokens(expr.right, arm_env))
        for fam in set(l_fam) & set(r_fam):
            if l_fam[fam] != r_fam[fam]:
                return True
    if isinstance(expr, ast.UnaryOp):
        return _is_contrast_binop(expr.operand, arm_env)
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mult):
        return _is_contrast_binop(expr.left, arm_env) or _is_contrast_binop(
            expr.right, arm_env
        )
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in {"abs", "round", "min", "max"}:
        return any(_is_contrast_binop(a, arm_env) for a in expr.args)
    return False


def _extract_literal_arms_ordered(literal_text: str) -> list[tuple[int, str, str]]:
    return [(m.start(), *_arm_id(m)) for m in ARM_LITERAL_RE.finditer(literal_text)]


def _check_ordered_formatted_cross_arm(
    node: ast.AST,
    parts_before_slots: list[str],
    slots: list[ast.AST],
    trailing_lit: str,
    lines: list[str],
    rel_name: str,
    arm_env: dict[str, list[str]],
) -> Finding | None:
    if not slots:
        return None
    start_ln = getattr(node, "lineno", 1)
    end_ln = getattr(node, "end_lineno", start_ln)
    if _has_escape(lines, start_ln, end_ln, "allow-cross-arm"):
        return None

    full_lit = " ".join(parts_before_slots + [trailing_lit])
    lit_by_fam: dict[str, set[str]] = {}
    for _, fam, aid in _extract_literal_arms_ordered(full_lit):
        lit_by_fam.setdefault(fam, set()).add(aid)

    # 1. Per-slot nearest-preceding-badge check (catches swapped labels: f"F3 {eta_f4} F4 {eta_f3}")
    var_by_fam: dict[str, set[str]] = {}
    active_badge_by_fam: dict[str, str] = {}
    for idx_s, sl in enumerate(slots):
        seg = parts_before_slots[idx_s] if idx_s < len(parts_before_slots) else ""
        seg_badges = _extract_literal_arms_ordered(seg)
        # Update active nearest badge per family from the literal segment immediately preceding this slot
        for _, fam, aid in seg_badges:
            active_badge_by_fam[fam] = aid

        if _is_contrast_binop(sl, arm_env):
            continue
        sl_fams = _classify_tokens_to_arms(_extract_expr_tokens(sl, arm_env))
        for fam, aids in sl_fams.items():
            var_by_fam.setdefault(fam, set()).update(aids)
            if len(aids) == 1 and fam in active_badge_by_fam:
                var_arm = next(iter(aids))
                badge_arm = active_badge_by_fam[fam]
                if var_arm != badge_arm:
                    return Finding(
                        "FAIL",
                        "FIG.CROSS_ARM_TEXT",
                        rel_name,
                        start_ln,
                        _line_snippet(lines, start_ln),
                        (
                            f"Formatted string pairs literal badge '{badge_arm}' with variable/key from '{var_arm}'. "
                            "Bind metrics from one arm dict or add `# figlint: allow-cross-arm`."
                        ),
                    )

    # 2. Cross-arm mixture within one family when literal omits one of the interpolated arms
    for fam, var_arms in var_by_fam.items():
        lit_arms = lit_by_fam.get(fam, set())
        # Numbered variables alone can be coordinates or unrelated metrics.
        if fam != "arm" and not lit_arms:
            continue
        if len(var_arms) >= 2 and not var_arms.issubset(lit_arms):
            missing_in_lit = sorted(var_arms - lit_arms)
            return Finding(
                "FAIL",
                "FIG.CROSS_ARM_TEXT",
                rel_name,
                start_ln,
                _line_snippet(lines, start_ln),
                (
                    f"Formatted string mixes distinct {fam} arm variables {sorted(var_arms)} "
                    f"while literal labels only {sorted(lit_arms) or ['(none)']} "
                    f"(unlabeled arm(s): {missing_in_lit}). Bind metrics from one arm dict or add `# figlint: allow-cross-arm`."
                ),
            )
    return None


def _top_level_bytecode_disabled_line(tree: ast.Module) -> int | None:
    """Return earliest top-level lineno where os.environ['PYTHONDONTWRITEBYTECODE'] is set truthy."""
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if (
                    isinstance(tgt, ast.Subscript)
                    and isinstance(tgt.value, ast.Attribute)
                    and tgt.value.attr == "environ"
                    and isinstance(tgt.slice, ast.Constant)
                    and tgt.slice.value == "PYTHONDONTWRITEBYTECODE"
                    and isinstance(stmt.value, ast.Constant)
                    and str(stmt.value.value) not in ("", "0")
                ):
                    return getattr(stmt, "lineno", 1)
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            c = stmt.value
            if (
                isinstance(c.func, ast.Attribute)
                and c.func.attr == "setdefault"
                and isinstance(c.func.value, ast.Attribute)
                and c.func.value.attr == "environ"
                and len(c.args) >= 2
                and isinstance(c.args[0], ast.Constant)
                and c.args[0].value == "PYTHONDONTWRITEBYTECODE"
                and isinstance(c.args[1], ast.Constant)
                and str(c.args[1].value) not in ("", "0")
            ):
                return getattr(stmt, "lineno", 1)
    return None


def _is_python_exe_node(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "sys" and node.attr == "executable":
        return True
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return bool(PYTHON_BIN_RE.search(node.value.strip()))
    return False


def _cmd_tokens_bytecode_status(tokens: list[str | None]) -> tuple[bool, bool, bool]:
    """Inspect a subprocess argv token list (None for dynamic non-string tokens).

    Returns (invokes_python, has_B_flag_before_script, has_isolated_I_flag_or_env_bc).
    When has_isolated_I_flag is True (e.g. `-I` without `B`), PYTHON* env vars are ignored by CPython!
    """
    py_idx: int | None = None
    env_bc_prefix = False
    for idx, tok in enumerate(tokens):
        if tok is None:
            continue
        is_py = tok == "<SYS_EXECUTABLE>" or bool(PYTHON_BIN_RE.search(tok.strip()))
        if is_py:
            if idx == 0:
                py_idx = 0
                break
            if tokens[0] is not None:
                head = pathlib.PurePosixPath(tokens[0].replace("\\", "/")).name.lower()
                if head in {"uv", "env", "nice", "timeout", "nohup"}:
                    if head == "env" and any(
                        t is not None and re.match(r"^PYTHONDONTWRITEBYTECODE=[1-9]", t)
                        for t in tokens[1:idx]
                    ):
                        env_bc_prefix = True
                    py_idx = idx
                    break
    if py_idx is None:
        return False, False, False

    has_b = False
    has_env_ignored = False
    i = py_idx + 1
    while i < len(tokens):
        tok = tokens[i]
        if tok is None or tok in {"-c", "-m", "--", "-"} or not tok.startswith("-"):
            break
        # Attached `-c...` or `-m...` terminates interpreter flags immediately (Carbon M4 + Astra M24)!
        if tok.startswith(("-c", "-m")):
            break
        if tok in PY_OPT_TAKES_ARG:
            i += 2
            continue
        if len(tok) > 2 and tok[:2] in PY_OPT_TAKES_ARG:
            i += 1
            continue
        if tok.startswith("--"):
            if tok == "--isolated":
                has_env_ignored = True
            i += 1
            continue
        # Parse bundled short flags strictly left-to-right; handle trailing arg-consuming flags (`-uW <arg>`, `-uc...`)
        consumed_next = False
        stop_opts = False
        for pos_c, ch in enumerate(tok[1:]):
            if ch in {"c", "m"}:
                stop_opts = True
                break
            if ch in {"W", "X", "Q"}:
                # If W/X/Q is the LAST char in the bundle (e.g. `-uW`), it consumes the NEXT token as its argument!
                if pos_c == len(tok) - 2:
                    consumed_next = True
                break
            if ch == "B":
                has_b = True
            if ch in {"I", "E"}:
                has_env_ignored = True
        if stop_opts:
            break
        i += 2 if consumed_next else 1
    if env_bc_prefix and not has_env_ignored:
        has_b = True
    return True, has_b, has_env_ignored


def _cmd_list_bytecode_status(elts: list[ast.AST]) -> tuple[bool, bool, bool]:
    tokens: list[str | None] = []
    for elt in elts:
        if isinstance(elt, ast.Attribute) and isinstance(elt.value, ast.Name) and elt.value.id == "sys" and elt.attr == "executable":
            tokens.append("<SYS_EXECUTABLE>")
        elif isinstance(elt, ast.Constant) and isinstance(elt.value, str):
            tokens.append(elt.value)
        else:
            tokens.append(None)
    return _cmd_tokens_bytecode_status(tokens)


def _shell_cmd_bytecode_status(cmd_s: str) -> tuple[bool, bool, bool]:
    """Parse ALL shell command segments (including single `&` background separator, M24) with shlex."""
    any_inv = False
    all_protected = True
    any_env_ignored = False
    for seg in re.split(r"(?:&&|\|\||(?<![<>])&(?![>])|;|\||\n)", cmd_s):
        seg = seg.strip()
        if not seg:
            continue
        try:
            toks = shlex.split(seg)
        except ValueError:
            toks = seg.split()
        if not toks:
            continue
        env_bc = False
        idx = 0
        while idx < len(toks) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[idx]):
            if re.match(r"^PYTHONDONTWRITEBYTECODE=[1-9]", toks[idx]):
                env_bc = True
            idx += 1
        inv, has_b, env_ign = _cmd_tokens_bytecode_status(list(toks[idx:]))
        if inv:
            any_inv = True
            if env_bc and not env_ign:
                has_b = True
            if not has_b:
                all_protected = False
                if env_ign:
                    any_env_ignored = True
    if not any_inv:
        return False, False, False
    return True, all_protected, any_env_ignored


def _call_env_kw_status(call: ast.Call, env_dicts: dict[str, bool]) -> tuple[bool, bool]:
    """Return (has_explicit_env_kw, env_sets_dont_write_bytecode)."""
    for kw in call.keywords:
        if kw.arg != "env":
            continue
        if isinstance(kw.value, ast.Dict):
            sets_bc = any(
                isinstance(k, ast.Constant)
                and k.value == "PYTHONDONTWRITEBYTECODE"
                and isinstance(v, ast.Constant)
                and str(v.value) not in ("", "0")
                for k, v in zip(kw.value.keys, kw.value.values)
            )
            return True, sets_bc
        if isinstance(kw.value, ast.Name):
            return True, bool(env_dicts.get(kw.value.id, False))
        return True, False
    return False, False


def _module_env_revoked(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Delete):
            for t in node.targets:
                if isinstance(t, ast.Subscript) and isinstance(t.value, ast.Attribute) and t.value.attr == "environ":
                    return True
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if (
                    isinstance(t, ast.Subscript)
                    and isinstance(t.value, ast.Attribute)
                    and t.value.attr == "environ"
                    and isinstance(t.slice, ast.Constant)
                    and t.slice.value == "PYTHONDONTWRITEBYTECODE"
                    and (not isinstance(node.value, ast.Constant) or str(node.value.value) in ("", "0"))
                ):
                    return True
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if (
                isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "environ"
                and node.func.attr in {"pop", "clear"}
            ):
                return True
    return False


def _resolve_format_call_ordered(fmt_str: str, call: ast.Call) -> tuple[list[str], list[ast.AST], str]:
    """Resolve positional (`{0}`, `{1}`, `{}`) and named (`{x}`) `.format(...)` placeholders in true template order."""
    kw_map = {kw.arg: kw.value for kw in call.keywords if kw.arg}
    before_parts: list[str] = []
    ordered_slots: list[ast.AST] = []
    trailing = ""
    auto_idx = 0
    try:
        parsed = list(string.Formatter().parse(fmt_str))
    except ValueError:
        return [fmt_str], list(call.args), ""
    for literal_text, field_name, _fmt_spec, _conv in parsed:
        if field_name is None:
            trailing += literal_text
            continue
        root_field = re.split(r"[.\[]", field_name, maxsplit=1)[0]
        slot_ast: ast.AST | None = None
        if root_field == "":
            if auto_idx < len(call.args):
                slot_ast = call.args[auto_idx]
            auto_idx += 1
        elif root_field.isdigit():
            pos_i = int(root_field)
            if 0 <= pos_i < len(call.args):
                slot_ast = call.args[pos_i]
        elif root_field in kw_map:
            slot_ast = kw_map[root_field]
        if slot_ast is not None:
            # Preserve attribute / subscript accessors from `{m[f4]}` or `{obj.group_3}` (M33)
            suffix_tail = field_name[len(root_field) :]
            if suffix_tail:
                for sm in re.finditer(r"\[([^\]]+)\]|\.([A-Za-z_][A-Za-z0-9_]*)", suffix_tail):
                    if sm.group(1) is not None:
                        key_s = sm.group(1).strip("'\"")
                        slot_ast = ast.Subscript(value=slot_ast, slice=ast.Constant(value=key_s), ctx=ast.Load())
                    elif sm.group(2) is not None:
                        slot_ast = ast.Attribute(value=slot_ast, attr=sm.group(2), ctx=ast.Load())
            before_parts.append(literal_text)
            ordered_slots.append(slot_ast)
        else:
            trailing += literal_text
    return before_parts, ordered_slots, trailing


def _collect_subprocess_aliases(tree: ast.Module) -> tuple[set[str], set[str]]:
    """Return (subprocess_module_aliases, imported_subprocess_func_aliases)."""
    mod_aliases: set[str] = set()
    fn_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess":
                    mod_aliases.add(alias.asname or "subprocess")
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            for alias in node.names:
                if alias.name in SUBPROCESS_FUNCS:
                    fn_aliases.add(alias.asname or alias.name)
    return mod_aliases, fn_aliases


def _check_format_call_parts(fmt_str: str, slots: list[ast.AST]) -> tuple[list[str], str]:
    """Split a `.format(...)` template string around `{...}` placeholders."""
    parts = re.split(r"\{[^{}]*\}", fmt_str)
    if len(parts) <= 1:
        return [fmt_str], ""
    before = parts[: len(slots)]
    trailing = " ".join(parts[len(slots) :])
    return before, trailing


def _check_percent_parts(fmt_str: str, slots: list[ast.AST]) -> tuple[list[str], str]:
    parts = re.split(r"%(?:\([^)]+\))?[#0\- +]?(?:\*|\d+)?(?:\.(?:\*|\d+))?[hlL]?[diouxXeEfFgGcrsa]", fmt_str)
    if len(parts) <= 1:
        return [fmt_str], ""
    before = parts[: len(slots)]
    trailing = " ".join(parts[len(slots) :])
    return before, trailing


def lint_script(path: pathlib.Path, *, direction_level: str = "FAIL") -> list[Finding]:
    findings: list[Finding] = []
    rel_name = path.name
    try:
        src = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [Finding("FAIL", "FIG.IO", rel_name, 1, str(path), f"Could not read script: {exc}")]

    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError as exc:
        return [Finding("FAIL", "FIG.SYNTAX", rel_name, exc.lineno or 1, str(exc.text or "").strip(), f"SyntaxError: {exc.msg}")]

    lines = src.splitlines()
    mod_no_bc_line = None if _module_env_revoked(tree) else _top_level_bytecode_disabled_line(tree)
    sp_mods, sp_fns = _collect_subprocess_aliases(tree)

    def _diagnostic_only_vars(stmts: list[ast.stmt]) -> set[str]:
        """Return variable names in this scope that are ONLY ever read inside print/logging/assert/raise."""
        diag_reads: set[str] = set()
        other_reads: set[str] = set()
        for st in stmts:
            is_diag = isinstance(st, (ast.Assert, ast.Raise))
            if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
                fn = st.value.func.id if isinstance(st.value.func, ast.Name) else (
                    st.value.func.attr if isinstance(st.value.func, ast.Attribute) else ""
                )
                if fn in NON_PLOT_PRINT_FUNCS:
                    is_diag = True
            for sub in ast.walk(st):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                    if is_diag:
                        diag_reads.add(sub.id)
                    else:
                        other_reads.add(sub.id)
        return diag_reads - other_reads

    def _diagnostic_only_functions(mod: ast.Module) -> set[str]:
        """Return helper function names whose calls ONLY occur inside print/logging/assert/raise (N6)."""
        diag_calls: set[str] = set()
        other_calls: set[str] = set()
        for st in ast.walk(mod):
            if isinstance(st, (ast.Assert, ast.Raise)):
                for sub in ast.walk(st):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                        diag_calls.add(sub.func.id)
            elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Call):
                cf = st.value.func.id if isinstance(st.value.func, ast.Name) else (
                    st.value.func.attr if isinstance(st.value.func, ast.Attribute) else ""
                )
                if cf in NON_PLOT_PRINT_FUNCS:
                    for arg in st.value.args:
                        for sub in ast.walk(arg):
                            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                                diag_calls.add(sub.func.id)
                    continue
                for sub in ast.walk(st):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                        other_calls.add(sub.func.id)
            elif isinstance(st, (ast.Assign, ast.AnnAssign, ast.Return)):
                for sub in ast.walk(st):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
                        other_calls.add(sub.func.id)
        return diag_calls - other_calls

    diag_only_funcs = _diagnostic_only_functions(tree)

    def _visit_scope(
        stmts: list[ast.stmt],
        parent_str_env: dict[str, ast.AST],
        parent_arm_env: dict[str, list[str]],
        parent_cmd_env: dict[str, list[ast.AST]],
        parent_env_dicts: dict[str, bool],
        in_function: bool,
        in_diag_func: bool = False,
    ) -> None:
        str_env = dict(parent_str_env)
        arm_env = dict(parent_arm_env)
        cmd_env = dict(parent_cmd_env)
        env_dicts = dict(parent_env_dicts)
        diag_only_names = _diagnostic_only_vars(stmts)

        def _scan_expr_node(root_expr: ast.AST, *, skip_cross_arm: bool = False) -> None:
            for node in ast.walk(root_expr):
                if isinstance(node, ast.Call):
                    fn_name = ""
                    if isinstance(node.func, ast.Attribute):
                        fn_name = node.func.attr
                    elif isinstance(node.func, ast.Name):
                        fn_name = node.func.id

                    # 1. FIG.HARDCODED_DIR on plotting text/title/label/tick calls
                    is_plot_text_call = fn_name in PLOT_TEXT_METHODS or fn_name.endswith(("_text", "draw_text", "put_text"))
                    is_plot_label_call = fn_name in PLOT_LABEL_METHODS
                    if is_plot_text_call or is_plot_label_call:
                        start_ln = getattr(node, "lineno", 1)
                        end_ln = getattr(node, "end_lineno", start_ln)
                        if not _has_escape(lines, start_ln, end_ln, "allow-direction-literal"):
                            text_args: list[ast.AST] = []
                            if is_plot_text_call:
                                if fn_name in {"text", "figtext"} or fn_name.endswith(("_text", "draw_text", "put_text")):
                                    if len(node.args) >= 3:
                                        text_args.append(node.args[2])
                                elif fn_name in {"set_xticks", "set_yticks", "xticks", "yticks"}:
                                    if len(node.args) >= 2:
                                        text_args.append(node.args[1])
                                elif fn_name == "legend" and node.args:
                                    # Inspect ALL positional args on `ax.legend(["rev"])`, `ax.legend(handles, ["rev"])`, `ax.legend(labels)` (M23)
                                    for larg in node.args:
                                        if isinstance(larg, (ast.List, ast.Tuple, ast.Name)):
                                            text_args.append(larg)
                                elif fn_name not in {"set", "legend"} and node.args:
                                    text_args.append(node.args[0])
                                for kw in node.keywords:
                                    if kw.arg in PLOT_TEXT_KEYWORDS:
                                        text_args.append(kw.value)
                            else:
                                for kw in node.keywords:
                                    if kw.arg in {"label", "title"}:
                                        text_args.append(kw.value)

                            hit_dir = False
                            for targ in text_args:
                                for unit in _extract_literal_units(targ, str_env):
                                    has_fwd = bool(DIR_FWD_RE.search(unit))
                                    has_rev = bool(DIR_REV_RE.search(unit))
                                    raw_slug = bool(RAW_DIR_SLUG_RE.search(unit))
                                    if (has_fwd ^ has_rev) or raw_slug:
                                        m = DIR_FWD_RE.search(unit) or DIR_REV_RE.search(unit) or RAW_DIR_SLUG_RE.search(unit)
                                        hit = m.group(0) if m else unit[:32]
                                        findings.append(
                                            Finding(
                                                direction_level,
                                                "FIG.HARDCODED_DIR",
                                                rel_name,
                                                start_ln,
                                                _line_snippet(lines, start_ln),
                                                (
                                                    f"Hardcoded direction literal '{hit}' in plotting call `{fn_name}(...)`. "
                                                    "Derive direction badge programmatically from the underlying data "
                                                    "(or mark `# figlint: allow-direction-literal`)."
                                                ),
                                            )
                                        )
                                        hit_dir = True
                                        break
                                if hit_dir:
                                    break

                    # 2b. `.format(...)` cross-arm check with true positional/named placeholder resolution
                    if not skip_cross_arm and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
                        if isinstance(node.func.value, ast.Constant) and isinstance(node.func.value.value, str):
                            before, slots, trail = _resolve_format_call_ordered(node.func.value.value, node)
                            fnd = _check_ordered_formatted_cross_arm(
                                node, before, slots, trail, lines, rel_name, arm_env
                            )
                            if fnd is not None:
                                findings.append(fnd)

                    # 3. FIG.BYTECACHE on subprocess Python invocations
                    is_subproc = (
                        isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id in sp_mods
                        and node.func.attr in SUBPROCESS_FUNCS
                    ) or (isinstance(node.func, ast.Name) and node.func.id in sp_fns)
                    if is_subproc:
                        start_ln = getattr(node, "lineno", 1)
                        end_ln = getattr(node, "end_lineno", start_ln)
                        if not _has_escape(lines, start_ln, end_ln, "allow-bytecache"):
                            cmd_arg: ast.AST | None = node.args[0] if node.args else None
                            if cmd_arg is None:
                                for kw in node.keywords:
                                    if kw.arg == "args":
                                        cmd_arg = kw.value
                                        break
                            def _flatten_cmd_expr(expr: ast.AST) -> list[ast.AST] | None:
                                if isinstance(expr, ast.Name) and expr.id in cmd_env:
                                    return list(cmd_env[expr.id])
                                if isinstance(expr, (ast.List, ast.Tuple)):
                                    return list(expr.elts)
                                if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
                                    lf = _flatten_cmd_expr(expr.left)
                                    rf = _flatten_cmd_expr(expr.right)
                                    if lf is not None:
                                        return lf + (rf if rf is not None else [expr.right])
                                return None

                            inv_py, has_b, iso_i = False, False, False
                            flat_elts = _flatten_cmd_expr(cmd_arg) if cmd_arg is not None else None
                            if flat_elts:
                                inv_py, has_b, iso_i = _cmd_list_bytecode_status(flat_elts)
                            elif isinstance(cmd_arg, ast.Name) and cmd_arg.id in str_env:
                                str_node = str_env[cmd_arg.id]
                                if isinstance(str_node, ast.Constant) and isinstance(str_node.value, str):
                                    inv_py, has_b, iso_i = _shell_cmd_bytecode_status(str_node.value)
                            elif isinstance(cmd_arg, ast.Constant) and isinstance(cmd_arg.value, str):
                                inv_py, has_b, iso_i = _shell_cmd_bytecode_status(cmd_arg.value)
                            if inv_py and not has_b:
                                has_env_kw, env_sets_bc = _call_env_kw_status(node, env_dicts)
                                mod_bc_active = mod_no_bc_line is not None and (in_function or mod_no_bc_line < start_ln)
                                # If -I (isolated mode) is passed, Python ignores PYTHONDONTWRITEBYTECODE env!
                                # If env= is explicitly passed, it replaces os.environ completely!
                                env_protects = (not iso_i) and (env_sets_bc if has_env_kw else mod_bc_active)
                                if not env_protects:
                                    findings.append(
                                        Finding(
                                            "FAIL",
                                            "FIG.BYTECACHE",
                                            rel_name,
                                            start_ln,
                                            _line_snippet(lines, start_ln),
                                            "Subprocess invokes Python without `-B` (before script/module) or effective `PYTHONDONTWRITEBYTECODE=1`.",
                                        )
                                    )

                # 2a. f-string (`JoinedStr`) cross-arm check
                elif not skip_cross_arm and isinstance(node, ast.JoinedStr):
                    before_parts: list[str] = []
                    slots = []
                    cur_lit: list[str] = []
                    for v in node.values:
                        if isinstance(v, ast.Constant) and isinstance(v.value, str):
                            cur_lit.append(v.value)
                        elif isinstance(v, ast.FormattedValue):
                            before_parts.append("".join(cur_lit))
                            cur_lit = []
                            slots.append(v.value)
                    trailing = "".join(cur_lit)
                    fnd = _check_ordered_formatted_cross_arm(
                        node, before_parts, slots, trailing, lines, rel_name, arm_env
                    )
                    if fnd is not None:
                        findings.append(fnd)

                # 2c. `%`-formatting cross-arm check (resolving named `%(key)s` mappings in template order, Carbon M5)
                elif not skip_cross_arm and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
                    if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                        fmt_s = node.left.value
                        named_rx = re.compile(r"%\(([^)]+)\)[#0\- +]?(?:\*|\d+)?(?:\.(?:\*|\d+))?[hlL]?[diouxXeEfFgGcrsa]")
                        named_ms = list(named_rx.finditer(fmt_s))
                        if named_ms:
                            dict_map: dict[str, ast.AST] = {}
                            if isinstance(node.right, ast.Dict):
                                for dk, dv in zip(node.right.keys, node.right.values):
                                    if isinstance(dk, ast.Constant) and isinstance(dk.value, str) and dv is not None:
                                        dict_map[dk.value] = dv
                            before_p: list[str] = []
                            slots = []
                            cur_pos = 0
                            for nm_m in named_ms:
                                before_p.append(fmt_s[cur_pos : nm_m.start()])
                                key_s = nm_m.group(1)
                                if key_s in dict_map:
                                    slots.append(dict_map[key_s])
                                else:
                                    slots.append(ast.Subscript(value=node.right, slice=ast.Constant(value=key_s), ctx=ast.Load()))
                                cur_pos = nm_m.end()
                            trail = fmt_s[cur_pos:]
                            fnd = _check_ordered_formatted_cross_arm(
                                node, before_p, slots, trail, lines, rel_name, arm_env
                            )
                            if fnd is not None:
                                findings.append(fnd)
                        else:
                            if isinstance(node.right, ast.Tuple):
                                slots = list(node.right.elts)
                            elif isinstance(node.right, ast.Dict):
                                slots = [v for v in node.right.values if v is not None]
                            else:
                                slots = [node.right]
                            before, trail = _check_percent_parts(fmt_s, slots)
                            fnd = _check_ordered_formatted_cross_arm(
                                node, before, slots, trail, lines, rel_name, arm_env
                            )
                            if fnd is not None:
                                findings.append(fnd)

        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _visit_scope(
                    stmt.body,
                    str_env,
                    arm_env,
                    cmd_env,
                    env_dicts,
                    in_function=True,
                    in_diag_func=(stmt.name in diag_only_funcs),
                )
                continue
            if isinstance(stmt, ast.ClassDef):
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                continue

            # Invalidate cached command list if mutated anywhere inside stmt (e.g. `cmd.remove("-B")`, `removed = cmd.pop(1)`, M24)
            for sub in ast.walk(stmt):
                if (
                    isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Attribute)
                    and isinstance(sub.func.value, ast.Name)
                    and sub.func.value.id in cmd_env
                    and sub.func.attr in {"remove", "pop", "clear", "reverse", "sort", "extend", "insert"}
                ):
                    cmd_env[sub.func.value.id] = [
                        e for e in cmd_env[sub.func.value.id]
                        if not (isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.startswith("-"))
                    ]
                elif (
                    isinstance(sub, ast.Subscript)
                    and isinstance(sub.ctx, (ast.Store, ast.Del))
                    and isinstance(sub.value, ast.Name)
                    and sub.value.id in cmd_env
                ):
                    cmd_env[sub.value.id] = [
                        e for e in cmd_env[sub.value.id]
                        if not (isinstance(e, ast.Constant) and isinstance(e.value, str) and e.value.startswith("-"))
                    ]

            # Track simple local bindings (Assign AND AnnAssign) within this scope
            assign_target: ast.AST | None = None
            assign_val: ast.AST | None = None
            if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                assign_target, assign_val = stmt.targets[0], stmt.value
            elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
                assign_target, assign_val = stmt.target, stmt.value

            assigned_diag_only = False
            if assign_target is not None and assign_val is not None:
                if isinstance(assign_target, ast.Name):
                    nm = assign_target.id
                    assigned_diag_only = nm in diag_only_names
                    if isinstance(assign_val, (ast.Constant, ast.JoinedStr, ast.IfExp, ast.List, ast.Tuple, ast.BinOp, ast.Call)):
                        str_env[nm] = assign_val
                    else:
                        str_env.pop(nm, None)
                    if isinstance(assign_val, (ast.IfExp, ast.Compare, ast.BoolOp)):
                        arm_env.pop(nm, None)
                    else:
                        toks = _extract_expr_tokens(assign_val, arm_env)
                        fam_map = _classify_tokens_to_arms(toks)
                        total_arms = sum(len(s) for s in fam_map.values())
                        if total_arms == 1:
                            arm_env[nm] = toks
                        else:
                            arm_env.pop(nm, None)
                    if isinstance(assign_val, (ast.List, ast.Tuple)):
                        cmd_env[nm] = list(assign_val.elts)
                    elif isinstance(assign_val, ast.BinOp) and isinstance(assign_val.op, ast.Add):
                        if isinstance(assign_val.left, (ast.List, ast.Tuple)):
                            cmd_env[nm] = list(assign_val.left.elts) + (list(assign_val.right.elts) if isinstance(assign_val.right, (ast.List, ast.Tuple)) else [assign_val.right])
                        else:
                            cmd_env.pop(nm, None)
                    else:
                        cmd_env.pop(nm, None)
                    if isinstance(assign_val, ast.Dict):
                        has_bc = any(
                            isinstance(k, ast.Constant)
                            and k.value == "PYTHONDONTWRITEBYTECODE"
                            and isinstance(v, ast.Constant)
                            and str(v.value) not in ("", "0")
                            for k, v in zip(assign_val.keys, assign_val.values)
                        )
                        env_dicts[nm] = has_bc
                    else:
                        env_dicts.pop(nm, None)
                elif (
                    isinstance(assign_target, ast.Subscript)
                    and isinstance(assign_target.value, ast.Name)
                    and isinstance(assign_target.slice, ast.Constant)
                    and assign_target.slice.value == "PYTHONDONTWRITEBYTECODE"
                ):
                    env_dicts[assign_target.value.id] = bool(
                        isinstance(assign_val, ast.Constant) and str(assign_val.value) not in ("", "0")
                    )

            # Skip cross-arm checks on non-plotting assert / raise / print / logging / diagnostic-only vars or helper returns
            if isinstance(stmt, (ast.Assert, ast.Raise)) or assigned_diag_only or (in_diag_func and isinstance(stmt, ast.Return)):
                _scan_expr_node(stmt, skip_cross_arm=True)
                continue
            if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
                call_fn = ""
                if isinstance(stmt.value.func, ast.Name):
                    call_fn = stmt.value.func.id
                elif isinstance(stmt.value.func, ast.Attribute):
                    call_fn = stmt.value.func.attr
                if call_fn in NON_PLOT_PRINT_FUNCS:
                    _scan_expr_node(stmt, skip_cross_arm=True)
                    continue

            # Recurse into compound statement blocks cleanly while scanning their headers
            if isinstance(stmt, ast.If):
                _scan_expr_node(stmt.test)
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                _visit_scope(stmt.orelse, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                _scan_expr_node(stmt.iter)
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                _visit_scope(stmt.orelse, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
            elif isinstance(stmt, ast.While):
                _scan_expr_node(stmt.test)
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                _visit_scope(stmt.orelse, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    _scan_expr_node(item.context_expr)
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
            elif isinstance(stmt, ast.Try):
                _visit_scope(stmt.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                for h in stmt.handlers:
                    _visit_scope(h.body, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                _visit_scope(stmt.orelse, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
                _visit_scope(stmt.finalbody, str_env, arm_env, cmd_env, env_dicts, in_function=in_function)
            else:
                _scan_expr_node(stmt)

    _visit_scope(tree.body, {}, {}, {}, {}, in_function=False)
    return findings


def collect_py_files(targets: list[pathlib.Path]) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    seen: set[pathlib.Path] = set()
    for t in targets:
        if t.is_file() and t.suffix == ".py":
            rp = t.resolve()
            if rp not in seen:
                seen.add(rp)
                files.append(rp)
        elif t.is_dir():
            for root, dirs, fns in os.walk(t):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for fn in sorted(fns):
                    if fn.endswith(".py"):
                        rp = (pathlib.Path(root) / fn).resolve()
                        if rp not in seen:
                            seen.add(rp)
                            files.append(rp)
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", type=pathlib.Path, help="Figure Python script(s) or directory(ies) to lint")
    ap.add_argument("--warn-only-direction", action="store_true", help="Downgrade FIG.HARDCODED_DIR from FAIL to WARN")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON report")
    ap.add_argument("--fail-on-warn", action="store_true", help="Exit 1 on warnings as well as failures")
    args = ap.parse_args(argv)

    missing = [str(t) for t in args.targets if not t.exists()]
    if missing:
        sys.exit(f"Target path(s) not found: {', '.join(missing)}")

    files = collect_py_files(args.targets)
    dir_level = "WARN" if args.warn_only_direction else "FAIL"
    all_findings: list[Finding] = []
    for pf in files:
        all_findings.extend(lint_script(pf, direction_level=dir_level))

    fails = sum(1 for f in all_findings if f.level == "FAIL")
    warns = sum(1 for f in all_findings if f.level == "WARN")
    ok = fails == 0 and (not args.fail_on_warn or warns == 0)
    report: dict[str, Any] = {
        "ok": ok,
        "files_checked": [str(p) for p in files],
        "summary": {"FAIL": fails, "WARN": warns},
        "findings": [asdict(f) for f in all_findings],
    }

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"check_figure_scripts: {len(files)} script(s) -> FAIL={fails} WARN={warns}")
        for f in all_findings:
            print(f"  [{f.level:4s}] {f.rule:18s} {f.file}:{f.line} | {f.snippet} | {f.message}")

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
