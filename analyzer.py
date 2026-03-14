from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, HTTPException

from app.logger import build_execution_log, track_onboarding_metrics
from app.roadmap_gen import build_phase_checklist, build_roadmap
from schemas.models import (
    AnalysisRequest,
    AnalysisResponse,
    DocumentSummary,
    Gap,
    IntegrationSpec,
    ResourceRequirements,
)

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover
    BeautifulSoup = None

try:
    from PyPDF2 import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None


router = APIRouter(tags=["onboarding"])


@router.post("/analyze", response_model=AnalysisResponse)
def analyze_client_onboarding(request: AnalysisRequest) -> AnalysisResponse:
    normalized_spec = normalize_integration_spec(request.integration_spec)
    document_summaries = summarize_documents(request.documents)
    gaps = identify_gaps(request.integration_spec, normalized_spec, document_summaries)
    roadmap = build_roadmap(gaps, request.client_profile.integration_complexity)
    resources = estimate_resources(gaps, request.integration_spec)
    execution_log = build_execution_log(
        client_id=str(request.client_profile.client_id),
        integration_complexity=request.client_profile.integration_complexity,
        docs_processed=len(document_summaries),
        identified_gaps=len(gaps),
        roadmap_generated=True,
    )
    metrics = track_onboarding_metrics(
        client_name=request.client_profile.client_name,
        ttv_estimate=roadmap.estimated_ttv_days,
        complexity_score=complexity_score(gaps, request.client_profile.integration_complexity),
        tokens_consumed=request.estimated_tokens_consumed,
        errors_detected=sum(1 for gap in gaps if gap.severity == "high"),
    )

    return AnalysisResponse(
        executive_summary=build_executive_summary(request, gaps, roadmap.estimated_ttv_days),
        technical_gap_analysis=gaps,
        resource_requirements=resources,
        phased_roadmap=roadmap,
        integration_guide=build_integration_guide(request.integration_spec, gaps),
        phase_checklist=build_phase_checklist(roadmap),
        processed_documents=document_summaries,
        normalized_spec=normalized_spec,
        execution_log=execution_log,
        metrics=metrics,
    )


def normalize_integration_spec(spec: IntegrationSpec) -> dict[str, Any]:
    return {
        "auth_method": spec.authentication.method.lower(),
        "required_scopes": sorted(scope.lower() for scope in spec.authentication.scopes),
        "webhook_security": spec.authentication.webhook_signature_required,
        "data_fields": {
            field.name: {
                "type": field.type.lower(),
                "required": field.required,
                "enum": field.enum or [],
            }
            for field in spec.data_fields
        },
        "endpoints": {
            endpoint.name: {
                "path": endpoint.path,
                "method": endpoint.method.upper(),
                "auth_required": endpoint.auth_required,
                "pagination": endpoint.pagination,
                "rate_limit_per_minute": endpoint.rate_limit_per_minute,
            }
            for endpoint in spec.endpoints
        },
        "requirements": {
            "sandbox_available": spec.operational.sandbox_available,
            "retry_support": spec.operational.retry_support,
            "idempotency_support": spec.operational.idempotency_support,
            "logging_hooks": spec.operational.logging_hooks,
            "compliance": sorted(item.upper() for item in spec.security.compliance),
        },
    }


def summarize_documents(documents: list[str]) -> list[DocumentSummary]:
    summaries: list[DocumentSummary] = []
    for raw_path in documents:
        path = Path(raw_path)
        if not path.exists():
            raise HTTPException(status_code=400, detail=f"Document not found: {raw_path}")
        text = extract_document_text(path)
        summaries.append(
            DocumentSummary(
                file_name=path.name,
                file_type=path.suffix.lower() or "unknown",
                character_count=len(text),
                extracted_preview=text[:400].strip(),
                endpoint_mentions=count_keyword_matches(text, ["GET ", "POST ", "PUT ", "DELETE "]),
            )
        )
    return summaries


def extract_document_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return path.read_text(encoding="utf-8")
    if suffix in {".yaml", ".yml", ".txt", ".md"}:
        return path.read_text(encoding="utf-8")
    if suffix == ".html":
        html = path.read_text(encoding="utf-8")
        if BeautifulSoup is None:
            return html
        return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    if suffix == ".pdf":
        if PdfReader is None:
            return "PDF detected, but PyPDF2 is not installed."
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def identify_gaps(
    spec: IntegrationSpec,
    normalized_spec: dict[str, Any],
    documents: list[DocumentSummary],
) -> list[Gap]:
    gaps: list[Gap] = []

    if normalized_spec["auth_method"] not in {"oauth2", "api_key"}:
        gaps.append(
            make_gap(
                "Authentication",
                "high",
                f"Unsupported authentication method: {spec.authentication.method}.",
                "Production onboarding will stall until auth is aligned.",
                "Implement OAuth2 client credentials or API key support.",
                "Client Engineering",
                16,
            )
        )

    if spec.authentication.method.lower() == "api_key" and spec.authentication.scopes:
        gaps.append(
            make_gap(
                "Authentication",
                "medium",
                "API key authentication includes scopes, but scopes are not typically enforced with static keys.",
                "Permissions may not map cleanly during go-live.",
                "Validate whether scoped keys or OAuth2 is required.",
                "Platform Engineering",
                4,
            )
        )

    required_platform_fields = {"customer_id": "uuid", "email": "string", "created_at": "datetime"}
    for field_name, field_type in required_platform_fields.items():
        if field_name not in normalized_spec["data_fields"]:
            gaps.append(
                make_gap(
                    "Data Model",
                    "high",
                    f"Missing required field `{field_name}`.",
                    "Core platform workflows cannot be hydrated without this field.",
                    f"Add `{field_name}` to the payload contract as `{field_type}`.",
                    "Client Engineering",
                    6,
                )
            )
            continue

        actual_type = normalized_spec["data_fields"][field_name]["type"]
        if actual_type != field_type:
            gaps.append(
                make_gap(
                    "Data Model",
                    "medium",
                    f"Field `{field_name}` type mismatch: expected `{field_type}`, found `{actual_type}`.",
                    "Schema translation or mapping logic will be required.",
                    f"Normalize `{field_name}` to `{field_type}` or introduce a transformation layer.",
                    "Integration Engineering",
                    5,
                )
            )

    required_endpoints = {
        "create_customer": ("POST", "/customers"),
        "get_customer": ("GET", "/customers/{id}"),
        "list_transactions": ("GET", "/transactions"),
    }
    existing_endpoints = {
        (endpoint.method.upper(), endpoint.path): endpoint.name for endpoint in spec.endpoints
    }
    for endpoint_name, endpoint_signature in required_endpoints.items():
        if endpoint_signature not in existing_endpoints:
            gaps.append(
                make_gap(
                    "Endpoint Compatibility",
                    "high",
                    f"Required endpoint `{endpoint_name}` is missing.",
                    "The standard onboarding workflow cannot be completed.",
                    f"Expose `{endpoint_signature[0]} {endpoint_signature[1]}` or map an equivalent route.",
                    "Client API Team",
                    10,
                )
            )

    if not spec.operational.sandbox_available:
        gaps.append(
            make_gap(
                "Operational Readiness",
                "high",
                "No sandbox environment is available.",
                "Integration and UAT will be delayed or unsafe in production.",
                "Provision a sandbox with stable test credentials and representative sample data.",
                "Client DevOps",
                12,
            )
        )

    if not spec.operational.idempotency_support:
        gaps.append(
            make_gap(
                "Operational Readiness",
                "medium",
                "Idempotency support is missing for write operations.",
                "Retries may create duplicate records during failure recovery.",
                "Add idempotency keys for POST and PUT requests.",
                "Client API Team",
                8,
            )
        )

    required_compliance = {"SOC2"}
    missing_compliance = required_compliance.difference(normalized_spec["requirements"]["compliance"])
    if missing_compliance:
        gaps.append(
            make_gap(
                "Security",
                "medium",
                f"Missing compliance attestations: {', '.join(sorted(missing_compliance))}.",
                "Security review may block production approval.",
                "Provide compliance evidence or document compensating controls.",
                "Security Team",
                6,
            )
        )

    documented_endpoints = sum(doc.endpoint_mentions for doc in documents)
    if documented_endpoints == 0 and documents:
        gaps.append(
            make_gap(
                "Documentation",
                "low",
                "Uploaded documents did not expose obvious endpoint signatures.",
                "Parsing confidence is reduced and may require manual review.",
                "Provide an OpenAPI spec, Postman collection, or richer API reference.",
                "Solutions Engineering",
                3,
            )
        )

    return gaps


def make_gap(
    category: str,
    severity: str,
    issue: str,
    impact: str,
    recommended_fix: str,
    owner: str,
    estimated_effort_hours: int,
) -> Gap:
    return Gap(
        gap_id=f"GAP-{uuid4().hex[:8].upper()}",
        category=category,
        severity=severity,
        issue=issue,
        impact=impact,
        recommended_fix=recommended_fix,
        owner=owner,
        estimated_effort_hours=estimated_effort_hours,
    )


def estimate_resources(gaps: list[Gap], spec: IntegrationSpec) -> ResourceRequirements:
    total_hours = sum(gap.estimated_effort_hours for gap in gaps) + 12
    api_keys_needed = ["OpenAI API key"]
    if spec.authentication.method.lower() == "oauth2":
        api_keys_needed.append("OAuth2 client credentials")
    return ResourceRequirements(
        estimated_dev_hours=total_hours,
        api_keys_needed=api_keys_needed,
        test_environments_needed=1 if spec.operational.sandbox_available else 2,
        stakeholders=["Integration Engineer", "Client API Owner", "QA Engineer"],
    )


def build_executive_summary(
    request: AnalysisRequest, gaps: list[Gap], estimated_ttv_days: int
) -> str:
    high_severity = sum(1 for gap in gaps if gap.severity == "high")
    return (
        f"{request.client_profile.client_name} onboarding was assessed as "
        f"{request.client_profile.integration_complexity.lower()} complexity. "
        f"We processed {len(request.documents)} document(s), identified {len(gaps)} gaps "
        f"with {high_severity} high-severity blockers, and estimate time-to-value at "
        f"{estimated_ttv_days} days assuming prompt access to credentials and a test environment."
    )


def build_integration_guide(spec: IntegrationSpec, gaps: list[Gap]) -> dict[str, Any]:
    return {
        "authentication": {
            "method": spec.authentication.method,
            "scopes": spec.authentication.scopes,
            "webhook_signature_required": spec.authentication.webhook_signature_required,
        },
        "recommended_sequence": [
            "Provision credentials and sandbox access.",
            "Validate required endpoints and payload contracts.",
            "Run connectivity and authentication smoke tests.",
            "Execute mapped functional and retry/idempotency tests.",
            "Promote to production after security and QA sign-off.",
        ],
        "priority_gaps": [
            {
                "gap_id": gap.gap_id,
                "issue": gap.issue,
                "recommended_fix": gap.recommended_fix,
            }
            for gap in gaps
            if gap.severity in {"high", "medium"}
        ],
    }


def complexity_score(gaps: list[Gap], complexity: str) -> float:
    base = {"low": 0.25, "medium": 0.5, "high": 0.75}.get(complexity.lower(), 0.5)
    gap_weight = min(len(gaps) * 0.03, 0.2)
    return round(min(base + gap_weight, 0.99), 2)


def count_keyword_matches(text: str, keywords: list[str]) -> int:
    content = text.upper()
    return sum(content.count(keyword.upper()) for keyword in keywords)
