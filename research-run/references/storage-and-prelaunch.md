# Storage Placement, Run Modes & Formal `orx` Pre-Launch Procedure

## 1. Storage Track vs. Run Mode (Independent Axes)

Storage placement (formal `orx`-tracked Git repository vs. pre-repo archive) is **independent** of launch rigor (exploratory vs. confirmatory). A formal `orx`-tracked project may run lightweight exploratory experiments; a confirmatory test requires a complete pre-run plan regardless of storage track.

### 1a. Storage Placement (Formal Project vs. Pre-Repo Probe)

- **Formal research project (multi-round experiments or paper-bound work):**
  - Live in a dedicated local Git repository under the approved project root, registered once in `orx.db` so `orx` tracks the experiment tree, immutable commit snapshots, and `run_id` ledger.
  - **One-time local registration (verified against `orx 0.2.32`):**
    1. Prepare or clone the local Git repository and confirm `main` / baseline commit is clean.
    2. In `orx 0.2.32`, local repository import in `orx up` invokes `/api/project-path/pick` (macOS native `choose folder` dialog; typed path input is for remote SSH only), `orx project import` accepts `.orx` bundles/links only, and `orx project create` requires a new or empty directory. Therefore, local repository registration requires the research owner to select the folder manually in `orx up`.
    3. Before confirming import in `orx up`, verify GitHub publication/sync stays off unless explicitly requested, and confirm Git initialization does not alter existing remotes or branches.
    4. After folder selection, run `orx projects --json` to capture the full project UUID, configure the run command via `orx project edit <project-uuid> --run-command '<cmd>'`, and shut down `orx up`. Any script or agent spawning an ephemeral `orx up` process must terminate its own PID on every exit path (for example via shell `trap`).
- **Pre-repo exploratory or one-off falsification probe (no repo yet):**
  - Do **not** register in `orx`. Place code and outputs strictly under `<archive-root>/<YYYY-MM-DD>-<topic>/` (never `/tmp/`). Promote to a dedicated Git repo + `orx` only when the research owner opens a formal project.

### 1b. Run Mode: Exploratory vs. Confirmatory (Prospective Only)

Applies prospectively to **new tasks and new stages only**; never retroactively alters in-flight runs, active study plans, or historical records.

- **Exploratory run (allowed in formal `orx` projects and pre-repo archives):**
  - Before launch, state only: (1) purpose or question, (2) budget (compute, time, or scope), and (3) stopping or promotion/escalation criteria.
- **Confirmatory run (testing a hypothesis or claim):**
  - **Pre-run plan & preservation:** Write or cite an existing complete plan, preserve it immutably before execution (committed in `run_commit`, an immutable prior commit, or a frozen pre-run archive file with hash), and cite it in the `orx` experiment `--description` when tracked in `orx`.
  - **Required 6 plan elements:** (1) hypothesis, (2) strongest plausible alternative explanation(s), (3) discriminating predictions separating them, (4) data, metrics, and controls, (5) failure or falsification criteria, and (6) decision mapping across possible outcomes.
  - **Gap-fill & authority boundary:** Fill any missing required element before running. Technical details may be completed within existing authorization; changes to research direction, core hypothesis, or main evaluation criteria require the research owner's decision.
  - **Post-run discipline:** Disclose any deviations from the preserved pre-run plan, their reasons, and their impact. Treat post-hoc patterns as exploratory findings until independently verified in a new confirmatory run.

## 2. Pre-Launch Checklist (Mandatory Before Every Formal Run)

1. **Resolve exact IDs:** Run `orx projects --json` and always pass the **full project UUID** (never a short prefix). Confirm target research line, `parent_exp_id`, and human authorization before large sweeps or new compute spend.
2. **Load authoritative runtime manuals:** `orx skill orx-experiment-tree`, `orx skill orx-git`, and `orx compute instructions show`.
3. **Isolate execution & inject explicit skill paths:**
   - Work in an isolated worktree or branch context (`git worktree add` or isolated subagent workspace) rather than mutating dirty checkouts or frozen baselines.
   - Inject literal resolved absolute paths in worker briefs (never unexpanded variables or worktree-relative guesses), verify readability before dispatch, and pass exact `orx_project_id` (full UUID), `parent_exp_id`, allowed repo/branch scope, and compute limits:
     - Implementation / exploration executor: `research-run/SKILL.md`, `research-acceptance/SKILL.md`, `research-acceptance/references/numeric-reports.md` (plus local weight-cache skill when pretrained weights are involved).
     - Read-only status inspector: `research-status/SKILL.md`.
     - Independent read-only pre-acceptance reviewer: `research-acceptance/SKILL.md`.
4. **Branch, edit, and commit cleanly on `orx/<slug>`:**
   - Create node: `orx create-experiment <project-uuid> --title '<short delta>' --parent <parent_exp_id> --description '<exploratory purpose/budget/stop rule, or confirmatory plan citation and delta>'` (omit `--parent` only for first root baseline, or pass `--baseline` for a new root).
   - Check out `orx/<slug>` inside the isolated worktree; never modify `main` or frozen baselines.
   - Stage task files only, verify clean `git status --short`, and commit locally (**zero AI attribution**, no `Co-Authored-By`, no emojis, **no auto-push**). Record SHA as `run_commit`.
   - **Immutability (`orx-git`):** Once a run answers an experiment, `orx/<slug>` and `run_commit` are **permanently immutable**. Save post-run reports/audits on `evidence/<slug>` (`evidence_commit`), and place code fixes on a new child node via `orx create-experiment`.
5. **Launch compute cleanly:**
   - Execute via `orx exp run --backend local <exp_id>` so `orx.db` records `run_commit`, `run_id`, and logs while driving approved remote compute.
   - Never run heavy GPU training locally on the controller. Warm-load weights once per process, flush stdout every 30-60 s, obey Colab retention rules, and never use dummy keep-alive loops.
   - Keep large checkpoints/media `.gitignore`d (stored in local experiment folders or remote artifact store) and indexed by path + SHA-256 in `PROVENANCE.json`.
   - When an approved remote scheduler bridge is deployed, route through that single bridge (binding `ORX_RUN_ID` to Slurm job ID or Colab session) and never submit concurrently via raw `sbatch`.
