"""Backend Lead agent output schema (Sprint 4B v2)."""

from pydantic import BaseModel, Field

from app.agents.schemas.delivery import DeliveryPhase


class ApiEndpoint(BaseModel):
    method: str
    path: str
    description: str
    auth_required: bool = True
    idempotent: bool = False
    related_story_ids: list[str] = Field(default_factory=list)


class ServiceDesignItem(BaseModel):
    name: str
    responsibility: str
    interfaces: list[str] = Field(default_factory=list)


class DomainEntity(BaseModel):
    name: str
    description: str
    key_attributes: list[str] = Field(default_factory=list)
    relationships: list[str] = Field(default_factory=list)


class RepositoryModule(BaseModel):
    path: str
    responsibility: str
    owns_entities: list[str] = Field(default_factory=list)


class MigrationStep(BaseModel):
    order: int
    name: str
    description: str
    tables_affected: list[str] = Field(default_factory=list)


class BackendLeadOutput(BaseModel):
    api_summary: str
    endpoints: list[ApiEndpoint] = Field(default_factory=list)
    service_design: list[ServiceDesignItem] = Field(default_factory=list)
    domain_models: list[DomainEntity] = Field(default_factory=list)
    repository_structure: list[RepositoryModule] = Field(default_factory=list)
    migration_plan: list[MigrationStep] = Field(default_factory=list)
    authentication_strategy: str
    data_flow_summary: str
    backend_roadmap: list[DeliveryPhase] = Field(default_factory=list)
