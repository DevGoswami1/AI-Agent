from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from schemas.models import ClientProfile, IntegrationSpec, Roadmap


class AgentTask(BaseModel):
    step: str
    objective: str
    status: Literal["pending", "completed"]
    output: str


class DocumentFinding(BaseModel):
    file_name: str
    summary: str
    confidence: float
    signals: list[str]
    recommended_follow_up: str


class MappingRecommendation(BaseModel):
    source_field: str
    target_field: str
    status: Literal["direct", "transform", "missing"]
    transformation: str
    rationale: str


class RiskFlag(BaseModel):
    title: str
    severity: Literal["low", "medium", "high"]
    reason: str
    mitigation: str


class ActionItem(BaseModel):
    owner: str
    action: str
    priority: Literal["P1", "P2", "P3"]
    outcome: str


class KPIProjection(BaseModel):
    estimated_ttv_days: int
    onboarding_acceleration_pct: int
    manual_effort_reduction_pct: int
    retention_lift_pct: int
    confidence: float
    rationale: str


class AgentTelemetry(BaseModel):
    tokens_estimated: int
    latency_ms: int
    tool_calls: int
    documents_processed: int
    success: bool
    manual_review_required: bool


class AgentPromptPack(BaseModel):
    system_prompt: str
    planning_prompt: str
    document_prompt: str
    mapping_prompt: str
    reporting_prompt: str


class AgentRequest(BaseModel):
    client_profile: ClientProfile
    integration_spec: IntegrationSpec
    documents: list[str] = Field(default_factory=list)
    business_goal: str = Field(
        default="Accelerate onboarding and reduce integration risk during client activation."
    )
    target_go_live_days: int = 30
    estimated_tokens_consumed: int = 0


class AgentResponse(BaseModel):
    mission_brief: str
    orchestration_plan: list[AgentTask]
    document_findings: list[DocumentFinding]
    mapping_recommendations: list[MappingRecommendation]
    risk_flags: list[RiskFlag]
    action_items: list[ActionItem]
    phased_roadmap: Roadmap
    kpi_projection: KPIProjection
    prompts: AgentPromptPack
    telemetry: AgentTelemetry
    normalized_spec: dict[str, Any]
