# Provenance Bundle, Colab Closeout & Independent Pre-Acceptance Audit

## 1. Mandatory Git-Native Provenance Bundle & Immutability Rule

Never commit post-run reports or audit transcripts onto an answered `exp/<slug>` (or legacy `orx/<slug>`) branch (answered experiment branches and their `run_commit` are permanently immutable).

- **Formal Git repository runs:**
  - Keep `exp/<slug>` (or legacy `orx/<slug>`) at its exact immutable `run_commit` (40-char SHA).
  - Save post-run `PROVENANCE.json`, Markdown result report, and independent audit report on a dedicated evidence branch (`evidence/<slug>`, yielding `evidence_commit`), with large binaries `.gitignore`d under `<artifact-root>/<project-slug>/<run_id>/` and indexed by path + 64-char SHA-256.
  - Validate `PROVENANCE.json` deterministically before calling the independent reviewer (pass `--transcript <transcript.jsonl>` whenever held-out test splits are declared via `heldout_test_globs` / `eval_test_markers` to enforce zero direct test-file peeking and zero post-test in-branch code mutation):
    ```bash
    python3 -B <skill-dir>/scripts/check_provenance.py PROVENANCE.json --repo <repo_dir> --report FINAL_REPORT.md --transcript <transcript.jsonl> --json
    ```
  - If the audit reveals a code bug requiring re-execution, do **not** edit `exp/<slug>`; create a new child branch `exp/<child-slug>` from the appropriate parent commit and re-run cleanly.
- **Pre-repo exploratory probes (`<archive-root>/<YYYY-MM-DD>-<topic>/`) & no-run direction shifts:**
  - Populate unavailable Git fields explicitly as `"N/A: pre-repo exploratory probe"` or `"N/A: direction/scope decision without new run"`, and supply exact archive path plus 64-char SHA-256 hashes of all scripts and result files.
- **Required fields in `PROVENANCE.json`:**
  - `project_slug` (or legacy `orx_project_id` for backward compatibility)
  - `exp_id`, `parent_exp_id`, and `run_id` (or `"N/A: <reason>"`)
  - `run_branch` and `run_commit` (exact 40-char SHA executed, or `"N/A: <reason>"`)
  - `evidence_branch` and `evidence_commit` (40-char SHA distinct from `run_commit`, `"SELF_REFERENTIAL_AT_COMMIT_TIME..."` prior to evidence commit, or archive path for pre-repo probes)
  - `config`, `dataset_split`, `seeds`, and `environment`
  - `artifacts` inventory (paths + 64-char SHA-256 digests for checkpoints, raw evaluation JSONs, or media bundles)
  - `evidence_level`: strictly one of `inspected`, `prepared`, `locally verified`, `run done (diagnostic only)`, `negative result`, `failed`, or `validated scientific/human-preference result`
- **Report hygiene:** Separate analytic derivations from Python numerical cross-checks; keep essential scope conditions beside claims (proxy metrics never prove human preference or comfort); disclose deviations from preserved `PRERUN_PLAN.json` and label post-hoc patterns as exploratory; keep working tree clean, zero AI attribution, zero `U+2014` em-dashes, and no unrequested `git push`.

## 2. Colab T4/L4 Closeout Audit (Read-Only)

Include this check in every read-only closeout audit for Colab runs:
- Verify startup request or reuse, T4 fallback after two temporary L4 failures (or concrete incompatibility reason), actual GPU, precision, and protocol parity. Flag any unreported experiment change.
- Verify recorded session name, accelerator, CU rate, external checkpoint path, and final runtime state. Idle T4/L4 retention after completion/error/review is intentional until natural expiry unless the research owner explicitly ordered release (`colab stop -s <name>`).
- Flag automatic teardown in launchers or cleanup handlers; distinguish provider expiry from agent-triggered stop. Never release, restart, provision, or rerun VMs during read-only review.

## 3. Independent Pre-Acceptance Audit Gate

- **Independence & routing:** A strictly read-only reviewer uninvolved in design or execution (`research-critic` or independent review session per local model-routing rules) inspects the preserved plan, implementation, and raw artifacts in a fresh context. The lead cannot count its own verification as this review. Return fixes to the executor; do not add a second redundant review layer.
- **Single-pass audit scope:**
  1. **Methodology, code-vs-report parity & immutability:** Run `check_provenance.py` and `exp_diff.py` first; verify numerical reproducibility, zero mutation of frozen baselines or answered `exp/<slug>` / `orx/<slug>` commits, and honest claim boundaries.
  2. **Pre-run comparison & deviations:** Compare results against the preserved `PRERUN_PLAN.json` (committed in `run_commit`, prior immutable commit, or hashed archive file). Never backfill a missing pre-run plan (keep un-preregistered results exploratory/diagnostic). Verify deviations and post-hoc labels are disclosed.
  3. **Strongest counter-explanation & minimal-intervention necessity:** Check whether the strongest plausible competing explanation is ruled out, inspect counterexamples/boundary failures/null slices, and apply Occam's Razor (verify whether any bundled sub-module or auxiliary loss is unnecessary to demonstrate the core mechanism).
  4. **Shared evidence dependencies & Ruler-Building 4-Gate Audit:** Check whether corroborating metrics, models, splits, or citations share underlying data, assumptions, or failure modes. Whenever an evaluation metric or diagnostic protocol ("ruler") is proposed or relied upon, verify all four gates:
     - *Backbone & Lineage Independence*: zero shared depth/flow/generative weights or surrogate lineage between judge and evaluated pipeline;
     - *Parametric Monotonicity & Invariance*: strictly monotonic response to controlled synthetic degradations and invariance to nuisance transforms;
     - *External Ground-Truth Anchor*: verified alignment against exact analytical/physical ground truth or independent offline human preference records;
     - *Diagnostic Stratification*: counterfactual/regime breakdown preventing single-scalar gaming or rapid saturation.
- **Verdict boundaries:** State (1) **what can be claimed** (with essential conditions attached), (2) **what cannot be claimed**, and (3) **what would change the conclusion**. Prefer narrowing claims when evidence is partial; recommend follow-up runs only when required for a key decision. **A rigorous negative or null result passes acceptance** (passing review validates rigor, provenance, and claim honesty, not that the hypothesis is true). Never draft or rewrite formal manuscript prose without explicit passage-level instruction.
