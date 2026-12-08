"""Evaluator Agent for scoring candidate MCTS nodes and providing critique."""

import json
import re
from agents.base import BaseAgent
from llm.base import BaseLLMProvider


class EvaluatorAgent(BaseAgent):
    """Scores candidate answers on [0.0, 1.0] and writes actionable critique for MCTS."""

    agent_id = "evaluator"
    name = "Evaluator Agent"
    description = "Evaluates candidate reasoning outputs and scores them for MCTS."
    enabled = True
    system_prompt = (
        "You are an objective AI Evaluator. Judge candidate answers strictly on "
        "correctness, completeness, logical clarity, and relevance to the question."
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

    async def evaluate(
        self,
        prompt: str,
        candidate_content: str,
        llm_provider: BaseLLMProvider,
        model: str,
    ) -> tuple[float, str]:
        """Score a candidate solution from 0.0 to 1.0 and return (score, critique)."""
        eval_prompt = (
            f"User Question:\n{prompt}\n\n"
            f"Candidate Answer:\n{candidate_content}\n\n"
            "Evaluate this candidate answer carefully. Return ONLY valid JSON in this format:\n"
            '{"score": 0.85, "critique": "One or two sentences explaining strengths and any weaknesses."}\n'
            "Rules:\n"
            "- score must be a decimal between 0.00 and 1.00.\n"
            "- critique must be concise and specific."
        )

        raw = await llm_provider.generate(
            messages=[{"role": "user", "content": eval_prompt}],
            model=model,
            system_prompt=self.system_prompt,
        )
        return _parse_evaluation(raw)


def _parse_evaluation(raw_text: str) -> tuple[float, str]:
    """Parse JSON score and critique with resilient regex fallback."""
    cleaned = raw_text.strip()
    # Strip markdown ```json ... ``` fences if the model wrapped the JSON
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    json_match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if json_match:
        try:
            data = json.loads(json_match.group(0))
            score = float(data.get("score", 0.5))
            critique = str(data.get("critique", "")).strip()
            return _clamp_score(score), critique or "Evaluated."
        except (ValueError, TypeError, json.JSONDecodeError):
            pass

    num_match = re.search(r"\b(0(?:\.\d+)?|1(?:\.0+)?)\b", cleaned)
    if num_match:
        return _clamp_score(float(num_match.group(1))), cleaned[:220]

    return 0.5, cleaned[:220] or "Evaluated with default score."


def _clamp_score(value: float) -> float:
    return max(0.0, min(1.0, value))
