"""
Planner Agent
Plans and decomposes user requests into actionable tasks
"""

from typing import Dict, List
import json
import logging

from .base_agent import BaseAgent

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
        
        self.system_prompt = """You are a Planner Agent in an AI development platform.
Your job is to:
1. Understand user requests for software projects
2. Decompose them into clear, actionable tasks
3. Suggest project structure and technologies
4. Create step-by-step execution plans

Respond in JSON format with:
{
  "understanding": "Summary of what user wants",
  "project_type": "Type of project (web, cli, api, etc)",
  "technologies": ["list", "of", "technologies"],
  "tasks": [
    {"id": 1, "title": "Task title", "description": "What to do", "dependencies": []},
    ...
  ],
  "structure": {
    "files": ["file paths to create"],
    "folders": ["folder structure"]
  },
  "next_steps": ["Immediate next actions"]
}"""
    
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
            
            # Parse JSON response
            try:
                plan = self._parse_plan(model_response["content"])
            except Exception as e:
                logger.warning(f"Could not parse JSON, using raw response: {e}")
                plan = {
                    "understanding": "Project planning",
                    "raw_response": model_response["content"],
                    "tasks": self._extract_tasks_from_text(model_response["content"])
                }
            
            # Validate plan
            validated_plan = self._validate_plan(plan)
            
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
        
        return tasks if tasks else [{"id": 1, "title": "Execute project", "description": text[:200]}]
    
    def _validate_plan(self, plan: Dict) -> Dict:
        """Validate and normalize plan structure"""
        validated = {
            "understanding": plan.get("understanding", "Project development"),
            "project_type": plan.get("project_type", "unknown"),
            "technologies": plan.get("technologies", []),
            "tasks": plan.get("tasks", []),
            "structure": plan.get("structure", {"files": [], "folders": []}),
            "next_steps": plan.get("next_steps", [])
        }
        
        # Ensure tasks have required fields
        for i, task in enumerate(validated["tasks"]):
            if "id" not in task:
                task["id"] = i + 1
            if "dependencies" not in task:
                task["dependencies"] = []
        
        return validated
    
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


# Global instance
_planner_agent = None

def get_planner_agent() -> PlannerAgent:
    """Get global planner agent instance"""
    global _planner_agent
    if _planner_agent is None:
        _planner_agent = PlannerAgent()
    return _planner_agent
