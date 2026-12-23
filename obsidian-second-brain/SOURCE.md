# Source and package notes

This skill began as a streamlined adaptation of [eugeniughelbur/obsidian-second-brain](https://github.com/eugeniughelbur/obsidian-second-brain), distributed under the included [MIT license](LICENSE), copyright 2026 Eugeniu Ghelbur.

On `2026-12-24`, the package was further condensed into a lean, vendor-neutral entrypoint plus two selective references (`references/note-operations.md` and `references/maintenance-workflows.md`), merging on-demand maintenance procedures and retiring the 47 unused slash-command docs, 9 incompatible upstream scripts, and legacy client-adapter references.

## Package boundary

Included:
- `SKILL.md`: concise entrypoint deferring to the active vault's `AGENTS.md` and `routes.json`.
- `references/note-operations.md`: capture, write-through propagation, and verification rules.
- `references/maintenance-workflows.md`: on-demand weekly vault health, weekly retro, and manual morning/night/EOD procedures.
- `LICENSE`: retained MIT license.

Not included: slash-command catalogs, upstream Python helpers, Claude hooks, client adapters, installers, MCP servers, or background runtimes. Host-specific validation hooks and route-aware health checkers live in the user's local ops scripts outside this portable skill package.
