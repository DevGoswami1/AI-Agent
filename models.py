from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class AuthenticationSpec(BaseModel):
    method: str = Field(examples=["OAuth2"])
    scopes: list[str] = Field(default_factory=list)
    webhook_signature_required: bool = True


class DataFieldSpec(BaseModel):
    name: str
    type: str
    required: bool = True
    enum: list[str] | None = None


class EndpointSpec(BaseModel):
    name: str
    path: str
    method: str
    auth_required: bool = True
    pagination: bool = False
    rate_limit_per_minute: int = 60


class OperationalSpec(BaseModel):
    sandbox_available: bool = True
    retry_support: bool = True
    idempotency_support: bool = False
    logging_hooks: bool = True


class SecuritySpec(BaseModel):
    compliance: list[str] = Field(default_factory=list)
    pii_present: bool = False
    encryption_at_rest: bool = True


class IntegrationSpec(BaseModel):
    authentication: AuthenticationSpec
    data_fields: list[DataFieldSpec]
    endpoints: list[EndpointSpec]
    operational: OperationalSpec
    security: SecuritySpec


class ClientProfile(BaseModel):
    client_id: UUID
    client_name: str
    industry: str
    integration_complexity: Literal["Low", "Medium", "High"]
    primary_contact: str


class AnalysisRequest(BaseModel):
    client_profile: ClientProfile
    integration_spec: IntegrationSpec
    documents: list[str] = Field(default_factory=list)
    estimated_tokens_consumed: int = 0


class Gap(BaseModel):
    gap_id: str
    category: str
    severity: Literal["low", "medium", "high"]
    issue: str
    impact: str
    recommended_fix: str
    owner: str
    estimated_effort_hours: int


class ResourceRequirements(BaseModel):
    estimated_dev_hours: int
    api_keys_needed: list[str]
    test_environments_needed: int
    stakeholders: list[str]


class RoadmapPhase(BaseModel):
    name: str
    duration_days: int
    objectives: list[str]
    deliverables: list[str]


class Roadmap(BaseModel):
    estimated_ttv_days: int
    phases: list[RoadmapPhase]
    risk_level: str
    remediation_effort_sprints: int


class PhaseChecklist(BaseModel):
    phase: str
    checklist: list[str]


class DocumentSummary(BaseModel):
    file_name: str
    file_type: str
    character_count: int
    extracted_preview: str
    endpoint_mentions: int


class AnalysisResponse(BaseModel):
    executive_summary: str
    technical_gap_analysis: list[Gap]
    resource_requirements: ResourceRequirements
    phased_roadmap: Roadmap
    integration_guide: dict[str, Any]
    phase_checklist: list[PhaseChecklist]
    processed_documents: list[DocumentSummary]
    normalized_spec: dict[str, Any]
    execution_log: dict[str, Any]
    metrics: dict[str, Any]
