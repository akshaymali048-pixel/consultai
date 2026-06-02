"""
CONSULTAI Prompt Renderer
=========================
Purpose: Safely render Jinja2 user prompts from AgentContext.
Why it exists: Separate rendering from loading for testability.
Dependencies: jinja2 SandboxedEnvironment, AgentContext.
Future extension: Token-aware truncation of upstream JSON blobs.
"""

from __future__ import annotations

import json
from typing import Any

from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment

from app.agents.interfaces.base_agent import AgentContext
from app.agents.prompts.models import PromptRenderError, PromptTemplate, RenderedPrompt

_UPSTREAM_KEYS = (
    "planner",
    "business_analyst",
    "system_architect",
    "backend_lead",
    "frontend_lead",
    "qa_lead",
    "project_manager",
)


def _json_pretty(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value, indent=2, default=str)


class PromptRenderer:
    """Renders PromptTemplate user sections with agent context."""

    def __init__(self) -> None:
        self._env = SandboxedEnvironment(
            autoescape=False,
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["json"] = _json_pretty

    def build_render_context(self, context: AgentContext) -> dict[str, Any]:
        """Map AgentContext + upstream_outputs to Jinja variables used in templates."""
        upstream = context.upstream_outputs or {}
        ctx: dict[str, Any] = {
            "title": context.title,
            "product_idea": context.product_idea,
            "config": _json_pretty(context.config),
            "run_id": context.run_id,
            "project_id": context.project_id,
            "workspace_id": context.workspace_id,
            "upstream_outputs": _json_pretty(upstream),
        }
        for key in _UPSTREAM_KEYS:
            ctx[key] = _json_pretty(upstream.get(key))
        arch = upstream.get("system_architect")
        if isinstance(arch, dict):
            ctx["database_design"] = arch.get("database_schema_description") or ""
        else:
            ctx["database_design"] = ""
        return ctx

    def render(self, template: PromptTemplate, context: AgentContext) -> RenderedPrompt:
        try:
            jinja_tpl = self._env.from_string(template.user_prompt_template)
            render_ctx = self.build_render_context(context)
            user_prompt = jinja_tpl.render(**render_ctx)
        except Exception as exc:
            raise PromptRenderError(
                f"Failed to render {template.metadata.template_id}: {exc}"
            ) from exc

        if not user_prompt.strip():
            raise PromptRenderError(f"Rendered empty user prompt for {template.metadata.template_id}")

        return RenderedPrompt(
            template_id=template.metadata.template_id,
            template_version=template.metadata.version,
            agent_type=template.metadata.agent_type,
            system_prompt=template.system_prompt,
            user_prompt=user_prompt.strip(),
        )
