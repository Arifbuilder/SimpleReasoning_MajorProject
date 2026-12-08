"""Tree node representation for Monte Carlo Tree Search (MCTS)."""

from dataclasses import dataclass, field
import math
from typing import Optional


@dataclass
class MCTSNode:
    """Represents a single state (prompt or candidate solution) in the MCTS tree."""

    node_id: str
    content: str
    agent_id: str = ""
    agent_name: str = ""
    provider: str = ""
    model: str = ""
    depth: int = 0
    parent: Optional["MCTSNode"] = field(default=None, repr=False)
    children: list["MCTSNode"] = field(default_factory=list)
    visits: int = 0
    total_value: float = 0.0
    raw_score: float = 0.0
    critique: str = ""
    pruned: bool = False
    prune_reason: str = ""

    @property
    def average_value(self) -> float:
        """Mean reward observed across visits to this node (0.0 if unvisited)."""
        if self.visits == 0:
            return 0.0
        return self.total_value / self.visits

    def ucb1_score(self, exploration_constant: float) -> float:
        """Compute UCB1 = exploitation + exploration * sqrt(ln(parent.visits) / visits)."""
        if self.visits == 0:
            return float("inf")
        parent_visits = self.parent.visits if self.parent and self.parent.visits > 0 else 1
        exploitation = self.average_value
        exploration = exploration_constant * math.sqrt(math.log(parent_visits) / self.visits)
        return exploitation + exploration

    def to_summary_dict(self) -> dict:
        """Return a JSON-serializable summary of this node for the MCTS trace."""
        return {
            "node_id": self.node_id,
            "parent_id": self.parent.node_id if self.parent else None,
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "provider": self.provider,
            "model": self.model,
            "depth": self.depth,
            "visits": self.visits,
            "average_score": round(self.average_value, 3),
            "raw_score": round(self.raw_score, 3),
            "critique": self.critique,
            "pruned": self.pruned,
            "prune_reason": self.prune_reason,
            "preview": self.content[:140] + ("..." if len(self.content) > 140 else ""),
        }
