# Source and changes

Newly authored on 2026-12-19. No upstream file is redistributed: these instructions were written independently for this repository.

## Companion upstream skills

This skill is intentionally thin and omits guidance already maintained in two upstream single skills, which remain on their own upstream registrations rather than being copied here:

| Upstream | Path | Commit | License | Role |
|---|---|---|---|---|
| [multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) | `skills/karpathy-guidelines` | `2c606141` | MIT | Think before coding, simplicity first, surgical changes, and verifiable goals |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `skills/code-simplification` | `57d90c8b` | MIT | On-demand, behavior-preserving simplification and complexity reduction |

## Local design boundaries

- Excludes `addyosmani/agent-skills` `code-review-and-quality` because it conflicts with the independent code-review separation policy (no self-review by implementation agents).
- Excludes `obra/superpowers` because its orchestration workflow overlaps with the host coordinator and execution model.
- Focuses strictly on rules not covered by the two companion skills: 60 to 80 line and 3-level nesting boundaries, intent-first commenting across Python/TypeScript/Rust/Typst, and linter-first hygiene with narrow suppression discipline.
