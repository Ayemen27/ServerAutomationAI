# 📖 دليل التنفيذ - Bridge Tool Admin Interface

## نظرة عامة

هذا الدليل يوضح خطوات التنفيذ التفصيلية لكل ميزة في واجهة Bridge Tool، مع مخططات التدفق والتسلسل الزمني.

---

## 1. Git Status Polling Flow

### 1.1 التدفق الكامل

```
User opens Bridge page
    ↓
Frontend loads bridge/index.html
    ↓
HTMX triggers GET /api/bridge/status (on load)
    ↓
BridgeGitService.get_status()
    ├─→ GitManager.check_git_available()
    ├─→ GitManager.get_current_branch()
    ├─→ GitManager.get_uncommitted_changes()
    ├─→ GitManager.get_remote_status()
    └─→ Return GitStatusResponse
    ↓
Render status_card.html partial
    ↓
HTMX swaps content into #remote-updates
    ↓
Schedule next poll in 30s (hx-trigger="every 30s")
```

### 1.2 الكود التنفيذي

#### Backend Service
```python
# dev_platform/services/bridge_git_service.py

from dataclasses import dataclass
from typing import Optional
from bridge_tool.services.git_manager import GitManager
import subprocess

@dataclass
class GitStatus:
    branch: str
    remote_url: str
    last_fetch: Optional[str]
    ahead: int
    behind: int
    has_changes: bool
    is_clean: bool
    uncommitted_files: int
    current_commit: str
    upstream_branch: str

class BridgeGitService:
    def __init__(self, repo_path: str = "."):
        from bridge_tool.config_loader import ConfigLoader
        config_loader = ConfigLoader()
        config = config_loader.load()
        git_config = config.get('git', {})
        
        self.git_manager = GitManager(git_config, repo_path)
        self.repo_path = repo_path
    
    def get_status(self) -> GitStatus:
        """Get comprehensive Git status"""
        
        if not self.git_manager.check_git_available():
            raise RuntimeError("Git not available")
        
        # Get current branch
        branch = self.git_manager.get_current_branch()
        
        # Get uncommitted changes
        changes = self.git_manager.get_uncommitted_changes()
        has_changes = len(changes) > 0
        
        # Get remote info
        remote_url = self._get_remote_url()
        ahead, behind = self._get_ahead_behind()
        
        # Get current commit
        current_commit = self._get_current_commit()
        
        return GitStatus(
            branch=branch,
            remote_url=remote_url,
            last_fetch=None,  # TODO: Track fetch time
            ahead=ahead,
            behind=behind,
            has_changes=has_changes,
            is_clean=not has_changes,
            uncommitted_files=len(changes),
            current_commit=current_commit,
            upstream_branch=f"origin/{branch}"
        )
    
    def _get_remote_url(self) -> str:
        """Get remote repository URL"""
        result = subprocess.run(
            ['git', 'config', '--get', 'remote.origin.url'],
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    
    def _get_ahead_behind(self) -> tuple[int, int]:
        """Get ahead/behind count"""
        result = subprocess.run(
            ['git', 'rev-list', '--left-right', '--count', 'HEAD...@{u}'],
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            ahead, behind = result.stdout.strip().split('\t')
            return int(ahead), int(behind)
        return 0, 0
    
    def _get_current_commit(self) -> str:
        """Get current commit hash"""
        result = subprocess.run(
            ['git', 'rev-parse', '--short', 'HEAD'],
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        return result.stdout.strip() if result.returncode == 0 else ""
```

#### API Endpoint
```python
# dev_platform/web/routes/bridge.py

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from ..services.bridge_git_service import BridgeGitService
from ..auth import get_current_user

router = APIRouter(prefix="/bridge", tags=["bridge"])
templates = Jinja2Templates(directory="dev_platform/web/templates")

@router.get("/api/status")
async def get_git_status(
    request: Request,
    user = Depends(get_current_user)
):
    """Get Git status and return as HTML partial"""
    
    try:
        git_service = BridgeGitService()
        status = git_service.get_status()
        
        return templates.TemplateResponse(
            "bridge/partials/status_card.html",
            {
                "request": request,
                "status": status,
                "user": user
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

#### Frontend Template
```html
<!-- dev_platform/web/templates/bridge/partials/status_card.html -->

<div class="git-status-card">
    <div class="git-status-card__header">
        <h3>Remote Updates</h3>
        <div class="git-status-indicator git-status-indicator--{{ 'clean' if status.is_clean else 'dirty' }}">
            <span class="dot"></span>
            <span>{{ 'Clean' if status.is_clean else 'Changes' }}</span>
        </div>
    </div>
    
    <div class="git-status-card__info">
        <div class="info-row">
            <span class="label">Branch:</span>
            <span class="value mono">{{ status.branch }}</span>
        </div>
        <div class="info-row">
            <span class="label">Remote:</span>
            <span class="value mono small">{{ status.remote_url }}</span>
        </div>
        <div class="info-row">
            <span class="label">Commit:</span>
            <span class="value mono">{{ status.current_commit }}</span>
        </div>
        <div class="info-row">
            <span class="label">Status:</span>
            <span class="value">
                {% if status.ahead > 0 %}
                    <span class="badge badge--info">{{ status.ahead }} ahead</span>
                {% endif %}
                {% if status.behind > 0 %}
                    <span class="badge badge--warning">{{ status.behind }} behind</span>
                {% endif %}
                {% if status.has_changes %}
                    <span class="badge badge--warning">{{ status.uncommitted_files }} files changed</span>
                {% endif %}
            </span>
        </div>
    </div>
    
    <div class="git-status-card__actions">
        <button 
            hx-post="/bridge/api/fetch"
            hx-swap="outerHTML"
            hx-target="#remote-updates"
            class="btn btn-secondary btn-sm"
        >
            Fetch
        </button>
        <button 
            hx-post="/bridge/api/pull"
            hx-swap="outerHTML"
            hx-target="#remote-updates"
            class="btn btn-secondary btn-sm"
        >
            Pull
        </button>
        <button 
            hx-post="/bridge/api/push"
            hx-swap="outerHTML"
            hx-target="#remote-updates"
            class="btn btn-primary btn-sm"
        >
            Push
        </button>
    </div>
</div>
```

---

## 2. Deployment Flow (End-to-End)

### 2.1 Sequence Diagram

```
User                Frontend              API                DeployService         CLI              Database
  │                     │                  │                      │                 │                  │
  │ Click "Deploy"      │                  │                      │                 │                  │
  ├────────────────────>│                  │                      │                 │                  │
  │                     │ POST /deploy     │                      │                 │                  │
  │                     ├─────────────────>│                      │                 │                  │
  │                     │                  │ prepare_deployment() │                 │                  │
  │                     │                  ├─────────────────────>│                 │                  │
  │                     │                  │                      │ Create record   │                  │
  │                     │                  │                      ├────────────────────────────────────>│
  │                     │                  │                      │                 │                  │
  │                     │                  │ start background task│                 │                  │
  │                     │                  ├─────────────────────>│                 │                  │
  │                     │<─ deployment_id ─┤                      │                 │                  │
  │                     │ SSE connect      │                      │                 │                  │
  │                     ├─────────────────>│                      │                 │                  │
  │                     │                  │                      │ push.run_push() │                  │
  │                     │                  │                      ├────────────────>│                  │
  │                     │                  │                      │                 │ Git commit       │
  │                     │                  │                      │                 │ Git tag          │
  │                     │<── progress 20% ─┤                      │                 │ Git push         │
  │<── "Pushing..." ────┤                  │                      │                 │                  │
  │                     │                  │                      │                 │ SSH to server    │
  │                     │<── progress 60% ─┤                      │                 │ Deploy code      │
  │<── "Deploying..." ──┤                  │                      │                 │                  │
  │                     │                  │                      │<── success ─────┤                  │
  │                     │                  │                      │ Update record   │                  │
  │                     │                  │                      ├────────────────────────────────────>│
  │                     │<── complete ─────┤                      │                 │                  │
  │<── "Success!" ──────┤                  │                      │                 │                  │
```

### 2.2 Implementation Steps

#### Step 1: Database Models
```python
# dev_platform/web/models/bridge_models.py

from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime

Base = declarative_base()

class DeploymentRecord(Base):
    __tablename__ = 'deployment_records'
    
    id = Column(Integer, primary_key=True)
    tag = Column(String(100), unique=True, nullable=False)
    author = Column(String(100), nullable=False)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    message = Column(Text, nullable=False)
    status = Column(String(20), nullable=False)  # in_progress, success, failed
    git_commit = Column(String(40), nullable=False)
    git_branch = Column(String(100), nullable=False)
    files_count = Column(Integer, default=0)
    errors = Column(Text)
    duration_seconds = Column(Integer)
```

#### Step 2: Deploy Service
```python
# dev_platform/services/deploy_service.py

import asyncio
from datetime import datetime
from typing import Optional
from bridge_tool.commands import push
import json

class DeployService:
    def __init__(self, db_session):
        self.db = db_session
    
    async def execute_deployment(
        self,
        message: str,
        author: str,
        files: Optional[list] = None
    ) -> dict:
        """Execute deployment and track progress"""
        
        # Generate tag
        tag = f"release_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create DB record
        from dev_platform.web.models.bridge_models import DeploymentRecord
        deployment = DeploymentRecord(
            tag=tag,
            author=author,
            message=message,
            status='in_progress',
            git_commit='pending',
            git_branch='main'
        )
        self.db.add(deployment)
        self.db.commit()
        
        deployment_id = deployment.id
        start_time = datetime.now()
        
        try:
            # Run deployment in thread pool
            success = await asyncio.to_thread(
                push.run_push,
                dry_run=False,
                skip_backup=False,
                skip_verify=False
            )
            
            # Update record
            deployment.status = 'success' if success else 'failed'
            deployment.duration_seconds = (datetime.now() - start_time).seconds
            
            # Parse report to get actual commit
            report_file = self._find_latest_report()
            if report_file:
                deployment.git_commit = self._extract_commit_from_report(report_file)
            
            self.db.commit()
            
            return {
                "deployment_id": deployment_id,
                "tag": tag,
                "status": deployment.status,
                "success": success
            }
            
        except Exception as e:
            deployment.status = 'failed'
            deployment.errors = str(e)
            self.db.commit()
            raise
    
    def _find_latest_report(self) -> Optional[str]:
        """Find latest deployment report"""
        import os
        from pathlib import Path
        
        reports_dir = Path('bridge_reports')
        if not reports_dir.exists():
            return None
        
        json_files = list(reports_dir.glob('deployment_*.json'))
        if not json_files:
            return None
        
        return str(max(json_files, key=os.path.getmtime))
    
    def _extract_commit_from_report(self, report_path: str) -> str:
        """Extract commit hash from report"""
        try:
            with open(report_path, 'r') as f:
                data = json.load(f)
                return data.get('git', {}).get('commit', 'unknown')
        except:
            return 'unknown'
```

#### Step 3: API with SSE
```python
# dev_platform/web/routes/bridge.py

from fastapi import BackgroundTasks
from fastapi.responses import StreamingResponse
import asyncio
import json

@router.post("/api/deploy")
async def deploy(
    message: str,
    background_tasks: BackgroundTasks,
    user = Depends(get_current_user),
    db = Depends(get_db)
):
    """Start deployment"""
    
    deploy_service = DeployService(db)
    
    # Start deployment in background
    task = asyncio.create_task(
        deploy_service.execute_deployment(
            message=message,
            author=user.username
        )
    )
    
    # Get deployment_id from DB
    # (simplified - in reality, return immediately after creating record)
    
    return {
        "success": True,
        "deployment_id": 1,  # Get from DB
        "stream_url": "/bridge/api/stream?deployment_id=1"
    }

@router.get("/api/stream")
async def stream_deployment(
    deployment_id: int,
    user = Depends(get_current_user),
    db = Depends(get_db)
):
    """Stream deployment progress via SSE"""
    
    async def event_generator():
        from dev_platform.web.models.bridge_models import DeploymentRecord
        
        while True:
            deployment = db.query(DeploymentRecord).get(deployment_id)
            
            if deployment.status == 'in_progress':
                # Send progress event
                yield f"data: {json.dumps({'message': 'Deploying...', 'percentage': 50})}\n\n"
                await asyncio.sleep(1)
            else:
                # Send completion event
                yield f"event: complete\n"
                yield f"data: {json.dumps({'status': deployment.status, 'tag': deployment.tag})}\n\n"
                break
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
```

#### Step 4: Frontend Integration
```html
<!-- Deployment trigger -->
<button
    hx-post="/bridge/api/deploy"
    hx-vals='js:{message: document.getElementById("commit-message").value}'
    hx-swap="innerHTML"
    hx-target="#deploy-result"
    class="btn btn-primary"
>
    Deploy All Changes
</button>

<div id="deploy-result"></div>

<!-- SSE connection (activated after deploy starts) -->
<script>
document.body.addEventListener('htmx:afterSwap', (event) => {
    if (event.detail.target.id === 'deploy-result') {
        const response = JSON.parse(event.detail.xhr.response);
        if (response.deployment_id) {
            startProgressStream(response.stream_url);
        }
    }
});

function startProgressStream(url) {
    const eventSource = new EventSource(url);
    
    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        document.getElementById('progress-message').textContent = data.message;
        document.getElementById('progress-bar').style.width = data.percentage + '%';
    };
    
    eventSource.addEventListener('complete', (event) => {
        const data = JSON.parse(event.data);
        showToast(`Deployment ${data.status}: ${data.tag}`, data.status);
        eventSource.close();
        // Refresh deployment history
        htmx.trigger('#deployment-history', 'refresh');
    });
}
</script>
```

---

## 3. Rollback Flow

### 3.1 التدفق

```
User selects release → Clicks "Rollback"
    ↓
Confirmation modal appears
    ↓
User confirms
    ↓
POST /api/rollback/{tag}
    ↓
RollbackService.validate_rollback(tag)
    ├─→ Check release exists in DB
    ├─→ Check release exists on server (SSH)
    └─→ Return validation result
    ↓
RollbackService.rollback_to(tag)
    ├─→ rollback.run_rollback(release=tag)
    ├─→ Update DB: previous_release.is_active = False
    ├─→ Update DB: new_release.is_active = True
    └─→ Return result
    ↓
Return success/failure to frontend
    ↓
Refresh release list
```

### 3.2 Implementation

```python
# dev_platform/services/rollback_service.py

from typing import List, Optional
from datetime import datetime
from bridge_tool.commands import rollback
import asyncio

class RollbackService:
    def __init__(self, db_session):
        self.db = db_session
    
    def list_releases(self) -> List[dict]:
        """List all releases from database"""
        from dev_platform.web.models.bridge_models import ReleaseInfo
        
        releases = self.db.query(ReleaseInfo).order_by(
            ReleaseInfo.deployed_at.desc()
        ).all()
        
        return [
            {
                "tag": r.tag,
                "deployed_at": r.deployed_at,
                "is_active": r.is_active,
                "rollback_count": r.rollback_count
            }
            for r in releases
        ]
    
    async def rollback_to(self, tag: str) -> dict:
        """Execute rollback to specific release"""
        from dev_platform.web.models.bridge_models import ReleaseInfo
        
        # Validate
        target_release = self.db.query(ReleaseInfo).filter_by(tag=tag).first()
        if not target_release:
            raise ValueError(f"Release {tag} not found")
        
        current_release = self.db.query(ReleaseInfo).filter_by(is_active=True).first()
        
        # Execute rollback via CLI
        success = await asyncio.to_thread(
            rollback.run_rollback,
            release=tag
        )
        
        if success:
            # Update database
            if current_release:
                current_release.is_active = False
            
            target_release.is_active = True
            target_release.rollback_count += 1
            target_release.last_rollback_at = datetime.now()
            
            self.db.commit()
            
            return {
                "success": True,
                "previous_tag": current_release.tag if current_release else None,
                "current_tag": tag,
                "message": "Rollback successful"
            }
        else:
            return {
                "success": False,
                "message": "Rollback failed"
            }
```

---

## 4. Real-Time Updates Strategy

### 4.1 اختيار التقنية

**الخيار الموصى به: Server-Sent Events (SSE)**

**الأسباب:**
- أبسط من WebSocket
- مدعوم من HTMX بشكل native
- كافٍ لتحديثات أحادية الاتجاه (server → client)
- أخف على الموارد

**متى نستخدم WebSocket:**
- إذا احتجنا تحديثات ثنائية الاتجاه
- إذا كان هناك عدد كبير من التحديثات في الثانية

### 4.2 تنفيذ SSE

```python
from fastapi.responses import StreamingResponse
import asyncio

@router.get("/api/events")
async def events_stream(user = Depends(get_current_user)):
    """Global events stream for all updates"""
    
    async def event_generator():
        while True:
            # Check for new deployments
            # Check for new commits
            # Check for status changes
            
            yield f"event: status_update\n"
            yield f"data: {json.dumps({'type': 'git_status', 'has_changes': True})}\n\n"
            
            await asyncio.sleep(5)  # Poll every 5 seconds
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )
```

---

## 5. Error Handling Patterns

### 5.1 Backend Error Handling

```python
from fastapi import HTTPException
import logging

logger = logging.getLogger(__name__)

@router.post("/api/deploy")
async def deploy(
    message: str,
    user = Depends(get_current_user),
    db = Depends(get_db)
):
    try:
        # Validate input
        if not message or len(message.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Deployment message is required"
            )
        
        # Execute deployment
        result = await deploy_service.execute_deployment(message, user.username)
        
        return {"success": True, "data": result}
        
    except ValueError as e:
        # Validation errors
        raise HTTPException(status_code=400, detail=str(e))
    
    except PermissionError as e:
        # Permission errors
        raise HTTPException(status_code=403, detail=str(e))
    
    except Exception as e:
        # Unexpected errors
        logger.exception("Deployment failed")
        raise HTTPException(
            status_code=500,
            detail="Deployment failed. Please check logs."
        )
```

### 5.2 Frontend Error Handling

```javascript
// Global HTMX error handler
document.body.addEventListener('htmx:responseError', (event) => {
    const xhr = event.detail.xhr;
    const status = xhr.status;
    
    let message = 'An error occurred';
    
    if (status === 400) {
        const response = JSON.parse(xhr.responseText);
        message = response.detail || 'Invalid request';
    } else if (status === 403) {
        message = 'Permission denied';
    } else if (status === 500) {
        message = 'Server error. Please try again later.';
    }
    
    showToast(message, 'error');
});
```

---

## 6. Testing Strategy

### 6.1 Unit Tests

```python
# tests/test_deploy_service.py

import pytest
from dev_platform.services.deploy_service import DeployService

def test_deploy_service_creates_record(db_session):
    """Test that deployment creates database record"""
    
    service = DeployService(db_session)
    
    result = await service.execute_deployment(
        message="Test deployment",
        author="test_user"
    )
    
    assert result['deployment_id'] is not None
    assert result['tag'].startswith('release_')
    
    # Verify DB record
    from dev_platform.web.models.bridge_models import DeploymentRecord
    deployment = db_session.query(DeploymentRecord).get(result['deployment_id'])
    assert deployment is not None
    assert deployment.message == "Test deployment"
    assert deployment.author == "test_user"
```

### 6.2 Integration Tests

```python
# tests/test_bridge_api.py

from fastapi.testclient import TestClient

def test_deploy_endpoint(client: TestClient, auth_headers):
    """Test deployment endpoint"""
    
    response = client.post(
        "/bridge/api/deploy",
        json={"message": "Test deployment"},
        headers=auth_headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data['success'] is True
    assert 'deployment_id' in data
```

---

## 7. Monitoring & Telemetry

### 7.1 Metrics to Track

```python
# dev_platform/monitoring/bridge_metrics.py

from prometheus_client import Counter, Histogram

# Deployment metrics
deployments_total = Counter(
    'bridge_deployments_total',
    'Total number of deployments',
    ['status']  # success, failed
)

deployment_duration = Histogram(
    'bridge_deployment_duration_seconds',
    'Deployment duration in seconds'
)

# Rollback metrics
rollbacks_total = Counter(
    'bridge_rollbacks_total',
    'Total number of rollbacks',
    ['status']
)

# Usage in DeployService
async def execute_deployment(self, message, author):
    start_time = time.time()
    
    try:
        result = await self._do_deployment(message, author)
        deployments_total.labels(status='success').inc()
        return result
    except Exception as e:
        deployments_total.labels(status='failed').inc()
        raise
    finally:
        duration = time.time() - start_time
        deployment_duration.observe(duration)
```

### 7.2 Logging

```python
import logging

logger = logging.getLogger('bridge_tool')

# في DeployService
logger.info(f"Starting deployment: {message} by {author}")
logger.debug(f"Deployment plan: {plan}")
logger.info(f"Deployment {deployment_id} completed: {status}")
logger.error(f"Deployment {deployment_id} failed: {error}", exc_info=True)
```

---

## 8. Performance Optimization

### 8.1 Database Queries

```python
# Use select_related/joinedload for related data
releases = db.query(ReleaseInfo).options(
    joinedload(ReleaseInfo.deployment)
).filter_by(is_active=True).all()

# Add indexes
class DeploymentRecord(Base):
    # ... columns ...
    
    __table_args__ = (
        Index('idx_status_timestamp', 'status', 'timestamp'),
        Index('idx_tag', 'tag'),
    )
```

### 8.2 Caching

```python
from functools import lru_cache
import time

class GitStatusCache:
    def __init__(self, ttl=30):
        self.ttl = ttl
        self._cache = {}
    
    def get_status(self, git_service):
        now = time.time()
        
        if 'status' in self._cache:
            cached_time, cached_status = self._cache['status']
            if now - cached_time < self.ttl:
                return cached_status
        
        # Fetch new status
        status = git_service.get_status()
        self._cache['status'] = (now, status)
        return status
```

---

## ملخص الخطوات الأولى

### للبدء بالتنفيذ:

1. **Setup Database**
   - إنشاء migrations للجداول
   - تشغيل migrations

2. **Setup Basic Routes**
   - إضافة bridge router
   - إنشاء templates الأساسية

3. **Implement Git Status**
   - BridgeGitService
   - GET /api/status endpoint
   - status_card.html template

4. **Test Git Status**
   - فتح الواجهة
   - التحقق من عرض البيانات بشكل صحيح

5. **Implement Deployment**
   - DeployService
   - POST /api/deploy endpoint
   - SSE streaming
   - Frontend integration

6. **Implement Rollback**
   - RollbackService
   - Rollback API
   - Confirmation modal

7. **Polish & Test**
   - معايير القبول
   - Accessibility
   - RTL
   - Error handling

---

**الحالة:** جاهز للتنفيذ  
**آخر تحديث:** 16 نوفمبر 2025
