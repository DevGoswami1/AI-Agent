from __future__ import annotations


def build_agent_telemetry(
    *,
    tokens_estimated: int,
    documents_processed: int,
    risk_count: int,
    gap_count: int,
    target_go_live_days: int,
) -> dict[str, object]:
    base_latency = 320 + (documents_processed * 85) + (gap_count * 30)
    tool_calls = max(2, documents_processed + 2)
    manual_review_required = risk_count > 0 or documents_processed == 0

    return {
        "tokens_estimated": tokens_estimated,
        "latency_ms": base_latency,
        "tool_calls": tool_calls,
        "documents_processed": documents_processed,
        "success": True,
        "manual_review_required": manual_review_required,
        "target_go_live_days": target_go_live_days,
    }


def build_metric_snapshot(
    *,
    estimated_ttv_days: int,
    gap_count: int,
    high_risk_count: int,
    documents_processed: int,
) -> dict[str, object]:
    completion_probability = max(0.45, round(0.92 - (high_risk_count * 0.09), 2))
    automation_coverage = min(0.88, round(0.45 + (documents_processed * 0.05), 2))

    return {
        "estimated_ttv_days": estimated_ttv_days,
        "completion_probability": completion_probability,
        "automation_coverage": automation_coverage,
        "gap_count": gap_count,
        "high_risk_count": high_risk_count,
    }
