"""
CONSULTAI Artifact Builders
===========================
Purpose: Build persisted artifacts from validated LLM agent outputs.
Why it exists: Sprint 3 — real markdown from LLM, not stub templates.
Dependencies: agent schemas, ArtifactType.
Future extension: Builders for Backend, Frontend, QA, PM, CTO agents.
"""

from app.agents.artifacts.builders import (
    DISCOVERY_LLM_AGENTS,
    IMPLEMENTATION_LLM_AGENTS,
    IMPLEMENTATION_SPECIALIST_ARTIFACT_TYPES,
    LLM_ARTIFACT_AGENTS,
    build_artifacts_for_agent,
)

__all__ = [
    "build_artifacts_for_agent",
    "DISCOVERY_LLM_AGENTS",
    "IMPLEMENTATION_LLM_AGENTS",
    "IMPLEMENTATION_SPECIALIST_ARTIFACT_TYPES",
    "LLM_ARTIFACT_AGENTS",
]
