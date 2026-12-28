# Storage Placement, Stage 0 Probing & Git-Native Pre-Launch Procedure

## 1. Storage Track vs. Run Mode (Independent Axes)

Storage placement (formal Git repository vs. pre-repo archive) is **independent** of launch rigor (exploratory vs. confirmatory). A formal Git project may run lightweight exploratory experiments; a confirmatory test requires a verified Stage 0 probe and a frozen pre-run plan regardless of storage track.

### 1a. Storage Placement (Formal Git Repository vs. Pre-Repo Probe)

- **Formal research project (multi-round experiments or paper-bound work):**
  - Live in a dedicated local Git repository under the approved project root, with `main` (or baseline branch) kept clean.
  - Keep large binary outputs, checkpoints, raw per-sample JSON shards, and rendered media outside Git under `<artifact-root>/<project-slug>/<run_id>/` (protected by `.gitignore` and indexed by path + 64-char SHA-256 in `PROVENANCE.json`).
  - Use a clean two-branch immutable topology:
    1. `exp/<slug>`: holds the frozen pre-run plan (`PRERUN_PLAN.json`) and exact code executed (`run_commit`). Once the run emits experimental results, `exp/<slug>` and `run_commit` are **permanently immutable** (legacy `orx/<slug>` branches obey the same contract).
    2. `evidence/<slug>`: holds post-run `PROVENANCE.json`, deterministic Markdown/table reports, and independent audit records (`evidence_commit`).
- **Pre-repo exploratory or one-off falsification probe (no repo yet):**
  - Place code, pre-run notes, and outputs strictly under `<archive-root>/<YYYY-MM-DD>-<topic>/` (never `/tmp/`). Promote to a dedicated Git repository when multi-round development begins.

### 1b. Run Mode: Exploratory vs. Confirmatory

- **Exploratory run (`R1`, allowed in Git repos and pre-repo archives):**
  - Before launch, state: (1) purpose or question, (2) budget (compute, time, or scope), and (3) stopping or promotion criteria.
- **Confirmatory run (`R2`, testing a hypothesis, mechanism, ruler, or paper claim):**
  - **Stage 0 Controlled Probe Prerequisite:** Before scaling to multi-hour GPU training or full-benchmark sweeps, isolate and verify the hypothesized failure mechanism, operator behavior, or geometric invariant in a fast Stage 0 probe:
    - `synthetic_controlled`: synthetic mathematical, projective, or physical test with known ground-truth parameters (for operators, gauges, invariants, or rulers);
    - `frozen_backbone_counterfactual`: zero-training counterfactual or representation intervention on frozen pretrained weights (mandatory when studying foundation-model bottlenecks where tiny from-scratch toy networks would distort visual priors);
    - `analytical_proof_check`: formal or numerical verification script cross-checking theoretical bounds or identities.
  - **Frozen `PRERUN_PLAN.json`:** Record and commit `PRERUN_PLAN.json` inside `run_commit` (or hash-locked archive file) before launching compute, and validate it deterministically:
    ```bash
    python3 -B <skill-dir>/scripts/check_prerun_gate.py PRERUN_PLAN.json --repo <repo_dir> --json
    ```
  - **Required `PRERUN_PLAN.json` elements:**
    1. `exp_id`, `parent_exp_id`, and `archetype` (`A_mechanism_minimal_repair`, `B_problem_ruler_baseline`, `C_invariant_bound_consequence`, or `D_rigorous_negative_boundary`);
    2. Core 6 preregistration elements: `hypothesis`, `competing_explanation`, `discriminating_prediction`, `data_metrics_controls` (including `ruler_validation` with `backbone_independence`, `parametric_invariance_test`, and `external_anchor` whenever proposing or evaluating a diagnostic metric/ruler), `falsification_criteria`, and `decision_map`;
    3. `durability_claim`: `three_year_replacement_survival` (why a future 10x larger model still needs this problem constraint, ruler, mechanism, or falsification boundary) and `minimal_intervention_scope` (why no redundant modules are bundled);
    4. `stage0_probe`: `mode`, `evidence_path_or_commit`, and `isolated_mechanism`.
  - **Post-run discipline:** Disclose any deviations from `PRERUN_PLAN.json`, their reasons, and their impact. Treat post-hoc patterns as exploratory findings until independently verified in a new confirmatory run.

## 2. Pre-Launch Checklist (Mandatory Before Every Formal Run)

1. **Confirm lineage & compute manual:** Verify `parent_exp_id`, read the local compute manual, and confirm human authorization before large sweeps or new compute tiers.
2. **Isolate execution & inject explicit skill paths:**
   - Work in an isolated `git worktree` or clean branch checkout (`exp/<slug>`) rather than mutating dirty checkouts or frozen baselines.
   - Inject literal resolved absolute paths in worker briefs (never unexpanded variables), verify readability before dispatch, and pass exact `project_slug`, `exp_id`, `parent_exp_id`, allowed repo/branch scope, and compute limits:
     - Implementation / exploration executor: `research-run/SKILL.md`, `research-acceptance/SKILL.md`, `research-acceptance/references/numeric-reports.md` (plus local weight-cache skill when pretrained weights are involved).
     - Read-only pre-run challenger: `research-run/SKILL.md`, `academic-writing/references/high-durability-archetypes.md`.
     - Read-only status inspector: `research-status/SKILL.md`.
     - Independent read-only pre-acceptance reviewer: `research-acceptance/SKILL.md`.
3. **Validate `PRERUN_PLAN.json` & commit `run_commit` on `exp/<slug>`:**
   - Run project unit/contract smoke tests and `check_prerun_gate.py PRERUN_PLAN.json --repo <repo_dir>`.
   - Stage task files only, verify clean `git status --short`, and commit locally (**zero AI attribution**, no `Co-Authored-By`, no emojis, zero `U+2014` em-dashes, **no auto-push**). Record exact 40-char SHA as `run_commit`.
4. **Launch compute cleanly:**
   - Never run heavy GPU training locally on the controller. Warm-load weights once per process, flush stdout every 30-60 s, checkpoint off-VM every ~15 min or per batch, obey Colab session retention rules, and never use dummy keep-alive loops.
   - Keep large checkpoints/media `.gitignore`d under `<artifact-root>/<project-slug>/<run_id>/` and index every artifact by path + 64-char SHA-256 in `PROVENANCE.json` on `evidence/<slug>`.
