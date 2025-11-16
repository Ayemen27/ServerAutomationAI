"""
FastAPI Web Dashboard Server

Provides REST API endpoints for monitoring the AI Multi-Agent Platform.
Uses JWT authentication with HttpOnly cookies for security.
"""
from fastapi import FastAPI, Depends, HTTPException, Header, Request, Response, Cookie, Form
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from typing import Optional, Dict, Any
import os
import uvicorn
import secrets
import logging

from dev_platform.agents import get_ops_coordinator_agent
from dev_platform.core.workflow_storage import WorkflowStorage
from dev_platform.web.metrics_provider import get_metrics_provider
from dev_platform.core.secrets_manager import get_secrets_manager
from dev_platform.web.auth import init_auth_manager, get_auth_manager
from dev_platform.web.middleware import RateLimitMiddleware, CSRFProtectionMiddleware
from dev_platform.web.database import SessionLocal, init_db
# Import Pydantic models for request validation
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# Define Pydantic models for request validation
class WorkflowStartRequest(BaseModel):
    workflow_type: str = Field(..., description="Type of workflow to start (e.g., delivery_pipeline, regression, maintenance, custom)")
    project_name: str = Field(..., description="Name of the project associated with the workflow")
    user_request: str = Field(..., description="The user's request or prompt for the workflow")
    parameters: Optional[Dict[str, Any]] = Field(None, description="Optional parameters for the workflow")


def create_app():
    """Application factory pattern"""
    app = FastAPI(
        title="AI Multi-Agent Platform Dashboard",
        version="2.3.0",
        description="Secure web dashboard with JWT authentication"
    )

    # Add security middleware
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=60)
    app.add_middleware(CSRFProtectionMiddleware)

    return app


app = create_app()
templates = Jinja2Templates(directory="dev_platform/web/templates")

app.mount("/static", StaticFiles(directory="dev_platform/web/static"), name="static")


# Initialize authentication on startup
@app.on_event("startup")
async def startup_event():
    """Initialize authentication system on startup"""
    secrets_mgr = get_secrets_manager()
    
    # Get or create JWT secret key
    jwt_secret = secrets_mgr.get("JWT_SECRET_KEY")
    if not jwt_secret:
        jwt_secret = secrets.token_urlsafe(64)
        secrets_mgr.set("JWT_SECRET_KEY", jwt_secret, encrypt=True)
        logger.info("JWT_SECRET_KEY generated and stored")
    
    # Get or create admin password
    admin_password = secrets_mgr.get("DASHBOARD_ADMIN_PASSWORD")
    if not admin_password:
        # Generate a shorter, easier to copy password
        admin_password = secrets.token_urlsafe(12)
        secrets_mgr.set("DASHBOARD_ADMIN_PASSWORD", admin_password, encrypt=True)
        print("\n" + "="*80)
        print("🔐 DASHBOARD ADMIN CREDENTIALS")
        print("="*80)
        print(f"Username: admin")
        print(f"Password: {admin_password}")
        print("="*80)
        print("⚠️  IMPORTANT: Save this password securely. You'll need it to login.")
        print("="*80 + "\n")
        logger.warning(f"Admin password auto-generated. See console output above.")
    else:
        print("\n" + "="*80)
        print("🔐 DASHBOARD LOGIN")
        print("="*80)
        print(f"Username: admin")
        print(f"Password: (stored in SecretsManager)")
        print("="*80)
        print("ℹ️  To view the password, check SecretsManager or logs from first startup")
        print("="*80 + "\n")
    
    # Initialize database tables
    try:
        init_db()
        logger.info("Database tables initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        logger.warning("Continuing without database - using legacy auth only")
    
    # Initialize auth manager with database support
    init_auth_manager(jwt_secret, admin_password, db_session_factory=SessionLocal)
    logger.info("Authentication system initialized with database support")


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


async def get_current_user(access_token: Optional[str] = Cookie(None)):
    """
    Dependency: Verify JWT token from HttpOnly cookie
    Returns user data if authenticated, raises 401 otherwise
    """
    if not access_token:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated. Please login."
        )
    
    try:
        auth_mgr = get_auth_manager()
        payload = auth_mgr.verify_access_token(access_token)
        return payload
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Authentication error: {e}")
        raise HTTPException(status_code=401, detail="Authentication failed")


@app.get("/api/health")
async def health_check():
    """Health check endpoint (public, no auth required)"""
    return {"status": "healthy", "version": "2.3.0"}


@app.post("/auth/login")
async def login(
    response: Response,
    username: str = Form(...),
    password: str = Form(...)
):
    """Login endpoint - sets HttpOnly cookie with JWT token"""
    try:
        auth_mgr = get_auth_manager()
        
        # Authenticate user
        access_token = auth_mgr.login(username, password)
        
        if not access_token:
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password"
            )
        
        # Create CSRF token
        csrf_token = auth_mgr.jwt_manager.create_csrf_token()
        
        # Set HttpOnly cookie with access token
        response.set_cookie(
            key="access_token",
            value=access_token,
            httponly=True,
            secure=False,  # Set to True in production with HTTPS
            samesite="lax",
            max_age=3600  # 1 hour
        )
        
        # Set CSRF token (NOT HttpOnly - needed by JavaScript)
        response.set_cookie(
            key="csrf_token",
            value=csrf_token,
            httponly=False,
            secure=False,
            samesite="lax",
            max_age=3600
        )
        
        logger.info(f"User {username} logged in successfully")
        
        return {
            "success": True,
            "message": "Login successful",
            "csrf_token": csrf_token
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Login failed")


@app.post("/auth/logout")
async def logout(
    response: Response,
    access_token: Optional[str] = Cookie(None)
):
    """Logout endpoint - clears cookies and revokes session"""
    try:
        if access_token:
            auth_mgr = get_auth_manager()
            auth_mgr.logout(access_token)
        
        # Clear cookies
        response.delete_cookie("access_token")
        response.delete_cookie("csrf_token")
        
        logger.info("User logged out")
        
        return {"success": True, "message": "Logout successful"}
    
    except Exception as e:
        logger.error(f"Logout error: {e}")
        return {"success": True, "message": "Logout successful"}


@app.get("/api/metrics")
async def get_system_metrics(
    metrics_provider = Depends(get_metrics),
    current_user: Dict = Depends(get_current_user)
):
    """Get current system metrics from dedicated provider"""
    return await metrics_provider.get_system_metrics()


@app.get("/api/workflows/partial", response_class=HTMLResponse)
async def workflows_partial(
    request: Request,
    storage = Depends(get_storage),
    current_user: Dict = Depends(get_current_user),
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
    current_user: Dict = Depends(get_current_user),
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
    current_user: Dict = Depends(get_current_user)
):
    """Get workflow detail by ID"""
    workflow = await storage.get_workflow(workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


@app.get("/api/agents/status")
async def get_agent_status(
    coordinator = Depends(get_coordinator),
    current_user: Dict = Depends(get_current_user)
):
    """Get status of all development agents"""
    return coordinator.get_agent_registry()


@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    access_token: Optional[str] = Cookie(None),
    csrf_token: Optional[str] = Cookie(None)
):
    """Main dashboard page - requires authentication"""
    # Check if user is authenticated
    if not access_token:
        return templates.TemplateResponse("login.html", {"request": request})
    
    try:
        # Verify token
        auth_mgr = get_auth_manager()
        user = auth_mgr.verify_access_token(access_token)
        
        # Render dashboard with CSRF token
        return templates.TemplateResponse("index.html", {
            "request": request,
            "user": user,
            "csrf_token": csrf_token or ""
        })
    except:
        # Invalid token - show login page
        return templates.TemplateResponse("login.html", {"request": request})


@app.get("/favicon.ico")
async def favicon():
    """Return empty favicon to prevent 404 errors"""
    from fastapi.responses import Response
    return Response(content=b'', media_type='image/x-icon')


@app.get("/api/metrics/partial", response_class=HTMLResponse)
async def metrics_partial(
    request: Request,
    metrics_provider = Depends(get_metrics),
    current_user: Dict = Depends(get_current_user)
):
    """Metrics HTML fragment for HTMX polling (XSS-safe via Jinja2)"""
    metrics = await metrics_provider.get_system_metrics()

    return templates.TemplateResponse(
        "partials/metrics.html",
        {"request": request, "metrics": metrics}
    )

@app.post("/api/workflows/start")
async def start_workflow(
    request: WorkflowStartRequest,
    coordinator: Any = Depends(get_coordinator),
    current_user: Dict = Depends(get_current_user)
):
    """Start a new workflow"""
    try:
        from dev_platform.agents.schemas import WorkflowType

        # Convert string to WorkflowType enum
        workflow_type_map = {
            "delivery_pipeline": WorkflowType.DELIVERY_PIPELINE,
            "regression": WorkflowType.REGRESSION,
            "maintenance": WorkflowType.MAINTENANCE,
            "custom": WorkflowType.CUSTOM
        }

        workflow_type_enum = workflow_type_map.get(request.workflow_type)
        if not workflow_type_enum:
            raise HTTPException(status_code=400, detail="Invalid workflow type")

        # Start workflow asynchronously
        workflow_id = await coordinator.start_and_execute_workflow_async(
            workflow_type=workflow_type_enum,
            project_name=request.project_name,
            user_request=request.user_request,
            parameters=request.parameters,
            auto_execute=True
        )

        logger.info(f"Started workflow {workflow_id} by user {current_user.get('user_id')}")

        return {
            "workflow_id": workflow_id,
            "status": "started",
            "message": "Workflow started successfully"
        }

    except Exception as e:
        logger.error(f"Error starting workflow: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def start_server(host: str = "0.0.0.0", port: int = 5000):
    """Start the web dashboard server"""
    logger.info(f"Starting FastAPI server on {host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    start_server()