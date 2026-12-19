---
name: code-craftsmanship
description: Enforce modular function design, intent-first comments, and linter-first hygiene when writing, modifying, or refactoring production code. Do not trigger for read-only inspection, prose-only edits, or unrelated formatting sweeps.
---

# Code Craftsmanship

Apply these rules whenever you write, modify, or refactor production code. Follow repository-local contracts first. This skill complements `karpathy-guidelines` (assumptions, simplicity, surgical scope, verifiable goals) and `code-simplification` (behavior-preserving simplification).

## 1. Modularity and Function Boundaries

- Keep each function focused on a single clear responsibility with flat control flow and early returns.
- Split newly written or substantively rewritten functions when they exceed roughly 60 to 80 lines, nest deeper than 3 levels, or mix distinct concerns such as routing, validation, persistence, and state transitions.
- Extract coherent helpers or submodules named after what they accomplish rather than sequential fragments like `step1` or `handlePartB`.
- Do not split trivial one-liners or introduce single-use abstractions that obscure control flow.
- Keep edits to legacy files strictly surgical. Do not sprawl-refactor untouched code in the same change; record pre-existing oversized functions for dedicated follow-up work.

## 2. Intent-First Comments (Why, Not What)

- Add idiomatic doc comments on public interfaces, core data structures, and module contracts (Python docstrings, TypeScript JSDoc, Rust `///`, Typst doc comments) stating inputs, outputs, invariants, and failure behavior.
- Write concise inline comments only where the code cannot explain itself: state-machine transitions, lock ordering, concurrency assumptions, non-obvious invariants, edge-case tradeoffs, and workarounds with their preconditions.
- Never add line-by-line narrating comments that merely restate the syntax (for example, incrementing a counter or assigning a field).
- Remove dead commented-out code instead of leaving it behind for history; rely on version control.
- Do not put Emoji or U+2014 em-dashes in comments, docstrings, or commit messages.

## 3. Linter, Formatter, and Type-Check Priority

- Run the repository's configured linters, formatters, and type checkers (`ruff`, `eslint`, `clippy`, `tsc`, `pyright`, or equivalents) before claiming verification. Do not invent tools or claim a check passed if it was unavailable.
- Fix root causes instead of silencing diagnostics.
- Do not add unjustified suppression directives (`# noqa`, `# type: ignore`, `eslint-disable`, `#[allow(...)]`). When an exception is genuinely unavoidable, target the narrowest rule code and state a brief reason on the same or preceding line.
- When creating a new project or module, prefer enabling proportionate complexity gates (such as `ruff` `C901`, `eslint` `complexity` and `max-lines-per-function`, or `clippy::too_many_lines`) scoped to guard new code without forcing rewrites of legacy code.

## 4. Verification Boundary

- Use this skill only to produce clean, maintainable implementations backed by passing local tests, builds, and linters.
- Report unrun checks, environment gaps, and remaining risks explicitly.
- Never use this skill to self-review code changes or substitute for independent code review.
