from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter

from app.analyzer import identify_gaps, normalize_integration_spec, summarize_documents
from app.metrics_logger import build_agent_telemetry, build_metric_snapshot
from app.prompts import build_prompt_pack
from app.roadmap_gen import build_roadmap
from schemas.agent_models import (
    ActionItem,
    AgentPromptPack,
    AgentRequest,
    AgentResponse,
    AgentTask,
    AgentTelemetry,
    DocumentFinding,
    KPIProjection,
    MappingRecommendation,
    RiskFlag,
)

router = APIRouter(tags=["agent"])


@router.get("/agent/capabilities")
def get_agent_capabilities() -> dict[str, object]:
    return {
        "name": "Client Onboarding and Integration Intelligence Agent",
        "version": "1.1.0",
        "capabilities": [
            "onboarding planning",
            "document intelligence",
            "schema mapping",
            "risk detection",
            "launch roadmap generation",
            "telemetry snapshot",
        ],
    }


@router.get("/agent/sample", response_model=AgentRequest)
def get_agent_sample() -> AgentRequest:
    sample_path = Path(__file__).resolve().parent.parent / "schemas" / "agent_request.json"
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    return AgentRequest.model_validate(payload)


@router.post("/agent/run", response_model=AgentResponse)
def run_onboarding_agent(request: AgentRequest) -> AgentResponse:
    normalized_spec = normalize_integration_spec(request.integration_spec)
    document_summaries = summarize_documents(request.documents)
    gaps = identify_gaps(request.integration_spec, normalized_spec, document_summaries)
    roadmap = build_roadmap(gaps, request.client_profile.integration_complexity)
    prompt_data = build_prompt_pack(
        request.client_profile,
        request.integration_spec,
        request.business_goal,
    )
    prompt_pack = AgentPromptPack(**prompt_data)

    orchestration_plan = build_orchestration_plan(request, gaps, document_summaries)
    document_findings = build_document_findings(document_summaries)
    mapping_recommendations = build_mapping_recommendations(normalized_spec)
    risk_flags = build_risk_flags(gaps, request.target_go_live_days, roadmap.estimated_ttv_days)
    action_items = build_action_items(gaps, request.client_profile.client_name)
    telemetry_payload = build_agent_telemetry(
        tokens_estimated=request.estimated_tokens_consumed or estimate_tokens(document_summaries),
        documents_processed=len(document_summaries),
        risk_count=len(risk_flags),
        gap_count=len(gaps),
        target_go_live_days=request.target_go_live_days,
    )
    telemetry = AgentTelemetry(
        tokens_estimated=int(telemetry_payload["tokens_estimated"]),
        latency_ms=int(telemetry_payload["latency_ms"]),
        tool_calls=int(telemetry_payload["tool_calls"]),
        documents_processed=int(telemetry_payload["documents_processed"]),
        success=bool(telemetry_payload["success"]),
        manual_review_required=bool(telemetry_payload["manual_review_required"]),
    )
    kpi_projection = build_kpi_projection(
        estimated_ttv_days=roadmap.estimated_ttv_days,
        target_go_live_days=request.target_go_live_days,
        gap_count=len(gaps),
        high_risk_count=sum(1 for risk in risk_flags if risk.severity == "high"),
        documents_processed=len(document_summaries),
    )

    return AgentResponse(
        mission_brief=(
            f"Drive {request.client_profile.client_name} from intake to integration readiness with "
            f"a focus on {request.business_goal.lower()}"
        ),
        orchestration_plan=orchestration_plan,
        document_findings=document_findings,
        mapping_recommendations=mapping_recommendations,
        risk_flags=risk_flags,
        action_items=action_items,
        phased_roadmap=roadmap,
        kpi_projection=kpi_projection,
        prompts=prompt_pack,
        telemetry=telemetry,
        normalized_spec=normalized_spec,
    )


def build_orchestration_plan(request: AgentRequest, gaps: list, document_summaries: list) -> list[AgentTask]:
    return [
        AgentTask(
            step="intake",
            objective="Validate client profile, integration contract, and delivery goal.",
            status="completed",
            output=(
                f"Captured {request.client_profile.integration_complexity.lower()} complexity onboarding "
                f"for {request.client_profile.client_name} with target go-live in "
                f"{request.target_go_live_days} days."
            ),
        ),
        AgentTask(
            step="document_intelligence",
            objective="Parse uploaded technical artifacts and identify API or schema evidence.",
            status="completed",
            output=f"Processed {len(document_summaries)} document(s) and extracted supporting integration context.",
        ),
        AgentTask(
            step="gap_detection",
            objective="Evaluate authentication, data model, endpoints, operations, and security posture.",
            status="completed",
            output=f"Identified {len(gaps)} onboarding gap(s) requiring remediation or validation.",
        ),
        AgentTask(
            step="launch_planning",
            objective="Translate technical findings into roadmap, KPI forecast, and owner-based actions.",
            status="completed",
            output="Generated roadmap, risk flags, and execution guidance for cross-functional teams.",
        ),
    ]


def build_document_findings(document_summaries: list) -> list[DocumentFinding]:
    findings: list[DocumentFinding] = []
    for summary in document_summaries:
        signals = []
        if summary.endpoint_mentions:
            signals.append(f"Detected {summary.endpoint_mentions} endpoint signature hint(s).")
        if summary.character_count > 5000:
            signals.append("Large artifact likely contains deeper integration detail.")
        if not signals:
            signals.append("Low-signal artifact; richer technical documentation recommended.")

        findings.append(
            DocumentFinding(
                file_name=summary.file_name,
                summary=(
                    f"Extracted {summary.character_count} characters from {summary.file_type} content and "
                    "screened it for integration-relevant evidence."
                ),
                confidence=round(min(0.98, 0.55 + (summary.endpoint_mentions * 0.08)), 2),
                signals=signals,
                recommended_follow_up=(
                    "Upload OpenAPI, Postman, or endpoint reference material if mapping confidence needs to improve."
                ),
            )
        )
    return findings


def build_mapping_recommendations(normalized_spec: dict[str, object]) -> list[MappingRecommendation]:
    expected_fields = {
        "customer_id": ("uuid", "Cast or remap source identifier to UUID if needed."),
        "email": ("string", "Use direct string mapping with validation."),
        "created_at": ("datetime", "Normalize timestamps to ISO-8601 UTC."),
    }
    source_fields = normalized_spec["data_fields"]
    recommendations: list[MappingRecommendation] = []

    for target_field, (expected_type, transformation) in expected_fields.items():
        source = source_fields.get(target_field)
        if source is None:
            recommendations.append(
                MappingRecommendation(
                    source_field="not_provided",
                    target_field=target_field,
                    status="missing",
                    transformation="Add source field before build phase.",
                    rationale="Platform contract requires this field for standard onboarding flows.",
                )
            )
            continue

        status = "direct" if source["type"] == expected_type else "transform"
        recommendations.append(
            MappingRecommendation(
                source_field=target_field,
                target_field=target_field,
                status=status,
                transformation=transformation,
                rationale=(
                    "Source field aligns directly with the platform contract."
                    if status == "direct"
                    else f"Source type {source['type']} should be normalized to {expected_type}."
                ),
            )
        )

    return recommendations


def build_risk_flags(gaps: list, target_go_live_days: int, estimated_ttv_days: int) -> list[RiskFlag]:
    risks = [
        RiskFlag(
            title=gap.category,
            severity=gap.severity,
            reason=gap.issue,
            mitigation=gap.recommended_fix,
        )
        for gap in gaps
    ]

    if estimated_ttv_days > target_go_live_days:
        risks.append(
            RiskFlag(
                title="Timeline risk",
                severity="high",
                reason=(
                    f"Estimated time-to-value is {estimated_ttv_days} days against a target of "
                    f"{target_go_live_days} days."
                ),
                mitigation=(
                    "Reduce blockers early, sequence sandbox validation first, and approve critical mappings within the first sprint."
                ),
            )
        )

    return risks


def build_action_items(gaps: list, client_name: str) -> list[ActionItem]:
    actions = [
        ActionItem(
            owner=gap.owner,
            action=gap.recommended_fix,
            priority="P1" if gap.severity == "high" else "P2",
            outcome=f"Resolve {gap.category.lower()} blocker for {client_name} onboarding.",
        )
        for gap in gaps
    ]

    actions.append(
        ActionItem(
            owner="Solutions Engineering",
            action="Review AI-generated field mappings and confirm launch sequence with client stakeholders.",
            priority="P2",
            outcome="Align technical remediation with business onboarding milestones.",
        )
    )
    return actions


def build_kpi_projection(
    *,
    estimated_ttv_days: int,
    target_go_live_days: int,
    gap_count: int,
    high_risk_count: int,
    documents_processed: int,
) -> KPIProjection:
    metric_snapshot = build_metric_snapshot(
        estimated_ttv_days=estimated_ttv_days,
        gap_count=gap_count,
        high_risk_count=high_risk_count,
        documents_processed=documents_processed,
    )
    acceleration = max(
        18,
        min(80, int(((target_go_live_days - estimated_ttv_days) / max(target_go_live_days, 1)) * 100 + 45)),
    )
    manual_effort = max(35, min(80, 45 + (documents_processed * 5) - (high_risk_count * 4)))
    retention_lift = max(10, min(55, 18 + (documents_processed * 3) + ((3 - min(high_risk_count, 3)) * 6)))

    return KPIProjection(
        estimated_ttv_days=estimated_ttv_days,
        onboarding_acceleration_pct=acceleration,
        manual_effort_reduction_pct=manual_effort,
        retention_lift_pct=retention_lift,
        confidence=float(metric_snapshot["completion_probability"]),
        rationale=(
            "Projection blends integration gap volume, document coverage, and timeline pressure to estimate "
            "how much faster onboarding can move once remediation is sequenced through the agent plan."
        ),
    )


def estimate_tokens(document_summaries: list) -> int:
    return 1200 + sum(min(summary.character_count // 3, 2500) for summary in document_summaries)
