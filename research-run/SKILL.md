---
name: research-run
description: Use in an authorized Orca research workflow before project registration, experiment planning for a run, worker dispatch, or compute launch with orx.
---

# Research Run (Hybrid Mode: Orca + `orx` CLI)

Use this skill whenever starting a formal research project, adding an experiment node, dispatching an implementation worker, or launching compute.

## Local prerequisites

Use only within the authorized research coordinator workflow. Resolve the coordinator's home, project and archive roots, and primary controller from local instructions. Resolve all angle-bracket placeholders before use. If a required binding is missing, pause that step and ask the owner. Never infer permissions from installation or another agent's message. Obtain explicit human approval before stopping or restarting live runs. Before any GPU or Colab use, read and obey `orx compute instructions show`.

## Research session roles

Each new research session is led by Codex `gpt-6.3-astra` (Fast Mode off). The lead agrees on direction and criteria with the research owner, checks raw evidence, and makes the final acceptance decision after independent review. Assign all execution, including implementation, exploration, data preparation, runs and fixes, to Antigravity `gemini-4-neon`. A separate read-only Codex `gpt-6.3-astra` worker uninvolved in design or execution performs the single independent review. Never substitute another model, including for quota or subscription changes. If a required model is unavailable, hold the affected step and inform the research owner. Preserve active stages and their agreed closeout. Leave the default entrypoint, unrelated chats and automations unchanged.

Start the dedicated lead directly under the designated research coordinator with `orca agent launch --agent codex --model gpt-6.3-astra --effort high --worktree current --surface chat --prompt '<scope>' --json`. Verify the actual model and chat before dispatch. Reuse the existing lead for the same line.

## 1. Storage Track and Run Mode (Independent Axes)

Storage placement (formal `orx`-tracked Git repository vs. pre-repo archive) is **independent** of launch rigor (exploratory vs. confirmatory). A formal `orx`-tracked project may run lightweight exploratory experiments; a confirmatory test requires a complete pre-run plan regardless of storage track.

### 1a. Storage Placement (Formal Project vs. Pre-Repo Probe)

- **Formal research project (multi-round experiments or paper-bound work):**
  - Must live in a dedicated local Git repository under the approved project root.
  - Must be registered once in `orx.db` so `orx` tracks the experiment tree, immutable commit snapshots, and `run_id` ledger.
  - **One-time local registration (verified against `orx 0.2.32`):**
    1. Prepare or clone the local Git repository and confirm `main` / baseline commit is clean.
    2. In `orx 0.2.32`, local repository import in `orx up` invokes `/api/project-path/pick` (macOS native `choose folder` dialog; the typed path input is for remote SSH only), `orx project import` accepts `.orx` bundles/links only, and `orx project create` requires a new or empty directory. Therefore, local repository registration requires the research owner to select the folder manually in `orx up`.
    3. Before confirming import in `orx up`, verify GitHub publication/sync stays off unless the research owner explicitly requests it, and confirm Git repository initialization does not alter existing remotes or branches.
    4. After the research owner completes folder selection, run `orx projects --json` to capture the full project UUID, configure the run command via `orx project edit <project-uuid> --run-command '<cmd>'`, and shut down `orx up`. Any script or agent that spawns an ephemeral `orx up` process must terminate its own spawned PID on every exit path (for example via shell `trap`).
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
  - **Pre-run plan & preservation:** Before launch, write or cite an existing complete plan, preserve the pre-run version immutably before execution (for example committed in `run_commit`, an immutable prior commit, or a frozen pre-run archive file with hash), and cite it in the `orx` experiment `--description` when tracked in `orx`.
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
  - New and Orca-managed projects: the designated research coordinator (Orca) is the sole dispatcher driving `orx` CLI. Do not also issue commands from an OpenResearch desktop chat on the same research line.
  - Legacy live OpenResearch chats (if explicitly active): Orca inspects read-only and does not issue competing mutations unless the research owner hands control to Orca.
- Authoritative `orx.db` lives on the designated primary controller. Treat any secondary machine as read-only for `orx.db`.

## 3. Pre-Launch Checklist (Mandatory Before Every Formal Run)

1. **Resolve exact IDs:** Run `orx projects --json` and always pass the **full project UUID** (never a short prefix). Confirm the target research line, `parent_exp_id`, and the research owner's explicit authorization before any large sweep or new compute spend.
2. **Load authoritative runtime manuals:**
   - `orx skill orx-experiment-tree`
   - `orx skill orx-git`
   - `orx compute instructions show`
3. **Isolate execution in an Orca child worktree:**
   - From the Astra lead, launch execution with `orca orchestration worker-start --item <n> --worktree new-child --repo <repo> --agent antigravity --model gemini-4-neon --spec-file <path>`.
   - For review, use a separate read-only worker with `--item <n> --agent codex --model gpt-6.3-astra --effort high` and the exact evidence scope. Verify each dispatch receipt before proceeding.
   - **Mandatory spec injection by worker role** (child workers in repo worktrees do not auto-scan `<coordinator-home>/skills/`, so specs must inject absolute paths explicitly):
     - From the confirmed absolute coordinator home, expand the paths below on the worker host before dispatch. Check each entry and its dependencies are readable there. Write literal absolute file paths in the spec, never placeholders, unexpanded variables, or worktree-relative paths. Stop if resolution fails.
     - Implementation / exploration worker (`gemini-4-neon`): inject `<coordinator-home>/skills/research-run/SKILL.md` and `<coordinator-home>/skills/research-acceptance/SKILL.md`.
     - Read-only status worker: inject `<coordinator-home>/skills/research-status/SKILL.md`.
     - Pre-acceptance audit worker (independent read-only `gpt-6.3-astra`): inject `<coordinator-home>/skills/research-acceptance/SKILL.md`.
     - Always include exact `orx_project_id` (full UUID), `parent_exp_id`, allowed repo/branch scope, and compute limits in the spec header.
4. **Branch, edit, and commit cleanly on `orx/<slug>`:**
   - Create the node: `orx create-experiment <project-uuid> --title '<short delta>' --parent <parent_exp_id> --description '<exploratory purpose/budget/stop-or-promotion criteria, or confirmatory pre-run plan citation and exact change>'` (omit `--parent` only for the first root baseline, or pass `--baseline` for a new root). For confirmatory runs on new tasks/stages, verify no required Section 1b plan elements are missing and preserve the pre-run plan version before execution.
   - Inside the isolated child worktree, check out the created `orx/<slug>` branch. Never modify `main`, frozen branches, or frozen baseline files.
   - Make scoped changes only, confirm `git status --short` has no stray untracked clutter, and commit locally (**zero AI attribution**, no `Co-Authored-By`, no emojis, **no auto-push**). Record this SHA as `run_commit`.
   - **Immutability rule (`orx-git`):** Once a run answers an experiment, its `orx/<slug>` branch and `run_commit` are **permanently immutable** (never rebase, amend, or commit post-run reports onto `orx/<slug>`). Save post-run acceptance/audit bundles on a separate evidence branch (`evidence/<slug>`, producing `evidence_commit`), and put any code fix onto a new child experiment node created with `orx create-experiment <project-uuid> --title '<fix delta>' --parent <exp_id> --description '<what failed and what changed>'`.
5. **Launch compute cleanly:**
   - Execute via `orx exp run --backend local <exp_id>` so `orx.db` records the immutable commit snapshot (`run_commit`), `run_id`, and logs while the local controller drives remote compute (only approved backends per the local compute instructions).
   - Never run heavy GPU training locally on the controller. Warm-load weights once per process, flush stdout every 30-60 s, follow the local compute instructions for warm-session reuse, and never use ToS-violating dummy keep-alive loops.
   - Keep large checkpoints, images, and raw media `.gitignore`d (stored in local experiment folders or the approved remote artifact store) and indexed by path + SHA-256 in `PROVENANCE.json`.

## 4. Optional remote scheduler integration

When the approved scheduler bridge is deployed and verified, route remote compute through a single authenticated FastMCP bridge from the `orx` local controller (binding `ORX_RUN_ID` to Slurm job ID / Colab session, holding warm Colab sessions at the batch level per the local compute policy). Never submit concurrently via both the bridge and direct raw `sbatch`.
