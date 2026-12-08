"""Agent layer for Deep Reason (Stage 1: single-agent chatbot, extensible for Stage 2+)."""

from agents.base import BaseAgent
from agents.registry import get_agent, list_agents

__all__ = ["BaseAgent", "get_agent", "list_agents"]
