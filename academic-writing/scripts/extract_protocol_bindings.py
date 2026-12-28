#!/usr/bin/env python3
"""Extract or verify AST-grounded Python code_bindings for protocol_spec.json (HB-024).

Zero external dependencies (stdlib Python 3.10+, pure `ast.parse` with zero code
execution). Delegates all schema validation, AST extraction, and value comparison
directly to `check_manuscript.py` so standalone `--verify` and manuscript audits
share one identical, non-vacuous validator.

Examples:
  # Emit starter code_bindings from a Python scorer file:
  python3 -B extract_protocol_bindings.py src/evaluate.py --rel-to paper

  # Verify existing code_bindings inside protocol_spec.json standalone:
  python3 -B extract_protocol_bindings.py --verify paper/protocol_spec.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import sys
from typing import Any

sys.dont_write_bytecode = True

UPPER_CONST_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")


def _load_check_manuscript():
    cm_path = pathlib.Path(__file__).resolve().parent / "check_manuscript.py"
    spec = importlib.util.spec_from_file_location("_cm_shared", cm_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_cm_shared"] = mod
    spec.loader.exec_module(mod)
    return mod


def build_bindings(
    py_files: list[pathlib.Path],
    *,
    rel_to: pathlib.Path | None = None,
    all_consts: bool = False,
) -> list[dict[str, Any]]:
    cm = _load_check_manuscript()
    bindings: list[dict[str, Any]] = []
    base = rel_to.resolve() if rel_to is not None else None
    for pf in py_files:
        resolved = pf.resolve()
        consts = cm._extract_py_module_constants(resolved)
        if base is not None:
            rel_str = pathlib.PurePosixPath(os.path.relpath(resolved, base).replace("\\", "/")).as_posix()
        else:
            rel_str = resolved.name
        for name, val in consts.items():
            if not all_consts and not UPPER_CONST_RE.match(name):
                continue
            json_val = cm._to_json_safe(val)
            bindings.append(
                {
                    "name": f"{resolved.name}::{name}",
                    "file": rel_str,
                    "ast_const": name,
                    "equals": json_val,
                }
            )
    return bindings


def verify_spec_code_bindings(spec_path: pathlib.Path) -> tuple[list[dict[str, str]], int]:
    """Verify code_bindings in a protocol_spec.json file read-only via check_manuscript's strict validator."""
    cm = _load_check_manuscript()
    findings, n_assert, _, _ = cm.check_protocol_spec([], spec_path, code_only=True)
    return [{"rule": f.rule, "message": f.message} for f in findings], n_assert


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=pathlib.Path, help="Python source file(s) to extract constants from")
    ap.add_argument("--rel-to", type=pathlib.Path, default=None, help="Base directory for relative 'file' paths (e.g. manuscript dir)")
    ap.add_argument("--all-consts", action="store_true", help="Include lowercase module constants in addition to UPPER_CASE")
    ap.add_argument("--verify", type=pathlib.Path, default=None, help="Verify code_bindings in an existing protocol_spec.json")
    ap.add_argument("--out", type=pathlib.Path, default=None, help="Optional JSON output path")
    args = ap.parse_args(argv)

    if args.verify is not None:
        errs, n_assert = verify_spec_code_bindings(args.verify)
        print(
            json.dumps(
                {"ok": not errs and n_assert > 0, "spec": str(args.verify), "assertions": n_assert, "errors": errs},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0 if (not errs and n_assert > 0) else 1

    if not args.files:
        ap.error("Provide Python source file(s) or --verify <protocol_spec.json>")

    try:
        bindings = build_bindings(args.files, rel_to=args.rel_to, all_consts=args.all_consts)
    except (OSError, UnicodeDecodeError, SyntaxError) as exc:
        print(
            json.dumps(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}", "files": [str(f) for f in args.files]},
                indent=2,
                ensure_ascii=False,
            )
        )
        return 1
    payload = {
        "schema": "protocol-spec-v1",
        "description": "Auto-extracted AST code bindings; pair with manuscript prose checks.",
        "code_bindings": bindings,
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
