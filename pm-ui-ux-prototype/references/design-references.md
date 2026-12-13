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

## Standard 3-Step Pairing Workflow

1. **Lock Aesthetic & Tokens (`PM`)**: Pick visual tone and tokens from `getdesign.md` (or `stringers.io/brands/`) and write the project's `DESIGN.md` brief.
2. **Lock Desktop Structure & Flows (`PM`)**: Pick 1 to 2 desktop layout/flow references from `Refero` / `Mobbin (Web)` / `SaaSUI` (for tools/consoles) or `Godly` (for landing pages), then build visual screens and clickable flows in **Google Stitch** (plus a throwaway single-file HTML demo only if deep client-side state needs hands-on testing).
3. **Production Build (`Engineering`)**: Implement cleanly with `shadcn/ui` + `21st.dev` primitives guided by the locked `DESIGN.md`, PRD Acceptance Gates, and production frontend craft skills.
