"""
Tests for versioned prompt loading and rendering (Sprint 2).
"""

import pytest
import yaml
from pydantic import ValidationError

from app.agents.implementations.llm_agent import LLMAgent
from app.agents.interfaces.base_agent import AgentContext
from app.agents.prompts.loader import PromptLoader, get_templates_root
from app.agents.prompts.models import (
    PromptRenderError,
    PromptTemplateInvalidError,
    PromptTemplateNotFoundError,
)
from app.agents.prompts.renderer import PromptRenderer
from app.domain.enums import AgentType


@pytest.fixture()
def templates_root():
    return get_templates_root()


@pytest.fixture()
def loader(templates_root):
    return PromptLoader(templates_root)


@pytest.fixture()
def renderer():
    return PromptRenderer()


def test_load_planner_from_manifest_default(loader):
    tpl = loader.load(AgentType.PLANNER)
    assert tpl.metadata.template_id == "planner_v1"
    assert tpl.metadata.agent_type == "planner"
    assert "Planner" in tpl.system_prompt
    assert "STRICT JSON MODE" in tpl.system_prompt
    assert "project_classification" in tpl.system_prompt
    assert "{{ title }}" in tpl.user_prompt_template or "title" in tpl.user_prompt_template


def test_manifest_fallback_architect(loader):
    tpl_id = loader.resolve_template_id(AgentType.SYSTEM_ARCHITECT, {})
    assert tpl_id == "architect_v1"
    tpl = loader.load(AgentType.SYSTEM_ARCHITECT, template_id=tpl_id)
    assert tpl.metadata.agent_type == "system_architect"


def test_prompt_version_override(loader):
    config = {"prompt_versions": {"planner": "planner_v1"}}
    assert loader.resolve_template_id(AgentType.PLANNER, config) == "planner_v1"


def test_missing_template_file(loader, tmp_path):
    bad = PromptLoader(tmp_path)
    (tmp_path / "manifest.yaml").write_text(yaml.dump({"defaults": {"planner": "missing_v1"}}), encoding="utf-8")
    with pytest.raises(PromptTemplateNotFoundError):
        bad.load(AgentType.PLANNER)


def test_invalid_template_id_format(loader):
    with pytest.raises(PromptTemplateInvalidError):
        loader.resolve_template_id(AgentType.PLANNER, {"prompt_versions": {"planner": "BAD"}})


def test_render_planner_context(loader, renderer):
    tpl = loader.load(AgentType.PLANNER)
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea="A long enough product idea for testing prompt rendering.",
        title="Campus Food",
        config={"llm_provider": "stub"},
    )
    rendered = renderer.render(tpl, ctx)
    assert "Campus Food" in rendered.user_prompt
    assert rendered.template_id == "planner_v1"
    assert rendered.system_prompt == tpl.system_prompt


def test_render_missing_jinja_variable_is_safe_empty(loader, renderer):
    tpl = loader.load(AgentType.BUSINESS_ANALYST)
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea="Product idea text for business analyst rendering test.",
        title="Test",
        upstream_outputs={},
    )
    rendered = renderer.render(tpl, ctx)
    assert "Test" in rendered.user_prompt


def test_agent_type_mismatch(loader):
    with pytest.raises(PromptTemplateInvalidError):
        loader.load(AgentType.CTO_REVIEW, template_id="planner_v1")


def test_invalid_template_missing_system_section(tmp_path):
    path = tmp_path / "bad_v1.md"
    path.write_text(
        "---\nagent_type: planner\ntemplate_id: bad_v1\nversion: '1.0.0'\n---\n\n## User Prompt Template\n\n```jinja\n{{ title }}\n```\n",
        encoding="utf-8",
    )
    bad_loader = PromptLoader(tmp_path)
    with pytest.raises(PromptTemplateInvalidError):
        bad_loader._parse_file(path, "bad_v1")


def test_prompt_caching(loader):
    a = loader.load(AgentType.PLANNER)
    b = loader.load(AgentType.PLANNER)
    assert a.metadata.template_id == b.metadata.template_id
    assert a.content_hash == b.content_hash


def test_ab_experiment_deterministic(loader):
    config = {
        "run_id": "run-abc",
        "prompt_experiment": {
            "planner": {
                "variant_a": "planner_v1",
                "variant_b": "planner_v1",
                "percent_b": 50,
            }
        },
    }
    id1 = loader.resolve_template_id(AgentType.PLANNER, config)
    id2 = loader.resolve_template_id(AgentType.PLANNER, config)
    assert id1 == id2 == "planner_v1"


def test_llm_agent_uses_template_not_inline(templates_root):
    agent = LLMAgent(AgentType.PLANNER, prompt_loader=PromptLoader(templates_root))
    ctx = AgentContext(
        run_id="r1",
        project_id="p1",
        workspace_id="w1",
        product_idea="A sufficiently long product idea for LLM agent integration testing.",
        title="Integration Test",
        config={"llm_provider": "stub"},
    )
    result = agent.execute(ctx)
    assert result.agent_type == AgentType.PLANNER
    assert "project_classification" in result.output
    assert result.token_usage is not None


def test_specialist_templates_v1_1_0(loader):
    for agent_type in (AgentType.BACKEND_LEAD, AgentType.FRONTEND_LEAD, AgentType.QA_LEAD):
        tpl = loader.load(agent_type)
        assert tpl.metadata.version == "1.1.0"
        assert "STRICT JSON MODE" in tpl.system_prompt


def test_schema_validation_rejects_invalid_planner_output(templates_root):
    """Invalid LLM JSON shape fails Pydantic validation (wrapped as PromptTemplateInvalidError in LLMAgent)."""
    agent = LLMAgent(AgentType.PLANNER, prompt_loader=PromptLoader(templates_root))
    with pytest.raises(ValidationError):
        agent.output_schema.model_validate({"not": "valid"})
