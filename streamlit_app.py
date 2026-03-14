from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.agent import get_agent_sample, run_onboarding_agent
from schemas.agent_models import AgentRequest

st.set_page_config(
    page_title="Onboarding Intelligence Console",
    page_icon="AI",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(circle at top left, rgba(79, 111, 255, 0.08), transparent 22%),
            radial-gradient(circle at top right, rgba(76, 175, 140, 0.08), transparent 24%),
            linear-gradient(180deg, #f7f9fc 0%, #eef3f8 52%, #e8eef5 100%);
        color: #17324d;
    }
    .block-container {
        padding-top: 1.6rem;
        padding-bottom: 2.2rem;
        max-width: 1400px;
    }
    .hero-card {
        padding: 1.7rem 1.8rem;
        border-radius: 24px;
        background: linear-gradient(135deg, #24476b, #356d8c);
        color: white;
        box-shadow: 0 20px 48px rgba(36, 71, 107, 0.18);
    }
    .hero-card h1 {
        margin: 0;
        font-size: 2.7rem;
        line-height: 1.02;
    }
    .hero-card p {
        margin-top: 0.8rem;
        max-width: 58rem;
        color: rgba(255, 255, 255, 0.88);
    }
    .metric-shell {
        padding: 1rem 1.1rem;
        border-radius: 18px;
        background: rgba(255, 255, 255, 0.9);
        border: 1px solid rgba(36, 71, 107, 0.08);
    }
    .section-shell {
        padding: 1.15rem 1.2rem 0.75rem;
        border-radius: 22px;
        background: rgba(255, 255, 255, 0.84);
        border: 1px solid rgba(36, 71, 107, 0.08);
        box-shadow: 0 12px 32px rgba(36, 71, 107, 0.08);
    }
    .mini-label {
        text-transform: uppercase;
        letter-spacing: 0.14em;
        font-size: 0.72rem;
        color: #60758a;
        margin-bottom: 0.3rem;
        font-weight: 700;
    }
    h1, h2, h3 {
        color: #17324d;
    }
    [data-testid="stMetricValue"] {
        color: #24476b;
    }
    [data-testid="stDataFrame"],
    [data-testid="stExpander"] {
        background: rgba(255, 255, 255, 0.76);
        border-radius: 16px;
    }
    div[data-baseweb="select"] > div,
    .stTextInput input,
    .stTextArea textarea,
    .stNumberInput input {
        background: rgba(255, 255, 255, 0.96);
        border-radius: 12px;
    }
    .stButton > button {
        border-radius: 999px;
        padding: 0.55rem 1rem;
        border: 1px solid rgba(36, 71, 107, 0.12);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_default_payload() -> dict[str, Any]:
    return get_agent_sample().model_dump()


def ensure_state() -> None:
    if "payload" not in st.session_state:
        st.session_state.payload = load_default_payload()


def reset_to_sample() -> None:
    st.session_state.payload = load_default_payload()


def split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def dataframe_for_fields(fields: list[dict[str, Any]]) -> pd.DataFrame:
    records = []
    for field in fields:
        records.append(
            {
                "name": field.get("name", ""),
                "type": field.get("type", "string"),
                "required": field.get("required", True),
                "enum": ", ".join(field.get("enum") or []),
            }
        )
    return pd.DataFrame(records or [{"name": "", "type": "string", "required": True, "enum": ""}])


def dataframe_for_endpoints(endpoints: list[dict[str, Any]]) -> pd.DataFrame:
    records = []
    for endpoint in endpoints:
        records.append(
            {
                "name": endpoint.get("name", ""),
                "path": endpoint.get("path", ""),
                "method": endpoint.get("method", "GET"),
                "auth_required": endpoint.get("auth_required", True),
                "pagination": endpoint.get("pagination", False),
                "rate_limit_per_minute": endpoint.get("rate_limit_per_minute", 60),
            }
        )
    return pd.DataFrame(
        records
        or [
            {
                "name": "",
                "path": "",
                "method": "GET",
                "auth_required": True,
                "pagination": False,
                "rate_limit_per_minute": 60,
            }
        ]
    )


def parse_fields(frame: pd.DataFrame) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for row in frame.fillna("").to_dict(orient="records"):
        name = str(row.get("name", "")).strip()
        if not name:
            continue
        enums = split_csv(str(row.get("enum", "")))
        cleaned.append(
            {
                "name": name,
                "type": str(row.get("type", "string")).strip() or "string",
                "required": bool(row.get("required", True)),
                "enum": enums or None,
            }
        )
    return cleaned


def parse_endpoints(frame: pd.DataFrame) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for row in frame.fillna("").to_dict(orient="records"):
        name = str(row.get("name", "")).strip()
        path = str(row.get("path", "")).strip()
        if not name or not path:
            continue
        cleaned.append(
            {
                "name": name,
                "path": path,
                "method": str(row.get("method", "GET")).strip().upper() or "GET",
                "auth_required": bool(row.get("auth_required", True)),
                "pagination": bool(row.get("pagination", False)),
                "rate_limit_per_minute": int(row.get("rate_limit_per_minute") or 60),
            }
        )
    return cleaned


def build_payload(fields_frame: pd.DataFrame, endpoints_frame: pd.DataFrame, documents_text: str) -> dict[str, Any]:
    payload = deepcopy(st.session_state.payload)

    payload["client_profile"] = {
        "client_id": st.session_state.client_id,
        "client_name": st.session_state.client_name,
        "industry": st.session_state.industry,
        "integration_complexity": st.session_state.integration_complexity,
        "primary_contact": st.session_state.primary_contact,
    }
    payload["business_goal"] = st.session_state.business_goal
    payload["target_go_live_days"] = int(st.session_state.target_go_live_days)
    payload["estimated_tokens_consumed"] = int(st.session_state.estimated_tokens_consumed)

    payload["integration_spec"] = {
        "authentication": {
            "method": st.session_state.auth_method,
            "scopes": split_csv(st.session_state.auth_scopes),
            "webhook_signature_required": st.session_state.webhook_signature_required,
        },
        "data_fields": parse_fields(fields_frame),
        "endpoints": parse_endpoints(endpoints_frame),
        "operational": {
            "sandbox_available": st.session_state.sandbox_available,
            "retry_support": st.session_state.retry_support,
            "idempotency_support": st.session_state.idempotency_support,
            "logging_hooks": st.session_state.logging_hooks,
        },
        "security": {
            "compliance": split_csv(st.session_state.compliance),
            "pii_present": st.session_state.pii_present,
            "encryption_at_rest": st.session_state.encryption_at_rest,
        },
    }
    payload["documents"] = [line.strip() for line in documents_text.splitlines() if line.strip()]
    st.session_state.payload = payload
    return payload


def render_results(result: dict[str, Any]) -> None:
    st.markdown("<div class='mini-label'>Mission brief</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='hero-card'><h1>{result['mission_brief']}</h1></div>", unsafe_allow_html=True)

    metric_cols = st.columns(4)
    metric_values = [
        ("TTV", f"{result['kpi_projection']['estimated_ttv_days']}d"),
        ("Acceleration", f"{result['kpi_projection']['onboarding_acceleration_pct']}%"),
        ("Manual effort", f"{result['kpi_projection']['manual_effort_reduction_pct']}%"),
        ("Retention lift", f"{result['kpi_projection']['retention_lift_pct']}%"),
    ]
    for column, (label, value) in zip(metric_cols, metric_values):
        with column:
            st.markdown("<div class='metric-shell'>", unsafe_allow_html=True)
            st.metric(label, value)
            st.markdown("</div>", unsafe_allow_html=True)

    summary_tab, delivery_tab, intelligence_tab, system_tab, payload_tab = st.tabs(
        ["Summary", "Delivery", "Intelligence", "System", "Payload"]
    )

    with summary_tab:
        left, right = st.columns(2)
        with left:
            st.subheader("Risk flags")
            for risk in result["risk_flags"]:
                severity = risk["severity"].upper()
                st.markdown(f"**{risk['title']}**  ")
                st.caption(f"{severity} | {risk['reason']}")
                st.write(risk["mitigation"])
                st.divider()
        with right:
            st.subheader("Action items")
            for action in result["action_items"]:
                st.markdown(f"**{action['owner']}**  ")
                st.caption(f"{action['priority']} | {action['outcome']}")
                st.write(action["action"])
                st.divider()

    with delivery_tab:
        left, right = st.columns(2)
        with left:
            st.subheader("Orchestration plan")
            for step in result["orchestration_plan"]:
                with st.expander(f"{step['step']} | {step['status']}", expanded=True):
                    st.write(step["objective"])
                    st.caption(step["output"])
        with right:
            st.subheader("Roadmap")
            for phase in result["phased_roadmap"]["phases"]:
                with st.expander(phase["name"], expanded=True):
                    st.write("Objectives")
                    st.write("\n".join(f"- {item}" for item in phase["objectives"]))
                    st.write("Deliverables")
                    st.write("\n".join(f"- {item}" for item in phase["deliverables"]))
                    st.caption(f"Duration: {phase['duration_days']} days")

    with intelligence_tab:
        left, right = st.columns(2)
        with left:
            st.subheader("Mapping recommendations")
            mapping_df = pd.DataFrame(result["mapping_recommendations"])
            st.dataframe(mapping_df, use_container_width=True, hide_index=True)
        with right:
            st.subheader("Document findings")
            findings = pd.DataFrame(result["document_findings"])
            if findings.empty:
                st.info("No documents were provided for this run.")
            else:
                st.dataframe(findings, use_container_width=True, hide_index=True)

    with system_tab:
        left, right = st.columns(2)
        with left:
            st.subheader("Telemetry")
            telemetry_df = pd.DataFrame([result["telemetry"]])
            st.dataframe(telemetry_df, use_container_width=True, hide_index=True)
        with right:
            st.subheader("Prompt pack")
            for key, value in result["prompts"].items():
                with st.expander(key.replace("_", " "), expanded=False):
                    st.code(value)

    with payload_tab:
        st.subheader("Normalized spec")
        st.json(result["normalized_spec"])
        st.subheader("Full agent response")
        st.json(result)


ensure_state()
payload = st.session_state.payload

st.markdown(
    """
    <div class="hero-card">
        <div class="mini-label">Client Onboarding and Integration Intelligence</div>
        <h1>Operate the agent through Streamlit.</h1>
        <p>Load a sample client, tune the onboarding contract, and generate roadmap, risk, mapping, KPI, and telemetry outputs without leaving a single workspace.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

sidebar = st.sidebar
sidebar.title("Control deck")
sidebar.caption("Use the sample as a starting point, then tune the contract before running the agent.")
if sidebar.button("Load sample payload", use_container_width=True):
    reset_to_sample()
    st.rerun()
if sidebar.button("Reset session", use_container_width=True):
    st.session_state.clear()
    st.rerun()
sidebar.success("Backend API remains available at /api/agent/run and /api/analyze.")

left_col, right_col = st.columns([1.05, 1], gap="large")

with left_col:
    st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
    st.subheader("Client profile")
    client_col_1, client_col_2 = st.columns(2)
    with client_col_1:
        st.text_input("Client ID", value=payload["client_profile"]["client_id"], key="client_id")
        st.text_input("Client name", value=payload["client_profile"]["client_name"], key="client_name")
        st.text_input("Industry", value=payload["client_profile"]["industry"], key="industry")
    with client_col_2:
        st.text_input(
            "Primary contact",
            value=payload["client_profile"]["primary_contact"],
            key="primary_contact",
        )
        st.selectbox(
            "Integration complexity",
            options=["Low", "Medium", "High"],
            index=["Low", "Medium", "High"].index(payload["client_profile"]["integration_complexity"]),
            key="integration_complexity",
        )
        st.number_input(
            "Target go-live days",
            min_value=1,
            value=int(payload["target_go_live_days"]),
            key="target_go_live_days",
        )

    st.subheader("Mission")
    st.text_area("Business goal", value=payload["business_goal"], height=110, key="business_goal")
    st.number_input(
        "Estimated tokens consumed",
        min_value=0,
        value=int(payload["estimated_tokens_consumed"]),
        key="estimated_tokens_consumed",
    )

    st.subheader("Authentication and operations")
    auth_col_1, auth_col_2 = st.columns(2)
    with auth_col_1:
        st.text_input(
            "Auth method",
            value=payload["integration_spec"]["authentication"]["method"],
            key="auth_method",
        )
        st.text_input(
            "Scopes",
            value=", ".join(payload["integration_spec"]["authentication"]["scopes"]),
            key="auth_scopes",
        )
        st.checkbox(
            "Webhook signatures required",
            value=payload["integration_spec"]["authentication"]["webhook_signature_required"],
            key="webhook_signature_required",
        )
    with auth_col_2:
        st.checkbox(
            "Sandbox available",
            value=payload["integration_spec"]["operational"]["sandbox_available"],
            key="sandbox_available",
        )
        st.checkbox(
            "Retry support",
            value=payload["integration_spec"]["operational"]["retry_support"],
            key="retry_support",
        )
        st.checkbox(
            "Idempotency support",
            value=payload["integration_spec"]["operational"]["idempotency_support"],
            key="idempotency_support",
        )
        st.checkbox(
            "Logging hooks",
            value=payload["integration_spec"]["operational"]["logging_hooks"],
            key="logging_hooks",
        )

    st.subheader("Security")
    sec_col_1, sec_col_2 = st.columns(2)
    with sec_col_1:
        st.text_input(
            "Compliance",
            value=", ".join(payload["integration_spec"]["security"]["compliance"]),
            key="compliance",
        )
    with sec_col_2:
        st.checkbox(
            "PII present",
            value=payload["integration_spec"]["security"]["pii_present"],
            key="pii_present",
        )
        st.checkbox(
            "Encryption at rest",
            value=payload["integration_spec"]["security"]["encryption_at_rest"],
            key="encryption_at_rest",
        )
    st.markdown("</div>", unsafe_allow_html=True)

with right_col:
    st.markdown("<div class='section-shell'>", unsafe_allow_html=True)
    st.subheader("Integration contract")
    field_editor = st.data_editor(
        dataframe_for_fields(payload["integration_spec"]["data_fields"]),
        use_container_width=True,
        num_rows="dynamic",
        key="fields_editor",
    )
    endpoint_editor = st.data_editor(
        dataframe_for_endpoints(payload["integration_spec"]["endpoints"]),
        use_container_width=True,
        num_rows="dynamic",
        key="endpoints_editor",
    )
    documents_text = st.text_area(
        "Document paths",
        value="\n".join(payload["documents"]),
        height=120,
        help="One path per line. Documents are read from disk by the backend logic.",
    )
    st.markdown("</div>", unsafe_allow_html=True)

run_col, info_col = st.columns([0.28, 0.72])
with run_col:
    run_clicked = st.button("Run onboarding agent", type="primary", use_container_width=True)
with info_col:
    st.caption("The Streamlit app calls the same agent logic used by the API, so the outputs stay aligned.")

if run_clicked:
    try:
        payload = build_payload(field_editor, endpoint_editor, documents_text)
        request = AgentRequest.model_validate(payload)
        result = run_onboarding_agent(request).model_dump()
        st.session_state.last_result = result
    except Exception as exc:  # pragma: no cover - surfaced in UI
        st.error(str(exc))

if "last_result" in st.session_state:
    render_results(st.session_state.last_result)
else:
    st.info("Run the agent to render roadmap, risk, mapping, KPI, and telemetry views.")
