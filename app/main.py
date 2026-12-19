import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.agent import run_agent
from app.db import check_db_health, get_recent_logs, init_db, log_execution

# Load environment variables from /opt/agentic-ai/.env or local .env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

app = FastAPI(title="Cloud Agentic AI System", version="1.0.0")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


class AgentRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=1000)


@app.on_event("startup")
def on_startup() -> None:
    try:
        init_db()
    except Exception as exc:
        print(f"[WARN] Database init deferred: {exc}")


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/api/health")
def health():
    db_ok = check_db_health()
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()
    model = (
        os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        if provider == "gemini"
        else os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    )
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
        "llm_provider": provider,
        "llm_model": model,
    }


@app.post("/api/agent")
def execute_agent(payload: AgentRequest):
    result = run_agent(payload.prompt)
    try:
        log_id = log_execution(
            user_prompt=payload.prompt,
            tool_used=result["tool_used"],
            tool_result=result["tool_result"],
            ai_response=result["ai_response"],
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Database logging error: {exc}") from exc

    result["log_id"] = log_id
    return result


@app.get("/api/logs")
def logs(limit: int = 10):
    safe_limit = max(1, min(limit, 50))
    try:
        return {"logs": get_recent_logs(limit=safe_limit)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch logs: {exc}") from exc
