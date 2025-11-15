"""
Pydantic Schemas for Agent Data Validation
"""

from typing import List, Dict, Optional
from pydantic import BaseModel, Field, field_validator


class Task(BaseModel):
    """Schema for a single task in the plan"""
    id: int = Field(..., ge=1, description="Task ID (must be >= 1)")
    title: str = Field(..., min_length=1, description="Task title")
    description: str = Field(..., min_length=1, description="Task description")
    dependencies: List[int] = Field(default_factory=list, description="List of task IDs this task depends on")
    
    @field_validator('dependencies')
    @classmethod
    def validate_dependencies(cls, v, info):
        """Ensure dependencies don't reference self"""
        task_id = info.data.get('id')
        if task_id and task_id in v:
            raise ValueError(f"Task cannot depend on itself (ID: {task_id})")
        return v


class ProjectStructure(BaseModel):
    """Schema for project file structure"""
    files: List[str] = Field(default_factory=list, description="List of files to create")
    folders: List[str] = Field(default_factory=list, description="List of folders to create")


class Plan(BaseModel):
    """Schema for a complete project plan"""
    understanding: str = Field(..., min_length=10, description="Summary of user's request")
    project_type: str = Field(..., description="Type of project (web, api, cli, etc)")
    technologies: List[str] = Field(default_factory=list, description="Technologies to use")
    tasks: List[Task] = Field(..., description="List of tasks to execute")
    structure: ProjectStructure = Field(default_factory=ProjectStructure, description="Project structure")
    next_steps: List[str] = Field(default_factory=list, description="Immediate next actions")
    
    @field_validator('tasks')
    @classmethod
    def validate_task_order(cls, v):
        """Validate task IDs are sequential and dependencies are valid"""
        if not v:
            raise ValueError("Plan must have at least one task")
        
        # Check for duplicate IDs
        task_ids = [task.id for task in v]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Duplicate task IDs found")
        
        # Check dependencies reference existing tasks
        for task in v:
            for dep_id in task.dependencies:
                if dep_id not in task_ids:
                    raise ValueError(f"Task {task.id} depends on non-existent task {dep_id}")
        
        return v
    
    @field_validator('project_type')
    @classmethod
    def validate_project_type(cls, v):
        """Normalize project type"""
        valid_types = ['web', 'api', 'cli', 'script', 'data', 'mobile', 'desktop', 'other']
        if v.lower() not in valid_types:
            return 'other'
        return v.lower()


class CodeExecutionRequest(BaseModel):
    """Schema for code execution request"""
    action: str = Field(..., description="Action: execute_python, execute_bash, file_operation, install_package")
    code: Optional[str] = Field(None, description="Python code to execute (for execute_python)")
    command: Optional[str] = Field(None, description="Bash command to execute (for execute_bash)")
    timeout: Optional[int] = Field(None, ge=1, le=600, description="Timeout in seconds (1-600)")
    cwd: Optional[str] = Field(None, description="Working directory for bash commands")
    
    @field_validator('action')
    @classmethod
    def validate_action(cls, v):
        """Validate action type"""
        valid_actions = ['execute_python', 'execute_bash', 'file_operation', 'install_package']
        if v not in valid_actions:
            raise ValueError(f"Invalid action. Must be one of: {', '.join(valid_actions)}")
        return v


class FileOperationRequest(BaseModel):
    """Schema for file operation request"""
    action: str = Field("file_operation", description="Must be 'file_operation'")
    operation: str = Field(..., description="Operation: read, write, list, delete")
    path: Optional[str] = Field(None, description="File/directory path")
    content: Optional[str] = Field(None, description="Content to write (for write operation)")
    create_dirs: bool = Field(True, description="Create parent directories if needed")
    recursive: bool = Field(False, description="Recursive listing (for list operation)")
    pattern: Optional[str] = Field(None, description="File pattern filter (for list operation)")
    
    @field_validator('operation')
    @classmethod
    def validate_operation(cls, v):
        """Validate file operation type"""
        valid_ops = ['read', 'write', 'list', 'delete']
        if v not in valid_ops:
            raise ValueError(f"Invalid operation. Must be one of: {', '.join(valid_ops)}")
        return v


class PackageInstallRequest(BaseModel):
    """Schema for package installation request"""
    action: str = Field("install_package", description="Must be 'install_package'")
    language: str = Field(..., description="Language: python, node, npm, pip")
    packages: List[str] = Field(..., min_length=1, description="List of packages to install")
    save: bool = Field(True, description="Save to requirements.txt/package.json")
    
    @field_validator('language')
    @classmethod
    def validate_language(cls, v):
        """Normalize language name"""
        language_map = {
            'py': 'python',
            'pip': 'python',
            'js': 'node',
            'javascript': 'node',
            'npm': 'node'
        }
        normalized = language_map.get(v.lower(), v.lower())
        if normalized not in ['python', 'node']:
            raise ValueError(f"Unsupported language: {v}. Supported: python, node")
        return normalized


class ExecutionResult(BaseModel):
    """Schema for execution result"""
    success: bool = Field(..., description="Whether execution succeeded")
    output: Optional[str] = Field(None, description="Standard output")
    error: Optional[str] = Field(None, description="Error message if any")
    returncode: Optional[int] = Field(None, description="Return code (for bash)")
    timestamp: Optional[str] = Field(None, description="Execution timestamp")
