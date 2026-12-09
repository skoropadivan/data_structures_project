#!/usr/bin/env python3

from __future__ import annotations
import math
from typing import Iterator
from collections import defaultdict

# Types

Neighbours = dict[str, float]
Edge       = tuple[str, str, float]

# Classes

class AdjacencyListGraph:
    def __init__(self) -> None:
        self._adj: defaultdict[str, Neighbours] = defaultdict(dict) ## vertex -> {neighbour: weight}
        
    def add_vertex(self, v: str) -> None:
        if v not in self._adj:
            self._adj[v] = {}

    def add_edge(self, u: str, v: str, rate: float, *, keep_best: bool = False) -> None:
        ## bool is a subclass of int so True would sneak through as a rate of 1
        if isinstance(rate, bool) or not math.isfinite(rate) or rate <= 0:
            raise ValueError(f'invalid rate {rate} for edge {u} -> {v}')

        weight = -math.log(rate)
        if weight == 0.0:   ## -log(1.0) is -0.0, store a clean 0.0
            weight = 0.0

        ## register both ends so len(self) == V
        self.add_vertex(u)
        self.add_vertex(v)

        if keep_best and v in self._adj[u]:
            weight = min(weight, self._adj[u][v]) ## smaller weight == better rate

        self._adj[u][v] = weight

    def remove_edge(self, u: str, v: str) -> None:
        if u in self._adj:
            self._adj[u].pop(v, None)

    def get_weight(self, u: str, v: str) -> float:
        return self._adj[u][v]

    def get_rate(self, u: str, v: str) -> float:
        return math.exp(-self.get_weight(u, v))

    def neighbors(self, u: str) -> Neighbours:
        return self._adj.get(u, {}) ## .get so a missing vertex doesnt get created by the defaultdict

    def vertices(self) -> list[str]:
        return list(self._adj)

    def edges(self) -> Iterator[Edge]:
        for u in self._adj:
            for v, weight in self._adj[u].items():
                yield u, v, weight

    def num_edges(self) -> int:
        return sum(len(neighbours) for neighbours in self._adj.values())

    def __len__(self) -> int:
        return len(self._adj)

    def __contains__(self, v: str) -> bool:
        return v in self._adj
