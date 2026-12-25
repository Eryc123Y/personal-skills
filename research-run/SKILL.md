---
name: research-run
description: Use in an authorized research workflow before project registration, experiment planning for a run, worker dispatch, or compute launch with orx.
---

# Research Run (Agent Harness + `orx` CLI)

Use this skill whenever starting a formal research project, adding an experiment node, dispatching an implementation worker, or launching compute.

## Core Invariants

1. **Local bindings & authorization:** Resolve approved project root, `<archive-root>`, remote artifact store, compute manual, optional weight-cache skill, and timezone from local instructions. Pause and ask the research owner if any required binding is missing or before stopping/restarting live runs. Read and obey `orx compute instructions show` before any GPU or Colab work.
2. **Role & review independence:** Keep lead planning/oversight, isolated execution (worktree or scoped branch), and strictly read-only pre-acceptance review (`research-critic` or independent reviewer) separated. Follow local model-routing rules without silent model substitution or waived review independence.
3. **Single-dispatcher guard:** Each research line has **one** active dispatcher driving `orx` CLI on the primary `orx.db` controller (treat secondary machines and legacy live chats as read-only unless control is explicitly transferred).
4. **Reproducible numeric reporting:** Use deterministic scripts for extraction, aggregation, rounding, rule-based decisions, and validation across every experiment (including pilots, probes, failed runs, and revisions). Never emit model-authored numeric results or hardcoded observations/verdicts in prose or generator code. Include [../research-acceptance/references/numeric-reports.md](../research-acceptance/references/numeric-reports.md) in executor handoffs and require a read-only regeneration check before delivery.
5. **Colab GPU retention & weight cache:** Reuse compatible named sessions or allocate via browser-first default (`colab.research.google.com` -> adopt helper -> `colab exec -s <name>`, never concurrent with `colab new`). **Keep T4/L4 allocated through idle gaps, reviews, errors, and batch completion until natural expiry** unless the research owner explicitly requests release (`colab stop -s <name>`). For full tier-fallback, launcher teardown checks, and pretrained weight-cache rules, read [references/colab-and-weights.md](references/colab-and-weights.md).

## Workflow & Progressive References

| Task | Key Rule Summary | Detailed Reference |
| :--- | :--- | :--- |
| **Choose storage track** (`orx` repo vs. `<archive-root>/<YYYY-MM-DD>-<topic>/`) | Formal multi-round/paper work uses `orx.db` + Git repo; pre-repo probes use `<archive-root>` (never `/tmp/`). Storage is independent of run mode. | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§1a) |
| **Choose run mode** (Exploratory vs. Confirmatory, prospective) | Exploratory states `(purpose, budget, stop/promotion rule)`; Confirmatory freezes a 6-part pre-run plan immutably before execution and discloses any post-run deviation. | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§1b) |
| **Formal `orx` pre-launch & worker dispatch** | Full project UUID (`orx projects --json`), isolated worktree on `orx/<slug>`, literal skill paths in worker briefs, clean local commit (`run_commit`, permanently immutable once answered), launch via `orx exp run --backend local <exp_id>`. | [references/storage-and-prelaunch.md](references/storage-and-prelaunch.md) (§2) |
| **Colab GPU allocation, T4 fallback & weight cache** | Sole allocator, early allocation, browser-first adopt, 2-failure L4 -> T4 fallback check, exit-handler audit (`colab exec` over `colab run`), verified pinned weight cache restore/writeback. | [references/colab-and-weights.md](references/colab-and-weights.md) (§1-2) |
