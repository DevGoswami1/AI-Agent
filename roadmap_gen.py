from __future__ import annotations

from math import ceil

from schemas.models import Gap, PhaseChecklist, Roadmap, RoadmapPhase


def build_roadmap(gaps: list[Gap], complexity: str) -> Roadmap:
    base_days = {"low": 10, "medium": 20, "high": 30}.get(complexity.lower(), 20)
    blocker_days = sum(2 for gap in gaps if gap.severity == "high")
    total_days = base_days + blocker_days

    phases = [
        RoadmapPhase(
            name="Phase 1: Discovery & Access",
            duration_days=5,
            objectives=[
                "Validate stakeholders, credentials, and sandbox access.",
                "Confirm source documentation quality and integration scope.",
            ],
            deliverables=["Access checklist", "Confirmed API inventory"],
        ),
        RoadmapPhase(
            name="Phase 2: Mapping & Remediation",
            duration_days=10,
            objectives=[
                "Resolve authentication, schema, and endpoint gaps.",
                "Define field mappings and exception handling paths.",
            ],
            deliverables=["Gap remediation tracker", "Field mapping specification"],
        ),
        RoadmapPhase(
            name="Phase 3: Build & Test",
            duration_days=10,
            objectives=[
                "Implement integration adapters and automated validation.",
                "Run functional, negative-path, and idempotency tests.",
            ],
            deliverables=["Test report", "Updated integration guide"],
        ),
        RoadmapPhase(
            name="Phase 4: Launch Readiness",
            duration_days=max(total_days - 25, 5),
            objectives=[
                "Obtain security, QA, and client sign-off.",
                "Execute production readiness checklist and cutover plan.",
            ],
            deliverables=["Launch checklist", "Production handoff plan"],
        ),
    ]

    return Roadmap(
        estimated_ttv_days=total_days,
        phases=phases,
        risk_level=derive_risk_level(gaps),
        remediation_effort_sprints=max(1, ceil(sum(gap.estimated_effort_hours for gap in gaps) / 40)),
    )


def build_phase_checklist(roadmap: Roadmap) -> list[PhaseChecklist]:
    return [
        PhaseChecklist(
            phase=phase.name,
            checklist=[
                f"Start: {objective}" for objective in phase.objectives
            ] + [f"Deliver: {deliverable}" for deliverable in phase.deliverables],
        )
        for phase in roadmap.phases
    ]


def derive_risk_level(gaps: list[Gap]) -> str:
    high = sum(1 for gap in gaps if gap.severity == "high")
    medium = sum(1 for gap in gaps if gap.severity == "medium")
    if high >= 3:
        return "high"
    if high >= 1 or medium >= 3:
        return "medium"
    return "low"
