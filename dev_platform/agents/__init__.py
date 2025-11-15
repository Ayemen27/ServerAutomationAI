"""AI Development Agents"""

from .base_agent import BaseAgent
from .planner_agent import PlannerAgent, get_planner_agent
from .code_executor_agent import CodeExecutorAgent

# Singleton instance
_code_executor_instance = None


def get_code_executor_agent():
    """Get singleton CodeExecutorAgent instance"""
    global _code_executor_instance
    if _code_executor_instance is None:
        _code_executor_instance = CodeExecutorAgent()
    return _code_executor_instance


__all__ = [
    "BaseAgent",
    "PlannerAgent",
    "get_planner_agent",
    "CodeExecutorAgent",
    "get_code_executor_agent"
]
