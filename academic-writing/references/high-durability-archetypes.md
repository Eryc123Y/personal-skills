# High-Durability Research Archetypes & Anti-Commoditization Overrides

Use this reference during pre-draft outline planning (`academic-writing` Workflow 1) and milestone blueprint freezes to anchor papers on durable scientific assets rather than short-lived leaderboard deltas.

## 1. Unified Durability Principles

1. **The 3-Year / 10x-Compute Replacement Test**:
   - Ask before freezing an outline: *"If a well-funded lab trains a 10x larger model next year that beats every raw table score in this paper, must they still cite our problem formulation, diagnostic ruler, failure mechanism, or theoretical/geometric bound?"*
   - Pure architectural module-swapping or loss-weight tuning on an unchanged benchmark (`Module A -> Module B for +1.5%`) fails this test.
   - Rigorous negative-result and metric-falsification studies pass this test when they prove why a widely trusted proxy metric or assumption fails and establish an identifiability boundary.
2. **Method as Minimal Evidence, Insight as Core (Occam's Razor)**:
   - An algorithmic module is the **minimal principled intervention** needed to verify the underlying mechanism, invariant, or constraint.
   - Simpler repairs provide stronger causal evidence for a root-cause claim: if a 1-DOF closed-form or structural fix eliminates a failure mode across backbones, adding auxiliary modules dilutes attribution.
   - **Deletion Test**: remove any sub-module or auxiliary loss whose removal still leaves the core mechanism proven, or demote optional engineering refinements clearly to secondary ablations.

---

## 2. Four High-Durability Paper Archetypes

Select one primary archetype before drafting Section 1 and Figure 1.

### Archetype A: `Empirical Anomaly -> Root-Cause Mechanism -> Minimal Principled Repair`
Best for representation probing, architectural routing bottlenecks, optimization pathologies, and controlled counterfactual diagnostics.

- **Abstract 4-Sentence Spine**:
  1. *Anomaly*: State the specific failure mode or counter-intuitive behavior observed across strong existing models (with concrete regime conditions).
  2. *Mechanism*: Pinpoint the root cause isolated via controlled counterfactual interventions and rule out the strongest competing explanation.
  3. *Minimal Repair*: Introduce the simplest structural, geometric, or representation intervention that removes the root cause without brute-force retraining.
  4. *Generality*: Report cross-backbone verification and precise scope boundaries.
- **Figure 1 Contract**: Left/Top shows a real visual or quantitative failure contrast where existing models break; Middle isolates the internal mechanism or counterfactual probe; Right shows the minimal repair restoring fidelity alongside cross-backbone summary metrics. Never open with a generic multi-box neural pipeline diagram.
- **Section Weighting**: §2-§3 carry primary intellectual weight (phenomenon isolation + falsifying competing explanations); §4 presents the minimal repair cleanly; §5 verifies transfer across backbones and stress regimes.

### Archetype B: `Setting/Metric Blind Spot -> Formal Constraint & Diagnostic Ruler -> SOTA Collapse -> Reference Baseline`
Best for defining missing physical, temporal, or perceptual constraints and building contamination-resistant evaluation protocols ("building the ruler, not just scraping data").

- **Abstract 4-Sentence Spine**:
  1. *Blind Spot*: Identify the real-world physical, geometric, or perceptual failure hidden by standard aggregate benchmarks/metrics.
  2. *Formal Constraint & Ruler*: Formulate the constrained problem and introduce an independent, calibrated diagnostic metric/protocol.
  3. *SOTA Audit*: Show systematically how and why current top methods fail under the new diagnostic ruler.
  4. *Reference Baseline*: Demonstrate feasibility with a clean, principled baseline respecting the constraint.
- **Four Mandatory Ruler-Building Checks**:
  1. *Backbone & Lineage Independence*: Zero shared feature extractors, depth/flow estimators, or generative priors between the ruler and evaluated models (prevents circular self-confirmation).
  2. *Parametric Monotonicity & Invariance*: Strictly monotonic response under known synthetic degradation levels and invariance to nuisance transformations.
  3. *External Ground-Truth Anchor*: Verified alignment against exact analytical/physical ground truth or independent human preference records.
  4. *Diagnostic Stratification*: Counterfactual or regime-stratified slices that diagnose *why* a model fails rather than collapsing to a single gameable scalar.
- **Figure 1 Contract**: Contrast a real failure case where legacy metrics (e.g., PSNR/SSIM) score high while perceptual/geometric integrity collapses, paired with the new diagnostic ruler separating valid vs. broken outputs.

### Archetype C: `Geometric/Theoretical Invariant or Bound -> Controlled Verification -> Practical Consequence`
Best for symmetry/gauge equivariance, identifiability limits, conservation laws, and sample/compute lower bounds grounded in real architectures.

- **Abstract 4-Sentence Spine**:
  1. *Structural Bottleneck*: Frame the fundamental ambiguity, symmetry mismatch, or identifiability question in practical models.
  2. *Theorem / Invariant*: State the formal bound, invariance law, or exact decomposition under realistic assumptions (explicitly avoiding toy assumptions detached from practice).
  3. *Controlled Verification*: Confirm exact predictions in a zero-confounder synthetic or controlled setting.
  4. *Algorithmic Consequence*: Derive a concrete design rule or minimal architecture/training modification validated on real benchmarks.
- **Figure 1 Contract**: Visually encode the geometric/mathematical transformation, what breaks under non-equivariant or non-identifiable designs, and exact empirical alignment with theoretical predictions.

### Archetype D: `Rigorous Proxy-Metric / Assumption Falsification & Identifiability Boundary`
Best for decisive negative results, debunking circular surrogate rewards, and re-evaluating assumed SOTA gains under matched controls.

- **Abstract 4-Sentence Spine**:
  1. *Prevailing Assumption*: State the widely assumed proxy metric, reward, or architectural heuristic and cite its standard usage.
  2. *Controlled Audit*: Describe the matched-strength, deconfounded experimental protocol designed to test whether the assumption holds.
  3. *Falsification & Failure Law*: Report the exact null/negative or rank-reversal finding (with confidence intervals) and explain the mechanism causing proxy divergence.
  4. *Actionable Boundary*: Specify what practitioners must stop claiming and what minimum protocol is required instead.
- **Figure 1 Contract**: Direct visual and quantitative proof of rank reversal or metric exploitation (e.g., higher proxy score producing visibly worse geometric distortion or no statistically detectable preference gain under matched controls).

---

## 3. Compatibility Overrides for External Template Skills

When combining `academic-writing` with general paper-planning skills:

1. **Override on `tech-paper-template` (`Challenges <-> Modules` Check)**:
   - Replace strict 1-to-1 cardinality (`3 Challenges -> 3 Modules`) with **root-cause coverage**: if 2 or 3 surface challenges stem from a single underlying mechanism, resolving all of them with **1 unifying minimal intervention** is superior to inventing 3 separate sub-modules.
   - Treat every additional proposed module beyond the minimal repair as a complexity liability requiring explicit ablation proof that the core mechanism fails without it.
2. **Override on `benchmark-paper-template` (`Construction Pipeline` & `Companion Method`)**:
   - Distinguish *Dataset-Scale Benchmarks* from *Diagnostic Ruler / Protocol Papers* (Archetype B).
   - For Diagnostic Ruler papers, prioritize the four Ruler-Building checks (lineage independence, parametric calibration, external anchor, diagnostic stratification) over raw web-scraping volume, and keep any companion model strictly a clean reference baseline rather than a benchmark-overfitted judge.
3. **Override on Related Work Placement Defaults (`pre-submission-reviewer`, `benchmark-paper-template`, `tech-paper-template`, `bestpaper-writing`)**:
   - Third-party skills remain unmodified under `skills` CLI auto-update: `pre-submission-reviewer` (`references/section-guides.md` §6) labels penultimate placement as the "preferred default for strong papers", `benchmark-paper-template` numbers Related Work as `§6` (while noting before/after Experiments flexibility), and `bestpaper-writing` (`references/latex-output.md`) sketches `sec/2_related.tex`.
   - Always defer placement decisions to the **Venue x Archetype x Reader-Prerequisite** matrix in `references/princeton-writing-guide.md` (`S.8`) and `scripts/fetch_venue_rules.py` (`venue_conventions`). Never flag a placement as a defect (`MAJOR`/`WARN`) solely because it uses `Section 2` instead of pre-Conclusion (or vice versa) when the target venue permits both slots; flag `appendix_only` as `FAIL` only for ARR/ACL/EMNLP/NAACL (and `WARN` elsewhere).
