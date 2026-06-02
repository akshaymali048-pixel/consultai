# CONSULTAI Prompt Refinement Plan (Sprint 3.5)

**Purpose:** Remediate discovery-agent prompt weaknesses before enabling specialist LLM agents.  
**Gate reference:** [DISCOVERY_QUALITY_REPORT.md](./DISCOVERY_QUALITY_REPORT.md)

---

## Cross-cutting improvements

| Priority | Change | Agents |
|----------|--------|--------|
| P0 | Add `product_idea` keyword checklist — output must reference ≥3 domain terms from the idea | Planner, BA, Architect |
| P0 | Forbid stack/vendor names in Planner JSON (move stack to Architect only) | Planner |
| P1 | Require `services[].maps_to` FR IDs from BA output | Architect |
| P1 | Minimum counts: BA ≥5 FR, ≥5 stories, ≥2 AC per story; Architect ≥2 services for high complexity | BA, Architect |
| P2 | Inject planner `shared_context.glossary` into BA/Architect user prompts verbatim | BA, Architect |

---

## planner_v1.md

| | |
|---|---|
| **Strengths** | Clear JSON-only contract; explicit anti-solutioning rules; rich schema with shared_context and missing_information. |
| **Weaknesses** | No minimum driver count in prompt body; deliverables list not tied to discovery-only scope; no keyword grounding to product_idea. |
| **Recommended improvements** | 1) Add “cite 3+ terms from product idea in domain_analysis.industry”. 2) Require ≥3 complexity drivers for `high` tier. 3) List discovery deliverables only (plan, BRD, architecture). 4) Ban technology tokens in JSON (regex examples in prompt). |

---

## business_analyst_v1.md

| | |
|---|---|
| **Strengths** | Strong traceability to planner; BABOK framing; explicit story ID and priority enums. |
| **Weaknesses** | No minimum backlog size; weak acceptance-criteria depth rules; no stakeholder matrix for multi-role domains. |
| **Recommended improvements** | 1) Require ≥5 functional requirements and ≥5 user stories. 2) Each story ≥2 measurable acceptance criteria. 3) Map each FR to at least one story ID in metadata. 4) Add “compliance requirements only if planner regulatory_notes non-empty”. |

---

## architect_v1.md

| | |
|---|---|
| **Strengths** | Security and scalability sections required; service decomposition encouraged; schema includes tech_stack and DB narrative. |
| **Weaknesses** | No service-to-requirement traceability; security patterns generic; scalability not tied to planner nfr_hints. |
| **Recommended improvements** | 1) Each service lists `covers_capabilities` from BA FR list. 2) Security: ≥1 domain-specific control (HIPAA, PCI, multi-tenant). 3) Scalability must address top planner `nfr_hints` by name. 4) For `high` complexity, require ≥2 services. |

---

## backend_v1.md (pre-enable)

| **Strengths** | API-first framing; defers business rules to BA. |
| **Weaknesses** | Not validated in Sprint 3.5; risk of duplicating architect services without OpenAPI scope limits. |
| **Recommended improvements** | Cap endpoints per run; require reference to architect `services[]` names only. |

---

## frontend_v1.md (pre-enable)

| **Strengths** | UX principles and screen hierarchy separation. |
| **Weaknesses** | No link to BA user journeys; may invent screens not in BRD. |
| **Recommended improvements** | Require traceability table: story ID → screen ID. |

---

## qa_v1.md (pre-enable)

| **Strengths** | Risk-based testing; structured test cases. |
| **Weaknesses** | May generate tests before API/UI exist. |
| **Recommended improvements** | Require coverage of BA acceptance criteria IDs; forbid new requirements. |

---

## pm_v1.md (pre-enable)

| **Strengths** | Sprint-oriented delivery plan. |
| **Weaknesses** | May over-estimate velocity without architect complexity signal. |
| **Recommended improvements** | Bind total weeks to planner `estimated_effort_band`. |

---

## cto_v1.md (pre-enable)

| **Strengths** | Contradiction and readiness review framing. |
| **Weaknesses** | Discovery graph no longer ends at CTO; template still full-package oriented. |
| **Recommended improvements** | Split `cto_discovery_v1` vs `cto_full_v1` manifests. |

---

## Rollout

1. Implement P0 prompt edits → `planner_v1.1`, `business_analyst_v1.1`, `architect_v1.1` in manifest.
2. Re-run `python scripts/run_discovery_quality_gate.py` with live LLM on all 20 scenarios.
3. Confirm [DISCOVERY_QUALITY_REPORT](./DISCOVERY_QUALITY_REPORT.md) approval table all green.
4. Enable specialist agents in `LLMAgent` + `DISCOVERY_LLM_AGENTS` expansion.

---

*Generated with Sprint 3.5 gate run — stub_mode=True.*
