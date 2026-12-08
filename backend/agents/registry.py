"""Agent registry for listing available and planned Deep Reason agents."""

from agents.base import BaseAgent
from agents.chatbot_agent import ChatbotAgent
from schemas import AgentOption

# Active agent instances (Stage 1)
_ACTIVE_AGENTS: dict[str, BaseAgent] = {
    "chatbot": ChatbotAgent(),
}

# Metadata exposed to the UI (includes planned Stage 2 agents as disabled placeholders)
_AGENT_CATALOG: list[AgentOption] = [
    AgentOption(
        id="chatbot",
        name="Single-Agent Chatbot",
        description="Standard conversational AI assistant (active in Stage 1).",
        enabled=True,
    ),
    AgentOption(
        id="generator",
        name="Generator Agent (Coming Soon)",
        description="Generates candidate reasoning steps for MCTS expansion.",
        enabled=False,
    ),
    AgentOption(
        id="evaluator",
        name="Evaluator Agent (Coming Soon)",
        description="Scores and critiques reasoning nodes during MCTS evaluation.",
        enabled=False,
    ),
]


def list_agents() -> list[AgentOption]:
    """Return all registered and planned agent options."""
    return _AGENT_CATALOG


def get_agent(agent_id: str) -> BaseAgent:
    """Return an active agent by ID, raising ValueError if missing or disabled."""
    normalized = agent_id.strip().lower()
    agent = _ACTIVE_AGENTS.get(normalized)
    if agent is None:
        raise ValueError(
            f"Agent '{agent_id}' is not active yet. Stage 1 only supports 'chatbot'."
        )
    return agent
