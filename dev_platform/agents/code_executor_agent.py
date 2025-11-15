"""
Code Executor Agent
Executes code, manages files, installs packages
"""

from typing import Dict, List, Optional, Any
import logging
from pathlib import Path

from .base_agent import BaseAgent

logger = logging.getLogger(__name__)


class CodeExecutorAgent(BaseAgent):
    """
    Code Executor Agent
    
    Responsibilities:
    - Execute Python and Bash code
    - Read/Write/Delete files
    - Install and manage packages
    - Track execution history
    - Provide execution context
    """
    
    def __init__(self):
        super().__init__(
            agent_id="code_executor",
            name="Code Executor Agent",
            description="Executes code and manages files/packages",
            permission_level="execute"
        )
        
        # Execution history
        self.execution_history: List[Dict] = []
        
        # Load history from cache
        self._load_history()
    
    def _load_history(self):
        """Load execution history from cache"""
        history = self.cache.cache_get(f"executor_history_{self.agent_id}")
        if history:
            self.execution_history = history[-100:]  # Keep last 100
    
    def _save_history(self):
        """Save execution history to cache"""
        self.cache.cache_set(
            f"executor_history_{self.agent_id}",
            self.execution_history[-100:],
            expire=86400
        )
    
    def _add_to_history(self, entry: Dict):
        """Add entry to execution history"""
        self.execution_history.append(entry)
        self._save_history()
    
    def execute(self, request: Dict) -> Dict:
        """
        Execute code executor request
        
        Args:
            request: Dict with:
                - action: "execute_python", "execute_bash", "file_operation", "install_package"
                - Additional action-specific parameters
        
        Returns:
            Dict with 'success', 'result', and optional 'error'
        """
        try:
            action = request.get("action")
            
            if not action:
                return {
                    "success": False,
                    "error": "No action specified. Valid actions: execute_python, execute_bash, file_operation, install_package"
                }
            
            # Route to appropriate handler
            if action == "execute_python":
                return self.execute_python_code(request)
            elif action == "execute_bash":
                return self.execute_bash_command(request)
            elif action == "file_operation":
                return self.file_operation(request)
            elif action == "install_package":
                return self.install_package(request)
            else:
                return {
                    "success": False,
                    "error": f"Unknown action: {action}"
                }
        
        except Exception as e:
            logger.error(f"Error in CodeExecutorAgent.execute: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def execute_python_code(self, request: Dict) -> Dict:
        """
        Execute Python code
        
        Args:
            request: Dict with 'code' and optional 'timeout'
        
        Returns:
            Execution result
        """
        code = request.get("code")
        timeout = request.get("timeout")
        
        if not code:
            return {"success": False, "error": "No code provided"}
        
        logger.info(f"Executing Python code ({len(code)} chars)")
        
        # Call execute_python tool
        result = self.call_tool(
            "execute_python",
            kwargs={"code": code, "timeout": timeout}
        )
        
        # Add to history
        self._add_to_history({
            "action": "execute_python",
            "code_length": len(code),
            "success": result.get("success"),
            "timestamp": self._get_timestamp()
        })
        
        return result
    
    def execute_bash_command(self, request: Dict) -> Dict:
        """
        Execute bash command
        
        Args:
            request: Dict with 'command', optional 'timeout', 'cwd'
        
        Returns:
            Execution result
        """
        command = request.get("command")
        timeout = request.get("timeout")
        cwd = request.get("cwd")
        
        if not command:
            return {"success": False, "error": "No command provided"}
        
        logger.info(f"Executing bash: {command[:100]}")
        
        # Call execute_bash tool
        result = self.call_tool(
            "execute_bash",
            kwargs={
                "command": command,
                "timeout": timeout,
                "cwd": cwd
            }
        )
        
        # Add to history
        self._add_to_history({
            "action": "execute_bash",
            "command": command[:100],
            "success": result.get("success"),
            "timestamp": self._get_timestamp()
        })
        
        return result
    
    def file_operation(self, request: Dict) -> Dict:
        """
        Perform file operation
        
        Args:
            request: Dict with:
                - operation: "read", "write", "list", "delete"
                - path: File/directory path
                - Additional operation-specific params
        
        Returns:
            Operation result
        """
        operation = request.get("operation")
        path = request.get("path")
        
        if not operation:
            return {"success": False, "error": "No operation specified"}
        
        if not path and operation != "list":
            return {"success": False, "error": "No path provided"}
        
        logger.info(f"File operation: {operation} on {path}")
        
        # Route to appropriate file tool
        if operation == "read":
            result = self.call_tool("read_file", kwargs={"path": path})
        
        elif operation == "write":
            content = request.get("content", "")
            create_dirs = request.get("create_dirs", True)
            result = self.call_tool(
                "write_file",
                kwargs={
                    "path": path,
                    "content": content,
                    "create_dirs": create_dirs
                }
            )
        
        elif operation == "list":
            directory = path or "."
            recursive = request.get("recursive", False)
            pattern = request.get("pattern")
            result = self.call_tool(
                "list_files",
                kwargs={
                    "directory": directory,
                    "recursive": recursive,
                    "pattern": pattern
                }
            )
        
        elif operation == "delete":
            result = self.call_tool("delete_file", kwargs={"path": path})
        
        else:
            return {
                "success": False,
                "error": f"Unknown file operation: {operation}"
            }
        
        # Add to history
        self._add_to_history({
            "action": f"file_{operation}",
            "path": path,
            "success": result.get("success"),
            "timestamp": self._get_timestamp()
        })
        
        return result
    
    def install_package(self, request: Dict) -> Dict:
        """
        Install package(s)
        
        Args:
            request: Dict with:
                - language: "python", "node", etc
                - packages: List of package names
                - save: Save to requirements/package.json
        
        Returns:
            Installation result
        """
        language = request.get("language")
        packages = request.get("packages", [])
        save = request.get("save", True)
        
        if not language:
            return {"success": False, "error": "No language specified"}
        
        if not packages:
            return {"success": False, "error": "No packages specified"}
        
        logger.info(f"Installing {len(packages)} {language} packages")
        
        # Call install_package tool
        result = self.call_tool(
            "install_package",
            kwargs={
                "language": language,
                "packages": packages,
                "save": save
            }
        )
        
        # Add to history
        self._add_to_history({
            "action": "install_package",
            "language": language,
            "packages": packages,
            "success": result.get("success"),
            "timestamp": self._get_timestamp()
        })
        
        return result
    
    def get_execution_history(self, limit: int = 20) -> List[Dict]:
        """
        Get recent execution history
        
        Args:
            limit: Number of recent entries
        
        Returns:
            List of execution history entries
        """
        return self.execution_history[-limit:]
    
    def clear_history(self):
        """Clear execution history"""
        self.execution_history = []
        self._save_history()
        logger.info("Execution history cleared")
    
    def _get_timestamp(self) -> str:
        """Get current timestamp"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def get_status(self) -> Dict:
        """
        Get current status
        
        Returns:
            Dict with agent status and stats
        """
        total_executions = len(self.execution_history)
        successful = sum(1 for e in self.execution_history if e.get("success"))
        failed = total_executions - successful
        
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "state": self.state,
            "permission_level": self.permission_level,
            "stats": {
                "total_executions": total_executions,
                "successful": successful,
                "failed": failed,
                "success_rate": f"{(successful/total_executions*100):.1f}%" if total_executions > 0 else "N/A"
            },
            "recent_history": self.get_execution_history(5)
        }
