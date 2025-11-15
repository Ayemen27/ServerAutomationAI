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
