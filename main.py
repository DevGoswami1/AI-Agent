from fastapi import FastAPI

from app.agent import router as agent_router
from app.analyzer import router as analyzer_router


app = FastAPI(
    title="Client Onboarding & Integration Intelligence Agent",
    version="1.2.0",
    description=(
        "Analyzes client integration requirements, identifies compatibility gaps, "
        "and exposes onboarding intelligence APIs for a Streamlit frontend."
    ),
)

app.include_router(analyzer_router, prefix="/api")
app.include_router(agent_router, prefix="/api")


@app.get("/")
def root() -> dict[str, str]:
    return {
        "message": "API is running. Launch the Streamlit UI with `streamlit run app/streamlit_app.py`."
    }


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
