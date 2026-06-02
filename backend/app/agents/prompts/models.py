"""
CONSULTAI Prompt Models
=======================
Purpose: Typed structures for template metadata, loaded templates, and rendered prompts.
Why it exists: Clear contracts between loader, renderer, and LLMAgent.
Dependencies: pydantic.
Future extension: Prompt lineage IDs for experiment tracking.
"""

from pathlib import Path

from pydantic import BaseModel, Field


class PromptError(Exception):
    """Base prompt system error."""


class PromptTemplateNotFoundError(PromptError):
    """Raised when a template file or manifest entry is missing."""


class PromptTemplateInvalidError(PromptError):
    """Raised when template structure or metadata is invalid."""


class PromptRenderError(PromptError):
    """Raised when Jinja rendering fails."""


class PromptMetadata(BaseModel):
    """YAML frontmatter from a versioned template file."""

    agent_type: str
    template_id: str
    version: str = "1.0.0"
    schema_ref: str = ""
    artifacts: list[str] = Field(default_factory=list)
    profile: str | None = None


class PromptTemplate(BaseModel):
    """Fully parsed template ready for rendering."""

    metadata: PromptMetadata
    system_prompt: str
    user_prompt_template: str
    source_path: Path
    content_hash: str = ""

    model_config = {"arbitrary_types_allowed": True}


class RenderedPrompt(BaseModel):
    """Final prompts sent to the LLM provider."""

    template_id: str
    template_version: str
    agent_type: str
    system_prompt: str
    user_prompt: str
