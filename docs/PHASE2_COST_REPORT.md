# CONSULTAI Phase 2 Cost Report (Sprint 3.5)

**Generated:** 2026-06-01T14:32:43.912597+00:00  
**Observed mode:** `llm` (`stub` / `stub-v1`)  

## Summary

| Metric | Value |
|--------|-------|
| Total cost (20 scenarios, observed) | **$0.000000** |
| Total tokens (observed) | 0 |
| Avg cost per scenario (observed) | $0.000000 |
| Projected cost per scenario (Gemini 2.0 Flash, ~18k tokens) | $0.003600 |
| Projected cost (20 × live LLM) | **$0.07** |

## Cost per scenario

| Scenario | Planner $ | BA $ | Architect $ | Total $ | Tokens |
|----------|-----------|------|---------------|---------|--------|
| CampusBite Food Delivery | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| CareFlow Hospital Management | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| LearnSphere LMS | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| PipelineHQ CRM | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| SpendPilot Expense Tracking | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| ShopNest E-Commerce Marketplace | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| HomeKey Real Estate Portal | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| FitPulse Fitness Tracker | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| TicketWave Event Platform | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| StockWise Warehouse WMS | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| CaseVault Legal Practice | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| PawSchedule Grooming Booking | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| GigBridge Freelancer Marketplace | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| GreenTrace Carbon Tracker | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| FaithHub Community Management | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| TableFlow Restaurant POS | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| HomeLink IoT Hub | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| CastHost Podcast Platform | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| DriveNow Car Rental Aggregator | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |
| MindWell Teletherapy Platform | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 0 |

## Cost per agent (aggregate)

| Agent | Runs | Tokens | Cost USD | Avg time (ms) |
|-------|------|--------|----------|---------------|
| business_analyst | 20 | 0 | 0.000000 | 2 |
| planner | 20 | 0 | 0.000000 | 5 |
| system_architect | 20 | 0 | 0.000000 | 2 |

## Most expensive prompts (live LLM projection)

| Rank | Template | Est. input tok | Est. output tok | Est. $/call (Gemini Flash) |
|------|----------|----------------|-----------------|---------------------------|
| 1 | architect_v1 | ~6,500 | ~3,500 | ~$0.0020 |
| 2 | business_analyst_v1 | ~5,500 | ~3,000 | ~$0.0018 |
| 3 | planner_v1 | ~3,500 | ~2,000 | ~$0.0011 |

## Optimization opportunities

1. **Truncate upstream JSON** in BA/Architect user prompts to glossary + constraints only (~40% token reduction).
2. **Cache planner shared_context** hash per project — skip re-planning on re-runs.
3. **Use gemini-2.0-flash** for Planner/BA; reserve larger models for Architect-only if scores <4.
4. **Parallelize** only after single-agent quality gate passes (no token savings, faster wall time).
5. **Stub-first CI** — full 20-scenario live run weekly, not per PR.

See [COST_ANALYTICS.md](./COST_ANALYTICS.md) and usage API `/api/v1/usage`.
