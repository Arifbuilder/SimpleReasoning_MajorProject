"""Base interface for Deep Reason agents.

In Stage 1, only the single-agent ChatbotAgent is active.
In later stages, GeneratorAgent and EvaluatorAgent will inherit from this same
interface and plug into the MCTS reasoning engine.
"""

from abc import ABC, abstractmethod
from llm.base import BaseLLMProvider


class BaseAgent(ABC):
    """Abstract base class for all Deep Reason agents."""

    agent_id: str
    name: str
    description: str
    enabled: bool = True
    system_prompt: str = ""

    @abstractmethod
    async def run(
        self,
        messages: list[dict],
        llm_provider: BaseLLMProvider,
        model: str,
    ) -> str:
        """Execute this agent's turn using the provided LLM provider."""
        raise NotImplementedError

    async def run_image(
        self,
        prompt: str,
        llm_provider: BaseLLMProvider,
        image_model: str,
    ) -> tuple[str, list[dict]]:
        """Generate an image for the user prompt using the provided LLM provider."""
        return await llm_provider.generate_image(prompt=prompt, model=image_model)
