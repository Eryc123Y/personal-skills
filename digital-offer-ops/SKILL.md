---
name: digital-offer-ops
description: >-
  Platform-agnostic digital product, course, and tutorial-to-offer packaging, pricing,
  conversion copy, and IP/commercial-rights verification. Turns free educational or
  technical content into paid exercises, walkthroughs, curated notes, templates, or
  standalone micro-tools without rework. Use when harvesting paid-tier assets during
  tutorial production, scoping a digital offer, writing store listings, pricing tiers,
  or checking commercial rights before launch. Not for automatic listing/publishing
  or handling payments without explicit user approval.
---

# Digital Offer Operations (Platform-Agnostic Core)

Convert durable technical or educational content into clean, zero-marginal-cost digital offers (courses, worked exercise packs, curated notes, runnable code kits, or standalone micro-tools) while keeping free content genuinely complete on concepts.

This skill designs offer manifests, harvests paid-tier ingredients during tutorial creation, writes conversion copy, and runs IP/commercial-rights audits. It does not publish listings, open stores, or transact without explicit per-item authorization.

## 1. Load only the active storefront / channel profile

- Bilibili courses, charging tiers & showcase: [Bilibili course & showcase](references/platforms/bilibili-course.md)
- Direct digital storefronts (Xianyu, Gumroad, LemonSqueezy, Rednote shop, etc.): [Direct digital store](references/platforms/direct-digital-store.md)
- Adding a new monetization channel: copy [offer channel template](references/platforms/_template.md).

## 2. The Free-vs-Paid Value Split

Never cripple free tutorials to force a purchase. Split cleanly by what saves the learner or builder time:

- **Free public content explains *Why* and *What***: intuition, visual mechanism, core theorem/method, and worked flagship examples.
- **Paid digital offers deliver *Practice, Execution & Ready-to-Use Kits***:
  1. **Original Practice Exercises & Guided Walkthroughs**: graded problem sets, common-mistake traps, and step-by-step video/text solutions.
  2. **Structured Study & Reference Packs**: print-ready cheat sheets (e.g., Typst/PDF), formula maps, annotated summaries, and self-check rubrics.
  3. **Runnable Code & Interactive Tools**: clean notebooks, verified scripts, reusable templates, or single-file interactive HTML visualizers.

## 3. Harvest-As-You-Build Protocol (Zero Rework)

When planning or finishing a tutorial episode or series, capture a lightweight **Offer Harvest Note** alongside the free piece:
- 3 to 5 originally authored or freshly constructed practice problems tied directly to the episode's pitfalls (including edge cases and numerical/code checks).
- 1 concise cheat-sheet block (definitions, conditions, failure modes, decision tree).
- Exact list of viewer questions logged by `growth-eaar` for this topic.

## 4. Offer Positioning, Pricing & Conversion Blueprint

Before creating any listing, lock one compact **Offer Spec**:

1. **Buyer & Urgent Trigger**: Exact persona and moment of need (e.g., exam prep week, lab/project implementation, research workflow setup).
2. **Concrete Deliverable Manifest**: Exact file formats, item counts, runtime (if video), and tool compatibility. Zero vague promises.
3. **Free Sample Proof**: Link or attach 1 genuine excerpt (1 worked problem, 1 cheat-sheet page, or 1 demo screen) so buyers verify quality before paying.
4. **Pricing & Tier Anchor**: State base tier (e.g., notes + exercises) vs complete tier (adds walkthrough videos + runnable kit), net proceeds after platform fees, and clear refund/update policy.
5. **Objection-Handling FAQ**: Answer the top 3 buyer hesitations plainly (prerequisites, device/software needs, license scope).

## 5. Mandatory IP, Licensing & Compliance Gate (Hard Stop)

Do not approve any paid offer for release until all four checks pass:

1. **Exercise & text originality**: Every problem, diagram, and note is originally written or newly constructed. Never copy textbook exercises, university lecture handouts, or third-party exam papers verbatim.
2. **Commercial-safe media & voice**: Verify every included video, voiceover, music track, font, and image carries commercial usage rights. Exclude any legacy non-commercial TTS tracks or CC BY-SA/NC assets (re-record walkthroughs with a commercially cleared voice and CC0/owned visuals).
3. **Platform CTA compliance**: Respect the active channel's rules on external links, pinned comments, QR codes, and commercial disclosure.
4. **Zero em-dashes & zero internal leaks**: Strip all em-dashes (`U+2014`, single or doubled), local file paths, and internal repo names from buyer-facing listings and deliverables.
