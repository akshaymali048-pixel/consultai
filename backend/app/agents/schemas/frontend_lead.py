"""Frontend Lead agent output schema (Sprint 4B v2)."""

from pydantic import BaseModel, Field

from app.agents.schemas.delivery import DeliveryPhase


class PageInventoryItem(BaseModel):
    id: str
    name: str
    route: str
    primary_role: str
    related_story_ids: list[str] = Field(default_factory=list)


class UserFlow(BaseModel):
    id: str
    name: str
    steps: list[str] = Field(default_factory=list)
    entry_screen_id: str
    related_story_ids: list[str] = Field(default_factory=list)


class ApiConsumptionItem(BaseModel):
    screen_or_flow_id: str
    endpoints_used: list[str] = Field(default_factory=list)
    caching_notes: str = ""


class ComponentNode(BaseModel):
    name: str
    parent: str | None = None
    responsibility: str = ""


class FrontendLeadOutput(BaseModel):
    ux_principles: str
    design_system_notes: str
    page_inventory: list[PageInventoryItem] = Field(default_factory=list)
    user_flows: list[UserFlow] = Field(default_factory=list)
    component_hierarchy: list[ComponentNode] = Field(default_factory=list)
    state_management_strategy: str
    api_consumption_plan: list[ApiConsumptionItem] = Field(default_factory=list)
    frontend_roadmap: list[DeliveryPhase] = Field(default_factory=list)
