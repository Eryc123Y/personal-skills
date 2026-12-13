# Source and changes

Newly authored on 2026-12-13. No upstream file is redistributed: the instructions, template, and critique rubric were written independently for this repository. Four public skill repositories were reviewed as design references only:

| Reviewed | Commit | License | What informed this skill |
|---|---|---|---|
| [phuryn/pm-skills](https://github.com/phuryn/pm-skills) (`pm-execution/skills/create-prd`) | `9af7bfd0` | MIT | Lean 1 to 2 page PRD default, max-3 clarifying questions rule, and explicit separation of facts vs. assumptions |
| [mattpocock/skills](https://github.com/mattpocock/skills) (`grill-me`, `to-spec`) | `7dd7987c` | MIT | Relentless pre-spec questioning and omitting volatile file paths/code snippets from product specs |
| [product-on-purpose/pm-skills](https://github.com/product-on-purpose/pm-skills) (`agents/pm-critic.md`, `deliver-edge-cases`) | `3c3f17a1` | Apache-2.0 | Adversarial `P0/P1/P2` pre-freeze self-check requiring concrete rewrites and explicit edge-case coverage |
| [deanpeters/Product-Manager-Skills](https://github.com/deanpeters/Product-Manager-Skills) (`prd-development`) | `222e27f4` | none stated | Idea-level review of problem-framing to engineering-handoff structure; no text or template was copied |

Local design differences:

- Enforces a single source of truth in the Obsidian Vault (`02 Work/Products/<Product>/`) with zero PRD duplication across Git code branches.
- Adds an explicit anti-middleman bypass gate so small fixes, CI/infra tweaks, and single-PR mechanical edits route directly to engineering.
- Ties scope freeze directly to black-box `Acceptance Gates` (`AG-*`) and explicit `NULL`/missing-data semantics.
