---
name: research-acceptance
description: Use in a research workflow before accepting milestones, filing negative results, changing direction, or syncing findings to Obsidian. Requires provenance and independent review.
---

# Research Acceptance & Two-Tier Record Contract

Use this skill whenever an experiment round finishes, hits a decisive negative result, or changes research direction. A finished run is never accepted until provenance is verified, numeric reporting passes regeneration checks, and the independent audit gate clears all blockers.

## Local Prerequisites

Use only within the authorized research workflow. Resolve `<archive-root>`, `$RESEARCH_PULSE` (or local vault lock-check helper), and Obsidian Vault paths (`<project-notes>`, `<literature-notes>`, `<knowledge-notes>`, `<classification-contract>`, `<vault-log-directory>`) from local instructions. If a dependency is unavailable, hold the affected step and report it. Respect existing human approvals and read-only assignments. Review does not authorize execution, a new direction, changes to main criteria, or stopping/restarting live runs.

## 1. Numeric Evidence Gate (Before Review & Delivery)

Apply by default to every experiment across projects, including pilots and pre-repo probes:
- Require an independent calculation from raw records for decision-critical values, checks of both input sensitivity and final-output edits, and separately verified manifest fields when applicable. Verify actual field coverage against the final deliverables.
- Never allow measured values or computed verdicts as literals in generator code, and never accept a model's statement of accuracy in place of a reproducible script and receipt.
- For quantitative reports, summaries, and revisions, follow [numeric reporting](references/numeric-reports.md). Executors must generate numbers from raw sources and check final files by regeneration. Before review and delivery, collect the exact check command, input and output identities, coverage, and zero unexplained differences. No hand-transcribed results; route mismatches to the original executor and keep raw data/snapshots intact.
- Within the existing independent review, the reviewer independently checks field meanings, denominators, and decision logic (including affected corrections). Passing a file comparison alone cannot validate a claim. A reusable stdlib helper is bundled at [scripts/report_numbers.py](scripts/report_numbers.py) (with regression tests in [scripts/test_report_numbers.py](scripts/test_report_numbers.py)).

## 2. Mandatory Provenance Bundle & Immutability Rule

Never commit post-run reports or audit transcripts onto an answered `orx/<slug>` branch (per `orx-git`, answered experiment branches and their `run_commit` are permanently immutable).

- **Formal `orx`-tracked repository runs:**
  - Keep `orx/<slug>` at its exact immutable `run_commit` (40-char SHA).
  - Save post-run `PROVENANCE.json`, Markdown result report, and independent audit report on a dedicated evidence branch (for example `evidence/<slug>`, yielding a distinct `evidence_commit`), with large binaries `.gitignore`d and indexed by path + SHA-256.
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
- **Report hygiene:** Distinguish analytic derivations from Python numerical cross-check outputs; state explicit scope limits and keep essential conditions beside claims (automatic proxy metrics are engineering diagnostics only and never prove human preference or comfort); for new confirmatory tasks/stages, disclose any deviations from the preserved pre-run plan (with reasons and impact) and label post-hoc patterns or hypotheses as exploratory findings until independently verified; keep working tree clean, zero AI attribution in commits, zero em-dashes, and no unrequested `git push`.

## 3. Colab T4/L4 Closeout Audit

For new Colab work, include this retention rule in the read-only audit prompt:
- Verify the recorded startup request or reuse, T4 fallback after two temporary L4 failures (or concrete reason T4 was unsuitable), and actual GPU, precision, and protocol compatibility. Flag any unreported change to the planned experiment.
- Check the recorded project session name, accelerator, CU rate, checkpoint location, and final runtime state. An idle T4/L4 after success, cancellation, error, review, or batch completion is intentional; only the research owner's explicit request authorizes release.
- Flag automatic teardown in launchers or cleanup handlers. Distinguish provider expiry from an agent stop. Review is strictly read-only: never release, restart, provision, rerun, or keep a VM alive while verifying.

## 4. Independent Pre-Acceptance Audit Gate

- **Independence & routing:**
  - Return fixes to the assigned executor. A different, strictly read-only reviewer uninvolved in design or execution (such as a `research-critic` subagent or independent read-only review session following local model-routing rules) performs the single independent review even when the executor uses the same model family.
  - The independent reviewer checks the preserved plan, implementation, and raw artifacts in a fresh context. The lead cannot count its own verification as this review.
  - Keep acceptance pending until the independent reviewer clears all blocking findings. Do not add a second redundant review layer.
- **Audit scope (single pre-acceptance pass; prospective checks for new tasks and stages only):**
  - Verify methodology, code-vs-report parity, numerical reproducibility, zero mutation of frozen baselines or immutable `orx/<slug>` branches, and honest claim boundaries. Fix all blocking issues (via child experiment node for code fixes, or evidence branch for report fixes) before acceptance.
  - Include these checks inside the same single audit pass (never retroactively alter or re-audit in-flight runs or historical records):
    1. **Pre-run comparison & plan deviations:** Locate the original pre-run plan using the experiment description as a pointer only (read-only `orx exp desc <exp_id>`, without `--set` or `--stdin`) and verify against the preserved pre-run version (`run_commit`, an immutable prior commit, or a frozen pre-run archive file/hash) as authoritative. Compare confirmatory outputs against that preserved pre-run plan (and exploratory outputs against stated purpose, budget, and stopping/promotion criteria). If no pre-run plan record exists, never backfill one after seeing results; keep the result strictly exploratory or diagnostic. Verify all deviations, reasons, and impact are disclosed, and label post-hoc patterns or hypotheses as exploratory findings until independently verified.
    2. **Strongest counter-explanation & failures:** Check whether the strongest plausible alternative explanation is addressed, and inspect counterexamples, boundary failures, and null/negative slices.
    3. **Shared evidence dependencies:** Check whether corroborating metrics, models, splits, or cited sources share underlying data, assumptions, or failure modes rather than providing independent confirmation.
- **Audit summary & verdict boundaries:**
  - Briefly state: (1) **what can be claimed** (keeping essential conditions beside the claim), (2) **what cannot be claimed**, and (3) **what would change the conclusion**.
  - When evidence is insufficient, **prefer narrowing the claim first**; recommend follow-up experiments **only** when needed for a key decision.
  - **A rigorous negative or null result can pass acceptance.** Passing quality review verifies methodological rigor, provenance, and honest claim boundaries; **it does not establish that the scientific hypothesis is true.**
- **Human-led prose boundary:** Never draft or rewrite formal paper manuscript prose paragraphs without the research owner's explicit passage-level instruction.

## 5. Two-Tier Record Contract: Repo/`orx` vs. Obsidian Vault

Keep high-density execution details in the Git repository and `orx.db`; keep high-level direction, logic chains, decisions, negative-result lessons, and reusable knowledge in Obsidian Vault.

### What Goes Where
- **Repo (`orx/<slug>` + `evidence/<slug>`) + `orx.db` + external artifact storage:** Code diffs, full configs, raw training/inference logs, per-sample JSON/CSV, full ablation tables, `PROVENANCE.json`, full audit reports, intermediate figures, and weights.
- **Obsidian `<project-notes>/<Project>.md` (`## Recent Experiment Sync`):** High-level direction, active claims and boundaries, key turns, and compact verified milestone entries only. Never dump raw logs, large per-scene tables, or unverified intermediate runs into Vault.
- **Obsidian `<literature-notes>/`:** Literature reading guides, cross-paper comparisons, collision scans, and claim-boundary mappings (must follow `<classification-contract>` 4 required Research fields; PDFs stay in the designated external library).
- **Obsidian `<knowledge-notes>/`:** Reusable cross-project mathematical derivations, geometric/physical mechanisms, and methodological pitfalls (4 required Knowledge fields; never tied to one disposable run ID).
- **Obsidian planning and decision hub notes (`Now.md`, `Board.md`, `Key Decisions.md`):** Updated in place only via the designated planning/maintenance workflow or with explicit research owner confirmation. Escalate on audited milestones, decisive negative results/stops, direction/claim shifts, missing project anchor notes, collaborator deliverables needing tracking, or major infrastructure blockers.

### Three-Trigger / One-Prohibition Sync Rule
- **Sync to Obsidian ONLY when:**
  1. An experiment milestone passes the independent audit gate;
  2. A decisive negative result or circuit-breaker stop concludes a direction;
  3. Research direction, target venue, or core claim scope changes.
- **Do NOT sync to Obsidian for:** routine bug fixes, environment/retry failures, or unverified intermediate runs (keep those strictly in `orx.db`, repo branches, and working session logs; do not append Vault log lines when no Vault note changed).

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
1. Run the configured vault lock check (for example `python3 "$RESEARCH_PULSE" --check-vault-lock` or `brain_pulse.py --check-vault-lock`). If non-zero, skip writing and report the lock block.
2. Read the target note first; perform localized edits only (no U+2014 em-dashes; preserve human prose).
3. Append one dated summary line to `<vault-log-directory>/YYYY-MM-DD.md` ONLY after an actual Obsidian Vault note write succeeds (never write to root `log.md`).
