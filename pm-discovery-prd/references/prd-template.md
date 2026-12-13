# Lean PRD Template & Pre-Freeze Critique Rubric

Use this structure for `02 Work/Products/<Product>/PRD-<Milestone>.md` in the Obsidian Vault. Keep initial drafts concise (about 1 to 2 pages); expand only when multi-role complexity genuinely requires it.

## 1. Document Template

```markdown
---
date: YYYY-MM-DD
updated: YYYY-MM-DD
type: prd
product: <ProductName>
milestone: <Milestone>
status: draft # draft | frozen | delivered | superseded
tags: [type/prd, topic/product]
---

# <Product>: <Milestone> PRD

## 1. Summary & Objective
- **Problem**: 1 to 2 sentences on the user pain point and why now.
- **Outcome**: 1 to 3 concrete, measurable results proving this milestone worked.
- **Related Technical Repo**: `<repo-name>` (technical docs and code live in Git; this note is the sole PRD source of truth).

## 2. Actors & Permission Matrix
| Actor / Role | Allowed Actions | Explicitly Forbidden Actions | Auth / Gate Boundary |
|---|---|---|---|
| Owner | ... | ... | ... |
| Collaborator / Guest | ... | ... | ... |

## 3. Core Objects & State Machine
- List the primary domain entities and their legal state transitions (use a short Mermaid `stateDiagram-v2` or concise transition table when helpful).
- Specify any mandatory human approval gates or irreversible transitions.

## 4. User Journeys & UX Intent
- Numbered core user journeys (Actor -> Action -> Expected System Response).
- Visual & interaction references: link to `DESIGN.md`, Google Stitch project/screens, and any owner-approved throwaway HTML prototype decisions (never embed raw throwaway HTML here).

## 5. Hard Scope Boundary
- **In Scope (this milestone)**: Bullet list of committed deliverables.
- **Out of Scope (deferred)**: Explicitly deferred items with target phase if known.
- **Non-Goals (anti-patterns)**: Things we intentionally refuse to build even if common in competitors.

## 6. Edge Cases & Data Semantics
- **Missing vs. Zero**: Define explicitly how `NULL` / unavailable metrics render (never coerce missing values to `0` or fabricate negative deltas).
- **Empty / Loading / Error / Permission-Denied States**: Define expected user guidance for each key screen.
- **External Dependencies & Failure Modes**: Quota limits, upstream API failures, partial syncs, or offline behavior.

## 7. Acceptance Gates (Black-Box Verification)
Each gate must be testable by both automated engineering tests and post-release browser UAT:

- **AG-01 (<Short Name>)**: Given <initial state/role>, when <action>, then <observable outcome and boundary enforced>.
- **AG-02 (<Short Name>)**: Given <missing/invalid/unauthorized input>, when <action>, then <safe rejection and clear feedback>.

## 8. Assumptions & Open Questions
- Mark every unverified assumption explicitly so engineering never treats guesses as facts.
```

## 2. Pre-Freeze Adversarial Self-Check Rubric

Before requesting owner sign-off, review the draft adversarially (look for weaknesses, not wins). Every issue must propose a concrete replacement wording.

| Severity | Criteria | Action |
|---|---|---|
| **P0 (Blocks Freeze)** | Missing or unenforceable permission/approval boundary; ambiguous destructive action; missing `In/Out of Scope`; contradictory state transitions; fabricated requirement without evidence. | Must rewrite before presenting to owner. |
| **P1 (Fix Before Handoff)** | Untestable or vague Acceptance Gate ("works smoothly", "looks clean"); missing empty/error/missing-data semantics; embedded volatile file paths or code implementation details. | Fix or convert into an explicit Open Question for owner. |
| **P2 (Optional Polish)** | Redundant prose that can be tightened; minor terminology inconsistency across sections. | Tighten if quick; do not inflate length. |

### Quick Pre-Freeze Checklist
1. Can an engineer tell what is **explicitly out of scope** without asking?
2. Does every permission rule specify **who is blocked** and **what observable error/state they see**?
3. Does every Acceptance Gate have a clear `Given / When / Then` pass/fail check?
4. Are `NULL` / missing data, empty views, and failure recovery explicitly addressed?
5. Are all unresolved items isolated in `Assumptions & Open Questions` rather than blended into requirements?
