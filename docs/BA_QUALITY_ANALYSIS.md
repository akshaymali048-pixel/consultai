# BA Quality Analysis (Sprint 3.8)

**Rubric:** `backend/app/agents/evaluation/openai_scoring.py` → `score_ba_categories()`  
**Gate threshold:** BA composite ≥ **4.0** per scenario (average of four category scores).

---

## Executive summary

| Scenario | BA score | Gate | Primary drag |
|----------|----------|------|----------------|
| **CRM SaaS** (passing) | **4.42** | ✅ | None — meets all category floors |
| **Hospital Management** (failing) | **3.98** | ❌ | **Acceptance criteria** (2.77) |
| **Food Delivery** (failing) | **3.85** | ❌ | **Acceptance criteria** (3.45), **NFR** (3.95) |

Schema validation was **100%** for all three; failures are **content depth**, not JSON shape.

---

## Scoring model (what the gate measures)

| Category | Formula (simplified) | To reach ≥ 4.0 |
|----------|----------------------|----------------|
| `functional_requirements` | `3.0 + min(2.0, count × 0.25) + relevance_adj` | **≥ 5** FR lines |
| `non_functional_requirements` | `3.0 + min(2.0, count × 0.35) + relevance_adj` | **≥ 4** NFR lines |
| `user_stories` | `3.0 + min(2.0, count × 0.25) + relevance_adj` | **≥ 5** stories |
| `acceptance_criteria` | Mean over stories of `min(5, 2.0 + AC_count × 0.6) + relevance_adj` | **≥ 3** AC per story on average |

`relevance_adj = (keyword_hits/6 - 0.5) × 0.5` using scenario `domain_keywords` in the serialized output.

---

## Passing vs failing — category comparison

| Category | CRM ✅ | Hospital ❌ | Food ❌ |
|----------|--------|-------------|---------|
| Functional requirements | **5.00** | 4.67 | 4.00 |
| Non-functional requirements | **4.65** | 4.57 | **3.95** |
| User stories | 4.00 | **3.92** | 4.00 |
| Acceptance criteria | **4.05** | **2.77** | **3.45** |

### CRM (PipelineHQ) — why it passes

- **5+ functional requirements** → FR category caps at 5.0.
- **4+ NFRs** including GDPR/tenant → NFR ≈ 4.65.
- **~3 acceptance criteria per story** on average → AC ≈ 4.05.
- Output uses rubric keywords: `crm`, `lead`, `pipeline`, `gdpr`, `tenant`.

### Hospital (CareFlow) — why it fails

- **Acceptance criteria (2.77):** Stories typically had **1 short AC** each (`2.0 + 0.6 = 2.6` per story). No Given/When/Then depth; HIPAA/audit themes under-specified in testable form.
- **User stories (3.92):** Only **3 stories** (minimum schema); gate rewards **5** stories (`3.0 + 1.25 = 4.25` max before adj).
- FR/NFR counts were adequate; **AC depth** alone pulled composite below 4.0.

### Food Delivery (CampusBite) — why it fails

- **Acceptance criteria (3.45):** ~**2 AC per story** → per-story score ~3.2; composite below 4.0.
- **Non-functional (3.95):** Often only **2 NFRs** (peak traffic, mobile) — missing explicit security/payment/compliance NFRs for split payments and lunch-rush SLA.
- **Functional (4.00):** Exactly **3 FRs** (schema minimum) — no bonus headroom vs CRM’s 5+.

---

## Gap checklist (failing scenarios)

| Gap | Hospital | Food | CRM |
|-----|----------|------|-----|
| Missing domain-specific FRs | Partial (EHR/lab under-covered) | Group order, meal plan, split pay thin | — |
| Weak NFRs | HIPAA mentioned in idea, not always 4 distinct NFR lines | Peak traffic only; payment/security light | — |
| Weak user stories | 3 stories vs 5 target | 3–4 stories; roles not diversified | 5+ stories |
| Weak acceptance criteria | **1 AC/story** | **~2 AC/story** | **3+ AC/story** |
| Weak global AC | Often `[]` | Often `[]` | Sometimes populated |
| Short `brd_summary` | Possible domain-in-summary penalty if &lt; 80 chars | Same risk | Longer summaries |

---

## Prompt repair (v1.3.0)

Minimal changes to `prompt_templates/business_analyst_v1.md`:

1. **Quality targets table** — 5 FR, 4 NFR, 5 stories, 3 AC/story, 2 global AC, 120-word BRD.
2. **Example JSON** — multi-line Given/When/Then acceptance criteria.
3. **User prompt reminder** — repeat minimum counts before “Return ONLY JSON”.

No schema, workflow, or agent architecture changes.

---

## Expected outcome after v1.3.0

| Category | Expected shift |
|----------|----------------|
| FR | 4.0 → 4.5+ (5 items) |
| NFR | 3.95–4.57 → 4.3+ (4 items) |
| User stories | 3.92–4.0 → 4.25+ (5 stories) |
| Acceptance criteria | 2.77–3.45 → **4.0+** (3× Given/When/Then per story) |

Composite BA score target: **≥ 4.15** per pilot scenario.

---

## Post-repair results (v1.3.0, 2026-06-01)

| Scenario | BA score | AC category | Status |
|----------|----------|-------------|--------|
| Food Delivery | **4.42** | 4.05 | ✅ |
| Hospital | **4.34** | 3.97 | ✅ (composite ≥ 4.0) |
| CRM | **4.42** | 4.05 | ✅ |

All pilot BA scores ≥ 4.0. See [DISCOVERY_GATE_FINAL_REPORT.md](./DISCOVERY_GATE_FINAL_REPORT.md).

---

*Pre-repair analysis from Sprint 3.7 gate; post-repair validation in `docs/reports/openai_validation_results.json` (model `gpt-4o-mini`).*
