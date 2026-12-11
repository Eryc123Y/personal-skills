#!/usr/bin/env python3
"""Read-only upstream watcher for adapted skills in personal-skills.

Compares each entry in docs/upstreams.json against its upstream GitHub branch
via `gh api` and reports only changes touching configured `watch_paths`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO_ROOT / "docs" / "upstreams.json"


def path_matches(filename: str, watch_paths: list[str]) -> bool:
    if not watch_paths:
        return True
    for pattern in watch_paths:
        if pattern.endswith("/"):
            if filename.startswith(pattern):
                return True
        elif filename == pattern:
            return True
    return False


def gh_api_json(endpoint: str, timeout: int = 20) -> tuple[dict[str, Any] | None, str | None]:
    try:
        proc = subprocess.run(
            ["gh", "api", endpoint],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        return None, "gh CLI not found"
    except subprocess.TimeoutExpired:
        return None, f"gh api timed out ({timeout}s)"
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip().splitlines()
        return None, err[0] if err else f"gh api exited {proc.returncode}"
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON from gh api: {exc}"


def check_entry(entry: dict[str, Any], timeout: int = 20) -> dict[str, Any]:
    skill = entry["skill"]
    repo = entry["repo"]
    branch = entry.get("branch", "main")
    reviewed = entry["reviewed_commit"]
    watch_paths = entry.get("watch_paths", [])

    data, err = gh_api_json(f"repos/{repo}/compare/{reviewed}...{branch}", timeout=timeout)
    if err or data is None:
        return {
            "skill": skill,
            "repo": repo,
            "branch": branch,
            "reviewed_commit": reviewed[:7],
            "status": "error",
            "error": err or "unknown error",
        }

    ahead_by = int(data.get("ahead_by", 0))
    commits = data.get("commits", []) or []
    head_sha = (
        commits[-1]["sha"][:7]
        if commits
        else str(data.get("base_commit", {}).get("sha", reviewed))[:7]
    )
    all_files = [f.get("filename", "") for f in (data.get("files") or []) if f.get("filename")]
    matched_files = [f for f in all_files if path_matches(f, watch_paths)]

    status = "relevant_updates" if matched_files else ("other_commits_only" if ahead_by > 0 else "up_to_date")
    recent_commits = [
        {
            "sha": c["sha"][:7],
            "date": (c.get("commit", {}).get("committer", {}).get("date") or "")[:10],
            "title": (c.get("commit", {}).get("message") or "").splitlines()[0],
        }
        for c in commits[-5:]
    ]
    return {
        "skill": skill,
        "repo": repo,
        "branch": branch,
        "reviewed_commit": reviewed[:7],
        "head_commit": head_sha,
        "ahead_by": ahead_by,
        "status": status,
        "matched_files": matched_files,
        "recent_commits": recent_commits if matched_files else [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path to upstreams.json")
    parser.add_argument("--timeout", type=int, default=20, help="Per-repo gh api timeout in seconds")
    parser.add_argument("--json", action="store_true", help="Emit JSON summary")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    results = [check_entry(entry, timeout=args.timeout) for entry in manifest.get("entries", [])]
    relevant = [r for r in results if r["status"] == "relevant_updates"]
    errors = [r for r in results if r["status"] == "error"]

    payload = {
        "checked": len(results),
        "has_relevant_updates": bool(relevant),
        "relevant_count": len(relevant),
        "error_count": len(errors),
        "results": results,
    }
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        for r in results:
            if r["status"] == "relevant_updates":
                files = ", ".join(r["matched_files"][:6])
                print(
                    f"[UPDATE] {r['skill']} ({r['repo']} {r['reviewed_commit']}..{r['head_commit']}, "
                    f"+{r['ahead_by']}): matched {len(r['matched_files'])} file(s): {files}"
                )
            elif r["status"] == "other_commits_only":
                print(
                    f"[CLEAN]  {r['skill']} ({r['repo']} {r['reviewed_commit']}..{r['head_commit']}, "
                    f"+{r['ahead_by']} unrelated commit(s), 0 watched-path changes)"
                )
            elif r["status"] == "up_to_date":
                print(f"[CLEAN]  {r['skill']} ({r['repo']} @ {r['reviewed_commit']}, up to date)")
            else:
                print(f"[ERROR]  {r['skill']} ({r['repo']}): {r['error']}")
    return 2 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
