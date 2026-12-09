#!/usr/bin/env python3

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ranker
from additive_arb import ArbOpportunity
from bellman_ford import CycleOpportunity

def make_opp(event_id: str, profit: float) -> ArbOpportunity:
    yes_ask = 0.40
    return ArbOpportunity(
        event_id          = event_id,
        yes_exchange      = 'kalshi',
        no_exchange       = 'polymarket',
        yes_ask           = yes_ask,
        no_ask            = round(1.0 - profit - yes_ask, 6),
        total_cost        = round(1.0 - profit, 6),
        guaranteed_profit = profit,
    )

class RankerTests(unittest.TestCase):
    Profits1  = [0.02, 0.09, 0.05]
    Ordering1 = ['E1', 'E2', 'E0']

    Profits2  = [0.01, 0.07, 0.03, 0.12]
    Top2      = ['E3', 'E1']

    def test_00_push_and_pop_best(self):
        r = ranker.OpportunityRanker()
        self.assertEqual(len(r), 0)

        for i, profit in enumerate(self.Profits1):
            r.push(make_opp(f'E{i}', profit))
        self.assertEqual(len(r), 3)

        self.assertEqual([r.pop_best().event_id for _ in range(3)], self.Ordering1)
        self.assertEqual(len(r), 0)

    def test_01_equal_profit(self):
        r = ranker.OpportunityRanker()
        first  = make_opp('FIRST', 0.04)
        second = make_opp('SECOND', 0.04)
        r.push(first)
        r.push(second)

        self.assertEqual(r.pop_best(), first)   ## ties come out in push order
        self.assertEqual(r.pop_best(), second)

    def test_02_top_k(self):
        r = ranker.OpportunityRanker()
        for i, profit in enumerate(self.Profits2):
            r.push(make_opp(f'E{i}', profit))

        self.assertEqual([o.event_id for o in r.top_k(2)], self.Top2)
        self.assertEqual(len(r), 4)             ## top_k doesnt pop anything
        self.assertEqual(len(r.top_k(10)), 4)

    def test_03_pop_empty(self):
        r = ranker.OpportunityRanker()
        with self.assertRaises(IndexError):
            r.pop_best()

    def test_04_mixed_opportunities(self):
        r     = ranker.OpportunityRanker()
        cycle = CycleOpportunity(('USD_KALSHI', 'E:YES', 'USD_POLYMARKET', 'USD_KALSHI'), 1.10, 0.10)
        hedge = make_opp('E', 0.05)
        r.push(hedge)
        r.push(cycle)

        self.assertEqual(r.pop_best(), cycle)
        self.assertEqual(r.pop_best(), hedge)

# Main Execution

if __name__ == '__main__':
    unittest.main()
