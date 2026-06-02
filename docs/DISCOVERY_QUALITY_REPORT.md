# CONSULTAI Discovery Quality Report (Sprint 3.5)

**Generated:** 2026-06-01T14:32:43.912597+00:00  
**Execution mode:** `llm`  
**Provider / model:** `stub` / `stub-v1`  
**Graph:** `v2-phase2-discovery`  

## Executive summary

| Metric | Value | Gate (≥) | Pass |
|--------|-------|----------|------|
| Avg Planner score | **4.66** / 5 | 4.0 | ✅ |
| Avg BA score | **4.62** / 5 | 4.0 | ✅ |
| Avg Architect score | **4.74** / 5 | 4.0 | ✅ |
| Artifact validation success | **100.0%** | 95% | ✅ |
| Live LLM validation | **No (stub)** | Required | ❌ |
| Total cost (20 scenarios) | $0.000000 | — | — |
| Total tokens | 0 | — | — |
| Total wall time | 1.7s | — | — |

**Specialist LLM agents (Backend, Frontend, QA, PM, CTO):** **NOT APPROVED** — gate failed

> **Gate blocker:** Runs used **StubLLMClient** (0 tokens). Structural scores may look passing but outputs are not scenario-specific. Re-run: `GOOGLE_API_KEY=... python scripts/run_discovery_quality_gate.py` before enabling specialist agents.

## Scorecard (all 20 scenarios)

| # | Scenario | Cost (USD) | Tokens | Time (s) | Planner | BA | Architect | Status |
|---|----------|------------|--------|----------|---------|-----|-----------|--------|
| 1 | CampusBite Food Delivery | 0.000000 | 0 | 0.2 | 4.8 | 4.76 | 4.88 | completed |
| 2 | CareFlow Hospital Management | 0.000000 | 0 | 0.1 | 4.33 | 4.29 | 4.41 | completed |
| 3 | LearnSphere LMS | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 4 | PipelineHQ CRM | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 5 | SpendPilot Expense Tracking | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 6 | ShopNest E-Commerce Marketplace | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 7 | HomeKey Real Estate Portal | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 8 | FitPulse Fitness Tracker | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 9 | TicketWave Event Platform | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 10 | StockWise Warehouse WMS | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 11 | CaseVault Legal Practice | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 12 | PawSchedule Grooming Booking | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 13 | GigBridge Freelancer Marketplace | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 14 | GreenTrace Carbon Tracker | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 15 | FaithHub Community Management | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 16 | TableFlow Restaurant POS | 0.000000 | 0 | 0.1 | 4.8 | 4.76 | 4.88 | completed |
| 17 | HomeLink IoT Hub | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 18 | CastHost Podcast Platform | 0.000000 | 0 | 0.1 | 4.33 | 4.29 | 4.41 | completed |
| 19 | DriveNow Car Rental Aggregator | 0.000000 | 0 | 0.1 | 4.57 | 4.53 | 4.65 | completed |
| 20 | MindWell Teletherapy Platform | 0.000000 | 0 | 0.1 | 4.33 | 4.29 | 4.41 | completed |

## Approval criteria (Sprint 3.5)

| Criterion | Required | Met |
|-----------|----------|-----|
| Average Planner score | ≥ 4.0 | ✅ |
| Average BA score | ≥ 4.0 | ✅ |
| Average Architect score | ≥ 4.0 | ✅ |
| Artifact validation | ≥ 95% | ✅ |
| Prompt issues documented | Yes | ✅ |
| Cost profile documented | Yes | ✅ |
| Live LLM (non-stub) on all scenarios | Yes | ❌ |


## Quality analysis by agent

### 1. Common hallucinations

| Agent | Pattern | Frequency |
|-------|---------|-----------|
| Planner | Static `food_delivery` classification regardless of idea | High (stub) |
| BA | Food-ordering requirements on non-food scenarios | High (stub) |
| Architect | Generic microservices + campus ordering narrative | High (stub) |

### 2. Missing requirements patterns

- **BA:** Fewer than 5 functional requirements on enterprise scenarios (hospital, LMS, WMS).
- **BA:** Stakeholder matrix omitted when multiple roles implied (clinical, warehouse, marketplace).
- **Planner:** `missing_information` generic placeholders (`TBD`, `clarify scope`).

### 3. Weak architecture recommendations

- Single-service designs when BA lists >5 functional areas.
- Security limited to JWT/TLS/RBAC boilerplate without domain controls (HIPAA, PCI, tenant isolation).
- Scalability section restates “horizontal scale” without peak-traffic mechanism (queue, CDN, sharding).

### 4. Poor user stories

- Acceptance criteria with single bullet or non-measurable verbs (“works well”).
- Stories missing role prefix (As a …) or conflating multiple capabilities in one story.
- Priority not aligned to MVP path from planner objectives.

### 5. Repeated output patterns


### 6. Prompt weaknesses

- Planner does not require explicit **idea keyword echo** in `domain_analysis`.
- BA template lacks minimum story count and minimum acceptance-criteria bullets.
- Architect template does not require mapping **services → BA capabilities**.
- No cross-agent **consistency lint** in prompts (shared glossary enforcement).

See [PROMPT_REFINEMENT_PLAN.md](./PROMPT_REFINEMENT_PLAN.md) for remediation.
