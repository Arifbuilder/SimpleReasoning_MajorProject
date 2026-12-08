"""Single-agent chatbot implementation for Stage 1."""

from agents.base import BaseAgent
from llm.base import BaseLLMProvider


class ChatbotAgent(BaseAgent):
    """Standard single-turn/multi-turn conversational assistant."""

    agent_id = "chatbot"
    name = "Chatbot Agent (Default)"
    description = "Standard single-agent assistant for Stage 1."
    enabled = True
    system_prompt = (
        "You are Deep Reason, a helpful, clear, and concise AI assistant. "
        "Provide accurate, well-structured answers."
    )

    async def run(
        self,
        messages: list[dict],
        llm_provider: BaseLLMProvider,
        model: str,
    ) -> str:
        return await llm_provider.generate(
            messages=messages,
            model=model,
            system_prompt=self.system_prompt,
        )
