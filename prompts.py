from __future__ import annotations

from schemas.models import ClientProfile, IntegrationSpec


def build_prompt_pack(client: ClientProfile, spec: IntegrationSpec, business_goal: str) -> dict[str, str]:
    endpoint_names = ", ".join(endpoint.name for endpoint in spec.endpoints) or "none provided"
    field_names = ", ".join(field.name for field in spec.data_fields) or "none provided"
    compliance = ", ".join(spec.security.compliance) or "none declared"

    return {
        "system_prompt": (
            "You are an AI research assistant for client onboarding and integration intelligence. "
            "Prioritize deterministic reasoning, structured outputs, operational risk reduction, "
            "and concise remediation guidance."
        ),
        "planning_prompt": (
            f"Create an onboarding execution plan for {client.client_name} in the {client.industry} industry. "
            f"Business goal: {business_goal}. Integration complexity: {client.integration_complexity}."
        ),
        "document_prompt": (
            "Review uploaded client artifacts, extract endpoint clues, authentication hints, schema details, "
            "and compliance signals. Flag missing evidence or low-confidence parsing immediately."
        ),
        "mapping_prompt": (
            f"Map client fields [{field_names}] and endpoints [{endpoint_names}] into the platform contract. "
            f"Account for auth method {spec.authentication.method} and compliance constraints {compliance}."
        ),
        "reporting_prompt": (
            "Summarize the result in terms of risks, next actions, time-to-value, manual effort reduction, "
            "and launch readiness. Output should be suitable for solutions engineering and operations leaders."
        ),
    }
