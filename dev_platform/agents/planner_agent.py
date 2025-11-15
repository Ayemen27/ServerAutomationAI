"""
Planner Agent
Plans and decomposes user requests into actionable tasks
"""

from typing import Dict, List, Optional
import json
import logging
from pydantic import ValidationError

from .base_agent import BaseAgent
from .schemas import (
    Plan,
    Task,
    TaskComplexity,
    ProjectStructure,
    ResourceEstimate,
    ProjectPlan
)

logger = logging.getLogger(__name__)


class PlannerAgent(BaseAgent):
    """
    Planner Agent
    
    Responsibilities:
    - Understand user requests
    - Decompose into actionable tasks
    - Create execution plans
    - Provide project structure recommendations
    """
    
    def __init__(self):
        super().__init__(
            agent_id="planner",
            name="Planner Agent",
            description="Plans and decomposes user requests into tasks",
            permission_level="basic"
        )
        
        # Maximum number of recovery attempts
        self.max_recovery_attempts = 2
        
        self.system_prompt = """You are a Planner Agent in an AI development platform.
Your job is to:
1. Understand user requests for software projects
2. Decompose them into clear, actionable tasks
3. Suggest project structure and technologies
4. Create step-by-step execution plans

CRITICAL: You MUST respond with VALID JSON only. No extra text before or after.

Required JSON format:
{
  "understanding": "Clear summary of what user wants (min 10 characters)",
  "project_type": "Type of project: web, api, cli, script, data, mobile, desktop, or other",
  "technologies": ["list", "of", "technologies"],
  "tasks": [
    {"id": 1, "title": "Task title", "description": "Detailed description", "dependencies": []},
    {"id": 2, "title": "Second task", "description": "Details", "dependencies": [1]}
  ],
  "structure": {
    "files": ["file/paths/to/create.ext"],
    "folders": ["folder/paths/to/create"]
  },
  "next_steps": ["Immediate action 1", "Immediate action 2"]
}

VALIDATION RULES:
- understanding: minimum 10 characters
- project_type: must be one of: web, api, cli, script, data, mobile, desktop, other
- tasks: minimum 1 task required
- Each task MUST have: id (number >= 1), title (not empty), description (not empty), dependencies (array of task IDs)
- Task dependencies must reference existing task IDs
- Task IDs must be unique
- structure: files and folders are optional arrays of strings

Respond with ONLY the JSON object. No markdown code blocks, no explanations."""
    
    def execute(self, request: Dict) -> Dict:
        """
        Execute planning
        
        Args:
            request: Dict with 'user_request' (str)
        
        Returns:
            Dict with 'success', 'plan', and optional 'error'
        """
        try:
            user_request = request.get("user_request", "")
            
            if not user_request:
                return {
                    "success": False,
                    "error": "No user request provided"
                }
            
            logger.info(f"Planning for: {user_request[:100]}...")
            
            # Create task
            task_id = self.create_task(
                task_description=f"Plan: {user_request[:50]}",
                metadata={"request": user_request}
            )
            
            # Update task status
            self.update_task(task_id, "in_progress")
            
            # Ask model for plan
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_request}
            ]
            
            model_response = self.ask_model(
                messages=messages,
                temperature=0.3,  # Lower temperature for more consistent planning
                use_cache=True
            )
            
            if not model_response.get("content"):
                self.update_task(task_id, "failed", "Model returned empty response")
                return {
                    "success": False,
                    "error": "Model returned empty response"
                }
            
            # Parse and validate plan with recovery attempts
            validated_plan, parsing_errors = self._parse_and_validate_with_recovery(
                model_response["content"],
                user_request,
                attempt=0
            )
            
            if not validated_plan:
                # All parsing attempts failed
                logger.error(f"Failed to generate valid plan after {self.max_recovery_attempts + 1} attempts")
                logger.error(f"Parsing errors: {parsing_errors}")
                
                self.update_task(task_id, "failed", f"Failed to parse plan: {parsing_errors[-1] if parsing_errors else 'Unknown error'}")
                
                return {
                    "success": False,
                    "error": f"Failed to generate valid plan: {parsing_errors[-1] if parsing_errors else 'Unknown error'}",
                    "parsing_errors": parsing_errors,
                    "raw_response": model_response["content"]
                }
            
            # Update task
            self.update_task(
                task_id,
                "completed",
                result=json.dumps(validated_plan, indent=2)
            )
            
            return {
                "success": True,
                "plan": validated_plan,
                "task_id": task_id,
                "model": model_response.get("model"),
                "tokens_used": model_response.get("tokens_used", 0)
            }
        
        except Exception as e:
            logger.error(f"Planning error: {e}")
            if self.current_task:
                self.update_task(self.current_task, "failed", str(e))
            
            return {
                "success": False,
                "error": str(e)
            }
    
    def _parse_and_validate_with_recovery(
        self,
        content: str,
        user_request: str,
        attempt: int = 0
    ) -> tuple[Optional[Dict], List[str]]:
        """
        Parse and validate plan with recovery attempts
        
        Returns:
            Tuple of (validated_plan_dict, list_of_errors)
        """
        errors = []
        
        try:
            # Parse JSON
            plan_dict = self._parse_plan(content)
            
            # Validate with Pydantic
            plan = Plan(**plan_dict)
            
            # Convert back to dict for compatibility
            validated_dict = plan.model_dump()
            
            logger.info(f"✓ Plan validated successfully (attempt {attempt + 1})")
            logger.debug(f"Plan details: {validated_dict.get('understanding', '')}")
            logger.debug(f"Tasks count: {len(validated_dict.get('tasks', []))}")
            
            return validated_dict, errors
        
        except json.JSONDecodeError as e:
            error_msg = f"JSON parsing error: {str(e)}"
            errors.append(error_msg)
            logger.warning(f"✗ {error_msg} (attempt {attempt + 1})")
            logger.debug(f"Content that failed: {content[:200]}...")
        
        except ValidationError as e:
            error_msg = f"Schema validation error: {str(e)}"
            errors.append(error_msg)
            logger.warning(f"✗ {error_msg} (attempt {attempt + 1})")
            logger.debug(f"Validation errors: {e.errors()}")
        
        except Exception as e:
            error_msg = f"Unexpected parsing error: {str(e)}"
            errors.append(error_msg)
            logger.error(f"✗ {error_msg} (attempt {attempt + 1})")
        
        # If we haven't exhausted recovery attempts, try again with repair prompt
        if attempt < self.max_recovery_attempts:
            logger.info(f"Attempting recovery (attempt {attempt + 2}/{self.max_recovery_attempts + 1})...")
            
            recovery_content = self._attempt_recovery(
                content,
                user_request,
                errors[-1],
                attempt
            )
            
            if recovery_content:
                # Recursive retry with recovered content
                recovered_plan, recovery_errors = self._parse_and_validate_with_recovery(
                    recovery_content,
                    user_request,
                    attempt + 1
                )
                
                errors.extend(recovery_errors)
                return recovered_plan, errors
        
        # All attempts failed - try fallback to text extraction
        logger.warning("All recovery attempts failed, using fallback text extraction")
        fallback_plan = self._fallback_text_extraction(content, user_request)
        
        return fallback_plan, errors
    
    def _attempt_recovery(
        self,
        failed_content: str,
        user_request: str,
        error_message: str,
        attempt: int
    ) -> Optional[str]:
        """
        Attempt to recover from parsing failure with a repair prompt
        
        Returns recovered content or None
        """
        recovery_prompt = f"""The previous response had an error: {error_message}

Original user request: {user_request}

Previous (invalid) response:
{failed_content[:500]}...

Please provide a CORRECTED response that follows ALL validation rules:
1. Valid JSON format (no markdown code blocks)
2. All required fields present
3. understanding: minimum 10 characters
4. project_type: one of [web, api, cli, script, data, mobile, desktop, other]
5. tasks: at least 1 task with id, title, description, dependencies
6. All task IDs must be unique and dependencies must reference existing tasks

Respond with ONLY the corrected JSON object:"""
        
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "assistant", "content": failed_content[:1000]},  # Show what failed
            {"role": "user", "content": recovery_prompt}
        ]
        
        try:
            response = self.ask_model(
                messages=messages,
                temperature=0.2,  # Lower temperature for more deterministic correction
                use_cache=False  # Don't cache recovery attempts
            )
            
            recovered_content = response.get("content", "")
            if recovered_content:
                logger.info("✓ Recovery prompt generated new response")
                return recovered_content
        
        except Exception as e:
            logger.error(f"Recovery attempt failed: {e}")
        
        return None
    
    def _parse_plan(self, content: str) -> Dict:
        """Parse JSON plan from model response"""
        # Try to extract JSON from markdown code blocks
        if "```json" in content:
            json_start = content.find("```json") + 7
            json_end = content.find("```", json_start)
            content = content[json_start:json_end].strip()
        elif "```" in content:
            json_start = content.find("```") + 3
            json_end = content.find("```", json_start)
            content = content[json_start:json_end].strip()
        
        # Parse JSON
        plan = json.loads(content)
        
        return plan
    
    def _fallback_text_extraction(self, text: str, user_request: str) -> Optional[Dict]:
        """
        Fallback: Extract a basic plan from plain text when all parsing fails
        
        Returns a minimal valid plan structure
        """
        logger.info("Using fallback text extraction for plan generation")
        
        tasks = self._extract_tasks_from_text(text)
        
        # Create minimal valid plan
        fallback_plan = {
            "understanding": f"Project planning based on: {user_request[:100]}",
            "project_type": "other",
            "technologies": [],
            "tasks": tasks if tasks else [
                {
                    "id": 1,
                    "title": "Execute project",
                    "description": text[:200] if text else user_request,
                    "dependencies": []
                }
            ],
            "structure": {
                "files": [],
                "folders": []
            },
            "next_steps": ["Review and refine the plan", "Begin implementation"]
        }
        
        logger.warning(f"Fallback plan generated with {len(fallback_plan['tasks'])} tasks")
        
        return fallback_plan
    
    def _extract_tasks_from_text(self, text: str) -> List[Dict]:
        """Extract tasks from plain text response"""
        tasks = []
        lines = text.split("\n")
        
        task_id = 1
        for line in lines:
            line = line.strip()
            
            # Look for numbered lists
            if line and (line[0].isdigit() or line.startswith("-") or line.startswith("*")):
                # Clean up line
                task_title = line.lstrip("0123456789.-* ").strip()
                
                if task_title:
                    tasks.append({
                        "id": task_id,
                        "title": task_title,
                        "description": task_title,
                        "dependencies": []
                    })
                    task_id += 1
        
        return tasks
    
    def analyze_request(self, user_request: str) -> Dict:
        """
        Quick analysis of user request without full planning
        
        Args:
            user_request: User's request
        
        Returns:
            Dict with request classification
        """
        messages = [
            {
                "role": "system",
                "content": "Classify this request in one word: web, api, cli, script, data, or other"
            },
            {"role": "user", "content": user_request}
        ]
        
        response = self.ask_model(messages, temperature=0.1, use_cache=True)
        project_type = response.get("content", "other").strip().lower()
        
        return {
            "project_type": project_type,
            "complexity": "simple" if len(user_request.split()) < 20 else "complex"
        }
    
    # ========== Extended Planning Methods (Phase 3) ==========
    
    def estimate_resources(self, tasks: List[Task]) -> ResourceEstimate:
        """
        تقدير الموارد المطلوبة بناءً على المهام
        
        Args:
            tasks: قائمة المهام
        
        Returns:
            تقدير الموارد
        """
        # Calculate total hours
        total_hours = sum(task.estimated_hours or 2.0 for task in tasks)
        
        # Complexity breakdown
        complexity_breakdown = {}
        for task in tasks:
            complexity = task.complexity.value if task.complexity else 'moderate'
            complexity_breakdown[complexity] = complexity_breakdown.get(complexity, 0) + 1
        
        # Calculate critical path (simplified - just longest dependency chain)
        critical_path = self._calculate_critical_path(tasks)
        
        # Estimate completion days (8h/day)
        completion_days = total_hours / 8.0
        
        # Recommend team size based on complexity
        complex_count = complexity_breakdown.get('complex', 0) + complexity_breakdown.get('very_complex', 0)
        team_size = min(1 + (complex_count // 3), 5)
        
        return ResourceEstimate(
            total_estimated_hours=total_hours,
            estimated_completion_days=completion_days,
            complexity_breakdown=complexity_breakdown,
            total_tasks=len(tasks),
            critical_path_hours=critical_path,
            recommended_team_size=team_size
        )
    
    def _calculate_critical_path(self, tasks: List[Task]) -> float:
        """Calculate critical path (longest dependency chain) in hours"""
        task_map = {task.id: task for task in tasks}
        
        def get_path_hours(task_id: int, visited: set) -> float:
            if task_id in visited:
                return 0
            
            task = task_map.get(task_id)
            if not task:
                return 0
            
            visited.add(task_id)
            task_hours = task.estimated_hours or 2.0
            
            if not task.dependencies:
                return task_hours
            
            # Get max of dependency paths
            dep_hours = max(
                (get_path_hours(dep_id, visited.copy()) for dep_id in task.dependencies),
                default=0
            )
            
            return task_hours + dep_hours
        
        # Find max path across all tasks
        return max(
            (get_path_hours(task.id, set()) for task in tasks),
            default=0
        )
    
    def generate_project_structure(self, project_type: str, technologies: List[str]) -> ProjectStructure:
        """
        توليد هيكل الملفات والمجلدات بناءً على نوع المشروع
        
        Args:
            project_type: نوع المشروع
            technologies: التقنيات المستخدمة
        
        Returns:
            هيكل المشروع
        """
        # Base files for all projects
        files = ['README.md']
        folders = []
        
        # Project type specific structure
        if project_type == 'web':
            files.extend(['index.html', 'styles.css', 'script.js'])
            folders.extend(['assets', 'css', 'js'])
        elif project_type == 'api':
            files.extend(['main.py', 'requirements.txt', '.env.example'])
            folders.extend(['api', 'models', 'tests'])
        elif project_type == 'cli':
            files.extend(['main.py', 'requirements.txt'])
            folders.extend(['src', 'tests'])
        
        # Technology-specific additions
        if 'python' in [t.lower() for t in technologies]:
            if 'requirements.txt' not in files:
                files.append('requirements.txt')
            if 'tests' not in folders:
                folders.append('tests')
        
        if any(t.lower() in ['javascript', 'nodejs', 'react', 'vue'] for t in technologies):
            if 'package.json' not in files:
                files.append('package.json')
            if 'node_modules' not in folders:
                folders.append('node_modules')
        
        if 'react' in [t.lower() for t in technologies]:
            files.extend(['vite.config.js', 'index.html'])
            folders.extend(['src', 'public', 'src/components'])
        
        return ProjectStructure(
            files=list(set(files)),
            folders=list(set(folders))
        )


# Global instance
_planner_agent = None

def get_planner_agent() -> PlannerAgent:
    """Get global planner agent instance"""
    global _planner_agent
    if _planner_agent is None:
        _planner_agent = PlannerAgent()
    return _planner_agent
