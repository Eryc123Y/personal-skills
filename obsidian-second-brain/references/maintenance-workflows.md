# Maintenance workflows

Read this only when running an explicitly requested or scheduled Vault maintenance pass: **Weekly Health**, **Weekly Retro**, or manual **Morning / Night / EOD** planning.

## Shared invariants

1. Never run `git commit` or `git push` inside the Obsidian Vault unless explicitly asked.
2. Resolve today's date via `TZ=Asia/Shanghai date +%Y-%m-%d` and derive the weekday from it.
3. Run `python3 ~/.local/share/eric-ops/scripts/brain_pulse.py --check-vault-lock` before ad-hoc writes.
4. Read `AGENTS.md`, `Home.md`, `Now.md`, and `00 System/obsidian-second-brain/routes.json` before edits.
5. Append one dated log line to `00 System/Logs/YYYY-MM-DD.md` only when files actually changed (new log file starts with `date`, `type: log`, `tags: [type/log, topic/vault-maintenance]`).
6. Never delete, merge, or move active notes outside sanctioned archival rules below.

## Hub caps (current-state only)

Rewrite changed bullets in place and archive superseded entries to `99 Archive/Planning/` rather than appending qualifier paragraphs:
- `Home.md`: `8 KiB` (`8192 B`)
- `Now.md`: `10 KiB` (`10240 B`)
- `index.md`: `16 KiB` (`16384 B`, lightweight Hub/Map directory only; never append per-file listings)
- `02 Work/Board.md`: `50 KiB` (`51200 B`; preserve trailing `%% kanban:settings %%`)
- `02 Work/Key Decisions.md`: `96 KiB` (`98304 B`)

## Weekly Vault Health (on demand)

1. Run the route-aware health checker read-only:
   `python3 ~/.local/share/eric-ops/scripts/vault_health.py --path "/Users/eric/Documents/Obsidian Vault" --json`
2. Run `python3 ~/.local/share/eric-ops/scripts/brain_pulse.py --brief` for hub sizes and overdue Board counts.
3. Verify `03 Research/` and `04 Knowledge/` compliance against `00 System/Knowledge Classification Contract.md` and map coverage (`Paper Map`, `Concept Map`).
4. Treat checker output as review candidates. Apply only clearly safe metadata/map/broken-link fixes when repair is authorized; never delete or merge notes without approval.
5. Save report to `02 Work/Reviews/Vault Health/YYYY-MM-DD - Vault Health.md` (`type: review`, `tags: [type/review, topic/vault-maintenance]`), refresh the pointer in `Home.md` and `index.md`, and append one log line.

## Weekly Retro (on demand / Mondays)

1. Cover the previous Monday through Sunday (`01 Daily/` plus any archived `99 Archive/Daily/YYYY-MM/`), `02 Work/Board.md`, `02 Work/Key Decisions.md`, recent `00 System/Logs/`, and the latest Vault Health report.
2. Save `02 Work/Reviews/Weekly/YYYY-MM-DD - Weekly Review.md` (`type: review`, `period: weekly`, `tags: [type/review, topic/planning]`) with:
   - Key Achievements, Project Status, Decisions Made, Focus Areas & Deadlines for Next Week.
   - 7-day Daily Output Ledger (intended first deliverable vs observed outcome: completed / partial / blocked / unknown).
   - Top 3-5 recurring Friction & Workflow Patterns (flagging patterns appearing 2+ times).
   - Explicit separation of Eric's independent work vs AI/system throughput, ending with the 3 fixed growth questions:
     1. What problem can you now solve or derive independently that you could not last week?
     2. What judgment did you actively change based on new evidence?
     3. What output entered another person's view and received real external feedback?
3. Two-tier optimization boundary: apply only low-risk Tier 1 hygiene fixes (stale Vault pointers, obvious typos) with backups; present Tier 2 proposals (rules, cadence, tooling, dropping tracks) as 2-3 numbered options for Eric to decide.
4. Refresh the Weekly Review link in `Home.md` and `index.md`, and append one log line.

## Manual Morning / Night / EOD modes (when requested by hand)

- **Morning:** run `brain_pulse.py --brief`, create or update `01 Daily/YYYY-MM-DD.md` by carrying forward open items from the previous daily note and `Board.md`, refresh `Now.md` date and `Home.md` Start Here links, and protect a `>=90` min un-outsourceable deep-work block.
- **Night:** run `brain_pulse.py --eod-check`, write or update `## End-of-Day Session Reports` (`<!-- brain:eod-formal-report -->`), `## Today's Output in Detail` (separating Eric's independent work from AI deliveries), `## Friction & Blockers`, `## Carry-forward Queue`, and `## Tomorrow's First Action`; check recent 48-hour Research/Knowledge classification, archive completed-month daily notes to `99 Archive/Daily/YYYY-MM/`, and trim over-limit hubs.
- **EOD (23:50-00:00):** append genuinely missing post-Night additions under `### Late additions` only if new evidence exists; otherwise edit nothing.
