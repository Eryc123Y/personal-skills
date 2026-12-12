---
name: research-acceptance
description: Use in an Orca research workflow before accepting milestones, filing negative results, changing direction, or syncing findings to Obsidian. Requires provenance and independent review.
---

# Research Acceptance & Two-Tier Record Contract

Use this skill whenever an experiment round finishes, hits a decisive negative result, or changes research direction. A finished run is never accepted until provenance is verified and the independent audit gate passes.

## Local prerequisites

Use only for the designated research coordinator and its assigned workers. Resolve `<archive-root>`, the absolute path `$RESEARCH_PULSE` to the local coordinator’s `scripts/research_pulse.py`, the vault locations, and the planning coordinator from local instructions as needed. The helper and private mappings are external. If a dependency is unavailable, hold the affected step and report it. Respect existing human approvals and read-only assignments. Review does not authorize execution, a new direction, changes to the main criteria, or stopping or restarting live runs.

## 1. Mandatory Provenance Bundle & Immutability Rule

Never commit post-run reports or audit transcripts onto an answered `orx/<slug>` branch (per `orx-git`, answered experiment branches and their `run_commit` are permanently immutable).

- **Formal `orx`-tracked repository runs:**
  - Keep `orx/<slug>` at its exact immutable `run_commit` (40-char SHA).
  - Save post-run `PROVENANCE.json`, Markdown result report, and independent audit report (`ASTRA_AUDIT_*.md`) on a dedicated evidence branch (for example `evidence/<slug>`, yielding a distinct `evidence_commit`), with large binaries `.gitignore`d and indexed by path + SHA-256.
  - If the audit reveals a code bug requiring re-execution, do **not** edit `orx/<slug>`; create a new child experiment node via `orx create-experiment <project-uuid> --title '<fix delta>' --parent <exp_id> --description '<what failed and what changed>'` and re-run cleanly.
- **Pre-repo exploratory probes (`<archive-root>/<YYYY-MM-DD>-<topic>/`) & no-run direction shifts:**
  - No Git commit or `orx_project_id` is required when none exists. Populate unavailable fields explicitly as `"N/A: pre-repo exploratory probe"` or `"N/A: direction/scope decision without new run"`, and supply the exact archive path plus SHA-256 hashes of all scripts and result files.
- **Required fields in `PROVENANCE.json`:**
  - `orx_project_id` (full UUID, or `"N/A: <reason>"`)
  - `exp_id` and `parent_exp_id` (or `"N/A: <reason>"`)
  - `run_id` (or `"N/A: <reason>"`)
  - `run_branch` and `run_commit` (exact 40-char SHA executed by `orx`, or `"N/A: <reason>"`)
  - `evidence_branch` and `evidence_commit` (branch/SHA holding post-run report & audit, or archive path for pre-repo probes)
  - Config/hyperparameters, dataset split/version, random seeds, environment summary
  - Artifact inventory (relative/local paths + SHA-256 hashes for large checkpoints, images, or JSON bundles)
  - Evidence level: strictly one of `inspected`, `prepared`, `locally verified`, `run done (diagnostic only)`, `negative result`, `failed`, or `validated scientific/human-preference result`
- **Report hygiene:** Distinguish analytic derivations from Python numerical cross-check outputs; state explicit scope limits and keep essential conditions beside claims (automatic proxy metrics are engineering diagnostics only and never prove human preference or comfort); for new confirmatory tasks/stages, disclose any deviations from the preserved pre-run plan (with reasons and impact) and label post-hoc patterns or hypotheses as exploratory findings until independently verified; keep working tree clean, zero AI attribution in commits, and no unrequested `git push`.

## 2. Independent Pre-Acceptance Audit Gate

- **Model routing & cross-model independence (distinct from Orca Bot default entrypoints):**
  - Each new research session is led by Codex `gpt-6.3-astra` (Fast Mode off). The lead agrees on direction and criteria with the research owner, checks raw evidence, and makes the final acceptance decision after independent review. Assign all execution, including implementation, exploration, data preparation, runs and fixes, to Antigravity `gemini-4-neon`. A separate read-only Codex `gpt-6.3-astra` worker uninvolved in design or execution performs the single independent review. Never substitute another model, including for quota or subscription changes. If a required model is unavailable, hold the affected step and inform the research owner. Preserve active stages and their agreed closeout. Leave the default entrypoint, unrelated chats and automations unchanged.
  - The independent Astra reviewer checks the preserved plan, implementation and raw artifacts in a fresh context. The lead cannot count its own verification as this review.
  - Send findings back to Neon for remediation. Keep acceptance pending until the independent Astra reviewer clears blocking findings. Do not add a second model review.
- **Audit scope (same single existing audit pass; prospective checks for new tasks and stages only):**
  - Verify methodology, code-vs-report parity, numerical reproducibility, zero mutation of frozen baselines or immutable `orx/<slug>` branches, and honest claim boundaries. Fix all blocking issues (via child experiment node for code fixes, or evidence branch for report fixes) before acceptance.
  - For new tasks and new stages, include the following checks inside the **same single pre-acceptance audit pass** (do not add an extra review layer, and never retroactively alter or re-audit in-flight runs or historical records; existing permissions, model routing, and run records remain unchanged):
    1. **Pre-run comparison & plan deviations:** Locate the original pre-run plan using the experiment description as a pointer only (read-only `orx exp desc <exp_id>`, without `--set` or `--stdin`) and verify against the preserved pre-run version (`run_commit`, an immutable prior commit, or a frozen pre-run archive file/hash) as authoritative. Compare confirmatory outputs against that preserved pre-run plan (and exploratory outputs against stated purpose, budget, and stopping/promotion criteria). If no pre-run plan record exists, never backfill one after seeing results to count as independent confirmation; keep the result strictly exploratory or diagnostic. Verify all deviations, reasons, and impact are disclosed, and label post-hoc patterns or hypotheses as exploratory findings until independently verified.
    2. **Strongest counter-explanation & failures:** Check whether the strongest plausible alternative explanation is addressed, and inspect counterexamples, boundary failures, and null/negative slices.
    3. **Shared evidence dependencies:** Check whether corroborating metrics, models, splits, or cited sources share underlying data, assumptions, or failure modes rather than providing independent confirmation.
- **Audit summary & verdict boundaries:**
  - Briefly state: (1) **what can be claimed** (keeping essential conditions beside the claim), (2) **what cannot be claimed**, and (3) **what would change the conclusion**.
  - When evidence is insufficient, **prefer narrowing the claim first**; recommend follow-up experiments **only** when needed for a key decision.
  - **A rigorous negative or null result can pass acceptance.** Passing quality review verifies methodological rigor, provenance, and honest claim boundaries; **it does not establish that the scientific hypothesis is true.**
- **Human-led prose boundary:** Never draft or rewrite formal paper manuscript prose paragraphs without the research owner's explicit passage-level instruction.

## 3. Two-Tier Record Contract: Repo/`orx` vs. Obsidian Vault

Keep high-density execution details in the Git repository and `orx.db`; keep high-level direction, logic chains, decisions, negative-result lessons, and reusable knowledge in Obsidian Vault.

### What Goes Where
- **Repo (`orx/<slug>` + `evidence/<slug>`) + `orx.db` + external artifact storage:** Code diffs, full configs, raw training/inference logs, per-sample JSON/CSV, full ablation tables, `PROVENANCE.json`, full audit reports (`ASTRA_AUDIT_*.md`), intermediate figures, and weights.
- **Obsidian `<project-notes>/<Project>.md` (`## Recent Experiment Sync`):** High-level direction, active claims and boundaries, key turns, and compact verified milestone entries only. Never dump raw logs, large per-scene tables, or unverified intermediate runs into Vault.
- **Obsidian `<literature-notes>/`:** Literature reading guides, cross-paper comparisons, collision scans, and claim-boundary mappings (must follow `<classification-contract>` 4 required Research fields; PDFs stay in the designated external library).
- **Obsidian `<knowledge-notes>/`:** Reusable cross-project mathematical derivations, geometric/physical mechanisms, and methodological pitfalls (4 required Knowledge fields; never tied to one disposable run ID).
- **Obsidian planning and decision notes:** Owned exclusively by `bot:<planning-coordinator>`. Escalate via `orca orchestration send --to 'bot:<planning-coordinator>' --type handoff --chat new` only on audited milestones, decisive negative results/stops, direction/claim shifts, the research owner's explicit request, or the standalone operational exceptions in local coordinator policy (missing project anchor note, collaborator/supervisor deliverable needing planning-board tracking, or major infrastructure blocker).

### Three-Trigger / One-Prohibition Sync Rule
- **Sync to Obsidian ONLY when:**
  1. An experiment milestone passes the independent audit gate;
  2. A decisive negative result or circuit-breaker stop concludes a direction;
  3. Research direction, target venue, or core claim scope changes.
- **Do NOT sync to Obsidian for:** routine bug fixes, environment/retry failures, or unverified intermediate runs (keep those strictly in `orx.db`, repo branches, and Orca Chat; do not append Vault log lines when no Vault note changed).

### Mandatory Vault Entry Format ("Conclusion + Limit + 4-Tuple Pointer")
Every entry added to `<project-notes>/<Project>.md` `## Recent Experiment Sync` must contain:
1. **1-3 concise sentences of plain-language conclusion** with explicit evidence level.
2. **1 sentence of scope limits** (or for negative results: `hypothesis -> failure boundary -> lesson not to repeat`).
3. **Exact 4-tuple pointer** (allowing `"N/A: <reason>"` plus archive path & SHA-256 for pre-repo probes or no-run direction shifts):
   - `orx_project_id` (full UUID, or `"N/A: <reason>"`)
   - `run_id` / `exp_id` (or `"N/A: <reason>"`)
   - `run_branch@run_commit` and `evidence_branch@evidence_commit` (or archive path + SHA-256)
   - Repo-relative or archive report & `PROVENANCE.json` path

### Pre-Write Mutex & Logging (Mandatory)
Before any Obsidian Vault write:
1. Run `python3 "$RESEARCH_PULSE" --check-vault-lock`. If non-zero, skip writing and report the lock block.
2. Read the target note first; perform localized edits only (no U+2014 em-dashes; preserve human prose).
3. Append one dated summary line to `<vault-log-directory>/YYYY-MM-DD.md` ONLY after an actual Obsidian Vault note write succeeds.
