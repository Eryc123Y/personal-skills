# Colab GPU Allocation, Retention & Weight Cache Policy

## 1. Colab T4/L4 Allocation & Retention Policy

Before dispatching authorized Colab GPU work, include the named project session, sole allocator, allowed tiers, T4 compatibility, and this policy in every lead, executor, retry, and handoff prompt:

- **Sole allocator:** Only the designated allocator requests or reuses VMs; read-only roles never allocate.
- **Early allocation:** At startup, read the local compute manual and check `colab sessions` and `colab usage`. Reuse a compatible named project session or request one immediately while preparing scripts and downloads (do not wait for prep to finish before requesting a compatible GPU).
- **Browser-assisted default:** When the local compute manual designates browser-assisted allocation as default (to avoid legacy CLI `HTTP 503` contention), open Colab in the built-in browser with a blank notebook, select the target runtime type, connect, verify actual GPU/VRAM/CU rate against silent web auto-fallback to another GPU tier, and adopt the active assignment into `colab-cli` using the local adopt helper. Never run `colab new` concurrently with a browser `Connect` attempt; fall back to `colab new` only when no browser is available.
- **Tier selection & fallback:** Use T4 for light work and L4 for routine work. After two temporary L4 failures, finish any pending request, reconcile `colab sessions`, and try compatible T4 next under the same backoff budget. Inspect the allocation loop beforehand to verify it accepts the selected tier and returns control at the fallback boundary (never launch an L4-only loop that blocks T4 fallback). Verify VRAM, precision, and required operators before T4 inference; preserve the planned protocol. If T4 is incompatible, record the concrete reason and continue compatible work under the compute manual.
- **Retention rule:** **Keep T4/L4 allocated through idle gaps, review, success, errors, cancellation, and batch completion until natural expiry** unless the research owner explicitly requests release (`colab stop -s <name>`). This overrides generic `colab-operator` and legacy repository cleanup defaults.
- **Exit-path & checkpoint audit:** Inspect actual launchers and their exit, exception, and cancellation handlers to prevent automatic teardown. Prefer `colab exec -s <name>` over self-cleaning `colab run` (if a new VM is required via `colab run`, verify `--keep` covers all exit paths). Store checkpoints off the VM and report session name, actual GPU, CU rate, checkpoint path, and retention state at handoff. Respect natural reclamation; never simulate activity or reallocate solely to reserve idle capacity. Other accelerators follow the live compute manual.

## 2. Pretrained Weight Cache Policy

When a local pretrained weight-cache skill is configured in local instructions, include its path along with the approved model/revision, named session, designated allocator, and retention rule in every new Owner Colab prompt involving pretrained weights:

- Check inventory during preparation and match the planned file, digest, format, configuration, and precision concurrently with GPU allocation.
- Restore supported pins from VM, trusted local controller, or private remote cache before redownloading; allow an approved pinned public download on a clean miss and use explicit verified writeback for approved reusable public weights. Retain verified path, pin, source, tool version, and receipt as evidence.
- Never silently switch models, versions, or precision. Keep restricted/unlisted weights out of the shared cache. Stop the affected transfer on identity, permission, login, or checksum failure. Never mount personal Drive or credentials inside VMs, and never grant cache access to collaborators.
