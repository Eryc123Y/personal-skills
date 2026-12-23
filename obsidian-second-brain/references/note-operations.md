# Note operations

Read this for an authorized capture, edit, or scoped reorganization task. The user's explicit scope and the vault's `AGENTS.md` take precedence over generic examples.

## Locate and classify

Search canonical notes by filename, title, aliases, and relevant terms (`batch_search` or `rg`) before creating a new note. State the search scope before concluding something is absent; skip excluded runtime/plugin directories.

Resolve the note type and destination from `00 System/obsidian-second-brain/routes.json`, existing templates, and neighboring notes. Follow `00 System/Knowledge Classification Contract.md` for `03 Research/` and `04 Knowledge/` notes.

## Preserve meaning and sources

Match the vault's durable-note language (English by default), YAML frontmatter (`date`, `date_created`, `updated`, `type`, `tags`, `status`, `description`, `ai-first: true`), wikilinks, and zero-em-dash style. Keep factual source URLs and attribution. Separate event date, report date, and update date when relevant. Preserve unresolved conflicts explicitly rather than silently picking a winner.

Keep `00 System/Raw/` immutable. Never overwrite the managed `<!-- litscout:begin -->` block in `Inbox.md`.

## Write-through matrix (authorized substantive writes)

Avoid half-writes (logging only to `00 System/Logs/` without updating active hubs):

| Change type | Required Vault targets (in-place) | Cross-layer boundary |
| --- | --- | --- |
| Durable career / research / product decision | `02 Work/Key Decisions.md` (concise entry) + today's `01 Daily/` (if exists) | Machine, server, compute, and AI agent-ops rules belong in Layer 1 (`~/.gemini/GEMINI.md` or `rules/`), not duplicated into `Key Decisions.md` |
| Task / milestone / deployment status | `02 Work/Board.md` + owning `02 Work/` project note + today's `01 Daily/` (if exists) | Execution details stay in the repo or owning project note |
| Priority / focus shift | `Now.md` + `02 Work/Board.md` + today's `01 Daily/` (if exists) | Rewrite bullets in place; never append dated qualifier paragraphs |
| New top-level project or research line | Owning `02 Work/` note + `02 Work/Board.md` + `Home.md` (one-line pointer if needed) | Research notes go under `03 Research/` or `04 Knowledge/` with map updates |

Write dated log lines only to `00 System/Logs/YYYY-MM-DD.md` as the final step of an authorized write batch.

## Verify and report

Inspect the diff or before/after text, verify frontmatter and `type/` tag alignment, confirm newly introduced links resolve to real targets, and check hub caps. Report changed note links and any unresolved conflicts. Never claim scientific results, submission, or learning mastery solely from a plan, commit, or proxy metric.
