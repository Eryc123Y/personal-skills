---
name: pr-review-checklist
description: How to review a pull request diff and report risky changes, each with file and line.
---

# Reviewing a pull request

Before reading code, confirm this is an independent read-only review context (never the same session that implemented the change) for the exact repository and PR. Keep other projects and PRs out of the review context.

Check the PR's single review record, pre-filter rules, and no-progress circuit breaker before starting:
- Run `python3 <skill-dir>/scripts/pr_preflight.py --repo <repo-root> --base <base-ref> --head <head-ref> --json` first to collapse exploratory `git diff --stat` turns into one deterministic pre-digest (exact handwritten business-logic LOC, high-risk surface touches, em-dashes, unjustified ignore directives, and `> 80`-line functions).
- Issue `FAST_TRACK_PASS` directly without substantive review ONLY when the PR meets Trivial Fast-Track thresholds (pure docs/comments/tests/static styles, or `<= 30` handwritten business logic lines across `<= 2` code files excluding tests and generated files) AND has zero high-risk touches (auth, permissions/`sudo`, isolation, SSRF/network, user-input/regex parsing, subprocess/shell construction, secrets/env parsing, DB schema/migrations/locks, concurrency state machines, billing/quotas, package release manifests like `typst.toml`/`package.json` version or exports, or deployment scripts).
- If the PR has already hit the circuit breaker (open root-cause blocker count failed to strictly decrease across 2 consecutive re-review rounds, or 5 substantive rounds completed without clearing all P0/P1 blockers), do not run another review round unless the repository owner explicitly authorized an exception. Preserve counts across commits, title changes and reopening the same change.

Workspace & read-only guardrails:
- Never touch development checkouts (`<repo-root>`) or active feature worktrees. Inspect and run scoped local verification (`nice -n 10`, one heavy check at a time) inside an isolated clean `git worktree` or a `git archive` export under `mktemp -d` (cleaning `/tmp` afterward).
- Strictly read-only: never modify repo, Obsidian Vault, or host files; never call unrelated write/browser MCP tools; never run any `gh` write/comment/review commands; verify `git status --short` in the review worktree is empty before finishing.

For Round 1 (initial substantive review), inspect the complete PR diff, callers, dependencies, tests and applicable risks below directly in this dedicated review chat. Group findings by root cause and report all confirmed blockers and their acceptance tests together. Continue past the first issue.

For Round 2+ (incremental re-reviews), verify each prior open root-cause blocker by ID. Freeze inspection scope to open prior blockers, the delta from the last reviewed commit to the current stable commit, directly affected paths, necessary tests and impacts of base changes. Never re-scan untouched old code for new issues or promote P2 items to blocking. If the prior diff cannot be reconstructed reliably or scope has materially changed, mark `PENDING VERIFICATION` with the reason rather than guessing, and preserve the round count.

## What to look for

1. **Behaviour changes.** Anything a user or another module would notice: a new default, a removed branch, a different error, changed ordering, a renamed setting.
2. **Edges.** Empty input, a missing value, a second call, a retry, a timeout, concurrent callers, a very large input.
3. **Missing tests.** A new branch or a fixed bug with no test that would fail without the change.
4. **Risky edits.** Migrations, deletes, permission checks, user-input parsing, shell/subprocess calls, anything that runs on startup, shared state, public APIs, package manifests and wire formats.
5. **Leftovers.** Debug logging, commented-out code, TODOs that hide a real gap.
6. **Maintainability, Why-comments, and Linter compliance (current PR diff only; never dig up unrelated legacy debt, and keep Round 2+ scope-freeze unchanged).**
   - **Modularity (anti-spaghetti):** On code newly added or substantively rewritten in this PR, flag obvious overly long mixed-responsibility functions (roughly `> 80-100` lines mixing multiple responsibilities or deep nesting) as **P2** by default with concrete split suggestions. Escalate to **P1** ONLY when severe tangling directly conceals a verifiable boundary, concurrency, or security defect or prevents verifying correctness.
   - **Intent comments (Why, not What):** Flag complete lack of intent comments on core state machines, concurrency lock ordering, non-obvious invariants/workarounds, or public boundary contracts as **P2**. Never nitpick self-explanatory small helpers, never demand redundant line-by-line narration, and never use this for pure style nitpicking.
   - **Linter & ignore directives:** Verify configured linter, formatter, and typecheck checks ran cleanly, and inspect any newly added suppression directives (`# noqa`, `eslint-disable`, `#[allow(...)]`) for missing or unjustified rationale.

## Severity and convergence across rounds

- **P0 (fatal defect, blocking in every substantive round):** Demonstrated serious unauthorized access, isolation failure, command/input injection, data corruption, or failure of a required core build or test caused by this change.
- **P1 (major defect, blocking in every substantive round):** A verifiable critical functional error, broken contract, or significant regression caused by this change. Keep blocking until fixed; never waive an unresolved P1 merely because of round count.
- **P2 (non-blocking in every round):** Minor improvements and general test suggestions; record as follow-up notes without blocking.
- **Convergence & circuit breaker:** Approve (`APPROVE`, or `APPROVE (with follow-up notes)` when only P2 items remain) once all P0 and P1 root-cause blockers reach zero. Continue re-reviewing automatically while open root-cause P0/P1 count strictly decreases each round. If open root-cause blocker count fails to strictly decrease across 2 consecutive re-review rounds, or cumulative substantive reviews reach 5 rounds with P0/P1 still open, issue `REQUEST CHANGES (circuit breaker reached)` with remaining root-cause IDs and evidence, and stop automatic review cycles.
- For permissions, sudo, isolation, input/shell boundaries and migrations, prioritize denial paths, recovery after failure and relevant concurrency constraints. Test ordinary UI, documentation and algorithms according to impact. Missing critical evidence means pending verification. Never assign severity by speculation.
- **Targeted probes & lean re-reviews (2026-12-20):** Write independent adversarial probes only where existing unit tests mock out real backends/runtimes, or where cross-boundary contracts, security/isolation, or concurrency/lifecycle races carry real risk; for routine static checks already covered by code inspection and unit tests, skip redundant probes. Scale re-review effort proportionally to the actual delta size (e.g., use `medium` or `low` effort on small bounded follow-up commits rather than defaulting to heavy full sweeps).
- For any blocker raised in Round 2+, show why an earlier root-cause blocker persists, the fix delta directly introduced a new P0/P1 regression, or new evidence establishes a fatal P0 issue missed in this PR. Include file and line, trigger, causal path or reproduction, impact and acceptance criteria. Record unrelated, unaffected historical issues separately. Never use the missed-issue exception to search unrelated areas.

## How to report

- One root-cause finding per bullet, most serious first, with stable IDs (`R1-P1-1`, etc.).
- Each finding names the file and line (`src/retry.ts:42`) and says what goes wrong, for whom, and when.
- Say how sure you are when you are not sure. Don't pad the list: three real findings beat ten guesses.
- Style and naming only when they hide a bug.
- Open with `APPROVE`, `APPROVE (with follow-up notes)`, `FAST_TRACK_PASS`, `REQUEST CHANGES`, `REQUEST CHANGES (circuit breaker reached)` or `PENDING VERIFICATION`, together with the substantive review round (`Round N`, or `Fast-Track`) and the exact reviewed commit. Report local tests, remote checks, merge and deployment status separately. End with the disposition of each root-cause finding ID, open blocker count progression (for Round 2+), follow-up notes, verification gaps and next steps. Verdicts are for internal review tracking only.

## Limits

- Report here, in chat. Comment on the pull request only when your owner said you can.
- Never push to someone else's branch.
