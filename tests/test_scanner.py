#!/usr/bin/env python3

import io
import sys
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import arb_scanner
import bellman_ford
import synthetic

try:
    import networkx
except ImportError:
    networkx = None

DATA = Path(__file__).resolve().parent.parent / 'data'

def load(*names):
    quotes = [] 
    for name in names:
        with open(DATA / name, 'r') as stream:
            quotes.extend(arb_scanner.read_quotes(stream))
    return quotes

class ScannerTests(unittest.TestCase):
    ## same contents as data/kalshi_small.csv and data/polymarket_small.csv
    Input1  = ('event_id,exchange,side,bid,ask\n'
               'FED_CUT_JAN,kalshi,YES,0.40,0.42\n'
               'FED_CUT_JAN,kalshi,NO,0.58,0.60\n'
               'BTC_100K,kalshi,YES,0.30,0.32\n'
               'BTC_100K,kalshi,NO,0.68,0.70\n'
               'RECESSION_27,kalshi,YES,0.20,0.22\n'
               'RECESSION_27,kalshi,NO,0.78,0.80\n')
    Input2  = ('event_id,exchange,side,bid,ask\n'
               'FED_CUT_JAN,polymarket,YES,0.47,0.48\n'
               'FED_CUT_JAN,polymarket,NO,0.52,0.53\n'
               'BTC_100K,polymarket,YES,0.30,0.31\n'
               'BTC_100K,polymarket,NO,0.69,0.70\n'
               'RECESSION_27,polymarket,YES,0.21,0.23\n'
               'RECESSION_27,polymarket,NO,0.77,0.79\n')
    Quotes1 = [
        {'event_id': 'FED_CUT_JAN', 'exchange': 'kalshi', 'side': 'YES', 'bid': 0.40, 'ask': 0.42},
        {'event_id': 'FED_CUT_JAN', 'exchange': 'kalshi', 'side': 'NO',  'bid': 0.58, 'ask': 0.60},
    ]

    ## buy FED YES on kalshi at .42, sell it on polymarket at .47, move the cash back (.99)
    Product1 = 0.47 / 0.42 * 0.99
    Cycle1   = ('USD_KALSHI', 'FED_CUT_JAN:YES', 'USD_POLYMARKET', 'USD_KALSHI')
    Output1  = [
        'CYCLE  +10.79%  USD_KALSHI -> FED_CUT_JAN:YES -> USD_POLYMARKET -> USD_KALSHI',
        'CYCLE   +8.34%  USD_POLYMARKET -> FED_CUT_JAN:NO -> USD_KALSHI -> USD_POLYMARKET',
        'HEDGE   +5.00%  FED_CUT_JAN: YES@kalshi 0.420 + NO@polymarket 0.530 = 0.950',
    ]

    ## the only vertices the planted synthetic cycle is allowed to touch
    Planted = {'USD_KALSHI', 'USD_POLYMARKET', 'SYNTH_PLANTED:YES', 'SYNTH_PLANTED:NO'}

    def test_00_read_quotes(self):
        stream = io.StringIO(self.Input1)
        self.assertEqual(arb_scanner.read_quotes(stream)[:2], self.Quotes1)

        stream = io.StringIO(self.Input2)
        self.assertEqual(len(arb_scanner.read_quotes(stream)), 6)

    def test_01_build_graph(self):
        quotes = arb_scanner.read_quotes(io.StringIO(self.Input1 + self.Input2.split('\n', 1)[1]))
        g      = arb_scanner.build_graph(quotes)

        self.assertEqual(len(g), 2 + 6)             ## 2 cash vertices + 3 events * YES/NO
        self.assertEqual(g.num_edges(), 24 + 2)     ## buy + sell per quote, transfer both ways
        self.assertAlmostEqual(g.get_rate('USD_KALSHI', 'FED_CUT_JAN:YES'), 1 / 0.42)
        self.assertAlmostEqual(g.get_rate('FED_CUT_JAN:YES', 'USD_POLYMARKET'), 0.47)
        self.assertAlmostEqual(g.get_rate('USD_POLYMARKET', 'USD_KALSHI'), arb_scanner.TRANSFER_RATE)

    def test_02_penny_quotes_skipped(self):
        quotes = [{'event_id': 'LONGSHOT', 'exchange': 'polymarket', 'side': 'YES', 'bid': 0.0, 'ask': 0.001}]
        g      = arb_scanner.build_graph(quotes)
        self.assertNotIn('LONGSHOT:YES', g)
        self.assertEqual(arb_scanner.quotes_to_contracts(quotes), [])

    def test_03_small_finds_cycle(self):
        r = arb_scanner.scan(load('kalshi_small.csv', 'polymarket_small.csv'))
        self.assertEqual(len(r), 3)

        best = r.pop_best()
        self.assertIsInstance(best, bellman_ford.CycleOpportunity)
        self.assertEqual(best.cycle, self.Cycle1)
        self.assertAlmostEqual(best.product, self.Product1)

    def test_04_small_single_exchange(self):
        self.assertEqual(len(arb_scanner.scan(load('kalshi_small.csv'))), 0)
        self.assertEqual(len(arb_scanner.scan(load('polymarket_small.csv'))), 0)

    def test_05_synthetic_finds_planted_cycle(self):
        r = arb_scanner.scan(load('synthetic_large.csv'))
        self.assertGreater(len(r), 0)

        hedges = 0
        while r:
            opp = r.pop_best()
            if isinstance(opp, bellman_ford.CycleOpportunity):
                self.assertTrue(set(opp.cycle) <= self.Planted)
            else:
                self.assertEqual(opp.event_id, synthetic.PLANTED_EVENT)
                hedges += 1
        self.assertEqual(hedges, 1)

    def test_06_synthetic_without_plant(self):
        quotes = synthetic.generate_quotes(300, planted=False)
        quotes = [{**q, 'bid': float(q['bid']), 'ask': float(q['ask'])} for q in quotes]
        self.assertEqual(len(arb_scanner.scan(quotes)), 0)

    def test_07_real_snapshot_is_consistent(self):
        quotes = load('kalshi_large.csv', 'polymarket_large.csv')
        g      = arb_scanner.build_graph(quotes)    ## fresh copy, scan() eats its own graph
        r      = arb_scanner.scan(quotes)

        while r:
            opp = r.pop_best()
            if isinstance(opp, bellman_ford.CycleOpportunity):
                self.assertEqual(opp.cycle[0], opp.cycle[-1])
                self.assertGreater(opp.product, 1.0)
                self.assertAlmostEqual(bellman_ford.cycle_product(g, list(opp.cycle)), opp.product)
            else:
                self.assertNotEqual(opp.yes_exchange, opp.no_exchange)
                self.assertLess(opp.total_cost, 1.0)

    @unittest.skipIf(networkx is None, 'networkx not installed')
    def test_08_agrees_with_networkx(self):
        for names in [('kalshi_small.csv', 'polymarket_small.csv'), ('kalshi_small.csv',),
                      ('kalshi_large.csv', 'polymarket_large.csv')]:
            with self.subTest(names=names):
                g  = arb_scanner.build_graph(load(*names))
                nx = networkx.DiGraph()
                nx.add_weighted_edges_from(g.edges())

                mine   = bellman_ford.find_negative_cycle(g) is not None
                theirs = networkx.negative_edge_cycle(nx)
                self.assertEqual(mine, theirs)

    def test_09_main(self):
        streams = [io.StringIO(self.Input1), io.StringIO(self.Input2)]
        with unittest.mock.patch('builtins.open', side_effect=streams), \
             unittest.mock.patch('sys.stdout', new=io.StringIO()) as mock_stdout:
                arb_scanner.main(['kalshi.csv', 'polymarket.csv'])
                self.assertEqual(mock_stdout.getvalue().strip().split('\n'), self.Output1)

        with unittest.mock.patch('builtins.open', return_value=io.StringIO(self.Input1)), \
             unittest.mock.patch('sys.stdout', new=io.StringIO()) as mock_stdout:
                arb_scanner.main(['kalshi.csv'])
                self.assertEqual(mock_stdout.getvalue().strip(), 'no arbitrage found')

# Main Execution

if __name__ == '__main__':
    unittest.main()
