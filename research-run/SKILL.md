---
name: research-run
description: Use in an authorized research workflow before experiment planning, Stage 0 controlled mechanism probing, pre-run preregistration, worker dispatch, or compute launch in a Git-Native experiment repository.
---

# Research Run (Git-Native Experiment Harness)

Use this skill whenever starting a formal research experiment, verifying Stage 0 mechanism probes, freezing a confirmatory `PRERUN_PLAN.json`, dispatching an implementation worker, or launching remote GPU compute.

## Core Invariants

1. **Local bindings & authorization:** Resolve approved project root, `<artifact-root>`, `<archive-root>`, remote artifact store, compute manual, optional weight-cache skill, and timezone from local instructions. Pause and ask the research owner if any required binding is missing or before stopping/restarting live runs. Read and obey the local compute manual before any GPU or Colab work.
2. **Role & review independence:** Keep lead planning/oversight, isolated execution (worktree or scoped `exp/<slug>` branch), and strictly read-only pre-run (`research-theorist`) / pre-acceptance (`research-critic`) review separated. Follow local model-routing rules without silent model substitution or waived review independence.
3. **Git-Native branch immutability:** Commit execution code and `PRERUN_PLAN.json` cleanly onto `exp/<slug>` (`run_commit`) before running compute. Once a run produces experimental outputs, `exp/<slug>` and `run_commit` are **permanently immutable** (legacy `orx/<slug>` branches obey the same rule). Commit post-run `PROVENANCE.json`, reports, and audits onto `evidence/<slug>` (`evidence_commit`), and place code fixes on a new `exp/<child-slug>` branch.
4. **Stage 0 controlled probe & deterministic pre-run gate:** Before launching multi-hour confirmatory runs, isolate the root mechanism or invariant in a fast Stage 0 controlled probe (`synthetic_controlled`, `frozen_backbone_counterfactual`, or `analytical_proof_check`) and validate `PRERUN_PLAN.json` via `python3 -B <skill-dir>/scripts/check_prerun_gate.py <PRERUN_PLAN.json>`.
5. **Reproducible numeric reporting:** Use deterministic scripts for extraction, aggregation, rounding, rule-based decisions, and validation across every experiment (including pilots, probes, failed runs, and revisions). Never emit model-authored numeric results or hardcoded observations/verdicts in prose or generator code. Include [../research-acceptance/references/numeric-reports.md](../research-acceptance/references/numeric-reports.md) in executor handoffs and require a read-only regeneration check before delivery.
6. **Colab GPU retention & weight cache:** Reuse compatible named sessions or allocate via browser-first default (`colab.research.google.com` -> adopt helper -> `colab exec -s <name>`, never concurrent with `colab new`). **Keep T4/L4 allocated through idle gaps, reviews, errors, and batch completion until natural expiry** unless the research owner explicitly requests release (`colab stop -s <name>`). For full tier-fallback, launcher teardown checks, and pretrained weight-cache rules, read [references/colab-and-weights.md](references/colab-and-weights.md).

## Workflow & Progressive References

| Task | Key Rule Summary | Detailed Reference |
| :--- | :--- | :--- |
| **Choose storage track** (Git repo vs. `<archive-root>/<YYYY-MM-DD>-<topic>/`) | Multi-round/paper work uses a Git repo (`exp/<slug>` + `evidence/<slug>`) + external `<artifact-root>/<project>/`; pre-repo probes use `<archive-root>` (never `/tmp/`). | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§1a) |
| **Choose run mode & Stage 0 probe** (Exploratory vs. Confirmatory) | Exploratory states `(purpose, budget, stop/promotion rule)`; Confirmatory completes a Stage 0 controlled probe, freezes `PRERUN_PLAN.json`, and passes `scripts/check_prerun_gate.py`. | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§1b-1c) |
| **Git-Native pre-launch & worker dispatch** | Isolated worktree/branch `exp/<slug>`, literal skill paths in worker briefs, clean local commit (`run_commit`, permanently immutable once answered), external binary storage indexed by SHA-256. | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§2) |
| **Colab GPU allocation, T4 fallback & weight cache** | Sole allocator, early allocation, browser-first adopt, 2-failure L4 -> T4 fallback check, exit-handler audit (`colab exec` over `colab run`), verified pinned weight cache restore/writeback. | [references/colab-and-weights.md](references/colab-and-weights.md) (§1-2) |
