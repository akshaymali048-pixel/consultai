# CONSULTAI Prompt Templates

Versioned LLM prompts for the Phase 2 consulting pipeline. **Not loaded by code yet** — see [docs/PROMPT_ARCHITECTURE.md](../docs/PROMPT_ARCHITECTURE.md).

## Files

| File | Agent (`AgentType`) |
|------|---------------------|
| `planner_v1.md` | `planner` |
| `business_analyst_v1.md` | `business_analyst` |
| `architect_v1.md` | `system_architect` |
| `backend_v1.md` | `backend_lead` |
| `frontend_v1.md` | `frontend_lead` |
| `qa_v1.md` | `qa_lead` |
| `pm_v1.md` | `project_manager` |
| `cto_v1.md` | `cto_review` |

## Editing rules

1. Do not change JSON field names without updating `backend/app/agents/schemas/`.
2. Bump `version` in YAML frontmatter for every edit.
3. Create `*_v2.md` for breaking prompt or output contract changes.
4. Update `manifest.yaml` when changing the default template for an agent.
