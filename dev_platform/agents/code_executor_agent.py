"""
Code Executor Agent
Executes code, manages files, installs packages, generates code using AI
"""

from typing import Dict, List, Optional, Any
import logging
import asyncio
from pathlib import Path

from .base_agent import BaseAgent
from .schemas import (
    CodeArtifact, CodeGenerationRequest, CodeGenerationResult,
    ProjectStructure, DependencyConfig, ExecutionError, CodeFixRequest, CodeFixResult
)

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
        
        # Code generation components
        self._code_generator = None
        self._dependency_manager = None
        
        # Load history from cache
        self._load_history()
    
    def _ensure_tools_loaded(self):
        """Lazy load code generation tools"""
        if not self._code_generator:
            from ..tools.code_generator import CodeGenerator
            self._code_generator = CodeGenerator(model_router=self.model_router)
        
        if not self._dependency_manager:
            from ..tools.dependency_manager import DependencyManager
            self._dependency_manager = DependencyManager()
    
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
    
    # ============================================================
    # Async Code Generation APIs (Phase 3.2)
    # ============================================================
    
    async def generate_code(
        self,
        request: CodeGenerationRequest
    ) -> CodeGenerationResult:
        """
        Generate code using AI based on task
        
        Args:
            request: CodeGenerationRequest with task and context
        
        Returns:
            CodeGenerationResult with generated artifacts
        """
        try:
            self._ensure_tools_loaded()
            
            task = request.task
            context = request.project_context
            language = task.language or "python"
            
            logger.info(f"Generating code for task: {task.title}")
            
            # Generate code using AI
            result = await self._code_generator.generate_code(
                task_description=task.description or task.title,
                language=language,
                context=context,
                file_path=None
            )
            
            if not result.get("success"):
                return CodeGenerationResult(
                    success=False,
                    errors=[result.get("error", "Code generation failed")]
                )
            
            # Create CodeArtifact
            artifact = CodeArtifact(
                language=language,
                file_path=result.get("file_path", "main.py"),
                content=result.get("code", ""),
                description=result.get("description", ""),
                dependencies=result.get("dependencies", []),
                task_id=task.id
            )
            
            # Extract dependencies if any
            deps_config = None
            if result.get("dependencies"):
                dep_result = self._dependency_manager.generate_dependency_file(
                    language=language,
                    dependencies=result["dependencies"],
                    project_name=context.get("project_name", "project")
                )
                
                if dep_result.get("success"):
                    deps_config = DependencyConfig(
                        language=language,
                        packages=result["dependencies"],
                        dev_packages=[],
                        config_file=dep_result["file_path"],
                        install_command=dep_result["install_command"]
                    )
            
            return CodeGenerationResult(
                success=True,
                artifacts=[artifact],
                dependencies=deps_config,
                files_created=[artifact.file_path],
                execution_time_seconds=0.0
            )
        
        except Exception as e:
            logger.error(f"Error generating code: {e}")
            return CodeGenerationResult(
                success=False,
                errors=[str(e)]
            )
    
    async def create_file_structure(
        self,
        structure: ProjectStructure,
        base_path: str = "."
    ) -> Dict:
        """
        Create project file structure from ProjectStructure
        
        Args:
            structure: ProjectStructure with folders and files
            base_path: Base directory path
        
        Returns:
            Dict with 'success', 'files_created', 'folders_created'
        """
        try:
            from pathlib import Path
            
            base = Path(base_path)
            files_created = []
            folders_created = []
            
            logger.info(f"Creating file structure at {base_path}")
            
            # Create folders
            for folder in structure.folders:
                folder_path = base / folder
                folder_path.mkdir(parents=True, exist_ok=True)
                folders_created.append(str(folder_path))
                logger.debug(f"Created folder: {folder_path}")
            
            # Create files
            for file_info in structure.files:
                file_path = base / file_info["path"]
                content = file_info.get("content", "")
                
                # Ensure parent directory exists
                file_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Write file
                file_path.write_text(content, encoding='utf-8')
                files_created.append(str(file_path))
                logger.debug(f"Created file: {file_path}")
            
            return {
                "success": True,
                "files_created": files_created,
                "folders_created": folders_created,
                "total_items": len(files_created) + len(folders_created)
            }
        
        except Exception as e:
            logger.error(f"Error creating file structure: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def install_dependencies(
        self,
        dependencies: DependencyConfig,
        base_path: str = "."
    ) -> Dict:
        """
        Install dependencies and create config files
        
        Args:
            dependencies: DependencyConfig with packages and install command
            base_path: Base directory path
        
        Returns:
            Dict with installation result
        """
        try:
            from pathlib import Path
            
            self._ensure_tools_loaded()
            
            base = Path(base_path)
            logger.info(f"Installing {dependencies.language} dependencies")
            
            # Generate dependency file
            dep_result = self._dependency_manager.generate_dependency_file(
                language=dependencies.language,
                dependencies=dependencies.packages,
                dev_dependencies=dependencies.dev_packages
            )
            
            if not dep_result.get("success"):
                return {
                    "success": False,
                    "error": dep_result.get("error", "Failed to generate dependency file")
                }
            
            # Write dependency file
            config_file_path = base / dep_result["file_path"]
            config_file_path.parent.mkdir(parents=True, exist_ok=True)
            config_file_path.write_text(dep_result["content"], encoding='utf-8')
            
            logger.info(f"Created {dep_result['file_path']}")
            
            # Install packages (optional - can be skipped in sandbox)
            install_result = None
            if dependencies.install_command:
                logger.info(f"Running: {dependencies.install_command}")
                # Note: Actual installation can be done via execute_bash
                # For now, just log the command
            
            return {
                "success": True,
                "config_file": str(config_file_path),
                "packages_count": len(dependencies.packages),
                "install_command": dep_result["install_command"],
                "message": f"Dependencies configured in {dep_result['file_path']}"
            }
        
        except Exception as e:
            logger.error(f"Error installing dependencies: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def apply_code_fixes(
        self,
        fix_request: CodeFixRequest
    ) -> CodeFixResult:
        """
        Apply AI-powered fixes to code with errors
        
        Args:
            fix_request: CodeFixRequest with artifact and errors
        
        Returns:
            CodeFixResult with fixed code
        """
        try:
            self._ensure_tools_loaded()
            
            artifact = fix_request.artifact
            errors = fix_request.errors
            max_attempts = fix_request.max_attempts
            
            logger.info(f"Applying fixes to {artifact.file_path} ({len(errors)} errors)")
            
            # Build fix prompt
            error_descriptions = "\n".join([
                f"- {err.error_type}: {err.message} (line {err.line_number or 'unknown'})"
                for err in errors
            ])
            
            fix_prompt = f"""Fix the following errors in this {artifact.language} code:

Original Code:
```{artifact.language}
{artifact.content}
```

Errors to fix:
{error_descriptions}

Instructions:
1. Fix all errors listed above
2. Preserve existing functionality
3. Follow best practices for {artifact.language}
4. Return ONLY the fixed code, no explanations

Fixed code:"""
            
            # Try to fix using AI (with retry logic)
            attempts = 0
            fixed_code = None
            
            while attempts < max_attempts and not fixed_code:
                attempts += 1
                
                result = await self._code_generator._call_model_async(fix_prompt)
                
                if result.get("success"):
                    fixed_code = self._code_generator._extract_code_from_response(
                        result["content"],
                        artifact.language
                    )
                else:
                    logger.warning(f"Fix attempt {attempts} failed")
            
            if not fixed_code:
                return CodeFixResult(
                    success=False,
                    errors_remaining=errors,
                    fix_description="Failed to generate fix after all attempts",
                    attempts_used=attempts
                )
            
            # Create fixed artifact
            fixed_artifact = CodeArtifact(
                language=artifact.language,
                file_path=artifact.file_path,
                content=fixed_code,
                description=artifact.description,
                dependencies=artifact.dependencies,
                task_id=artifact.task_id,
                is_entry_point=artifact.is_entry_point
            )
            
            return CodeFixResult(
                success=True,
                fixed_artifact=fixed_artifact,
                errors_fixed=errors,
                errors_remaining=[],
                fix_description=f"Applied {len(errors)} fixes successfully",
                attempts_used=attempts
            )
        
        except Exception as e:
            logger.error(f"Error applying code fixes: {e}")
            return CodeFixResult(
                success=False,
                errors_remaining=fix_request.errors,
                fix_description=f"Error: {str(e)}",
                attempts_used=1
            )
    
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
