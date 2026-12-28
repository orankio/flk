"""The algebra of FLK: Lived Degree, No-Genesis and Echo-Free Corroboration.

A memory item is (content, origin, parents). Pure Python, no model involved.
"""
from __future__ import annotations

from dataclasses import dataclass

from .origins import FIRSTHAND, ORIGINS, POSTURES


@dataclass(frozen=True)
class Item:
    """A node in a lineage graph. No parents means a leaf; `joint` says the parents were used together."""

    id: str
    mode: str
    target: str | None = None
    agent: str = "self"
    reliability: float = 1.0
    posture: str = "asserted"
    parents: tuple["Item", ...] = ()
    joint: bool = True

    def __post_init__(self):
        if self.mode not in ORIGINS or self.posture not in POSTURES or not 0.0 <= self.reliability <= 1.0:
            raise ValueError("invalid lineage item")


def _ordered(item: Item) -> list[Item]:
    """Every ancestor of `item` once, parents before children (no recursion limit)."""
    order: list[Item] = []
    seen: set[int] = set()
    stack = [(item, False)]
    while stack:
        node, expanded = stack.pop()
        if expanded:
            order.append(node)
        elif id(node) not in seen:
            seen.add(id(node))
            stack.append((node, True))
            stack.extend((parent, False) for parent in node.parents)
    return order


def leaves(item: Item) -> dict[str, Item]:
    """The set of original sources, by id: the same ancestor counts once."""
    found: dict[str, Item] = {}
    for node in _ordered(item):
        if not node.parents and (node.id not in found or node.reliability > found[node.id].reliability):
            found[node.id] = node
    return found


def lived(item: Item, event: str) -> float:
    """Lived Degree of `item` with respect to `event`. Deriving never creates it (No-Genesis Law)."""
    value: dict[int, float] = {}
    for node in _ordered(item):
        if node.posture != "asserted":
            result = 0.0
        elif not node.parents:
            own = node.agent == "self" and node.mode in FIRSTHAND and node.target == event
            result = node.reliability if own else 0.0
        else:
            parts = [value[id(parent)] for parent in node.parents]
            result = node.reliability
            if node.joint:  # used together: product
                for part in parts:
                    result *= part
            else:  # alternative paths: maximum
                result *= max(parts)
        value[id(node)] = result
    return value[id(item)]


def corroboration(item: Item) -> dict[str, float]:
    """Echo-Free Corroboration: 1 - prod(1 - r) over the set of leaves of each origin."""
    absent = {origin: 1.0 for origin in ORIGINS}
    for leaf in leaves(item).values():
        absent[leaf.mode] *= 1.0 - leaf.reliability
    return {origin: 1.0 - value for origin, value in absent.items()}
