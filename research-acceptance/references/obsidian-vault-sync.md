# Two-Tier Record Contract: Git-Native Repo vs. Obsidian Vault

Keep high-density execution artifacts in the Git repository and external `<artifact-root>`; keep high-level direction, logic chains, decisions, negative-result lessons, and reusable knowledge in Obsidian Vault.

## 1. Surface Placement

- **Repo (`exp/<slug>` + `evidence/<slug>`) + `<artifact-root>/<project-slug>/`:** Code diffs, `PRERUN_PLAN.json`, full configs, raw training/inference logs, per-sample JSON/CSV, full ablation tables, `PROVENANCE.json`, full audit reports, intermediate figures, and checkpoints.
- **Obsidian `<project-notes>/<Project>.md` (`## Recent Experiment Sync`):** High-level direction, active claims and boundaries, key turns, and compact verified milestone entries only. Never dump raw logs, large per-scene tables, or unverified intermediate runs into Vault.
- **Obsidian `<literature-notes>/`:** Literature reading guides, cross-paper comparisons, collision scans, and claim-boundary mappings (must follow `<classification-contract>` 4 required Research fields; PDFs stay in the external library).
- **Obsidian `<knowledge-notes>/`:** Reusable cross-project mathematical derivations, geometric/physical mechanisms, and methodological pitfalls (4 required Knowledge fields; never tied to one disposable run ID).
- **Obsidian planning/decision hubs (`Now.md`, `Board.md`, `Key Decisions.md`):** Updated in place only via the designated planning/maintenance workflow or with explicit research owner confirmation. Escalate on audited milestones, decisive negative results/stops, direction/claim shifts, missing project anchor notes, collaborator deliverables, or major infra blockers.

## 2. Three-Trigger / One-Prohibition Sync Rule

- **Sync to Obsidian ONLY when:**
  1. An experiment milestone passes the independent audit gate;
  2. A decisive negative result or circuit-breaker stop concludes a direction;
  3. Research direction, target venue, or core claim scope changes.
- **Do NOT sync to Obsidian for:** routine bug fixes, environment/retry failures, or unverified intermediate runs (keep those in repository branches and working session logs; never append Vault log lines when no Vault note changed).

## 3. Mandatory Vault Entry Format ("Conclusion + Limit + 4-Tuple Pointer")

Every entry added to `<project-notes>/<Project>.md` `## Recent Experiment Sync` must contain:
1. **1-3 concise sentences of plain-language conclusion** with explicit evidence level.
2. **1 sentence of scope limits** (or for negative results: `hypothesis -> failure boundary -> lesson not to repeat`).
3. **Exact 4-tuple pointer** (allowing `"N/A: <reason>"` plus archive path & SHA-256 for pre-repo probes or no-run direction shifts):
   - `project_slug` / repository path (or legacy `orx_project_id`)
   - `exp_id` / `run_id` (or `"N/A: <reason>"`)
   - `run_branch@run_commit` and `evidence_branch@evidence_commit` (or archive path + SHA-256)
   - Repo-relative or archive report & `PROVENANCE.json` path

## 4. Pre-Write Mutex & Logging (Mandatory)

Before any Obsidian Vault write:
1. Run the configured vault lock check (for example `python3 "$RESEARCH_PULSE" --check-vault-lock` or `brain_pulse.py --check-vault-lock`). If non-zero, skip writing and report the lock block.
2. Read the target note first; perform localized edits only (zero U+2014 em-dashes; preserve human prose).
3. Append one dated summary line to `<vault-log-directory>/YYYY-MM-DD.md` ONLY after an actual Obsidian Vault note write succeeds (never write to root `log.md`).
