---
name: pm-ui-ux-prototype
description: Define UI/UX information architecture, visual tone (DESIGN.md), Google Stitch screens and clickable flows, and disposable single-file HTML interactive state prototypes before production frontend engineering. Use when a product milestone has user-facing screens, layout trade-offs, or complex UI states; never use to edit production codebases.
---

# UI/UX Direction, Google Stitch, and Disposable Prototypes

Use this skill to make user experience, visual direction, and interactive flows concrete **before** production frontend coding starts, without crossing into production repository engineering.

## Clear PM vs. Engineering Frontend Boundary

No separate Frontend Engineer bot is needed. Keep visual/UX definition cleanly separated from production implementation:

- **Product Manager owns (this skill)**:
  - Information architecture (IA), screen hierarchy, user flows, UX copy, and state coverage (empty, loading, error, missing data, permission denied).
  - Visual tone and design-system direction encoded in `DESIGN.md` using curated Web and brand references.
  - Multi-screen visual mockups and clickable user flows in **Google Stitch** (primary visual design tool).
  - **Disposable single-file HTML interactive prototypes** (in-memory realistic mock data, zero backend) when validating complex client-side states Stitch cannot simulate cleanly.
- **Engineering Coordinator owns (separate handoff)**:
  - All production frontend code (React, TypeScript, Tailwind, routing, API wiring, tests).
  - Production component assembly (`shadcn/ui`, `21st.dev`), project `DESIGN.md` / CSS token integration, accessibility, responsive hardening, motion polish (`impeccable`), and browser devtools audits.
  - In-repo `?variant=` refinements inside an existing production page (do not draw throwaway standalone HTML for minor tweaks on already-shipped screens).

**Hard Rule (Avoid the Standalone Prototype Trap)**: Every Stitch export or single-file HTML demo produced here is strictly **THROWAWAY** (a living UX specification, never merged directly into a production repository). Never edit production code repositories from this role.

## Tooling Ladder (Google-First + Lightweight Supplement)

Read [references/design-references.md](references/design-references.md) for the curated reference catalog and [references/stitch-and-html-playbook.md](references/stitch-and-html-playbook.md) for step-by-step execution details.

### 1. Lock Visual Tone & Layout References (`DESIGN.md` First)
Before generating any screen:
1. Pick visual tone, palette, typography, and banned patterns from **`getdesign.md`** (Web-first `DESIGN.md` specs) or **`stringers.io/brands/`** (brand mood transfer, noting its previews are mobile-first so pair with desktop layouts), and consult **`Design Systems Surf`** / **`Component Gallery`** for component norms when needed.
2. Pick 1 to 2 real desktop layout/flow references matching the product surface:
   - **Web tools, dashboards, admin/approval consoles**: `Refero`, `Mobbin (Web)`, `SaaSUI`, `SaaSFrame`, `Nicelydone`, `Page Flows`.
   - **Landing pages & showcases**: `Godly`, `Landing.love`, `Curated.design`.
3. Write a compact `DESIGN.md` brief:
   - Visual atmosphere, **3 contestable attributes paired with nearby failure modes (anti-attributes)** (e.g., `Exacting` vs `Cold`, `Hospitable` vs `Cute`), and a 1-sentence **remix thesis** (`Typography of A x Color of B x Density of C`) grounded in real references (`>= 30%` non-UI, each with a `Taken:` line).
   - Palette hexes, type scale, spacing scale with 3-tier bands and grid/gutter rules from `references/design-references.md`, and density mode.
   - Explicit anti-slop rules ordered **Conceptual > Structural > Visual**: no hollow claims or fake stats/logos, no marketing hero or default 4-KPI row inside an internal dashboard, no question-less decorative charts, no 3-icon-card filler grids, no nested bordered cards, and no Lorem ipsum. Pass the **Mirror Test** (if a neighboring product in the same category would get the exact same layout/palette, change at least one structural or visual decision) before generating screens.

### 2. Primary Visual & Clickable Flow Path: Google Stitch
Prefer **Google Stitch** (`stitch.withgoogle.com`, or the official Stitch MCP server `https://stitch.googleapis.com/mcp` when configured) as the primary visual UI design environment:
- Feed the locked `DESIGN.md` and PRD user journeys into Stitch to generate core screens.
- Explore **2 to 3 genuinely distinct directions** when layout or density is still open (differing in structure, density, or interaction model, never just accent color). Name directions descriptively (for example, `Dense Console`, `Split Inbox`, `Calendar First`), never `Option A/B/C`.
- Connect key screens in Stitch Play mode for clickable flow walkthroughs; iterate visually with the owner until the layout direction is chosen.
- Open-source manual canvas tools (such as Penpot) are optional fallbacks **only** when a human explicitly requests collaborative manual vector editing, never the default.

### 3. Targeted Supplement: Disposable Single-File HTML Interactive Demo
Build a self-contained single-file HTML demo **only** when validating dynamic interaction logic that static or screen-linked Stitch flows cannot prove (for example, live multi-filter tables, approval queue priority shifts, `NULL` vs. `0` metric displays, or multi-step form validation):
- Store the file in an isolated local prototype folder outside both the Obsidian Vault and production code repositories (for example, a dedicated local scratch/prototype directory configured by the owner). Never dump throwaway `.html` files into the Vault or production repos.
- Zero build step, zero backend, in-memory realistic domain data (no Lorem ipsum, no dead buttons).
- Include a compact top/bottom switcher for **2 to 3 named layout/interaction variants** plus quick toggles for **edge states** (`normal`, `worst-case` with long names/emails and `count=1`, `empty`, `loading`, `error`, `denied`). Compare variants from an identical neutral starting state (same data, filters, and selection).
- Preview via the host built-in browser or inline visual viewer for owner review.

### 4. Freeze Decisions Back to the Vault PRD & Hand Off
Once the owner selects the winning direction:
- Record the finalized UX decisions, `DESIGN.md` summary/path, Google Stitch project/screen URLs, key state behaviors, and target component hints (`shadcn/ui` / `21st.dev`) directly inside the authoritative Vault PRD (`02 Work/Products/<Product>/PRD-<Milestone>.md`).
- Mark any generated HTML demo clearly as `THROWAWAY REFERENCE ONLY` and hand off to the engineering coordinator for clean production implementation.
