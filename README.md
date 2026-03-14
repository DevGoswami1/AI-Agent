# Client Onboarding & Integration Intelligence Agent

FastAPI backend plus a Streamlit frontend for analyzing client integration requirements, surfacing onboarding gaps, and generating roadmap, mapping, risk, KPI, and telemetry outputs.

## Features

- Analyze client integration metadata and uploaded document paths.
- Normalize auth, endpoint, schema, operational, and security requirements.
- Detect common onboarding gaps such as auth mismatch, missing fields, missing endpoints, and missing sandbox access.
- Run an onboarding intelligence agent that returns orchestration steps, document findings, mapping recommendations, risk flags, action items, KPI projections, and telemetry.
- Operate the entire frontend through Streamlit with editable client profile, integration contract, and document-path inputs.
- Keep the FastAPI backend available for programmatic access and Swagger testing.

## Project Structure

```text
client-onboarding-intelligence/
|-- app/
|   |-- agent.py
|   |-- analyzer.py
|   |-- logger.py
|   |-- main.py
|   |-- metrics_logger.py
|   |-- prompts.py
|   |-- streamlit_app.py
|   `-- roadmap_gen.py
|-- schemas/
|   |-- agent_models.py
|   |-- agent_request.json
|   |-- client_input.json
|   |-- integration_spec.yaml
|   `-- models.py
|-- app/requirements.txt
`-- README.md
```

## Run

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r app/requirements.txt
```

Backend API:

```bash
uvicorn app.main:app --reload
```

Streamlit frontend:

```bash
streamlit run app/streamlit_app.py
```

## UI

Open these routes after the apps start:

- `http://127.0.0.1:8501/` for the Streamlit onboarding console
- `http://127.0.0.1:8000/docs` for FastAPI Swagger UI
- `http://127.0.0.1:8000/health` for health status

## API

### `POST /api/analyze`

Rules-based onboarding analysis. Request example is available in `schemas/client_input.json`.

### `GET /api/agent/capabilities`

Returns the supported agent capabilities.

### `GET /api/agent/sample`

Returns a sample payload for the UI or manual testing.

### `POST /api/agent/run`

Runs the onboarding intelligence agent. Request example is available in `schemas/agent_request.json`.

Response includes:

- Mission brief
- Orchestration plan
- Document findings
- Mapping recommendations
- Risk flags
- Action items
- Phased roadmap
- KPI projection
- Prompt pack
- Telemetry snapshot
- Normalized integration spec
