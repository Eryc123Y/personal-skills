# Curated Web & Brand UI Design Reference Library

Use this catalog during Step 1 (`DESIGN.md` and layout exploration) to ground visual direction and desktop interaction patterns in shipped real-world products rather than generic AI defaults.

## 1. AI-Ready `DESIGN.md` & Brand Style Token Catalogs

| Platform | URL | Best For | Usage Notes |
|---|---|---|---|
| **getdesign.md** (`awesome-design-md`) | `https://getdesign.md/` | **Primary Web-first `DESIGN.md` library**. Reverse-engineered specs for real Web products (Stripe, Vercel, Linear, Notion, Supabase, Apple, Claude) with color hexes, type scales, spacing, and Do/Don't rules. | Supports CLI fetch (`npx getdesign add <slug>`). Feeds directly into Google Stitch and engineering `DESIGN.md`. |
| **Stringers Brands** | `https://stringers.io/brands/` | 300+ famous brand design languages packaged as copyable `DESIGN.md` files (Linear, Vercel, Stripe Press, Raycast, Framer, AWS, National Geographic, Polestar). | Preview cards are mobile-first (4-screen phone frames). Use for palette, typography, and visual atmosphere; pair with desktop layout references below for Web apps. |
| **Design Systems Surf** | `https://designsystems.surf/` | Inspecting real tech-company Web design systems and token hierarchies. | Good for checking token naming and dark/light semantic pairs. |
| **The Component Gallery** | `https://component.gallery/` | Cross-product component anatomy and interaction specifications (tables, drawers, tabs, modals, banners). | Good for aligning component vocabulary between PM and Engineering. |

## 2. Shipped Desktop Web App & SaaS Dashboard Patterns

Use these to avoid mobile-card bloat on desktop productivity tools, consoles, and multi-panel workbenches:

| Platform | URL | Best For |
|---|---|---|
| **Mobbin (Web section)** | `https://mobbin.com/` | Broadest real-product screenshot and multi-step flow catalog covering desktop Web SaaS and mobile. |
| **Refero** | `https://refero.design/` | Granular Web/SaaS pattern lookup by UI surface (settings, data tables, modals, empty states, filters). |
| **SaaSUI** | `https://saasui.design/` | Logged-in B2B and developer tool dashboards, sidebars, dense tables, and status views. |
| **SaaSFrame** | `https://saasframe.io/` | Curated SaaS workflows, billing/quota panels, and onboarding patterns. |
| **Nicelydone** | `https://nicelydone.club/` | Clean Web product patterns and component-level inspiration. |
| **Page Flows** | `https://pageflows.com/` | Recorded end-to-end user journeys (approvals, onboarding, multi-step wizards) instead of static screenshots. |

## 3. High-Craft Landing Pages & AI-Friendly Component Registries

| Platform | URL | Best For |
|---|---|---|
| **Godly** | `https://godly.website/` | Editorial, portfolio, and high-craft open-source landing page inspiration. |
| **Landing.love** | `https://www.landing.love/` | Modern marketing sites and motion pacing references. |
| **Curated.design** | `https://www.curated.design/` | Distinct visual identities and clean typography-led Web sites. |
| **21st.dev** | `https://21st.dev/` | Agent-friendly React/Tailwind component registry with live previews and prompts (for engineering handoff). |
| **shadcn/ui** | `https://ui.shadcn.com/` | Default accessible React/Tailwind primitives to pair with a project's `DESIGN.md` during engineering build. |

## 4. Authoritative Spacing & Layout Specifications

Use these 6 foundational spacing and layout systems to prevent generic, guessed, or flat uniform AI spacing when authoring `DESIGN.md` and reviewing Stitch/HTML prototypes:

| System | URL | Scale & Grid | Core Spacing & Layout Takeaways |
|---|---|---|---|
| **Apple HIG Layout** | `https://developer.apple.com/design/human-interface-guidelines/layout` | Size classes (`compact` / `regular`), Safe Areas & Layout Guides | Drive layout by available space rather than device idiom; reflow horizontal pairs vertically for large text; avoid critical controls on macOS window bottom edges; keep spatial/visionOS control centers `>= 60pt` apart. |
| **Material Design 3** | `https://m3.material.io/foundations/layout/grids-spacing/spacing` | Breakpoint-adaptive spacing & density modes | Prefer **implicit grouping** (proximity + open space) over **explicit grouping** (borders, dividers, shadows) unless signaling interactivity; apply Rhythm, Similarity, Proximity, and Continuity; use density to express tone (denser = focused/serious, spacious = calm/open). |
| **Microsoft Fluent 2** | `https://fluent2.microsoft.design/layout` | `4px` base (`0` to `56px`; `2/6/10px` for icon bounding-box alignment), 12-col grid | Separate Component, Pattern, Layout, and Responsive spacing; center-align variable-width icons in fixed slots and left-align text; enforce minimum touch targets (`44x44` Web/iOS, `48x48` Android); apply Reposition, Resize, Reflow, Show/hide, and Re-architect across breakpoints. |
| **IBM Carbon** | `https://carbondesignsystem.com/building-blocks/foundations/spacing/overview` | `2x Grid` (`2/4/8` scale: `$spacing-01` `2px` to `$spacing-13` `160px`) | **Parent owns spacing** (`Stack` + `gap`); leaf components carry internal padding only and zero outer margin; token values stay fixed while layouts step up/down the scale at breakpoints; dense panels still need page-level rest whitespace. |
| **Atlassian Design** | `https://atlassian.design/foundations/spacing` | `8px` base (`space.0` to `space.1000` `80px`, plus negative/`Bleed`) | Split spacing into 3 explicit bands: **Compact (`0-8px`)** for icons/badges/cells/inputs/popover offsets, **Medium (`12-24px`)** for card padding/avatar gaps/in-card vertical flow, and **Macro (`32-80px`)** for page-level section separation; finish with in-scale optical adjustments. |
| **Ant Design Layout** | `https://ant.design/docs/spec/layout-cn` | `8px` base + `24`-column grid, `1440px` reference canvas | For desktop consoles (`1280/1366/1440/1920`), keep **gutters fixed** and let **columns stretch**; use fixed-sidebar + fluid-workspace (left-right) or minimum-side-margin + fluid-center (top-bottom); align blocks strictly to column boundaries. |

### Cross-System Spacing Guardrails (Anti-Uniform-AI-UI)

1. **Lock a `4px` base / `8px` rhythm scale** (`0, 4, 8, 12, 16, 20, 24, 32, 40, 48, 64, 80`, reserving `2/6/10px` strictly for icon optical alignment). Never guess arbitrary pixels.
2. **Enforce 3-tier contrast (`intra-group < sibling < section`)**: avoid repeating `16px` or `24px` everywhere; pair compact inner gaps (`4-8px`), medium component padding (`12-24px`), and generous section breaks (`32-80px+`).
3. **Proximity before borders**: group related elements with tighter spacing and open whitespace first; avoid nested bordered cards unless marking distinct interactive boundaries.
4. **Parent owns layout rhythm**: specify `Stack` / flex-grid `gap` on containers rather than outer margins on reusable child components.
5. **Responsive stepping & fixed gutters**: step spacing tokens across breakpoints rather than inventing ad-hoc values, and keep desktop grid gutters fixed while columns adapt.

## Standard 3-Step Pairing Workflow

1. **Lock Aesthetic, Spacing & Tokens (`PM`)**: Pick visual tone and tokens from `getdesign.md` (or `stringers.io/brands/`), select a spacing scale, grid/gutter model, and density band from Section 4, and write the project's `DESIGN.md` brief.
2. **Lock Desktop Structure & Flows (`PM`)**: Pick 1 to 2 desktop layout/flow references from `Refero` / `Mobbin (Web)` / `SaaSUI` (for tools/consoles) or `Godly` (for landing pages), then build visual screens and clickable flows in **Google Stitch** (plus a throwaway single-file HTML demo only if deep client-side state needs hands-on testing).
3. **Production Build (`Engineering`)**: Implement cleanly with `shadcn/ui` + `21st.dev` primitives guided by the locked `DESIGN.md`, PRD Acceptance Gates, and production frontend craft skills.
