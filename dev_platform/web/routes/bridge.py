from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from typing import Optional

try:
    from dev_platform.web.auth import get_current_user
except ImportError:
    async def get_current_user():
        return None

router = APIRouter(prefix="/bridge", tags=["bridge"])
templates = Jinja2Templates(directory="dev_platform/web/templates")


@router.get("", response_class=HTMLResponse)
async def bridge_page(request: Request, user=Depends(get_current_user)):
    """صفحة Bridge Tool الرئيسية"""
    
    return templates.TemplateResponse(
        "bridge/index.html",
        {
            "request": request,
            "user": user,
            "page_title": "Bridge Tool - أداة النشر"
        }
    )


@router.get("/api/git/partial", response_class=HTMLResponse)
async def get_git_status_partial(
    request: Request,
    user=Depends(get_current_user)
):
    """Get Git status as HTML partial for HTMX polling"""
    
    try:
        from dev_platform.services.bridge_git_service import BridgeGitService
        
        git_service = BridgeGitService()
        status = git_service.get_status()
        
        git_available = True
        staged_count = len(status.staged_files)
        unstaged_count = len(status.unstaged_files)
        untracked_count = len(status.untracked_files)
        
        return templates.TemplateResponse(
            "partials/git_status.html",
            {
                "request": request,
                "user": user,
                "git_available": git_available,
                "status": status,
                "staged_count": staged_count,
                "unstaged_count": unstaged_count,
                "untracked_count": untracked_count
            }
        )
    except Exception as e:
        return templates.TemplateResponse(
            "partials/git_status.html",
            {
                "request": request,
                "user": user,
                "git_available": False,
                "error": str(e)
            }
        )
