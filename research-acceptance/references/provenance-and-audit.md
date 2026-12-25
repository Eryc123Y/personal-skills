# Provenance Bundle, Colab Closeout & Independent Pre-Acceptance Audit

## 1. Mandatory Provenance Bundle & Immutability Rule

Never commit post-run reports or audit transcripts onto an answered `orx/<slug>` branch (answered experiment branches and their `run_commit` are permanently immutable).

- **Formal `orx`-tracked repository runs:**
  - Keep `orx/<slug>` at its exact immutable `run_commit` (40-char SHA).
  - Save post-run `PROVENANCE.json`, Markdown result report, and independent audit report on a dedicated evidence branch (for example `evidence/<slug>`, yielding `evidence_commit`), with large binaries `.gitignore`d and indexed by path + SHA-256.
  - If the audit reveals a code bug requiring re-execution, do **not** edit `orx/<slug>`; create a new child experiment node via `orx create-experiment <project-uuid> --title '<fix delta>' --parent <exp_id> --description '<what failed and what changed>'` and re-run cleanly.
- **Pre-repo exploratory probes (`<archive-root>/<YYYY-MM-DD>-<topic>/`) & no-run direction shifts:**
  - Populate unavailable fields explicitly as `"N/A: pre-repo exploratory probe"` or `"N/A: direction/scope decision without new run"`, and supply exact archive path plus SHA-256 hashes of all scripts and result files.
- **Required fields in `PROVENANCE.json`:**
  - `orx_project_id` (full UUID, or `"N/A: <reason>"`)
  - `exp_id`, `parent_exp_id`, and `run_id` (or `"N/A: <reason>"`)
  - `run_branch` and `run_commit` (exact 40-char SHA executed by `orx`, or `"N/A: <reason>"`)
  - `evidence_branch` and `evidence_commit` (or archive path for pre-repo probes)
  - Config/hyperparameters, dataset split/version, random seeds, environment summary
  - Artifact inventory (paths + SHA-256 hashes for large checkpoints, images, or JSON bundles)
  - Evidence level: strictly one of `inspected`, `prepared`, `locally verified`, `run done (diagnostic only)`, `negative result`, `failed`, or `validated scientific/human-preference result`
- **Report hygiene:** Separate analytic derivations from Python numerical cross-checks; keep essential scope conditions beside claims (proxy metrics never prove human preference or comfort); disclose deviations from preserved pre-run plans and label post-hoc patterns as exploratory; keep working tree clean, zero AI attribution, zero em-dashes, and no unrequested `git push`.

## 2. Colab T4/L4 Closeout Audit (Read-Only)

Include this check in every read-only closeout audit for Colab runs:
- Verify startup request or reuse, T4 fallback after two temporary L4 failures (or concrete incompatibility reason), actual GPU, precision, and protocol parity. Flag any unreported experiment change.
- Verify recorded session name, accelerator, CU rate, external checkpoint path, and final runtime state. Idle T4/L4 retention after completion/error/review is intentional until natural expiry unless the research owner explicitly ordered release.
- Flag automatic teardown in launchers or cleanup handlers; distinguish provider expiry from agent-triggered stop. Never release, restart, provision, or rerun VMs during read-only review.

## 3. Independent Pre-Acceptance Audit Gate

- **Independence & routing:** A strictly read-only reviewer uninvolved in design or execution (`research-critic` or independent review session per local model-routing rules) inspects the preserved plan, implementation, and raw artifacts in a fresh context. The lead cannot count its own verification as this review. Return fixes to the executor; do not add a second redundant review layer.
- **Single-pass audit scope (prospective for new tasks/stages):**
  1. **Methodology, code-vs-report parity & immutability:** Verify numerical reproducibility, zero mutation of frozen baselines or answered `orx/<slug>` commits, and honest claim boundaries.
  2. **Pre-run comparison & deviations:** Read `orx exp desc <exp_id>` (read-only, without `--set` or `--stdin`) as pointer and compare results against the authoritative preserved pre-run plan (`run_commit`, prior immutable commit, or hashed archive file). Never backfill a missing pre-run plan (keep un-preregistered results exploratory/diagnostic). Verify deviations and post-hoc labels are disclosed.
  3. **Strongest counter-explanation & failures:** Check whether the strongest plausible competing explanation is addressed and inspect counterexamples, boundary failures, and null/negative slices.
  4. **Shared evidence dependencies:** Check whether corroborating metrics, models, splits, or citations share underlying data, assumptions, or failure modes rather than providing independent confirmation.
- **Verdict boundaries:** State (1) **what can be claimed** (with essential conditions attached), (2) **what cannot be claimed**, and (3) **what would change the conclusion**. Prefer narrowing claims when evidence is partial; recommend follow-up runs only when required for a key decision. **A rigorous negative or null result passes acceptance** (passing review validates rigor, provenance, and claim honesty, not that the hypothesis is true). Never draft or rewrite formal manuscript prose without explicit passage-level instruction.
