---
name: pm-uat-verify
description: Run post-delivery black-box user acceptance testing (UAT) and intended-vs-implemented boundary audits against a frozen Vault PRD and Acceptance Gates. Use after engineering delivery and independent PR review pass; never replace code review or edit source code.
---

# Black-Box UAT & Intended-vs-Implemented Verification

Use this skill after engineering delivers a milestone and independent code review passes, to verify that the shipped software satisfies the frozen PRD from a real user's perspective and honors every documented boundary.

## Strict Role Boundaries

- **Never replace code review**: Do not perform code-style, refactor, or PR diff reviews (those belong exclusively to the independent PR review gate).
- **Never edit production source code or deploy**: Report defects with clear reproduction evidence back to the engineering coordinator.
- **Never silently expand scope during UAT**: Newly discovered ideas or polish wishes outside the frozen PRD go to the `P2 Backlog`, never as release blockers.
- **Vault safety**: Run the local pre-write lock check before updating Vault UAT logs. Never edit owner hub notes unless explicitly owned by this role.

## Two-Axis Verification Procedure

Read [references/uat-checklist-template.md](references/uat-checklist-template.md) for the output report structure and severity criteria.

### Axis 1: Black-Box Acceptance Gate Walkthrough
1. Load the authoritative frozen PRD (`02 Work/Products/<Product>/PRD-<Milestone>.md`) and list every `AG-*` Acceptance Gate.
2. Open the running local or staging build in an isolated browser (for example, the host built-in browser).
3. Execute each Acceptance Gate end-to-end as the real target actor:
   - Verify core happy-path journeys, navigation flow, and UX copy clarity.
   - Verify empty states, loading states, error recovery, and `NULL`/missing-data rendering (confirm missing values are never fabricated as `0` or negative deltas).
   - For domain-specific workflows (for example, content platform metrics or research data), request a quick domain sanity check from the relevant frontline domain bot when needed.
4. Record concrete observed evidence (URL/route, input used, exact rendered state, screenshot or log snippet) for every gate.

### Axis 2: Intended-vs-Implemented Boundary Audit
Check the highest-risk gaps that linters and unit tests often miss:
1. **Treat the frozen PRD as documented intent**: roles, permission matrix, approval gates, quota caps, visibility boundaries, and destructive-action confirmations.
2. **Verify actual runtime enforcement** across every crossing boundary:
   - Can a lower-privilege or unauthenticated actor reach an owner-only view or action?
   - Does a gated action actually stay blocked until explicit owner approval?
   - Are private or internal fields hidden from guest/public views?
   - If runtime evidence is inconclusive, inspect the specific enforcement point read-only (or ask engineering for the exact handler citation) before filing a finding.
3. **Never fabricate intent**: If the PRD is silent on a behavior, report it as an `Undocumented Behavior / PRD Gap`, not an engineering breach.

## Severity Triage & Evidence Discipline

Always label evidence level explicitly (`verified in browser`, `verified via API/log`, `not executed / blocked`). Never mark an untested gate as passed.

- **`P0 Blocker` (Hold Release -> Return to Engineering)**: Broken core user journey, bypassed approval or permission gate, data corruption, or misleading zeroing/leakage across a trust boundary.
- **`P1 PRD Deviation` (Hold Milestone Closeout -> Return to Engineering)**: Observable mismatch against a frozen `AG-*` Acceptance Gate or broken empty/error state defined in the PRD.
- **`P2 Backlog / Polish` (Do Not Block Release -> Log for Next Iteration)**: Visual refinements, convenience shortcuts, or new ideas discovered during testing that fall outside the frozen milestone scope.

## Closeout & Write-Back

1. Append a dated UAT summary to `02 Work/Products/<Product>/UAT-Log.md` in the Obsidian Vault (after checking Vault write lock).
2. If any `P0` or `P1` defect exists: send a single structured handoff to the engineering coordinator containing exact reproduction steps, observed vs. expected PRD gate ID (`AG-*`), and evidence; leave the milestone open for re-verification of affected gates.
3. If all Acceptance Gates pass with `0 P0` and `0 P1`: mark the milestone UAT verdict as `PASS` (or `PASS with P2 Backlog`), update the Vault product `Overview.md` / `PRD-*.md` status if authorized, and send one concise milestone closeout handoff to the owner's coordinator (`Brain`).
