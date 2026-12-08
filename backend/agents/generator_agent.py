"""Generator Agent for producing and refining candidate reasoning paths in MCTS."""

from agents.base import BaseAgent
from llm.base import BaseLLMProvider


class GeneratorAgent(BaseAgent):
    """Generates initial answers or refines promising MCTS branches using critique."""

    agent_id = "generator"
    name = "Generator Agent"
    description = "Generates and refines candidate reasoning solutions for MCTS."
    enabled = True
    system_prompt = (
        "You are the Generator Agent in Deep Reason. Produce clear, accurate, "
        "well-reasoned solutions."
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

    async def refine(
        self,
        prompt: str,
        candidate_content: str,
        critique: str,
        llm_provider: BaseLLMProvider,
        model: str,
        slot_system_prompt: str = "",
    ) -> str:
        """Expand an MCTS branch by improving a candidate answer based on Evaluator critique."""
        refinement_prompt = (
            f"Original user question:\n{prompt}\n\n"
            f"Previous candidate answer:\n{candidate_content}\n\n"
            f"Evaluator critique:\n{critique}\n\n"
            "Write an improved, complete, and accurate final answer that fixes any gaps "
            "or weaknesses mentioned in the critique while keeping the best parts."
        )
        return await llm_provider.generate(
            messages=[{"role": "user", "content": refinement_prompt}],
            model=model,
            system_prompt=slot_system_prompt or self.system_prompt,
        )
