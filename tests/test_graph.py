#!/usr/bin/env python3

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import graph

class GraphTests(unittest.TestCase):
    Edges1    = [('USD', 'EUR', 0.90), ('USD', 'GBP', 0.78), ('EUR', 'GBP', 0.85)]
    Vertices1 = {'USD', 'EUR', 'GBP'}
    Pairs1    = {('USD', 'EUR'), ('USD', 'GBP'), ('EUR', 'GBP')}

    BadRates  = [0, 0.0, -1.0, -1e-9, float('nan'), float('inf'), float('-inf'), False, True]

    def build(self, edges):
        g = graph.AdjacencyListGraph()
        for u, v, rate in edges:
            g.add_edge(u, v, rate)
        return g

    def test_00_empty_graph(self):
        g = graph.AdjacencyListGraph()
        self.assertEqual(len(g), 0)
        self.assertEqual(g.vertices(), [])
        self.assertEqual(list(g.edges()), [])
        self.assertEqual(g.num_edges(), 0)
        self.assertEqual(g.neighbors('USD'), {})
        self.assertNotIn('USD', g)

    def test_01_add_edge(self):
        g = graph.AdjacencyListGraph()
        g.add_edge('USD', 'EUR', 0.92)

        self.assertEqual(len(g), 2)
        self.assertIn('USD', g)
        self.assertIn('EUR', g)
        self.assertEqual(g.num_edges(), 1)
        self.assertAlmostEqual(g.get_weight('USD', 'EUR'), -math.log(0.92))
        self.assertAlmostEqual(g.get_rate('USD', 'EUR'), 0.92)

    def test_02_unit_rate(self):
        g = graph.AdjacencyListGraph()
        g.add_edge('A', 'B', 1.0)
        weight = g.get_weight('A', 'B')
        self.assertEqual(weight, 0.0)
        self.assertEqual(math.copysign(1.0, weight), 1.0)

    def test_03_edges_and_neighbors(self):
        g = self.build(self.Edges1)
        self.assertEqual(set(g.neighbors('USD')), {'EUR', 'GBP'})
        self.assertEqual(g.neighbors('GBP'), {})
        self.assertEqual({(u, v) for u, v, _ in g.edges()}, self.Pairs1)
        self.assertEqual(set(g.vertices()), self.Vertices1)
        self.assertEqual(len(g), 3)
        self.assertEqual(g.num_edges(), 3)

    def test_04_keep_best(self):
        g = graph.AdjacencyListGraph()
        g.add_edge('USD', 'EUR', 0.90)
        g.add_edge('USD', 'EUR', 0.95)
        self.assertAlmostEqual(g.get_rate('USD', 'EUR'), 0.95)

        g.add_edge('USD', 'EUR', 0.85, keep_best=True)
        self.assertAlmostEqual(g.get_rate('USD', 'EUR'), 0.95)

        g.add_edge('USD', 'EUR', 0.98, keep_best=True)
        self.assertAlmostEqual(g.get_rate('USD', 'EUR'), 0.98)

    def test_05_bad_rates(self):
        for bad_rate in self.BadRates:
            with self.subTest(bad_rate=bad_rate):
                g = graph.AdjacencyListGraph()
                with self.assertRaises(ValueError):
                    g.add_edge('USD', 'EUR', bad_rate)
                self.assertEqual(len(g), 0)
                self.assertEqual(g.num_edges(), 0)

    def test_06_remove_edge(self):
        g = self.build(self.Edges1)
        g.remove_edge('USD', 'EUR')
        self.assertEqual(g.num_edges(), 2)
        self.assertNotIn('EUR', g.neighbors('USD'))
        self.assertIn('EUR', g)     ## vertices stay

        g.remove_edge('USD', 'EUR') ## removing twice is fine
        g.remove_edge('NOPE', 'EUR')
        self.assertEqual(g.num_edges(), 2)

# Main Execution

if __name__ == '__main__':
    unittest.main()
