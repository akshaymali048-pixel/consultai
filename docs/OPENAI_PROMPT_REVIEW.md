# CONSULTAI OpenAI Prompt Review (Sprint 3.6)

**Gate decision:** 1. APPROVED FOR SPRINT 4  
**Prompt versions:** planner `planner_v1`, BA `business_analyst_v1`, architect `architect_v1`

---

## planner_v1

| | |
|---|---|
| **What worked** | JSON-only contract; anti-solutioning rules; shared_context structure propagates downstream. |
| **What failed** | Domain grounding uneven across diverse scenarios; complexity drivers sometimes generic. |
| **Repeated patterns** | Similar consultation plan phases across unrelated domains when model rushes. |
| **Missing instructions** | Require ≥3 idea keywords in `domain_analysis`; minimum 3 complexity drivers for `high` tier. |
| **Recommended changes** | Add explicit product-idea keyword checklist; discovery-only deliverables list. |

## business_analyst_v1

| | |
|---|---|
| **What worked** | Traceability to planner context; structured FR/NFR/story schema. |
| **What failed** | Thin acceptance criteria on complex domains; occasional compliance overreach. |
| **Repeated patterns** | Payment/security NFRs appearing without idea signal. |
| **Missing instructions** | Minimum 5 FRs, 5 stories, 2 AC bullets per story; compliance guard. |
| **Recommended changes** | Map each story to planner objectives; forbid new regulations not in planner. |

## architect_v1

| | |
|---|---|
| **What worked** | Security + scalability sections required; service decomposition encouraged. |
| **What failed** | Generic JWT/TLS/RBAC security; weak service↔requirement mapping. |
| **Repeated patterns** | Same stack defaults (Next.js/FastAPI/PostgreSQL) across scenarios. |
| **Missing instructions** | `covers_capabilities` per service; domain-specific security control. |
| **Recommended changes** | Tie scalability to planner `nfr_hints`; require ≥2 services when FR count > 5. |

## Specialist templates (not enabled — stub only)

Backend, Frontend, QA, PM, and CTO templates were **not exercised** in Sprint 3.6 per scope. Review deferred until discovery gate passes with live OpenAI.

---

*Generated from OpenAI validation run — 3 scenarios.*
