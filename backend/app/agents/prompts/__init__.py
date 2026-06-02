"""
CONSULTAI Prompt Package
========================
Purpose: Load and render versioned prompt templates from prompt_templates/.
Why it exists: Decouple prompt wording from LLMAgent and provider code.
Dependencies: loader, renderer, models.
Future extension: Prompt analytics; remote template registry.
"""

from app.agents.prompts.loader import PromptLoader, get_prompt_loader
from app.agents.prompts.models import (
    PromptError,
    PromptMetadata,
    PromptRenderError,
    PromptTemplate,
    PromptTemplateInvalidError,
    PromptTemplateNotFoundError,
    RenderedPrompt,
)
from app.agents.prompts.renderer import PromptRenderer

__all__ = [
    "PromptLoader",
    "PromptRenderer",
    "PromptMetadata",
    "PromptTemplate",
    "RenderedPrompt",
    "PromptError",
    "PromptTemplateNotFoundError",
    "PromptTemplateInvalidError",
    "PromptRenderError",
    "get_prompt_loader",
]
