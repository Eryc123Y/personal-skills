# Google Stitch & Disposable HTML Prototype Playbook

Use this playbook to choose the right prototyping fidelity and keep handoffs clean.

## 1. Decision Matrix: Which Artifact to Produce?

| Question to Answer | Best Artifact | Owner |
|---|---|---|
| What visual tone, color hierarchy, and typography should this product use? | `DESIGN.md` brief grounded in `getdesign.md` / `stringers.io/brands/` | Product Manager |
| What should core screens look like, and how do users navigate between them? | **Google Stitch** multi-screen canvas + clickable Play flow | Product Manager |
| Does this complex state model, filterable table, approval queue, or `NULL`-vs-`0` chart feel right in real use? | **Disposable single-file HTML demo** (in-memory realistic mock data + state toggles) | Product Manager |
| How should an existing shipped page tweak a card, drawer, or micro-interaction? | In-repo `?variant=` exploration directly on the real route | Engineering Coordinator |

## 2. Google Stitch Workflow (Primary)

### Prerequisites & MCP Awareness
- Web canvas: `https://stitch.withgoogle.com`
- Official hosted MCP (optional, if configured in the host environment): `https://stitch.googleapis.com/mcp`
- Official companion skill ecosystem for reference: `google-labs-code/stitch-skills` (`generate-design`, `design-md`, `taste-design`, `extract-design-md`, `stitch-loop`).
- Never hardcode or commit Stitch API keys in files or logs.

### Execution Steps
1. **Prepare a crisp `DESIGN.md` prompt context**:
   - Surface mode: `Operate` (dense dashboards/workbenches prioritizing scanability and restraint), `Read` (docs/reports), or `Persuade` (landing pages).
   - Palette: 4 to 6 named hex values (surface, elevated surface, primary text, muted text, 1 primary accent, semantic status colors).
   - Typography: 1 or 2 intentional font families, clear scale, monospace strictly for numeric tables/IDs/timestamps when relevant.
   - Banned defaults: no generic purple-blue AI gradients, no uniform rounded-card soup, no decorative ALL-CAPS eyebrow spam, no Lorem ipsum.
2. **Generate 2 to 3 genuinely divergent directions** when layout is undecided:
   - State the divergence axis up front (for example: `Dense Table Console` vs. `Split Master-Detail Inbox` vs. `Timeline/Calendar First`).
   - Use real domain labels, realistic numbers, and explicit missing-data placeholders (`--` or `N/A`, never `0`).
3. **Wire clickable Play flows** across primary journeys (for example: Submit -> Pending Approval -> Approved/Rejected -> Audit Log).
4. **Capture the decision**: Save the Stitch project URL, chosen screen names, and `DESIGN.md` summary into the Vault PRD. Exported HTML/Tailwind from Stitch is a visual reference for engineering, not production architecture.

## 3. Disposable Single-File HTML Demo Rules (Supplement)

Use only when Stitch's screen-to-screen clicks cannot test rich client-side state:

1. **Location**: Save in a dedicated local prototype folder outside both the Obsidian Vault and any Git product repository (for example, `~/Workspaces/pm-prototypes/<product>/<milestone>-proto.html`, resolved from local conventions).
2. **Self-contained & zero friction**: One `.html` file using inline CSS/JS (no build step, no external backend). Double-click or open in the built-in browser to test immediately.
3. **Clear Throwaway Header**: Add a top comment and small unobtrusive ribbon noting `THROWAWAY UX PROTOTYPE (MOCK DATA ONLY)`.
4. **Compact Switcher Bar**: Provide a minimal floating bar with:
   - **2 to 3 named layout/interaction variants** diverging on real structure, not color tint.
   - **State toggles** (`Normal`, `Empty`, `Loading`, `Error`, `Missing Data / NULL`, `Permission Denied`) so the owner can verify edge cases before coding begins.
5. **Realistic Domain Data**: Every table row, status badge, error message, and CTA button must reflect real product copy and work interactively in memory.

## 4. Handoff Package to Engineering

When handing a UI-facing milestone to the engineering coordinator, pass:
1. Authoritative Vault PRD path (`status: frozen`) with `Acceptance Gates`.
2. Finalized `DESIGN.md` (palette, type, density, banned defaults).
3. Chosen Google Stitch project URL + screen list (and throwaway HTML path if one was built, explicitly marked non-production).
4. Recommended production primitive stack (`shadcn/ui`, `21st.dev`, plus project's existing design system constraints).
