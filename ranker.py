#!/usr/bin/env python3

from __future__ import annotations
import heapq
from additive_arb import ArbOpportunity
from bellman_ford import CycleOpportunity

# Types

Opportunity = ArbOpportunity | CycleOpportunity
HeapItem    = tuple[float, int, Opportunity]


class OpportunityRanker:
    """Max-heap wrapper (via negated profit) to rank arbitrage opportunities."""

    def __init__(self) -> None:
        self._heap: list[HeapItem] = []
        self._counter = 0 ## tie breaker so heapq never has to compare two dataclasses

    def push(self, opp: Opportunity) -> None:
        heapq.heappush(self._heap, (-opp.guaranteed_profit, self._counter, opp)) ## heapq is a min heap -> negate
        self._counter += 1

    def pop_best(self) -> Opportunity:
        if not self._heap:
            raise IndexError('pop_best from an empty ranker')
        return heapq.heappop(self._heap)[2]

    def top_k(self, k: int) -> list[Opportunity]:
        ## nsmallest reads the heap without popping anything
        return [opp for _, _, opp in heapq.nsmallest(k, self._heap)]

    def __len__(self) -> int:
        return len(self._heap)
