"""
CONSULTAI LLM Agent Executor
============================
Purpose: Run agents via versioned prompts, LLMClient, schema validation, and artifacts.
Why it exists: Phase 2 llm execution mode with external prompt templates.
Dependencies: PromptLoader, PromptRenderer, stub_factory, LLM factory.
Future extension: Streaming completions; prompt token budgeting.
"""

import json

from pydantic import ValidationError

from app.agents.artifacts.builders import LLM_ARTIFACT_AGENTS, build_artifacts_for_agent
from app.agents.interfaces.base_agent import AgentContext, AgentResult, BaseAgent
from app.agents.prompts import PromptLoader, PromptRenderer, PromptTemplateInvalidError, get_prompt_loader
from app.agents.stub_factory import get_stub_agent
from app.domain.enums import AgentType
from app.infrastructure.llm.client import LLMRequest
from app.infrastructure.llm.factory import get_llm_client


class LLMAgent(BaseAgent):
    """LLM-backed agent using versioned prompts from prompt_templates/."""

    def __init__(
        self,
        agent_type: AgentType,
        *,
        prompt_loader: PromptLoader | None = None,
        prompt_renderer: PromptRenderer | None = None,
    ) -> None:
        self.agent_type = agent_type
        self._stub = get_stub_agent(agent_type)
        self.output_schema = self._stub.output_schema
        self._loader = prompt_loader or get_prompt_loader()
        self._renderer = prompt_renderer or PromptRenderer()

    def execute(self, context: AgentContext) -> AgentResult:
        template = self._loader.load(self.agent_type, config=context.config)
        rendered = self._renderer.render(template, context)

        client = get_llm_client(context.config.get("llm_provider"))
        default_max = 6144 if self.agent_type == AgentType.QA_LEAD else 4096
        request = LLMRequest(
            system_prompt=rendered.system_prompt,
            user_prompt=rendered.user_prompt,
            model=context.config.get("llm_model"),
            temperature=float(context.config.get("temperature", 0.2)),
            max_output_tokens=int(context.config.get("max_output_tokens", default_max)),
            response_format="json",
            metadata={
                "agent_type": self.agent_type.value,
                "template_id": rendered.template_id,
                "template_version": rendered.template_version,
                "agent_context": context.model_dump(),
            },
        )
        response = client.complete(request)

        try:
            data = json.loads(response.content)
        except json.JSONDecodeError as exc:
            raise PromptTemplateInvalidError(
                f"LLM returned non-JSON for {rendered.template_id}: {exc}"
            ) from exc

        try:
            validated = self.output_schema.model_validate(data)
        except ValidationError as exc:
            raise PromptTemplateInvalidError(
                f"Output failed schema validation for {rendered.template_id}: {exc}"
            ) from exc

        if self.agent_type in LLM_ARTIFACT_AGENTS:
            artifacts = build_artifacts_for_agent(self.agent_type, validated)
            output_dict = validated.model_dump()
        else:
            stub_result = self._stub.execute(context)
            artifacts = stub_result.artifacts
            output_dict = validated.model_dump()

        return AgentResult(
            agent_type=self.agent_type,
            output=output_dict,
            artifacts=artifacts,
            token_usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
                "provider": response.usage.provider,
                "model_name": response.usage.model_name,
            },
        )

    def validate_output(self, data: dict):
        return self._stub.validate_output(data)
