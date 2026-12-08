"""Agent registry for listing available Deep Reason agents."""

from agents.base import BaseAgent
from agents.chatbot_agent import ChatbotAgent
from agents.evaluator_agent import EvaluatorAgent
from agents.generator_agent import GeneratorAgent
from schemas import AgentOption

_ACTIVE_AGENTS: dict[str, BaseAgent] = {
    "chatbot": ChatbotAgent(),
    "generator": GeneratorAgent(),
    "evaluator": EvaluatorAgent(),
}

_AGENT_CATALOG: list[AgentOption] = [
    AgentOption(
        id="chatbot",
        name="Single-Agent Chatbot",
        description="Standard conversational AI assistant.",
        enabled=True,
    ),
    AgentOption(
        id="generator",
        name="Generator Agent",
        description="Generates and refines candidate reasoning solutions for MCTS.",
        enabled=True,
    ),
    AgentOption(
        id="evaluator",
        name="Evaluator Agent",
        description="Scores and critiques candidate outputs during MCTS evaluation.",
        enabled=True,
    ),
]


def list_agents() -> list[AgentOption]:
    """Return all registered agent options."""
    return _AGENT_CATALOG


def get_agent(agent_id: str) -> BaseAgent:
    """Return an active agent by ID, raising ValueError if missing."""
    normalized = agent_id.strip().lower()
    agent = _ACTIVE_AGENTS.get(normalized)
    if agent is None:
        raise ValueError(f"Unknown agent '{agent_id}'.")
    return agent
