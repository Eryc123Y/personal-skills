---
name: research-status
description: Use in an Orca research workflow for read-only experiment status, run comparisons, logs, and compute health via orx.
---

# Research Status (Read-Only One-Screen Aggregator)

Use this skill to inspect experiment state, logs, metric deltas, and compute health strictly via read-only CLI commands without opening `OpenResearch.app` or driving any GUI.

Use only within the authorized research coordinator workflow. From the coordinator’s local instructions resolve `$RESEARCH_PULSE` to the absolute path of its external `scripts/research_pulse.py`, `<archive-root>` to the approved probe archive, and the reporting time zone. If a source is unavailable, mark the corresponding fields unverified and continue with available read-only evidence.

## 1. Security & No-GUI Boundary

- Do **not** drive `OpenResearch.app` via `cua-driver` for routine status checks or commands.
- `orx up` binds to a loopback address with **no authentication and no true read-only mode** (`--no-agent` only skips spawning opencode on startup; the web UI still exposes agent/terminal controls). Never expose `orx up` across devices; use this CLI workflow for routine inspection and cross-device status summaries.

## 2. Standard Read-Only Inspection Sequence (Verified on `orx 0.2.32`)

Run commands in this order and always resolve **full project UUIDs** and exact **run IDs** first:

1. **Global pulse (and optional live Colab balance):**
   ```zsh
   python3 "$RESEARCH_PULSE" --hours 24
   ```
   - Add `--live-colab` only when the local Colab CLI log (`colab.log`) is writable (in read-only sandboxes, inner `colab sessions` / `colab usage` exit non-zero even if the outer pulse exits `0`). Never claim live Colab CU balance is verified unless the inner `colab` subcommands returned exit code `0`.
2. **Project registry (full UUIDs):**
   ```zsh
   orx projects --json
   ```
3. **Experiment tree & recent runs (pass full project UUID):**
   ```zsh
   orx project view <full-project-uuid>
   orx runs <full-project-uuid>
   ```
4. **Target node status, run view, log preview & metric comparison:**
   ```zsh
   orx exp status <exp-id>
   orx exp view show <run-id>
   orx logs <run-id>
   orx metrics <parent-run-id> <child-run-id>
   ```
   - `orx exp view show` takes `<run-id>` (not `<exp-id>`).
   - `orx logs <run-id>` prints a compact summary/preview by default.
   - `orx metrics` takes explicit `<run-id>` arguments (for example `<parent-run-id> <child-run-id>`, not `<full-project-uuid>`). Always identify the parent experiment's latest successful `run_id`, confirm the compared runs share a valid comparison basis (model/split/arm comparability), and report `unavailable (no Trackio metrics logged)` whenever `orx metrics` has no data instead of fabricating deltas.
   - *(If a line is a pre-repo exploratory probe outside `orx`, inspect its directory under `<archive-root>/` and its `PROVENANCE.json` / report directly.)*

## 3. One-Screen Report Schema (Required Output Format)

Present results concisely with conclusion first and zero U+2014 em-dashes:

| Field | Required Content |
| :--- | :--- |
| **Snapshot Time** | Exact timestamp in the configured reporting time zone (include zone and UTC offset) |
| **Project & Line** | Project name, full `orx_project_id` (or archive path), active dispatcher |
| **Latest Node / Run** | `exp_id`, `orx/<slug>`, `run_id`, exact `run_commit`, current run status |
| **Parent vs. Child Delta** | Parent `exp_id`/`run_id`, comparability check, and measured metric deltas (or `unavailable` if Trackio/logs lack comparable metrics; distinguish diagnostic proxies from scientific/human-preference evidence) |
| **Anomalies / Blockers** | Errors, OOMs, `HTTP 412`/`503` retries, missing remote metric sync, or stalled processes |
| **Compute & Artifacts** | Verified live Colab sessions / CU balance (or marked unverified if read-only sandbox blocked `colab.log`), remote compute status, and exact paths to logs, `PROVENANCE.json`, and reports |

## 4. Evidence Honesty Rules

- Distinguish `running`, `run done (diagnostic only)`, `locally verified`, `negative result`, `failed`, and `validated scientific/human-preference result`.
- Never claim a run succeeded or improved human preference or comfort from a launch receipt, log preview, or proxy metric alone.
- Do not assume OpenResearch chat notifications reach Orca automatically; always verify live state directly from CLI/DB/files.
