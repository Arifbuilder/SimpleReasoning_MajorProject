"""Monte Carlo Tree Search (MCTS) algorithm for selecting and refining the best answer.

Implements the full System-2 reasoning loop over N model outputs:
1. Selection (UCB1)
2. Expansion (GeneratorAgent refines promising nodes)
3. Simulation / Evaluation (EvaluatorAgent scores 0.0 - 1.0 with critique)
4. Backpropagation (updates visits and total_value up to root)
5. Intelligent Pruning & Backtracking (prunes weak branches, backtracks to stronger ones)
6. Final Decision Generation (selects the strongest unpruned solution)
"""

import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable

from mcts.node import MCTSNode

# Callback signatures injected by the caller so the MCTS engine stays decoupled
RefineFn = Callable[[MCTSNode], Awaitable[dict]]
EvaluateFn = Callable[[MCTSNode], Awaitable[tuple[float, str]]]


@dataclass
class MCTSConfig:
    iterations: int = 4
    exploration_constant: float = 1.41
    max_depth: int = 2
    prune_threshold: float = 0.40


@dataclass
class MCTSResult:
    best_node: MCTSNode
    root: MCTSNode
    all_nodes: list[MCTSNode]
    iterations_run: int
    pruned_count: int
    winning_path: list[str]


class MCTSEngine:
    """Runs MCTS over N initial candidate outputs to find and refine the best solution."""

    def __init__(self, config: MCTSConfig):
        self.config = config
        self._node_counter = 0

    def _next_id(self) -> str:
        self._node_counter += 1
        return f"node_{self._node_counter}"

    async def search(
        self,
        prompt: str,
        initial_candidates: list[dict],
        refine_fn: RefineFn,
        evaluate_fn: EvaluateFn,
    ) -> MCTSResult:
        """Execute MCTS starting from N candidate outputs and return the best solution."""
        valid_candidates = [c for c in initial_candidates if (c.get("reply") or "").strip()]
        if not valid_candidates:
            raise ValueError("No valid candidate outputs available for MCTS evaluation.")

        root = MCTSNode(
            node_id="root",
            content=prompt,
            agent_name="Root Prompt",
            depth=0,
        )
        all_nodes: list[MCTSNode] = [root]

        # Depth 1 Expansion: attach each model's candidate output as a child of root
        depth_one_nodes: list[MCTSNode] = []
        for candidate in valid_candidates:
            node = MCTSNode(
                node_id=self._next_id(),
                content=candidate["reply"],
                agent_id=candidate.get("agent_id", ""),
                agent_name=candidate.get("agent_name", "Agent"),
                provider=candidate.get("provider", ""),
                model=candidate.get("model", ""),
                depth=1,
                parent=root,
            )
            root.children.append(node)
            depth_one_nodes.append(node)
            all_nodes.append(node)

        # Simulation (Evaluation) of all N initial candidates concurrently, then Backpropagate
        eval_results = await asyncio.gather(*[evaluate_fn(node) for node in depth_one_nodes])
        for node, (score, critique) in zip(depth_one_nodes, eval_results):
            node.raw_score = score
            node.critique = critique
            self._backpropagate(node, score)

        self._prune_weak_children(root)

        # Iterative MCTS loop: Selection -> Expansion -> Simulation -> Backpropagation -> Pruning
        iterations_run = 0
        for _ in range(max(0, self.config.iterations)):
            selected = self._select(root)
            if selected is None:
                break

            iterations_run += 1

            # Expansion: if selected node can go deeper and isn't already refined, generate refinement
            if selected.depth < self.config.max_depth and not selected.children:
                refined = await refine_fn(selected)
                child = MCTSNode(
                    node_id=self._next_id(),
                    content=refined["reply"],
                    agent_id=refined.get("agent_id", selected.agent_id),
                    agent_name=f"{refined.get('agent_name', selected.agent_name)} (Refined)",
                    provider=refined.get("provider", selected.provider),
                    model=refined.get("model", selected.model),
                    depth=selected.depth + 1,
                    parent=selected,
                )
                selected.children.append(child)
                all_nodes.append(child)

                # Simulation on newly expanded child
                score, critique = await evaluate_fn(child)
                child.raw_score = score
                child.critique = critique
                self._backpropagate(child, score)
                self._prune_weak_children(selected)
            else:
                # Re-evaluate or reinforce leaf at max depth (or backtrack if pruned)
                self._backpropagate(selected, selected.raw_score)

            self._prune_weak_children(root)

        best_node = self._select_best_final_node(all_nodes)
        winning_path = self._trace_path(best_node)
        pruned_count = sum(1 for node in all_nodes if node.pruned)

        return MCTSResult(
            best_node=best_node,
            root=root,
            all_nodes=all_nodes,
            iterations_run=iterations_run,
            pruned_count=pruned_count,
            winning_path=winning_path,
        )

    def _select(self, root: MCTSNode) -> MCTSNode | None:
        """Select a promising node via UCB1, backtracking automatically past pruned branches."""
        current = root
        while current.children:
            active_children = [c for c in current.children if not c.pruned]
            if not active_children:
                # Intelligent backtracking: if all children were pruned, mark this branch pruned
                # (except root) and fall back to the highest-scoring child.
                if current is not root:
                    current.pruned = True
                    current.prune_reason = "All child refinements pruned"
                    return None
                active_children = current.children

            # Prefer any unvisited child first
            unvisited = [c for c in active_children if c.visits == 0]
            if unvisited:
                return unvisited[0]

            # Stop descending if any active child is expandable (< max_depth and has no children yet)
            best_child = max(
                active_children,
                key=lambda child: child.ucb1_score(self.config.exploration_constant),
            )
            if best_child.depth < self.config.max_depth and not best_child.children:
                return best_child
            current = best_child

        return current if current is not root else None

    def _backpropagate(self, node: MCTSNode, reward: float) -> None:
        """Propagate evaluation reward back up the tree to the root node."""
        current: MCTSNode | None = node
        while current is not None:
            current.visits += 1
            current.total_value += reward
            current = current.parent

    def _prune_weak_children(self, parent: MCTSNode) -> None:
        """Prune clearly weak branches while always keeping at least the strongest sibling."""
        evaluated = [c for c in parent.children if c.visits > 0]
        if len(evaluated) <= 1:
            return

        best_sibling = max(evaluated, key=lambda c: c.average_value)
        for child in evaluated:
            if child is best_sibling:
                continue
            if child.average_value < self.config.prune_threshold:
                child.pruned = True
                if not child.prune_reason:
                    child.prune_reason = (
                        f"Score {child.average_value:.2f} below threshold "
                        f"{self.config.prune_threshold:.2f}"
                    )

    def _select_best_final_node(self, all_nodes: list[MCTSNode]) -> MCTSNode:
        """Choose the final winning candidate node (highest average value, preferring unpruned)."""
        candidates = [n for n in all_nodes if n.depth >= 1 and n.visits > 0]
        unpruned = [n for n in candidates if not n.pruned]
        pool = unpruned if unpruned else candidates
        return max(
            pool,
            key=lambda n: (round(n.average_value, 4), n.raw_score, n.depth, n.visits),
        )

    def _trace_path(self, node: MCTSNode) -> list[str]:
        """Return node IDs from root down to the winning node."""
        path: list[str] = []
        current: MCTSNode | None = node
        while current is not None:
            path.append(current.node_id)
            current = current.parent
        path.reverse()
        return path
