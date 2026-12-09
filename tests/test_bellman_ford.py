#!/usr/bin/env python3

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bellman_ford
import graph

class BellmanFordTests(unittest.TestCase):
    Dag1       = [('USD', 'EUR', 0.92), ('EUR', 'GBP', 0.86), ('USD', 'GBP', 0.79)]

    UnitCycle1 = [('USD', 'EUR', 0.80), ('EUR', 'USD', 1.25)]                       # 0.8 * 1.25 = 1.0
    LossCycle1 = [('USD', 'EUR', 0.90), ('EUR', 'GBP', 0.80), ('GBP', 'USD', 1.30)] # 0.936 < 1.0

    ArbCycle1  = [('USD', 'EUR', 0.90), ('EUR', 'GBP', 0.85), ('GBP', 'USD', 1.35)] # 1.03275 > 1.0
    ArbSet1    = {'USD', 'EUR', 'GBP'}
    Product1   = 0.90 * 0.85 * 1.35

    ## A is a tail into the cycle B -> C -> D -> B, X -> Y is a separate component
    TailCycle2 = [('X', 'Y', 0.5), ('A', 'B', 1.0), ('B', 'C', 1.1), ('C', 'D', 1.1), ('D', 'B', 1.1)]
    ArbSet2    = {'B', 'C', 'D'}
    Product2   = 1.1 ** 3

    def build(self, edges):
        g = graph.AdjacencyListGraph()
        for u, v, rate in edges:
            g.add_edge(u, v, rate)
        return g

    def test_00_empty_and_single_vertex(self):
        g = graph.AdjacencyListGraph()
        self.assertIsNone(bellman_ford.find_negative_cycle(g))

        g.add_vertex('USD')
        self.assertIsNone(bellman_ford.find_negative_cycle(g))

    def test_01_no_cycle(self):
        self.assertIsNone(bellman_ford.find_negative_cycle(self.build(self.Dag1)))

    def test_02_unit_and_losing_cycles(self):
        self.assertIsNone(bellman_ford.find_negative_cycle(self.build(self.UnitCycle1)))
        self.assertIsNone(bellman_ford.find_negative_cycle(self.build(self.LossCycle1)))

    def test_03_arbitrage_cycle(self):
        g     = self.build(self.ArbCycle1)
        cycle = bellman_ford.find_negative_cycle(g)

        self.assertIsNotNone(cycle)
        self.assertEqual(len(cycle), 4)
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle[:-1]), self.ArbSet1)
        self.assertAlmostEqual(bellman_ford.cycle_product(g, cycle), self.Product1)

    def test_04_cycle_with_tail(self):
        g     = self.build(self.TailCycle2)
        cycle = bellman_ford.find_negative_cycle(g)

        self.assertIsNotNone(cycle)
        self.assertEqual(cycle[0], cycle[-1])
        self.assertNotIn('A', cycle)
        self.assertEqual(set(cycle[:-1]), self.ArbSet2)
        self.assertAlmostEqual(bellman_ford.cycle_product(g, cycle), self.Product2)

    def test_05_cycle_edges_go_forward(self):
        g     = self.build(self.ArbCycle1)
        cycle = bellman_ford.find_negative_cycle(g)
        for u, v in zip(cycle, cycle[1:]):
            self.assertIn(v, g.neighbors(u))

# Main Execution

if __name__ == '__main__':
    unittest.main()
