from __future__ import annotations

from datetime import datetime, timezone


def build_execution_log(
    client_id: str,
    integration_complexity: str,
    docs_processed: int,
    identified_gaps: int,
    roadmap_generated: bool,
) -> dict[str, object]:
    return {
        "client_id": client_id,
        "integration_complexity": integration_complexity,
        "docs_processed": docs_processed,
        "identified_gaps": identified_gaps,
        "roadmap_generated": roadmap_generated,
        "execution_time": datetime.now(timezone.utc).isoformat(),
    }


def track_onboarding_metrics(
    client_name: str,
    ttv_estimate: int,
    complexity_score: float,
    tokens_consumed: int,
    errors_detected: int,
) -> dict[str, object]:
    return {
        "client_name": client_name,
        "ttv_estimate_days": ttv_estimate,
        "complexity_score": complexity_score,
        "tokens_consumed": tokens_consumed,
        "errors_detected": errors_detected,
        "manual_intervention_rate": round(0.15 + (errors_detected * 0.05), 2),
    }
