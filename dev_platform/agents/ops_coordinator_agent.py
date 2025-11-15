"""
Ops Coordinator Agent
Orchestrates workflows and coordinates between all development agents
"""

from typing import Dict, List, Optional
import logging
import uuid
from datetime import datetime

from .base_agent import BaseAgent
from .schemas import (
    WorkflowType, WorkflowStatus,
    AgentCommand, AgentResult,
    ProjectProgressSnapshot,
    StartWorkflowRequest, StartWorkflowResponse,
    WorkflowStatusUpdate,
    UserInteractionRequest, UserInteractionResponse,
    AlertNotification, SeverityLevel
)

logger = logging.getLogger(__name__)


class OpsCoordinatorAgent(BaseAgent):
    """
    Ops Coordinator Agent
    
    Responsibilities:
    - Coordinate between all development agents (Planner → Code Executor → QA/Test)
    - Manage workflow execution (Delivery Pipeline, Regression, Maintenance)
    - Track project progress and metrics
    - Provide CLI/TUI interface for user interaction
    - Alert and notification management
    """
    
    def __init__(self):
        super().__init__(
            agent_id="ops_coordinator",
            name="Ops Coordinator Agent",
            description="Workflow orchestration and agent coordination",
            permission_level="execute"
        )
        
        # Active workflows
        self.active_workflows: Dict[str, Dict] = {}
        
        # Workflow history
        self.workflow_history: List[Dict] = []
        
        # Project snapshots
        self.project_snapshots: Dict[str, ProjectProgressSnapshot] = {}
        
        # Alerts and notifications
        self.alerts: List[AlertNotification] = []
        
        # Load state
        self._load_ops_state()
    
    def _load_ops_state(self):
        """Load Ops Coordinator state from cache"""
        # Load active workflows
        workflows = self.cache.cache_get(f"ops_active_workflows_{self.agent_id}")
        if workflows:
            self.active_workflows = workflows
        
        # Load workflow history
        history = self.cache.cache_get(f"ops_workflow_history_{self.agent_id}")
        if history:
            self.workflow_history = history[-100:]  # Keep last 100
        
        # Load project snapshots
        snapshots = self.cache.cache_get(f"ops_project_snapshots_{self.agent_id}")
        if snapshots:
            self.project_snapshots = {
                k: ProjectProgressSnapshot(**v) for k, v in snapshots.items()
            }
        
        # Load alerts
        alerts_data = self.cache.cache_get(f"ops_alerts_{self.agent_id}")
        if alerts_data:
            self.alerts = [AlertNotification(**a) for a in alerts_data[-50:]]
    
    def _save_ops_state(self):
        """Save Ops Coordinator state to cache"""
        # Save active workflows
        self.cache.cache_set(
            f"ops_active_workflows_{self.agent_id}",
            self.active_workflows,
            expire=86400 * 7  # 7 days
        )
        
        # Save workflow history
        self.cache.cache_set(
            f"ops_workflow_history_{self.agent_id}",
            self.workflow_history[-100:],
            expire=86400 * 30  # 30 days
        )
        
        # Save project snapshots
        self.cache.cache_set(
            f"ops_project_snapshots_{self.agent_id}",
            {k: v.model_dump() for k, v in self.project_snapshots.items()},
            expire=86400 * 30
        )
        
        # Save alerts
        self.cache.cache_set(
            f"ops_alerts_{self.agent_id}",
            [a.model_dump() for a in self.alerts[-50:]],
            expire=86400 * 7
        )
    
    def execute(self, request: Dict) -> Dict:
        """
        Execute Ops Coordinator request
        
        Args:
            request: Dict with:
                - action: "start_workflow", "get_status", "pause_workflow", 
                         "resume_workflow", "cancel_workflow", "list_workflows"
                - Additional action-specific parameters
        
        Returns:
            Dict with 'success', 'result', and optional 'error'
        """
        try:
            action = request.get("action")
            
            if not action:
                return {
                    "success": False,
                    "error": "No action specified. Valid actions: start_workflow, get_status, pause_workflow, resume_workflow, cancel_workflow, list_workflows"
                }
            
            # Route to appropriate handler
            if action == "start_workflow":
                return self.start_workflow(request)
            elif action == "get_status":
                return self.get_workflow_status(request)
            elif action == "pause_workflow":
                return self.pause_workflow(request)
            elif action == "resume_workflow":
                return self.resume_workflow(request)
            elif action == "cancel_workflow":
                return self.cancel_workflow(request)
            elif action == "list_workflows":
                return self.list_workflows()
            else:
                return {
                    "success": False,
                    "error": f"Unknown action: {action}"
                }
        
        except Exception as e:
            logger.error(f"Error in OpsCoordinatorAgent.execute: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    # ========== Workflow Management Methods ==========
    
    def start_workflow(self, request: Dict) -> Dict:
        """
        Start a new workflow
        
        Args:
            request: StartWorkflowRequest dict
        
        Returns:
            StartWorkflowResponse dict
        """
        try:
            # Validate request
            workflow_req = StartWorkflowRequest(**request)
            
            # Generate workflow ID
            workflow_id = f"wf_{uuid.uuid4().hex[:8]}"
            
            # Initialize workflow
            workflow_data = {
                "workflow_id": workflow_id,
                "workflow_type": workflow_req.workflow_type.value,
                "status": WorkflowStatus.PENDING.value,
                "project_name": workflow_req.project_name,
                "user_request": workflow_req.user_request,
                "parameters": workflow_req.parameters,
                "auto_execute": workflow_req.auto_execute,
                "created_at": datetime.now().isoformat(),
                "steps": [],
                "current_step": None
            }
            
            # Store in active workflows
            self.active_workflows[workflow_id] = workflow_data
            self._save_ops_state()
            
            # Determine next steps based on workflow type
            next_steps = self._get_workflow_steps(workflow_req.workflow_type)
            
            logger.info(f"Started workflow {workflow_id} of type {workflow_req.workflow_type.value}")
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "workflow_type": workflow_req.workflow_type.value,
                "status": WorkflowStatus.PENDING.value,
                "message": f"Workflow {workflow_id} created successfully",
                "next_steps": next_steps
            }
        
        except Exception as e:
            logger.error(f"Error starting workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_workflow_status(self, request: Dict) -> Dict:
        """
        Get workflow status
        
        Args:
            request: Dict with 'workflow_id'
        
        Returns:
            WorkflowStatusUpdate dict
        """
        try:
            workflow_id = request.get("workflow_id")
            
            if not workflow_id:
                return {
                    "success": False,
                    "error": "workflow_id is required"
                }
            
            if workflow_id not in self.active_workflows:
                return {
                    "success": False,
                    "error": f"Workflow {workflow_id} not found"
                }
            
            workflow = self.active_workflows[workflow_id]
            
            # Calculate progress
            total_steps = len(workflow.get("steps", []))
            completed_steps = sum(
                1 for step in workflow.get("steps", [])
                if step.get("status") == "completed"
            )
            progress_percent = (completed_steps / total_steps * 100) if total_steps > 0 else 0
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": workflow["status"],
                "progress_percent": progress_percent,
                "current_step": workflow.get("current_step"),
                "agent_results": workflow.get("agent_results", []),
                "errors": workflow.get("errors", []),
                "timestamp": datetime.now().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Error getting workflow status: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def pause_workflow(self, request: Dict) -> Dict:
        """Pause a running workflow"""
        try:
            workflow_id = request.get("workflow_id")
            
            if not workflow_id or workflow_id not in self.active_workflows:
                return {
                    "success": False,
                    "error": f"Workflow {workflow_id} not found"
                }
            
            workflow = self.active_workflows[workflow_id]
            
            if workflow["status"] != WorkflowStatus.RUNNING.value:
                return {
                    "success": False,
                    "error": f"Cannot pause workflow in {workflow['status']} state"
                }
            
            workflow["status"] = WorkflowStatus.PAUSED.value
            workflow["paused_at"] = datetime.now().isoformat()
            self._save_ops_state()
            
            logger.info(f"Paused workflow {workflow_id}")
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.PAUSED.value,
                "message": f"Workflow {workflow_id} paused"
            }
        
        except Exception as e:
            logger.error(f"Error pausing workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def resume_workflow(self, request: Dict) -> Dict:
        """Resume a paused workflow"""
        try:
            workflow_id = request.get("workflow_id")
            
            if not workflow_id or workflow_id not in self.active_workflows:
                return {
                    "success": False,
                    "error": f"Workflow {workflow_id} not found"
                }
            
            workflow = self.active_workflows[workflow_id]
            
            if workflow["status"] != WorkflowStatus.PAUSED.value:
                return {
                    "success": False,
                    "error": f"Cannot resume workflow in {workflow['status']} state"
                }
            
            workflow["status"] = WorkflowStatus.RUNNING.value
            workflow["resumed_at"] = datetime.now().isoformat()
            self._save_ops_state()
            
            logger.info(f"Resumed workflow {workflow_id}")
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.RUNNING.value,
                "message": f"Workflow {workflow_id} resumed"
            }
        
        except Exception as e:
            logger.error(f"Error resuming workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def cancel_workflow(self, request: Dict) -> Dict:
        """Cancel a workflow"""
        try:
            workflow_id = request.get("workflow_id")
            
            if not workflow_id or workflow_id not in self.active_workflows:
                return {
                    "success": False,
                    "error": f"Workflow {workflow_id} not found"
                }
            
            workflow = self.active_workflows[workflow_id]
            workflow["status"] = WorkflowStatus.CANCELLED.value
            workflow["cancelled_at"] = datetime.now().isoformat()
            
            # Move to history
            self.workflow_history.append(workflow)
            del self.active_workflows[workflow_id]
            
            self._save_ops_state()
            
            logger.info(f"Cancelled workflow {workflow_id}")
            
            return {
                "success": True,
                "workflow_id": workflow_id,
                "status": WorkflowStatus.CANCELLED.value,
                "message": f"Workflow {workflow_id} cancelled"
            }
        
        except Exception as e:
            logger.error(f"Error cancelling workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def list_workflows(self) -> Dict:
        """List all workflows (active and recent history)"""
        try:
            active = [
                {
                    "workflow_id": wf_id,
                    "type": wf["workflow_type"],
                    "status": wf["status"],
                    "created_at": wf["created_at"]
                }
                for wf_id, wf in self.active_workflows.items()
            ]
            
            recent_history = [
                {
                    "workflow_id": wf["workflow_id"],
                    "type": wf["workflow_type"],
                    "status": wf["status"],
                    "created_at": wf["created_at"]
                }
                for wf in self.workflow_history[-10:]  # Last 10
            ]
            
            return {
                "success": True,
                "active_workflows": active,
                "recent_history": recent_history,
                "total_active": len(active),
                "total_history": len(self.workflow_history)
            }
        
        except Exception as e:
            logger.error(f"Error listing workflows: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    # ========== Helper Methods ==========
    
    def _get_workflow_steps(self, workflow_type: WorkflowType) -> List[str]:
        """Get steps for a workflow type"""
        if workflow_type == WorkflowType.DELIVERY_PIPELINE:
            return [
                "Plan validation",
                "Task dispatch",
                "Execution monitoring",
                "QA run",
                "Report consolidation"
            ]
        elif workflow_type == WorkflowType.REGRESSION:
            return [
                "Trigger from QA failures",
                "Reproduce via Code Executor",
                "Planner feedback loop"
            ]
        elif workflow_type == WorkflowType.MAINTENANCE:
            return [
                "Health checks",
                "Dependency scans",
                "Documentation refresh"
            ]
        else:  # CUSTOM
            return ["Custom workflow execution"]
    
    def send_alert(self, alert: AlertNotification) -> None:
        """Send an alert notification"""
        try:
            # Add timestamp
            if not alert.timestamp:
                alert.timestamp = datetime.now().isoformat()
            
            # Store alert
            self.alerts.append(alert)
            self._save_ops_state()
            
            # Log based on severity
            if alert.severity in [SeverityLevel.CRITICAL, SeverityLevel.HIGH]:
                logger.error(f"ALERT [{alert.alert_type}]: {alert.title} - {alert.message}")
            elif alert.severity == SeverityLevel.MEDIUM:
                logger.warning(f"ALERT [{alert.alert_type}]: {alert.title} - {alert.message}")
            else:
                logger.info(f"ALERT [{alert.alert_type}]: {alert.title} - {alert.message}")
        
        except Exception as e:
            logger.error(f"Error sending alert: {e}")
    
    def get_recent_alerts(self, limit: int = 10) -> List[AlertNotification]:
        """Get recent alerts"""
        return self.alerts[-limit:]
