# CONSULTAI OpenAI Cost Analysis (Sprint 3.6)

**Model:** `gpt-4o-mini`  
**Scenarios:** 3  

## Observed costs

| Metric | Value |
|--------|-------|
| Total cost | **$0.005806** |
| Total tokens | 22,178 |
| Average cost per run | $0.0019 |
| Average tokens per run | 7,392 |

## Cost per scenario

| Scenario | Planner | BA | Architect | Total |
|----------|---------|-----|-----------|-------|
| CampusBite Food Delivery | $0.000407 | $0.000942 | $0.000592 | $0.001941 |
| CareFlow Hospital Management | $0.000396 | $0.000934 | $0.000632 | $0.001962 |
| PipelineHQ CRM | $0.000386 | $0.000936 | $0.000581 | $0.001903 |

## Cost per agent

| Agent | Total USD | Tokens |
|-------|-----------|--------|
| business_analyst | 0.002812 | 8,759 |
| planner | 0.001189 | 5,088 |
| system_architect | 0.001805 | 8,331 |

## Projected monthly cost (from observed avg/run)

| Volume | Estimated USD |
|--------|---------------|
| 100 runs | $0.19 |
| 500 runs | $0.95 |
| 1000 runs | $1.90 |

## Optimization opportunities

1. **Truncate upstream JSON** in BA/Architect prompts (~30–40% input token savings).
2. **Lower temperature** (0.1–0.2) to reduce completion verbosity.
3. **Architect-only** use of larger model; keep Planner/BA on `gpt-5-mini` / `gpt-4o-mini`.
4. **Cache planner shared_context** per project to skip re-planning.
5. **Expensive sections:** full upstream JSON dump in user prompt; Quality Checklist prose in system prompt.
