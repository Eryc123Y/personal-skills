---
name: research-status
description: Use in a research workflow for read-only experiment status, Git-Native branch comparisons, logs, and compute health.
---

# Research Status (Read-Only Git-Native Aggregator)

Use this skill to inspect experiment state, Git-Native execution/evidence branches, metric deltas, and compute health strictly via read-only CLI commands without driving any GUI.

Use only within the authorized research workflow. From local project or domain instructions, resolve `$RESEARCH_PULSE` to the absolute path of the external status helper (when configured), `<artifact-root>` to the external binary artifact directory, `<archive-root>` to the approved probe archive, and the reporting timezone. If a source is unavailable, mark the corresponding fields unverified and continue with available read-only evidence.

## 1. Read-Only & Reporting Boundaries

- Use read-only CLI or script output for live status. For experimental numbers and derived comparisons, use verified generated artifacts or follow the [numeric reporting procedure](../research-acceptance/references/numeric-reports.md).
- Never ask a model to transcribe, aggregate, or round experimental results by hand. Missing or unchecked data remain explicitly unverified. Keep reporting progress and blockers without waiting for final results.

## 2. Colab T4/L4 Read-Only Status Policy

- At startup, check the named project session and allocator read-only. Report request, assignment, and inference separately. Flag delayed allocation during preparation or repeated L4-only retries after two temporary failures when T4 is compatible. Report the next eligible attempt or specific blocker to the lead without competing with the allocator.
- Report job state separately from runtime state. A named T4/L4 can be intentionally retained for extended idle periods, including after success, failure, cancellation, or review. Idle time alone never establishes abandonment.
- Report the session name, actual GPU, CU rate, and checkpoint location when available, and mark unavailable data unverified. Only the research owner can authorize releasing that session (`colab stop -s <name>`). This status role is strictly read-only: never stop, restart, provision, renew, or generate activity to prevent idle expiry.

## 3. Standard Read-Only Inspection Sequence (Git-Native)

Run commands in this order:

1. **Global pulse (when `$RESEARCH_PULSE` is configured):**
   ```zsh
   python3 "$RESEARCH_PULSE" --hours 24
   ```
   - Add `--live-colab` only when the local Colab CLI log (`colab.log`) is writable (in read-only sandboxes, inner `colab sessions` / `colab usage` exit non-zero even if the outer pulse exits `0`). Never claim live Colab CU balance is verified unless the inner `colab` subcommands returned exit code `0`.
2. **Git-Native experiment & evidence branches in the target repository:**
   ```zsh
   git -C <repo-dir> for-each-ref --sort=-committerdate \
     --format='%(committerdate:iso8601) %(objectname:short) %(refname:short) %(subject)' \
     refs/heads/exp refs/heads/evidence refs/heads/orx | head -n 20
   ```
3. **Deterministic parent-child comparison (`exp_diff.py`):**
   - Compare local files/directories or compare directly across two Git refs without switching branches:
   ```zsh
   python3 -B <skill-dir>/scripts/exp_diff.py <parent_path> <child_path> --strict --json
   python3 -B <skill-dir>/scripts/exp_diff.py --git-refs <repo-dir> \
     evidence/<parent-slug>:PROVENANCE.json evidence/<child-slug>:PROVENANCE.json --strict --json
   ```
   - Verifies identical sample denominators `N`, dataset/split/hardware parity, detects `NaN`/`Inf`, and tags diagnostic proxy metrics automatically.
   - *(If a line is a pre-repo exploratory probe, inspect its directory under `<archive-root>/` and its `PROVENANCE.json` / report directly.)*

## 4. One-Screen Report Schema (Required Output Format)

Present results concisely with conclusion first and zero U+2014 em-dashes:

| Field | Required Content |
| :--- | :--- |
| **Snapshot Time** | Exact timestamp in the configured reporting timezone (include zone and UTC offset) |
| **Project & Line** | Project slug, repository path (or archive path), active branch |
| **Latest Node / Run** | `exp_id`, `exp/<slug>` (or legacy `orx/<slug>`), exact 40-char `run_commit`, `evidence/<slug>@evidence_commit`, current status |
| **Parent vs. Child Delta** | Parent `exp_id`/ref, comparability check from `exp_diff.py`, and verified generated metric deltas (distinguishing diagnostic proxies from scientific/human-preference evidence) |
| **Anomalies / Blockers** | Errors, OOMs, `HTTP 412`/`503` retries, denominator drift, `NaN`/`Inf`, or stalled processes |
| **Compute & Artifacts** | Verified live Colab sessions / CU balance (or marked unverified if read-only sandbox blocked `colab.log`), retention state, remote compute status, and exact paths to `<artifact-root>`, `PROVENANCE.json`, and reports |

## 5. Evidence Honesty Rules

- Distinguish `running`, `run done (diagnostic only)`, `locally verified`, `negative result`, `failed`, and `validated scientific/human-preference result`.
- Never claim a run succeeded or improved human preference or comfort from a launch receipt, log preview, or automatic proxy metric alone.
- Always verify live state directly from Git refs, `<artifact-root>`, and CLI output rather than relying on chat summaries.
