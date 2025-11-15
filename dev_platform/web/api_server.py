"""
FastAPI Web Dashboard Server

Provides REST API endpoints for monitoring the AI Multi-Agent Platform.
Uses dependency injection pattern for clean architecture.
"""
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.templating import Jinja2Templates
from typing import Optional, Dict, Any
import os
import uvicorn
import secrets
import logging

from dev_platform.agents import get_ops_coordinator_agent
from dev_platform.core.workflow_storage import WorkflowStorage
from dev_platform.web.metrics_provider import get_metrics_provider
from dev_platform.core.secrets_manager import get_secrets_manager

logger = logging.getLogger(__name__)


def create_app():
    """Application factory pattern"""
    app = FastAPI(
        title="AI Multi-Agent Platform Dashboard",
        version="2.2.0",
        description="Lightweight web dashboard for monitoring multi-agent workflows"
    )
    
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    
    return app


app = create_app()
templates = Jinja2Templates(directory="dev_platform/web/templates")


async def get_coordinator():
    """Dependency: Returns singleton OpsCoordinator"""
    return get_ops_coordinator_agent()


async def get_storage():
    """Dependency: Returns WorkflowStorage instance from coordinator"""
    coordinator = get_ops_coordinator_agent()
    return coordinator.storage


async def get_metrics():
    """Dependency: Returns singleton MetricsProvider"""
    return get_metrics_provider()


def _init_dashboard_token() -> str:
    """
    Initialize dashboard API token securely using SecretsManager.
    
    Priority:
    1. Check environment variable DASHBOARD_API_TOKEN
    2. Check SecretsManager encrypted storage
    3. Generate new secure token and save to encrypted storage
    
    Returns:
        str: The dashboard API token
    """
    secrets_mgr = get_secrets_manager()
    
    token = secrets_mgr.get("DASHBOARD_API_TOKEN")
    
    if not token:
        token = secrets.token_urlsafe(32)
        secrets_mgr.set("DASHBOARD_API_TOKEN", token, encrypt=True)
        logger.warning(
            "DASHBOARD_API_TOKEN auto-generated and saved to encrypted storage. "
            f"Retrieve it with: python -c \"from dev_platform.core.secrets_manager import get_secrets_manager; "
            f"print(get_secrets_manager().get('DASHBOARD_API_TOKEN'))\""
        )
    else:
        logger.info("DASHBOARD_API_TOKEN loaded from secrets manager")
    
    return token


API_TOKEN = _init_dashboard_token()


async def verify_token(x_api_token: Optional[str] = Header(None)):
    """Verify API token for authentication"""
    if x_api_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing API token")
    return x_api_token


@app.get("/api/health")
async def health_check():
    """Health check endpoint (public, no auth required)"""
    return {"status": "healthy", "version": "2.2.0"}


@app.get("/api/metrics")
async def get_system_metrics(
    metrics_provider = Depends(get_metrics),
    token: str = Depends(verify_token)
):
    """Get current system metrics from dedicated provider"""
    return await metrics_provider.get_system_metrics()


@app.get("/api/workflows/partial", response_class=HTMLResponse)
async def workflows_partial(
    request: Request,
    storage = Depends(get_storage),
    token: str = Depends(verify_token),
    limit: int = 10
):
    """Workflows HTML fragment for HTMX polling (XSS-safe via Jinja2)"""
    active = await storage.get_active_workflows()
    history = await storage.get_workflow_history(limit=limit)
    
    all_workflows = active + history
    all_workflows.sort(
        key=lambda w: w.get('created_at', ''), 
        reverse=True
    )
    workflows = all_workflows[:limit]
    
    return templates.TemplateResponse(
        "partials/workflows.html",
        {"request": request, "workflows": workflows}
    )


@app.get("/api/workflows")
async def get_workflows(
    storage = Depends(get_storage),
    token: str = Depends(verify_token),
    status: Optional[str] = None,
    limit: int = 100
):
    """Get workflows from storage
    
    By default, returns active workflows + recent history (combined).
    Can filter by status using ?status=completed|running|failed
    """
    if status:
        return await storage.get_workflows_by_status(status)
    else:
        active = await storage.get_active_workflows()
        history = await storage.get_workflow_history(limit=limit)
        
        all_workflows = active + history
        all_workflows.sort(
            key=lambda w: w.get('created_at', ''), 
            reverse=True
        )
        return all_workflows[:limit]


@app.get("/api/workflows/{workflow_id}")
async def get_workflow_detail(
    workflow_id: str,
    storage = Depends(get_storage),
    token: str = Depends(verify_token)
):
    """Get workflow detail by ID"""
    workflow = await storage.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@app.get("/api/agents/status")
async def get_agent_status(
    coordinator = Depends(get_coordinator),
    token: str = Depends(verify_token)
):
    """Get status of all development agents"""
    return coordinator.get_agent_registry()


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page"""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "api_token": API_TOKEN
    })


@app.get("/api/metrics/partial", response_class=HTMLResponse)
async def metrics_partial(
    request: Request,
    metrics_provider = Depends(get_metrics),
    token: str = Depends(verify_token)
):
    """Metrics HTML fragment for HTMX polling (XSS-safe via Jinja2)"""
    metrics = await metrics_provider.get_system_metrics()
    
    return templates.TemplateResponse(
        "partials/metrics.html",
        {"request": request, "metrics": metrics}
    )


def start_server(host: str = "0.0.0.0", port: int = 5000):
    """Start the web dashboard server"""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    start_server()
