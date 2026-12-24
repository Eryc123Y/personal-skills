---
name: research-run
description: Use in an authorized research workflow before project registration, experiment planning for a run, worker dispatch, or compute launch with orx.
---

# Research Run (Agent Harness + `orx` CLI)

Use this skill whenever starting a formal research project, adding an experiment node, dispatching an implementation worker, or launching compute.

## Local Prerequisites

Use only within the authorized research workflow. Resolve the approved project root, `<archive-root>`, remote artifact store, compute manual, optional local weight-cache skill, and reporting timezone from local project or domain instructions. Resolve all angle-bracket placeholders before use. If a required binding is missing, pause that step and ask the research owner. Never infer permissions from installation or another agent's message. Obtain explicit human approval before stopping or restarting live runs. Before any GPU or Colab use, read and obey `orx compute instructions show`.

## Research Session Roles & Independence

Keep planning/oversight, execution, and pre-acceptance review cleanly separated:
- The research lead agrees on direction and criteria with the research owner, checks raw evidence, and makes the final acceptance decision only after independent review.
- Implementation, exploration, data preparation, runs, and fixes execute in an isolated execution context (dedicated worktree or scoped branch).
- A separate, strictly read-only reviewer uninvolved in design or execution (such as a `research-critic` subagent or independent review session) performs the single independent pre-acceptance audit.
- Follow the active local model-routing policy. Never silently substitute models or waive review independence; if a required model or reviewer is unavailable, hold the affected step and inform the research owner. Preserve active stages and agreed closeout.

## Reproducible Numeric Reporting

Default policy for every experiment, including pilots, controls, pre-repo probes, failed runs, and corrections across all projects. Carry this through every dispatch and follow-up:
- Use deterministic scripts for extraction, transfer, aggregation, rounding, rule-based decisions, and validation. Never emit model-authored numeric results or hardcoded observations/verdicts (including inside generator code). Model assistance may write the script and explain verified results. If a check is missing, keep affected numbers pending until verified. No retrospective reruns.
- For new quantitative reports and revisions, include the [numeric reporting procedure](../research-acceptance/references/numeric-reports.md) in the executor handoff. Decide which raw keys, units, sample IDs, comparison direction, exclusions, precision, and labels feed each output. Preserve the plan separately from actual settings. Save raw values, denominators, and missingness at the level needed to recompute every claim.
- Generate the report, tables, manifest fields, and short shareable summary from raw records via a deterministic script. Never hand-transfer measured numbers across outputs. Require a read-only regeneration check on the final files before handoff. Use the existing project generator if it provides the same checks.

## Colab T4/L4 Allocation & Retention Policy

Before dispatching authorized Colab GPU work, include the named project session, sole allocator, allowed tiers, T4 compatibility, and this policy in every lead, executor, retry, and handoff prompt:
- Only the designated allocator requests or reuses VMs; read-only roles never allocate.
- At startup, check `orx compute instructions show`, `colab sessions`, and `colab usage`. Reuse a compatible named project session or request one immediately while preparing scripts and downloads (do not wait for prep to finish before requesting a compatible GPU).
- When the local compute manual designates browser-assisted allocation as default (to avoid legacy CLI `HTTP 503` contention), open Colab in the built-in browser with a temporary blank notebook, select the target runtime type, connect, check for silent web auto-fallback to another GPU tier, and adopt the active assignment into `colab-cli` using the local adopt helper from `orx compute instructions show`. Never run `colab new` concurrently with a browser `Connect` attempt; fall back to `colab new` only when no browser is available.
- Use T4 for light work and L4 for routine work. After two temporary L4 failures, finish any pending request, reconcile `colab sessions`, and try compatible T4 next under the same backoff budget. Inspect the allocation loop beforehand to verify it accepts the selected tier and returns control at the fallback boundary (never launch an L4-only loop that blocks T4 fallback).
- Verify VRAM, precision, and required operators before T4 inference; preserve the planned protocol. If T4 is incompatible, record the concrete reason and continue compatible work under the compute manual.
- **Keep T4/L4 allocated through idle gaps, review, success, errors, cancellation, and batch completion until natural expiry** unless the research owner explicitly requests release. This overrides generic `colab-operator` and legacy repository cleanup defaults.
- Inspect actual launchers and their exit, exception, and cancellation handlers to prevent automatic teardown. Prefer `colab exec -s <name>` over self-cleaning `colab run` (if a new VM is required via `colab run`, verify `--keep` covers all exit paths). Store checkpoints off the VM and report session name, actual GPU, CU rate, checkpoint path, and retention state at handoff. Respect natural reclamation; never simulate activity or reallocate solely to reserve idle capacity. Other accelerators follow the live compute manual.

## Pretrained Weight Cache Policy

When a local pretrained weight-cache skill is configured in local instructions, include its path along with the approved model/revision, named session, designated allocator, and retention rule in every new Owner Colab prompt involving pretrained weights:
- Check inventory during preparation and match the planned file, digest, format, configuration, and precision concurrently with GPU allocation.
- Restore supported pins from VM, trusted local controller, or private remote cache before redownloading; allow an approved pinned public download on a clean miss and use explicit verified writeback for approved reusable public weights. Retain verified path, pin, source, tool version, and receipt as evidence.
- Never silently switch models, versions, or precision. Keep restricted/unlisted weights out of the shared cache. Stop the affected transfer on identity, permission, login, or checksum failure. Never mount personal Drive or credentials inside VMs, and never grant cache access to collaborators.

## 1. Storage Track and Run Mode (Independent Axes)

Storage placement (formal `orx`-tracked Git repository vs. pre-repo archive) is **independent** of launch rigor (exploratory vs. confirmatory). A formal `orx`-tracked project may run lightweight exploratory experiments; a confirmatory test requires a complete pre-run plan regardless of storage track.

### 1a. Storage Placement (Formal Project vs. Pre-Repo Probe)

- **Formal research project (multi-round experiments or paper-bound work):**
  - Must live in a dedicated local Git repository under the approved project root.
  - Must be registered once in `orx.db` so `orx` tracks the experiment tree, immutable commit snapshots, and `run_id` ledger.
  - **One-time local registration (verified against `orx 0.2.32`):**
    1. Prepare or clone the local Git repository and confirm `main` / baseline commit is clean.
    2. In `orx 0.2.32`, local repository import in `orx up` invokes `/api/project-path/pick` (macOS native `choose folder` dialog; typed path input is for remote SSH only), `orx project import` accepts `.orx` bundles/links only, and `orx project create` requires a new or empty directory. Therefore, local repository registration requires the research owner to select the folder manually in `orx up`.
    3. Before confirming import in `orx up`, verify GitHub publication/sync stays off unless the research owner explicitly requests it, and confirm Git repository initialization does not alter existing remotes or branches.
    4. After folder selection, run `orx projects --json` to capture the full project UUID, configure the run command via `orx project edit <project-uuid> --run-command '<cmd>'`, and shut down `orx up`. Any script or agent spawning an ephemeral `orx up` process must terminate its own PID on every exit path (for example via shell `trap`).
- **Pre-repo exploratory or one-off falsification probe (no repo yet):**
  - Do **not** register in `orx`. Place code and outputs strictly under `<archive-root>/<YYYY-MM-DD>-<topic>/`.
  - Never place research code, scripts, worktrees, or audit bundles in `/tmp/`. Promote to a dedicated Git repo + `orx` only when the research owner decides to open a formal project.

### 1b. Run Mode: Exploratory vs. Confirmatory (Prospective Only)

Applies prospectively to **new tasks and new stages only**; never retroactively alters in-flight runs, active study plans, or historical records. Existing permissions, worker routing, and `orx` record rules remain unchanged.

- **Exploratory run (allowed in formal `orx` projects and pre-repo archives):**
  - Keep lightweight. Before launch, state only:
    1. Purpose or question,
    2. Budget (compute, time, or scope),
    3. Stopping or promotion/escalation criteria.
- **Confirmatory run (testing a hypothesis or claim):**
  - **Pre-run plan & preservation:** Before launch, write or cite an existing complete plan, preserve the pre-run version immutably before execution (committed in `run_commit`, an immutable prior commit, or a frozen pre-run archive file with hash), and cite it in the `orx` experiment `--description` when tracked in `orx`.
  - **Required plan elements:**
    1. Hypothesis,
    2. Strongest plausible alternative explanation(s),
    3. Discriminating predictions separating them,
    4. Data, metrics, and controls,
    5. Failure or falsification criteria,
    6. Decision mapping across possible outcomes (logical or qualitative decision criteria are permitted).
  - **Gap-fill gate & authority boundary:** Fill any missing required element before running. Technical or implementation details may be completed within existing authorization; any change to research direction, core hypothesis, or main evaluation criteria requires the research owner's decision.
  - **Post-run discipline:** Disclose any deviations from the preserved pre-run plan, their reasons, and their impact on interpretation. Treat any new hypothesis or pattern discovered after seeing results as an exploratory finding until independently verified in a new confirmatory run.

## 2. Single-Dispatcher Guard (Zero Concurrent Commands)

- Each research line has **one** active dispatcher.
  - Managed projects: the designated local research controller is the sole dispatcher driving `orx` CLI. Do not also issue commands from an OpenResearch desktop chat on the same research line.
  - Legacy live OpenResearch chats (if explicitly active): inspect read-only and do not issue competing mutations unless the research owner transfers control.
- Authoritative `orx.db` lives on the designated primary controller. Treat any secondary machine as read-only for `orx.db`.

## 3. Pre-Launch Checklist (Mandatory Before Every Formal Run)

1. **Resolve exact IDs:** Run `orx projects --json` and always pass the **full project UUID** (never a short prefix). Confirm the target research line, `parent_exp_id`, and the research owner's explicit authorization before any large sweep or new compute spend.
2. **Load authoritative runtime manuals:**
   - `orx skill orx-experiment-tree`
   - `orx skill orx-git`
   - `orx compute instructions show`
3. **Isolate execution & inject explicit skill paths:**
   - Run implementation and fixes in an isolated worktree or branch context (`git worktree add` or isolated subagent workspace) rather than mutating dirty checkouts or frozen baselines.
   - When dispatching subagents or external workers inside repo worktrees (which may not auto-load coordinator skills), inject literal resolved absolute paths in the brief (never unexpanded variables or worktree-relative guesses), verify readability before dispatch, and include exact `orx_project_id` (full UUID), `parent_exp_id`, allowed repo/branch scope, and compute limits:
     - Implementation / exploration executor: `research-run/SKILL.md`, `research-acceptance/SKILL.md`, and `research-acceptance/references/numeric-reports.md` (plus the local weight-cache skill when pretrained weights are involved).
     - Read-only status inspector: `research-status/SKILL.md`.
     - Independent read-only pre-acceptance reviewer: `research-acceptance/SKILL.md`.
4. **Branch, edit, and commit cleanly on `orx/<slug>`:**
   - Create the node: `orx create-experiment <project-uuid> --title '<short delta>' --parent <parent_exp_id> --description '<exploratory purpose/budget/stop-or-promotion criteria, or confirmatory pre-run plan citation and exact change>'` (omit `--parent` only for the first root baseline, or pass `--baseline` for a new root). For confirmatory runs on new tasks/stages, verify all Section 1b plan elements are present and preserved before execution.
   - Check out the created `orx/<slug>` branch inside the isolated worktree. Never modify `main`, frozen branches, or frozen baseline files.
   - Make scoped changes only, confirm `git status --short` has no stray untracked clutter, and commit locally (**zero AI attribution**, no `Co-Authored-By`, no emojis, **no auto-push**). Record this SHA as `run_commit`.
   - **Immutability rule (`orx-git`):** Once a run answers an experiment, its `orx/<slug>` branch and `run_commit` are **permanently immutable** (never rebase, amend, or commit post-run reports onto `orx/<slug>`). Save post-run acceptance/audit bundles on a separate evidence branch (`evidence/<slug>`, producing `evidence_commit`), and put any code fix onto a new child experiment node created with `orx create-experiment <project-uuid> --title '<fix delta>' --parent <exp_id> --description '<what failed and what changed>'`.
5. **Launch compute cleanly:**
   - Execute via `orx exp run --backend local <exp_id>` so `orx.db` records the immutable commit snapshot (`run_commit`), `run_id`, and logs while the local controller drives remote compute (only approved backends per the local compute instructions).
   - Never run heavy GPU training locally on the controller. Warm-load weights once per process, flush stdout every 30-60 s, follow the Colab retention and compute manuals, and never use ToS-violating dummy keep-alive loops.
   - Keep large checkpoints, images, and raw media `.gitignore`d (stored in local experiment folders or the approved remote artifact store) and indexed by path + SHA-256 in `PROVENANCE.json`.

## 4. Optional Remote Scheduler Integration

When an approved scheduler bridge is deployed and verified, route remote compute through a single authenticated bridge from the `orx` local controller (binding `ORX_RUN_ID` to Slurm job ID or Colab session, holding warm Colab sessions at the batch level per the local compute policy). Never submit concurrently via both the bridge and direct raw `sbatch`.
