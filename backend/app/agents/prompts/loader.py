"""
CONSULTAI Prompt Loader
=======================
Purpose: Load versioned templates from prompt_templates/ with manifest resolution and cache.
Why it exists: Sprint 2 prompt architecture per PROMPT_ARCHITECTURE.md.
Dependencies: PyYAML, pathlib, AgentType.
Future extension: S3 template store; hot reload webhook.
"""

from __future__ import annotations

import hashlib
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.agents.prompts.models import (
    PromptMetadata,
    PromptTemplate,
    PromptTemplateInvalidError,
    PromptTemplateNotFoundError,
)
from app.domain.enums import AgentType

_SECTION_HEADER_RE = re.compile(r"\n## [^#]")
_JINJA_BLOCK_RE = re.compile(r"```jinja\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def _repo_prompt_templates_dir() -> Path:
    """Resolve prompt_templates/ at monorepo root (parent of backend/)."""
    # backend/app/agents/prompts/loader.py -> parents[4] = repo root
    return Path(__file__).resolve().parents[4] / "prompt_templates"


def get_templates_root() -> Path:
    """Templates directory; honors PROMPT_TEMPLATES_DIR env via settings when set."""
    from app.config.settings import get_settings

    settings = get_settings()
    if settings.prompt_templates_dir:
        return Path(settings.prompt_templates_dir)
    return _repo_prompt_templates_dir()


class PromptLoader:
    """Loads and caches PromptTemplate instances from disk."""

    def __init__(self, templates_root: Path | None = None) -> None:
        self._root = templates_root or get_templates_root()
        self._manifest_path = self._root / "manifest.yaml"
        self._cache: dict[str, tuple[float, PromptTemplate]] = {}

    def load_manifest(self) -> dict[str, Any]:
        if not self._manifest_path.is_file():
            raise PromptTemplateNotFoundError(f"Manifest not found: {self._manifest_path}")
        with self._manifest_path.open(encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        if "defaults" not in data:
            raise PromptTemplateInvalidError("manifest.yaml missing 'defaults' key")
        return data

    def resolve_template_id(
        self,
        agent_type: AgentType,
        config: dict[str, Any] | None = None,
    ) -> str:
        """
        Resolution order:
        1. config.prompt_versions[agent_type]
        2. config.prompt_experiment (A/B bucket)
        3. config.prompt_profile -> manifest.profiles
        4. manifest.defaults
        """
        config = config or {}
        agent_key = agent_type.value

        versions = config.get("prompt_versions") or {}
        if agent_key in versions:
            return self._validate_template_id(versions[agent_key])

        experiment = (config.get("prompt_experiment") or {}).get(agent_key)
        if experiment:
            return self._resolve_experiment_variant(experiment, config)

        profile_name = config.get("prompt_profile")
        if profile_name:
            manifest = self.load_manifest()
            profiles = manifest.get("profiles") or {}
            profile = profiles.get(profile_name) or {}
            if agent_key in profile:
                return self._validate_template_id(profile[agent_key])

        manifest = self.load_manifest()
        defaults = manifest.get("defaults") or {}
        if agent_key not in defaults:
            raise PromptTemplateNotFoundError(
                f"No default template for agent '{agent_key}' in manifest.yaml"
            )
        return self._validate_template_id(defaults[agent_key])

    def load(
        self,
        agent_type: AgentType,
        *,
        template_id: str | None = None,
        config: dict[str, Any] | None = None,
    ) -> PromptTemplate:
        """Load template by explicit id or resolved id from config/manifest."""
        resolved_id = template_id or self.resolve_template_id(agent_type, config)
        path = self._root / f"{resolved_id}.md"
        if not path.is_file():
            raise PromptTemplateNotFoundError(f"Template file not found: {path}")

        mtime = path.stat().st_mtime
        cached = self._cache.get(resolved_id)
        if cached and cached[0] == mtime:
            template = cached[1]
        else:
            template = self._parse_file(path, resolved_id)
            self._cache[resolved_id] = (mtime, template)

        if template.metadata.agent_type != agent_type.value:
            raise PromptTemplateInvalidError(
                f"Template {resolved_id} agent_type={template.metadata.agent_type} "
                f"does not match requested {agent_type.value}"
            )
        return template

    def _validate_template_id(self, template_id: str) -> str:
        if not template_id or not re.match(r"^[a-z][a-z0-9_]*_v\d+$", template_id):
            raise PromptTemplateInvalidError(f"Invalid template_id format: {template_id!r}")
        return template_id

    def _resolve_experiment_variant(self, experiment: dict[str, Any], config: dict[str, Any]) -> str:
        """Pick variant for A/B tests using deterministic bucket from run_id."""
        variant_a = experiment.get("variant_a")
        variant_b = experiment.get("variant_b")
        if not variant_a or not variant_b:
            raise PromptTemplateInvalidError("prompt_experiment requires variant_a and variant_b")
        bucket_key = str(experiment.get("bucket_key") or config.get("run_id") or "default")
        pct_b = int(experiment.get("percent_b", 50))
        digest = int(hashlib.sha256(bucket_key.encode()).hexdigest(), 16)
        chosen = variant_b if (digest % 100) < pct_b else variant_a
        return self._validate_template_id(chosen)

    def _parse_file(self, path: Path, template_id: str) -> PromptTemplate:
        raw = path.read_text(encoding="utf-8")
        metadata, body = self._parse_frontmatter(raw, path)
        if metadata.template_id != template_id:
            raise PromptTemplateInvalidError(
                f"Filename {template_id} does not match frontmatter template_id={metadata.template_id}"
            )
        system_prompt = self._extract_system_prompt(body)
        user_tpl = self._extract_user_jinja(body)
        content_hash = hashlib.sha256(raw.encode()).hexdigest()[:16]
        return PromptTemplate(
            metadata=metadata,
            system_prompt=system_prompt,
            user_prompt_template=user_tpl,
            source_path=path,
            content_hash=content_hash,
        )

    def _parse_frontmatter(self, raw: str, path: Path) -> tuple[PromptMetadata, str]:
        if not raw.startswith("---"):
            raise PromptTemplateInvalidError(f"Missing YAML frontmatter in {path}")
        parts = raw.split("---", 2)
        if len(parts) < 3:
            raise PromptTemplateInvalidError(f"Invalid frontmatter block in {path}")
        try:
            meta_dict = yaml.safe_load(parts[1]) or {}
        except yaml.YAMLError as exc:
            raise PromptTemplateInvalidError(f"Invalid YAML frontmatter in {path}: {exc}") from exc
        required = ("agent_type", "template_id")
        for key in required:
            if key not in meta_dict:
                raise PromptTemplateInvalidError(f"Missing '{key}' in frontmatter of {path}")
        metadata = PromptMetadata.model_validate(meta_dict)
        return metadata, parts[2]

    def _extract_system_prompt(self, body: str) -> str:
        header = "## System Prompt"
        user_header = "## User Prompt Template"
        start = body.find(header)
        if start == -1:
            raise PromptTemplateInvalidError("Missing '## System Prompt' section")
        content_start = start + len(header)
        rest = body[content_start:]
        # Stop at User Prompt Template, not at nested ## sections (STRICT JSON MODE, etc.)
        user_start = rest.find(user_header)
        if user_start != -1:
            section = rest[:user_start]
        else:
            match = _SECTION_HEADER_RE.search(rest)
            section = rest[: match.start()] if match else rest
        text = section.strip()
        if not text:
            raise PromptTemplateInvalidError("Empty System Prompt section")
        return text

    def _extract_user_jinja(self, body: str) -> str:
        header = "## User Prompt Template"
        if header not in body:
            raise PromptTemplateInvalidError("Missing '## User Prompt Template' section")
        section_start = body.find(header)
        section_body = body[section_start:]
        match = _JINJA_BLOCK_RE.search(section_body)
        if not match:
            raise PromptTemplateInvalidError("Missing ```jinja code block in User Prompt Template")
        tpl = match.group(1).strip()
        if not tpl:
            raise PromptTemplateInvalidError("Empty jinja user prompt template")
        return tpl


@lru_cache
def get_prompt_loader() -> PromptLoader:
    """Process-wide cached loader instance."""
    return PromptLoader()
