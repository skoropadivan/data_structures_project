#!/usr/bin/env python3

from __future__ import annotations
import math
from dataclasses import dataclass
from graph import AdjacencyListGraph

# Types

Distances    = dict[str, float]
Predecessors = dict[str, str | None]


@dataclass(frozen=True)
class CycleOpportunity:
    cycle: tuple[str, ...]      # [v0, v1, ..., v0]
    product: float              # rate you get back for every $1 sent around the loop
    guaranteed_profit: float    # product - 1.0 (same field name as ArbOpportunity so the ranker can take both)

# Functions

def find_negative_cycle(
    graph: AdjacencyListGraph, tol: float = 1e-12
) -> list[str] | None:
    """Detect any negative-weight cycle using Bellman-Ford with a virtual source.

    Returns:
        Ordered list of vertices forming the cycle [v0, v1, ..., v0], or None.
    """
    vertices = graph.vertices()
    if not vertices:
        return None

    ## virtual source has a 0 weight edge into every vertex -> every dist starts at 0
    dist: Distances    = {v: 0.0 for v in vertices}
    pred: Predecessors = {v: None for v in vertices}
    edges = list(graph.edges())

    ## relax every edge V - 1 times
    for _ in range(len(vertices) - 1):
        updated = False
        for u, v, w in edges:
            if dist[u] + w < dist[v] - tol:
                dist[v] = dist[u] + w
                pred[v] = u
                updated = True
        if not updated: ## nothing changed this pass so nothing will change on pass V either
            return None

    ## pass V: anything that still relaxes is on or reachable from a negative cycle
    x = None
    for u, v, w in edges:
        if dist[u] + w < dist[v] - tol:
            pred[v] = u
            x = v
            break

    if x is None:
        return None

    ## walk back V times so x is guaranteed to be ON the cycle, not just hanging off it
    for _ in range(len(vertices)):
        x = pred[x]
        if x is None:   ## only happens if tol hides a cycle that is basically 0
            return None

    ## follow pred pointers around the cycle, then flip it so the edges go forward
    cycle = [x]
    vertex = pred[x]
    while vertex != x:
        cycle.append(vertex)
        vertex = pred[vertex]
    cycle.append(x)
    cycle.reverse()

    return cycle


def cycle_product(graph: AdjacencyListGraph, cycle: list[str]) -> float:
    """Compute the multiplicative exchange rate product around a closed cycle."""
    total_weight = 0.0
    for u, v in zip(cycle, cycle[1:]):
        total_weight += graph.get_weight(u, v)

    return math.exp(-total_weight) ## sum of -ln(rate) back into a product of rates
