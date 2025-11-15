"""
Interactive CLI/TUI Interface for Developer Platform
Built with Textual for rich terminal experience
"""

from typing import Optional
from datetime import datetime
import asyncio
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Button, Static, Label, ProgressBar, ListItem, ListView
from textual.screen import Screen
from textual.binding import Binding
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
import logging

from dev_platform.agents.ops_coordinator_agent import OpsCoordinatorAgent
from dev_platform.agents.schemas import WorkflowType, WorkflowStatus

logger = logging.getLogger(__name__)


class WorkflowScreen(Screen):
    """Screen for selecting and running workflows"""
    
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("escape", "back", "Back to Menu"),
        Binding("c", "cancel_workflow", "Cancel Workflow", show=False),
    ]
    
    def __init__(self, workflow_type: WorkflowType, coordinator: OpsCoordinatorAgent):
        super().__init__()
        self.workflow_type = workflow_type
        self.coordinator = coordinator
        self.workflow_id: Optional[str] = None
        self._is_running = False
        self._stream_worker = None
    
    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Label(f"Workflow: {self.workflow_type.value}", id="workflow-title"),
            Static(self._get_workflow_description(), id="workflow-description"),
            Horizontal(
                Button("Start Workflow", id="start-workflow", variant="primary"),
                Button("Cancel", id="cancel-workflow", variant="error", disabled=True),
                id="button-row"
            ),
            ProgressBar(id="progress-bar", total=100, show_eta=False),
            Static("", id="workflow-status"),
            Static("", id="workflow-output"),
            id="workflow-container"
        )
        yield Footer()
    
    def _get_workflow_description(self) -> str:
        """Get workflow description"""
        descriptions = {
            WorkflowType.DELIVERY_PIPELINE: "Complete delivery pipeline: Plan → Execute → QA → Report",
            WorkflowType.REGRESSION: "Regression testing: QA Failures → Reproduce → Feedback Loop",
            WorkflowType.MAINTENANCE: "System maintenance: Health Checks → Dependency Scans → Quality Analysis",
            WorkflowType.CUSTOM: "Custom workflow with user-defined commands"
        }
        return descriptions.get(self.workflow_type, "Unknown workflow")
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press"""
        if event.button.id == "start-workflow":
            if not self._is_running:
                self.run_worker(self._start_workflow_async())
        elif event.button.id == "cancel-workflow":
            if self._is_running:
                self.run_worker(self._handle_cancel())
    
    async def _start_workflow_async(self) -> None:
        """Start the selected workflow asynchronously using new async API"""
        try:
            status_widget = self.query_one("#workflow-status", Static)
            start_btn = self.query_one("#start-workflow", Button)
            cancel_btn = self.query_one("#cancel-workflow", Button)
            
            status_widget.update("🚀 Initializing workflow...")
            
            # Ensure coordinator is async-initialized
            await self.coordinator.initialize_async()
            
            # Create workflow first (synchronous part)
            result = self.coordinator.start_workflow({
                "action": "start_workflow",
                "workflow_type": self.workflow_type.value,
                "user_request": "CLI/TUI initiated workflow",
                "project_name": "cli_project",
                "parameters": {},
                "auto_execute": True
            })
            
            if not result.get("success"):
                status_widget.update(f"❌ Error: {result.get('error', 'Unknown error')}")
                return
            
            self.workflow_id = result.get("workflow_id")
            
            if not self.workflow_id:
                status_widget.update("❌ Error: Failed to get workflow ID")
                return
            
            status_widget.update(f"🚀 Starting workflow {self.workflow_id}...")
            
            # Start async execution
            await self.coordinator.execute_workflow_async(self.workflow_id)
            
            # Update UI state
            self._is_running = True
            start_btn.disabled = True
            cancel_btn.disabled = False
            
            # Start streaming progress
            self._stream_worker = self.run_worker(self._stream_progress_updates())
        
        except Exception as e:
            logger.error(f"Error starting workflow: {e}", exc_info=True)
            status_widget = self.query_one("#workflow-status", Static)
            status_widget.update(f"❌ Error: {str(e)}")
    
    async def _stream_progress_updates(self) -> None:
        """Stream real-time progress updates from workflow"""
        try:
            if not self.workflow_id:
                return
            
            progress_bar = self.query_one("#progress-bar", ProgressBar)
            status_widget = self.query_one("#workflow-status", Static)
            output_widget = self.query_one("#workflow-output", Static)
            
            output_lines = []
            
            async for update in self.coordinator.get_progress_stream(self.workflow_id):
                # Update progress bar
                if "progress_percent" in update:
                    progress_bar.update(progress=update["progress_percent"])
                
                # Update status message
                if "message" in update:
                    message = update["message"]
                    output_lines.append(f"• {message}")
                    output_widget.update("\n".join(output_lines[-10:]))  # Show last 10 lines
                
                # Update status based on workflow state
                if "status" in update:
                    status_text = update["status"]
                    
                    if status_text == WorkflowStatus.COMPLETED.value:
                        status_widget.update(f"✅ Workflow completed successfully")
                        self._cleanup_after_completion()
                        break
                    elif status_text == WorkflowStatus.FAILED.value:
                        error = update.get("error", "Unknown error")
                        status_widget.update(f"❌ Workflow failed: {error}")
                        self._cleanup_after_completion()
                        break
                    elif status_text == WorkflowStatus.CANCELLED.value:
                        status_widget.update(f"🚫 Workflow cancelled")
                        self._cleanup_after_completion()
                        break
                    elif status_text == WorkflowStatus.RUNNING.value:
                        status_widget.update(f"🔄 Workflow running...")
        
        except asyncio.CancelledError:
            logger.info("Progress stream cancelled")
        except Exception as e:
            logger.error(f"Error streaming progress: {e}", exc_info=True)
            status_widget = self.query_one("#workflow-status", Static)
            status_widget.update(f"❌ Stream error: {str(e)}")
            self._cleanup_after_completion()
    
    async def _handle_cancel(self) -> None:
        """Handle workflow cancellation"""
        try:
            if not self.workflow_id:
                return
            
            status_widget = self.query_one("#workflow-status", Static)
            status_widget.update("🚫 Cancelling workflow...")
            
            # Cancel async workflow
            success = await self.coordinator.cancel_workflow_async(self.workflow_id)
            
            if success:
                status_widget.update("🚫 Workflow cancelled")
            else:
                status_widget.update("⚠️ Failed to cancel workflow")
            
            self._cleanup_after_completion()
        
        except Exception as e:
            logger.error(f"Error cancelling workflow: {e}", exc_info=True)
            status_widget = self.query_one("#workflow-status", Static)
            status_widget.update(f"❌ Cancel error: {str(e)}")
    
    def _cleanup_after_completion(self) -> None:
        """Cleanup UI state after workflow completion/failure/cancellation"""
        try:
            self._is_running = False
            start_btn = self.query_one("#start-workflow", Button)
            cancel_btn = self.query_one("#cancel-workflow", Button)
            start_btn.disabled = False
            cancel_btn.disabled = True
        except Exception as e:
            logger.error(f"Error in cleanup: {e}")
    
    def action_cancel_workflow(self) -> None:
        """Action for cancel workflow binding (keyboard 'c')"""
        if self._is_running:
            self.run_worker(self._handle_cancel())
    
    def _format_workflow_steps(self, steps: list) -> str:
        """Format workflow steps for display"""
        if not steps:
            return ""
        
        output = "\n📋 Workflow Steps:\n\n"
        for i, step in enumerate(steps, 1):
            title = step.get("title", f"Step {i}")
            description = step.get("description", "")
            status = step.get("status", "pending")
            
            status_icon = {
                "pending": "⏳",
                "running": "🔄",
                "completed": "✅",
                "failed": "❌"
            }.get(status, "⏳")
            
            output += f"{i}. {status_icon} {title}\n"
            if description:
                output += f"   {description}\n"
        
        return output
    
    def action_back(self) -> None:
        """Go back to main menu"""
        self.app.pop_screen()


class MainMenuScreen(Screen):
    """Main menu screen for workflow selection"""
    
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("1", "delivery", "Delivery Pipeline"),
        Binding("2", "regression", "Regression Testing"),
        Binding("3", "maintenance", "Maintenance"),
        Binding("4", "custom", "Custom Workflow"),
        Binding("s", "status", "View Status"),
        Binding("h", "history", "View History"),
    ]
    
    def __init__(self, coordinator: OpsCoordinatorAgent):
        super().__init__()
        self.coordinator = coordinator
    
    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Label("🤖 AI Multi-Agent Development Platform", id="app-title"),
            Static("Phase 2A: Developer UX Interface\n", id="subtitle"),
            ListView(
                ListItem(Label("1️⃣  Delivery Pipeline - Plan → Execute → QA → Report")),
                ListItem(Label("2️⃣  Regression Testing - QA Failures → Reproduce → Feedback")),
                ListItem(Label("3️⃣  Maintenance - Health Checks → Scans → Quality")),
                ListItem(Label("4️⃣  Custom Workflow - User-defined commands")),
                ListItem(Label("📊 View Status - Check active workflows")),
                ListItem(Label("📜 View History - See workflow history")),
            ),
            Static("\nPress number key to select workflow, 's' for status, 'h' for history, 'q' to quit", id="help-text"),
            id="menu-container"
        )
        yield Footer()
    
    def action_delivery(self) -> None:
        """Start Delivery Pipeline workflow"""
        self.app.push_screen(WorkflowScreen(WorkflowType.DELIVERY_PIPELINE, self.coordinator))
    
    def action_regression(self) -> None:
        """Start Regression Testing workflow"""
        self.app.push_screen(WorkflowScreen(WorkflowType.REGRESSION, self.coordinator))
    
    def action_maintenance(self) -> None:
        """Start Maintenance workflow"""
        self.app.push_screen(WorkflowScreen(WorkflowType.MAINTENANCE, self.coordinator))
    
    def action_custom(self) -> None:
        """Start Custom workflow"""
        self.app.push_screen(WorkflowScreen(WorkflowType.CUSTOM, self.coordinator))
    
    def action_status(self) -> None:
        """View workflow status"""
        self.app.push_screen(StatusScreen(self.coordinator))
    
    def action_history(self) -> None:
        """View workflow history"""
        self.app.push_screen(HistoryScreen(self.coordinator))


class StatusScreen(Screen):
    """Screen for viewing active workflow status"""
    
    BINDINGS = [
        Binding("escape", "back", "Back"),
        Binding("r", "refresh", "Refresh"),
    ]
    
    def __init__(self, coordinator: OpsCoordinatorAgent):
        super().__init__()
        self.coordinator = coordinator
    
    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Label("📊 Active Workflows Status", id="status-title"),
            Static(self._get_status_display(), id="status-content"),
            Button("Refresh", id="refresh-btn"),
            id="status-container"
        )
        yield Footer()
    
    def _get_status_display(self) -> str:
        """Get formatted status display"""
        try:
            result = self.coordinator.execute({"action": "list_workflows"})
            workflows = result.get("active_workflows", [])
            
            if not workflows:
                return "\n✨ No active workflows\n"
            
            output = f"\n🔄 Active Workflows ({len(workflows)}):\n\n"
            for wf in workflows:
                wf_id = wf.get("workflow_id", "Unknown")
                wf_type = wf.get("workflow_type", "Unknown")
                status = wf.get("status", "unknown")
                started_at = wf.get("started_at", "")
                
                status_icon = {
                    "running": "🔄",
                    "completed": "✅",
                    "failed": "❌",
                    "paused": "⏸️"
                }.get(status, "❓")
                
                output += f"{status_icon} {wf_id[:8]}... - {wf_type}\n"
                output += f"   Status: {status}\n"
                output += f"   Started: {started_at}\n\n"
            
            return output
        
        except Exception as e:
            logger.error(f"Error getting status: {e}", exc_info=True)
            return f"\n❌ Error: {str(e)}\n"
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press"""
        if event.button.id == "refresh-btn":
            self.action_refresh()
    
    def action_refresh(self) -> None:
        """Refresh status display"""
        content_widget = self.query_one("#status-content", Static)
        content_widget.update(self._get_status_display())
    
    def action_back(self) -> None:
        """Go back to main menu"""
        self.app.pop_screen()


class HistoryScreen(Screen):
    """Screen for viewing workflow history"""
    
    BINDINGS = [
        Binding("escape", "back", "Back"),
    ]
    
    def __init__(self, coordinator: OpsCoordinatorAgent):
        super().__init__()
        self.coordinator = coordinator
    
    def compose(self) -> ComposeResult:
        yield Header()
        yield Container(
            Label("📜 Workflow History", id="history-title"),
            Static(self._get_history_display(), id="history-content"),
            id="history-container"
        )
        yield Footer()
    
    def _get_history_display(self) -> str:
        """Get formatted history display with persistent state"""
        try:
            # Get history from coordinator's persistent cache
            history = self.coordinator.workflow_history
            
            if not history:
                # Check if there's cached history
                cached_history = self.coordinator.cache.cache_get(
                    f"ops_workflow_history_{self.coordinator.agent_id}"
                )
                if cached_history:
                    history = cached_history
                else:
                    return "\n✨ No workflow history\n"
            
            output = f"\n📜 Recent Workflows (Last {len(history)}):\n\n"
            for wf in history[-10:]:  # Show last 10
                wf_id = wf.get("workflow_id", "Unknown")
                wf_type = wf.get("workflow_type", "Unknown")
                status = wf.get("final_status", wf.get("status", "unknown"))
                started_at = wf.get("started_at", "")
                completed_at = wf.get("completed_at", "")
                
                status_icon = {
                    "completed": "✅",
                    "failed": "❌",
                    "cancelled": "🚫",
                    "running": "🔄",
                    "pending": "⏳"
                }.get(status, "❓")
                
                output += f"{status_icon} {wf_id[:8]}... - {wf_type}\n"
                output += f"   Status: {status}\n"
                output += f"   Started: {started_at}\n"
                if completed_at:
                    output += f"   Completed: {completed_at}\n"
                output += "\n"
            
            return output
        
        except Exception as e:
            logger.error(f"Error getting history: {e}", exc_info=True)
            return f"\n❌ Error: {str(e)}\n"
    
    def action_back(self) -> None:
        """Go back to main menu"""
        self.app.pop_screen()


class DeveloperCLI(App):
    """Main Developer Platform CLI/TUI Application"""
    
    CSS = """
    #app-title {
        text-align: center;
        text-style: bold;
        color: #00ff00;
        padding: 1;
    }
    
    #subtitle {
        text-align: center;
        color: #888888;
    }
    
    #menu-container {
        padding: 2;
    }
    
    #workflow-title {
        text-style: bold;
        color: #00aaff;
        padding: 1;
    }
    
    #workflow-description {
        color: #cccccc;
        padding: 1;
    }
    
    #workflow-container {
        padding: 2;
    }
    
    #status-title, #history-title {
        text-style: bold;
        color: #ffaa00;
        padding: 1;
    }
    
    #help-text {
        text-align: center;
        color: #666666;
        padding: 1;
    }
    
    Button {
        margin: 1;
    }
    """
    
    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
    ]
    
    def __init__(self):
        super().__init__()
        self.coordinator = OpsCoordinatorAgent()
    
    def on_mount(self) -> None:
        """Initialize the app"""
        self.title = "AI Multi-Agent Development Platform"
        self.sub_title = "Phase 2A: Developer UX"
        self.push_screen(MainMenuScreen(self.coordinator))
    
    async def action_quit(self) -> None:
        """Quit the application"""
        self.exit()


def run_cli():
    """Run the CLI/TUI application"""
    app = DeveloperCLI()
    app.run()


def run_simple_cli():
    """Run simple Rich-based CLI (non-interactive)"""
    console = Console()
    coordinator = OpsCoordinatorAgent()
    
    console.print(Panel.fit(
        "[bold cyan]AI Multi-Agent Development Platform[/bold cyan]\n"
        "[dim]Phase 2A: Developer UX Interface[/dim]",
        border_style="cyan"
    ))
    
    console.print("\n[bold]Available Workflows:[/bold]\n")
    
    workflows = [
        ("1", "Delivery Pipeline", "Plan → Execute → QA → Report"),
        ("2", "Regression Testing", "QA Failures → Reproduce → Feedback"),
        ("3", "Maintenance", "Health Checks → Scans → Quality"),
        ("4", "Custom Workflow", "User-defined commands"),
    ]
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim", width=3)
    table.add_column("Workflow", style="cyan")
    table.add_column("Description", style="dim")
    
    for num, name, desc in workflows:
        table.add_row(num, name, desc)
    
    console.print(table)
    
    console.print("\n[bold]Active Workflows:[/bold]")
    result = coordinator.list_workflows()
    active = result.get("active_workflows", [])
    
    if active:
        for wf in active:
            console.print(f"  • {wf.get('workflow_id')} - {wf.get('workflow_type')} - {wf.get('status')}")
    else:
        console.print("  [dim]No active workflows[/dim]")
    
    console.print("\n[bold]Recent History:[/bold]")
    history = coordinator.workflow_history[-5:]
    
    if history:
        for wf in history:
            status_icon = "✅" if wf.get("final_status") == "completed" else "❌"
            console.print(f"  {status_icon} {wf.get('workflow_type')} - {wf.get('final_status')}")
    else:
        console.print("  [dim]No workflow history[/dim]")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--simple":
        run_simple_cli()
    else:
        run_cli()
