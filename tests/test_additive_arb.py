#!/usr/bin/env python3

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import additive_arb

class AdditiveArbTests(unittest.TestCase):
    ## kalshi YES .42 + polymarket NO .53 = .95 -> +.05 (the other direction is 1.08)
    Contracts1 = [
        {'event_id': 'FED_CUT', 'exchange': 'kalshi',     'side': 'YES', 'price': 0.42},
        {'event_id': 'FED_CUT', 'exchange': 'kalshi',     'side': 'NO',  'price': 0.60},
        {'event_id': 'FED_CUT', 'exchange': 'polymarket', 'side': 'YES', 'price': 0.48},
        {'event_id': 'FED_CUT', 'exchange': 'polymarket', 'side': 'NO',  'price': 0.53},
    ]

    ## crossed both ways: .40 + .46 and .44 + .45
    Contracts2  = [
        {'event_id': 'E1', 'exchange': 'kalshi',     'side': 'YES', 'price': 0.40},
        {'event_id': 'E1', 'exchange': 'kalshi',     'side': 'NO',  'price': 0.45},
        {'event_id': 'E1', 'exchange': 'polymarket', 'side': 'YES', 'price': 0.44},
        {'event_id': 'E1', 'exchange': 'polymarket', 'side': 'NO',  'price': 0.46},
    ]
    Directions2 = {('kalshi', 'polymarket'), ('polymarket', 'kalshi')}

    ## exactly $1.00 and $1.02 -> nothing
    Contracts3 = [
        {'event_id': 'E1', 'exchange': 'kalshi',     'side': 'YES', 'price': 0.55},
        {'event_id': 'E1', 'exchange': 'polymarket', 'side': 'NO',  'price': 0.45},
        {'event_id': 'E1', 'exchange': 'polymarket', 'side': 'YES', 'price': 0.56},
        {'event_id': 'E1', 'exchange': 'kalshi',     'side': 'NO',  'price': 0.47},
    ]

    ## cheap, but different events -> not a hedge
    Contracts4 = [
        {'event_id': 'EVENT_A', 'exchange': 'kalshi',     'side': 'YES', 'price': 0.20},
        {'event_id': 'EVENT_B', 'exchange': 'polymarket', 'side': 'NO',  'price': 0.20},
    ]

    BadPrices = [0.0, 1.0, -0.1, 1.05]

    def test_00_finds_one_direction(self):
        opps = additive_arb.find_additive_arbitrage(self.Contracts1)
        self.assertEqual(len(opps), 1)
        self.assertEqual(opps[0].event_id, 'FED_CUT')
        self.assertEqual(opps[0].yes_exchange, 'kalshi')
        self.assertEqual(opps[0].no_exchange, 'polymarket')
        self.assertAlmostEqual(opps[0].yes_ask, 0.42)
        self.assertAlmostEqual(opps[0].no_ask, 0.53)
        self.assertAlmostEqual(opps[0].total_cost, 0.95)
        self.assertAlmostEqual(opps[0].guaranteed_profit, 0.05)

    def test_01_finds_both_directions(self):
        opps = additive_arb.find_additive_arbitrage(self.Contracts2)
        self.assertEqual(len(opps), 2)
        self.assertEqual({(o.yes_exchange, o.no_exchange) for o in opps}, self.Directions2)

    def test_02_no_arb_at_one_dollar(self):
        self.assertEqual(additive_arb.find_additive_arbitrage(self.Contracts3), [])

    def test_03_different_events(self):
        self.assertEqual(additive_arb.find_additive_arbitrage(self.Contracts4), [])

    def test_04_bad_prices(self):
        for bad_price in self.BadPrices:
            with self.subTest(bad_price=bad_price):
                contracts = [
                    {'event_id': 'E1', 'exchange': 'kalshi',     'side': 'YES', 'price': bad_price},
                    {'event_id': 'E1', 'exchange': 'polymarket', 'side': 'NO',  'price': 0.40},
                ]
                with self.assertRaises(ValueError):
                    additive_arb.find_additive_arbitrage(contracts)

    def test_05_empty_market(self):
        self.assertEqual(additive_arb.find_additive_arbitrage([]), [])

# Main Execution

if __name__ == '__main__':
    unittest.main()
