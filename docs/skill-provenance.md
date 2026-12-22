# Maintained skill provenance

Vercel `skills` CLI installs these customizations from `Eryc123Y/personal-skills`, branch
`main`. This repository is the source of truth; installed copies are deployment
outputs. Do not point an installed customization back at its historical upstream
and expect local edits to survive an upstream update.

## Independently maintained instruction-only entries

The following folders contain newly authored instructions and do not redistribute
historical upstream scripts, templates, prompts, or other resources:

- `pdf`, `docx`, `pptx`: scoped document operations. The old Anthropic bundles are
  not included. Ordinary authoring uses the current host's document skills.
- `skill-creator`: the `skill-evaluation` entry; no legacy Claude runner is bundled.
- `deep-research`: evidence-backed investigation with task-dependent scope.
- `paper-analyzer`, `paper-comic`, `paper-deck`: paper interpretation and visual
  deliverables using capabilities available in the current host.
- `weekly-attendance-check-in`: current-semester unit discovery and verified
  attendance submission from the user's authenticated Monash course sources.
- `manim-video`: narrated, silent, and host-timed Manim CE animations. Three public Manim skills
  were reviewed as design references only; `manim-video/SOURCE.md` lists them.
- `pm-discovery-prd`, `pm-ui-ux-prototype`, `pm-uat-verify`: product discovery, lean PRD and scope freeze,
  Google Stitch and disposable HTML prototyping with curated Web/brand UI references, and post-delivery
  black-box UAT with intended-vs-implemented boundary audits. Reviewed public skill repositories are
  listed as design references in each skill's `SOURCE.md`.
- `code-craftsmanship`: modular function boundaries, intent-first comments, and linter-first
  engineering hygiene. Companion upstream skills (`karpathy-guidelines` and `code-simplification`)
  remain on their own upstream registrations; `code-craftsmanship/SOURCE.md` documents the split.
- `research-run`, `research-status`, `research-acceptance`: independently maintained research
  experiment harness covering `orx` immutability, Colab T4/L4 retention, independent read-only
  audit gates, two-tier Obsidian sync, and stdlib reproducible numeric verification
  (`research-acceptance/scripts/report_numbers.py`).
- `pr-review-checklist`: independently maintained PR review harness covering Trivial Fast-Track,
  Round 1 vs Round 2+ scope freeze, P0/P1/P2 convergence, maintainability checks, and circuit breaker.
- `video-scriptwriting`: independently maintained bilingual (English and Chinese) video scriptwriting
  and script-audit skill covering long-form visual explainers, technical walkthroughs, vertical Shorts,
  short-form talking-head scripts, anti-AI-slop spoken cadence, and TTS hygiene. Reviewed public
  scriptwriting repositories are listed as design references only in `video-scriptwriting/SOURCE.md`.
- `audience-packaging`, `growth-eaar`, `digital-offer-ops`: independently maintained, platform-agnostic
  content operations and growth skills using a core `SKILL.md` + pluggable `references/platforms/`
  adapter pattern (covering Packaging-First hooks and retention audits, 4-stage funnel analytics with
  EAAR single-variable experiments and pipeline P&L tracking, and tutorial-to-offer digital product
  packaging with IP/commercial-rights gates). Reviewed public repositories are listed as design
  references only in each skill's `SOURCE.md`.
- `content-publisher`: independently maintained multi-platform release verification and publishing
  router (`references/platforms/` supports Bilibili, YouTube, Rednote, and an extensible template).

The historical installations were associated with `anthropics/skills`,
`199-biotechnologies/claude-deep-research-skill`, and
`zsyggg/paper-craft-skills`. Those repositories remain independent upstreams.
The restrictive document-bundle terms and unconfirmed licensing of the research
and paper-craft resources are why those resources are not redistributed here.

## Attributed adaptations

| Folder | Upstream | License and changes |
|---|---|---|
| `python-best-practices` | [alleneubank/claude-code](https://github.com/alleneubank/claude-code) (formerly `0xbigboss/claude-code`) | Apache-2.0; condensed implementation/review guidance |
| `obsidian-second-brain` | [eugeniughelbur/obsidian-second-brain](https://github.com/eugeniughelbur/obsidian-second-brain) | MIT; scoped vault operations, adapted command entrypoints, reduced runtime dependencies |
| `paper-figures` | [ChenLiu-1996/figures4papers](https://github.com/ChenLiu-1996/figures4papers) | CC BY-NC 4.0 (non-commercial); style notes and palette adapted; helper module, tests and examples written independently; print-size, font-embedding, zero-baseline and error-bar changes |
| `paper-diagram` | [dwzhu-pku/PaperBanana](https://github.com/dwzhu-pku/PaperBanana) | Apache-2.0; NeurIPS diagram style guide and Planner/Stylist/Critic workflow adapted; external API/agent runners removed; native Antigravity hybrid inset + Typst/CeTZ workflow and `scripts/prep_inset.py` written independently |
| `academic-figures` | [zlab-princeton-internal/figure-guide](https://github.com/zlab-princeton-internal/figure-guide) (CC BY 4.0), [xzx34/PaperDraw](https://github.com/xzx34/PaperDraw) (Apache-2.0), [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) (MIT), [dwzhu-pku/PaperBanana](https://github.com/dwzhu-pku/PaperBanana) (Apache-2.0), [ChenLiu-1996/figures4papers](https://github.com/ChenLiu-1996/figures4papers) (CC BY-NC 4.0) | Unified replacement for `paper-figures` and `paper-diagram`; standalone `printpage.py`, `figcheck.py`, `onpage.py`, `palette_audit.py`, `paperfig.py`, and `prep_inset.py` with Arial/Helvetica default typography and optional remote CNS gallery API reference (zero vendored gallery assets) |
| `academic-writing` | [zlab-princeton-internal/writing-guide](https://github.com/zlab-princeton-internal/writing-guide) (CC BY 4.0), [zlab-princeton-internal/ai-paper-checking](https://github.com/zlab-princeton-internal/ai-paper-checking) (MIT), [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) (MIT) | Human-led ML/CV writing guide and Checkpoint 4 audit protocol with standalone stdlib `check_manuscript.py` (Ctrl+F searchable quotes) and strict separation from figure code |

Each adapted folder includes its license and `SOURCE.md`, which identify the
upstream and describe the local changes. Preserve these notices when packaging
skills. The `vibe-research-workflow` adaptation and its bundled references were
removed on 2026-10-14; its historical source and license remain in Git history.
The `context7-auto-research` wrapper and fallback helper were also removed on
2026-10-14. Context7 remains available through the connected tool; no separate
personal wrapper is maintained. Historical attribution remains in Git history.

## Repository-to-client verification

After an authorized push, run `skills update` and compare each installed
skill directory with its repository counterpart. Check source registration,
client enablement, and content together. A local commit alone is not publication;
a push alone is not proof that clients installed the new revision.

A future upstream revision is first reviewed and incorporated here, retaining
license notices and local behavior. `skills update` then refreshes clients from this maintained
repository. Other third-party skills not customized here retain their original
upstream registrations.
