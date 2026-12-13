---
name: pm-discovery-prd
description: Turn frontline discovery notes and product goals into a lean, decision-ready PRD, explicit scope freeze, and black-box acceptance gates stored in the Obsidian Vault single source of truth. Use for 0-to-1 products, major milestones, or multi-role/state-machine/UI-IA changes; bypass for small bug fixes, CI/infra tweaks, or single-PR mechanical edits.
---

# Product Discovery, Lean PRD, and Scope Freeze

Use this skill to move from scattered frontline pain points, competitor research, and owner intent to a lean, verifiable product specification before engineering starts coding.

## Local Prerequisites & Single Source of Truth

- **Single source of truth (Obsidian Vault)**: Store all product discovery notes, PRDs, scope freeze records, and acceptance gates under the product folder in the configured knowledge base (default `02 Work/Products/<Product>/`, resolved from local workspace instructions).
- **Never duplicate PRDs into code repositories**: Code repositories hold implementation code and technical docs (README, architecture/API schemas, tests, deploy scripts). Link back to the Vault PRD by title and milestone; never maintain a second copy of the PRD across Git branches.
- **Vault safety**: Before any Vault write, run the local pre-write lock check if configured. Never modify owner hub notes (`Now.md`, `Home.md`, `Board.md`, `index.md`, `Key Decisions.md`) or research-only folders unless explicitly owned by this role.
- **Never mutate business code**: This skill covers product definition only. Implementation belongs to the engineering coordinator; code review belongs to the independent PR review gate.

## Trigger & Bypass Gate (Anti-Middleman Rule)

Confirm the request belongs in the PM workflow before drafting:

- **Use this skill** when at least one holds:
  1. New 0-to-1 self-developed product or major milestone release.
  2. Multi-role permissions, approval gates, state machines, core domain data-model changes, or major UI information-architecture changes.
  3. Multi-PR user-facing workflow requiring structured black-box UAT after delivery.
- **Bypass directly to engineering** when the work is a bug fix, CI/build/deploy change, infra script, single-PR mechanical tweak with no new user interaction or data model change, or an exploratory research script.

## Workflow

### 1. Ingest Existing Context First
Read existing frontline discovery logs (for example, domain-bot pain-point logs, prior `Overview.md`, existing ADRs, or competitor notes) before asking the owner anything. Research public competitor or domain details yourself; only ask the owner what only the owner knows (problem evidence, target users, hard constraints, success criteria).

### 2. Bounded Clarifying Interview (Max 3 Questions)
If the core problem, target actors, or primary success metric is missing, stop and ask **at most 3 concrete, high-leverage questions** in a single message (no PRD draft yet). Once answered, or if the owner instructs you to proceed with assumptions, write the draft and list every unresolved item explicitly under `Assumptions & Open Questions`. Never invent requirements or metrics as facts.

### 3. Draft the Lean PRD (1 to 2 Pages by Default)
Read [references/prd-template.md](references/prd-template.md) and write the shortest decision-ready document that unblocks engineering without bloat:
- Keep every section tight; omit empty boilerplate sections rather than filling them with "TBD".
- Do **not** embed volatile repository file paths or implementation code snippets inside the PRD. Focus on **What**, **Why**, **Actors & Permissions**, **Domain State Machine**, **UX Intent** (linking to `DESIGN.md` / Stitch / prototype artifacts from `pm-ui-ux-prototype`), **Hard Scope Boundaries (`In Scope` / `Out of Scope` / `Non-Goals`)**, **Edge Cases & Data Semantics** (explicitly distinguishing `NULL`/missing data from `0`, empty states, error states, and denied actions), and **Acceptance Gates (`Given / When / Then`)**.

### 4. Pre-Freeze Adversarial Self-Check
Before asking the owner to approve and freeze, apply the `P0 / P1 / P2` self-critique checklist in [references/prd-template.md](references/prd-template.md):
- Hunt for ambiguous roles, unenforceable permission rules, missing failure/empty states, silent scope creep, and untestable acceptance statements.
- Every finding must include a concrete rewrite, not vague commentary. Fix all `P0` and `P1` defects before presenting the draft.

### 5. Explicit Scope Freeze & Engineering Handoff
- Keep the PRD frontmatter status as `draft` until the owner explicitly confirms freeze.
- Upon owner approval, update status to `frozen` with the freeze date in the Vault PRD.
- Hand off to the engineering coordinator with a concise message naming:
  1. The authoritative Vault PRD path and milestone name.
  2. The locked `In Scope` / `Out of Scope` boundaries and `Acceptance Gates` count.
  3. Linked `DESIGN.md` / Google Stitch project / throwaway prototype references (if UI-facing).
- **Mid-flight scope changes**: If technical constraints or new discoveries require altering frozen scope or dropping an acceptance gate, open a short change note and get owner sign-off before updating the Vault PRD.
