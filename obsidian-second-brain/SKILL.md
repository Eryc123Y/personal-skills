---
name: obsidian-second-brain
description: Read, search, capture, edit, audit, and maintain notes in a user-selected Obsidian vault (including on-demand weekly vault health checks, weekly retros, and manual morning/night/EOD planning). Use when the user requests vault work; ordinary research or conversation does not imply saving notes or starting maintenance.
---

# Obsidian Second Brain

Operate directly on the vault's Markdown files using its existing structure, route map, and writing conventions. Complete the requested operation and report affected notes with clickable links.

## Establish the working context

- Resolve the vault from the user's request or workspace (for Eric: `/Users/eric/Documents/Obsidian Vault`). Use direct filesystem access; do not assume or install an Obsidian MCP server.
- Read the vault's `AGENTS.md` and `00 System/obsidian-second-brain/routes.json` before editing. Follow user and host rules first, then the vault manual.
- Never recreate retired root folders (`wiki/`, `raw/`, `Boards/`, `Templates/`, `Daily/`, `Logs/`, `Projects/`, `Ideas/`, `Dev Logs/`, `Agent Staging/`) or legacy client directories (`.codex/`, `.opencode/`, `.gemini/`, `.claude/`).
- Append dated operation logs only to the routed log directory (`00 System/Logs/YYYY-MM-DD.md`), never to root `log.md`.
- Exclude runtime and plugin folders (`.obsidian/`, `.smart-env/`, `.git/`, `copilot/`, `Claude/Scheduled/`, `00 System/Raw/`, `00 System/Assets/`) from ordinary note scans.

## Match the operation to the request

**Read, search, explain, audit:** stay strictly read-only. Return evidence, links, and search limits; do not save notes, repair findings, append logs, or modify indexes as side effects. Use `agy-fast` (`batch_search`) or `rg` to locate notes rather than assuming a full per-file index.

**Capture or edit:** search for an existing destination first, preserve provenance and unrelated content, and apply only directly necessary consistency updates. For note-writing rules and write-through propagation, read [note operations](references/note-operations.md).

**Maintenance (weekly health, weekly retro, or manual morning/night/EOD):** run only when explicitly requested or scheduled. Read [maintenance workflows](references/maintenance-workflows.md) for lock checks, hub size caps, health scanning (`vault_health.py`), and review formats.

**Deletion, archival, or bulk reorganization:** confirm scope before modifying or archiving non-empty active notes, and keep a recoverable backup snapshot for bulk changes.

## Completion

Verify intended paths, valid YAML frontmatter, `type/` tag alignment, zero Unicode em-dashes, and target links. Summarize what actually changed and preserve unknowns or open conflicts explicitly.
