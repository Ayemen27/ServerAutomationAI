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
    
    def __init__(self, dry_run: bool = False, mock_agents: Optional[Dict] = None):
        super().__init__(
            agent_id="ops_coordinator",
            name="Ops Coordinator Agent",
            description="Workflow orchestration and agent coordination",
            permission_level="execute"
        )
        
        # Execution mode
        self.dry_run = dry_run
        self.mock_agents = mock_agents or {}
        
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
    
    # ========== WorkflowEngine Methods ==========
    
    def execute_workflow(self, workflow_id: str) -> Dict:
        """
        Execute a workflow end-to-end
        
        Args:
            workflow_id: Workflow ID to execute
        
        Returns:
            Dict with execution results
        """
        try:
            if workflow_id not in self.active_workflows:
                return {
                    "success": False,
                    "error": f"Workflow {workflow_id} not found"
                }
            
            workflow = self.active_workflows[workflow_id]
            workflow_type = WorkflowType(workflow["workflow_type"])
            
            # Update status to running
            workflow["status"] = WorkflowStatus.RUNNING.value
            workflow["started_at"] = datetime.now().isoformat()
            self._save_ops_state()
            
            logger.info(f"Executing workflow {workflow_id} of type {workflow_type.value}")
            
            # Route to appropriate workflow executor
            if workflow_type == WorkflowType.DELIVERY_PIPELINE:
                result = self._execute_delivery_pipeline(workflow_id, workflow)
            elif workflow_type == WorkflowType.REGRESSION:
                result = self._execute_regression_workflow(workflow_id, workflow)
            elif workflow_type == WorkflowType.MAINTENANCE:
                result = self._execute_maintenance_workflow(workflow_id, workflow)
            else:  # CUSTOM
                result = self._execute_custom_workflow(workflow_id, workflow)
            
            # Update final status
            if result["success"]:
                workflow["status"] = WorkflowStatus.COMPLETED.value
                workflow["completed_at"] = datetime.now().isoformat()
                
                # Move to history
                self.workflow_history.append(workflow)
                del self.active_workflows[workflow_id]
            else:
                workflow["status"] = WorkflowStatus.FAILED.value
                workflow["failed_at"] = datetime.now().isoformat()
                workflow["error"] = result.get("error")
            
            self._save_ops_state()
            
            return result
        
        except Exception as e:
            logger.error(f"Error executing workflow {workflow_id}: {e}")
            
            # Mark as failed
            if workflow_id in self.active_workflows:
                self.active_workflows[workflow_id]["status"] = WorkflowStatus.FAILED.value
                self.active_workflows[workflow_id]["error"] = str(e)
                self._save_ops_state()
            
            return {
                "success": False,
                "error": str(e)
            }
    
    def _execute_delivery_pipeline(self, workflow_id: str, workflow: Dict) -> Dict:
        """
        Execute delivery pipeline workflow
        
        Steps: Plan validation → Task dispatch → Execution → QA → Report
        """
        try:
            results = []
            user_request = workflow.get("user_request", "")
            
            if not user_request:
                return {
                    "success": False,
                    "error": "user_request is required for delivery pipeline"
                }
            
            # Step 1: Plan validation (call Planner agent)
            logger.info(f"[{workflow_id}] Step 1: Plan validation")
            plan_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="planner",
                    action="execute",
                    parameters={"user_request": user_request},
                    timeout=None
                )
            )
            results.append(plan_result)
            
            if not plan_result.success:
                return {
                    "success": False,
                    "error": f"Planning failed: {plan_result.error}",
                    "results": results
                }
            
            # Extract plan
            plan = plan_result.result.get("plan", {}) if plan_result.result else {}
            tasks = plan.get("tasks", [])
            
            # Step 2: Task dispatch and execution
            logger.info(f"[{workflow_id}] Step 2: Executing {len(tasks)} tasks")
            
            for task in tasks:
                task_result = self._dispatch_agent_command(
                    AgentCommand(
                        agent_id="code_executor",
                        action="execute",
                        parameters={
                            "action": "execute_bash",
                            "command": f"echo 'Executing task: {task.get('title')}'"
                        },
                        timeout=None
                    )
                )
                results.append(task_result)
            
            # Step 3: QA run
            logger.info(f"[{workflow_id}] Step 3: QA run")
            qa_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="qa_test",
                    action="execute",
                    parameters={
                        "action": "run_tests",
                        "test_type": "all"
                    },
                    timeout=None
                )
            )
            results.append(qa_result)
            
            # Step 4: Report consolidation
            logger.info(f"[{workflow_id}] Step 4: Report consolidation")
            
            total_steps = len(results)
            successful_steps = sum(1 for r in results if r.success)
            
            report = {
                "workflow_id": workflow_id,
                "workflow_type": "delivery_pipeline",
                "total_steps": total_steps,
                "successful_steps": successful_steps,
                "failed_steps": total_steps - successful_steps,
                "plan": plan,
                "results": [r.model_dump() for r in results]
            }
            
            return {
                "success": successful_steps == total_steps,
                "report": report,
                "results": results
            }
        
        except Exception as e:
            logger.error(f"Error in delivery pipeline: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _execute_regression_workflow(self, workflow_id: str, workflow: Dict) -> Dict:
        """
        Execute regression workflow
        
        Steps: Trigger from QA failures → Reproduce → Feedback loop
        """
        try:
            results = []
            
            # Step 1: Analyze QA failures
            logger.info(f"[{workflow_id}] Step 1: Analyzing QA failures")
            qa_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="qa_test",
                    action="execute",
                    parameters={
                        "action": "report_bug",
                        "auto_triage": True,
                        "suggest_fixes": True
                    },
                    timeout=None
                )
            )
            results.append(qa_result)
            
            if not qa_result.success:
                return {
                    "success": False,
                    "error": "Failed to analyze QA failures",
                    "results": results
                }
            
            # Step 2: Reproduce failures
            logger.info(f"[{workflow_id}] Step 2: Reproducing failures")
            
            defects = qa_result.result.get("defects", []) if qa_result.result else []
            for defect in defects[:5]:  # Limit to 5 defects
                reproduce_result = self._dispatch_agent_command(
                    AgentCommand(
                        agent_id="code_executor",
                        action="execute",
                        parameters={
                            "action": "execute_bash",
                            "command": f"pytest {defect.get('file_path', 'tests/')} -v"
                        },
                        timeout=None
                    )
                )
                results.append(reproduce_result)
            
            # Step 3: Generate fixes
            logger.info(f"[{workflow_id}] Step 3: Feedback loop")
            
            return {
                "success": True,
                "message": f"Regression workflow completed. Analyzed {len(defects)} defects",
                "results": results
            }
        
        except Exception as e:
            logger.error(f"Error in regression workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _execute_maintenance_workflow(self, workflow_id: str, workflow: Dict) -> Dict:
        """
        Execute maintenance workflow
        
        Steps: Health checks → Dependency scans → Documentation refresh
        """
        try:
            results = []
            
            # Step 1: Health checks
            logger.info(f"[{workflow_id}] Step 1: Health checks")
            health_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="code_executor",
                    action="execute",
                    parameters={
                        "action": "execute_bash",
                        "command": "python -m pytest tests/ --collect-only -q"
                    },
                    timeout=None
                )
            )
            results.append(health_result)
            
            # Step 2: Dependency scans
            logger.info(f"[{workflow_id}] Step 2: Dependency scans")
            dep_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="code_executor",
                    action="execute",
                    parameters={
                        "action": "execute_bash",
                        "command": "pip list --outdated"
                    },
                    timeout=None
                )
            )
            results.append(dep_result)
            
            # Step 3: Quality analysis
            logger.info(f"[{workflow_id}] Step 3: Quality analysis")
            quality_result = self._dispatch_agent_command(
                AgentCommand(
                    agent_id="qa_test",
                    action="execute",
                    parameters={
                        "action": "analyze_quality",
                        "check_types": ["lint", "coverage"]
                    },
                    timeout=None
                )
            )
            results.append(quality_result)
            
            return {
                "success": all(r.success for r in results),
                "message": "Maintenance workflow completed",
                "results": results
            }
        
        except Exception as e:
            logger.error(f"Error in maintenance workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _execute_custom_workflow(self, workflow_id: str, workflow: Dict) -> Dict:
        """Execute custom workflow"""
        try:
            parameters = workflow.get("parameters", {})
            commands = parameters.get("commands", [])
            
            if not commands:
                return {
                    "success": False,
                    "error": "No commands specified for custom workflow"
                }
            
            results = []
            for i, command in enumerate(commands):
                logger.info(f"[{workflow_id}] Executing command {i+1}/{len(commands)}")
                
                result = self._dispatch_agent_command(
                    AgentCommand(
                        agent_id="code_executor",
                        action="execute",
                        parameters={
                            "action": "execute_bash",
                            "command": command
                        },
                        timeout=None
                    )
                )
                results.append(result)
            
            return {
                "success": all(r.success for r in results),
                "message": f"Custom workflow completed ({len(commands)} commands)",
                "results": results
            }
        
        except Exception as e:
            logger.error(f"Error in custom workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def _dispatch_agent_command(self, command: AgentCommand) -> AgentResult:
        """
        Dispatch command to an agent
        
        Args:
            command: AgentCommand to execute
        
        Returns:
            AgentResult with execution result
        """
        try:
            start_time = datetime.now()
            
            # Dry run mode - simulate success
            if self.dry_run:
                logger.info(f"[DRY RUN] Would dispatch to {command.agent_id}: {command.action}")
                return AgentResult(
                    agent_id=command.agent_id,
                    success=True,
                    result={"simulated": True, "action": command.action},
                    error=None,
                    duration=0.001,
                    timestamp=datetime.now().isoformat()
                )
            
            # Mock mode - use provided mock
            if command.agent_id in self.mock_agents:
                mock_result = self.mock_agents[command.agent_id]
                if callable(mock_result):
                    result = mock_result(command.parameters)
                else:
                    result = mock_result
                
                return AgentResult(
                    agent_id=command.agent_id,
                    success=result.get("success", True),
                    result=result,
                    error=result.get("error"),
                    duration=0.001,
                    timestamp=datetime.now().isoformat()
                )
            
            # Real execution
            # Import agents dynamically to avoid circular imports
            from . import (
                get_planner_agent,
                get_code_executor_agent,
                get_qa_test_agent
            )
            
            # Get agent instance
            if command.agent_id == "planner":
                agent = get_planner_agent()
            elif command.agent_id == "code_executor":
                agent = get_code_executor_agent()
            elif command.agent_id == "qa_test":
                agent = get_qa_test_agent()
            else:
                raise ValueError(f"Unknown agent: {command.agent_id}")
            
            # Execute command
            result = agent.execute(command.parameters)
            
            # Calculate duration
            duration = (datetime.now() - start_time).total_seconds()
            
            # Create AgentResult
            agent_result = AgentResult(
                agent_id=command.agent_id,
                success=result.get("success", False),
                result=result,
                error=result.get("error"),
                duration=duration,
                timestamp=datetime.now().isoformat()
            )
            
            logger.info(f"Agent {command.agent_id} completed in {duration:.2f}s: {agent_result.success}")
            
            return agent_result
        
        except Exception as e:
            logger.error(f"Error dispatching command to {command.agent_id}: {e}")
            return AgentResult(
                agent_id=command.agent_id,
                success=False,
                result=None,
                error=str(e),
                duration=None,
                timestamp=datetime.now().isoformat()
            )
