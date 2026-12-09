#!/usr/bin/env python3

import csv
import random
import sys

# Constants

PLANTED_EVENT = 'SYNTH_PLANTED'
FIELDS        = ['event_id', 'exchange', 'side', 'bid', 'ask']

# Functions

def make_side_quotes(event_id: str, exchange: str, yes_bid: float, yes_ask: float) -> list[dict]:
    ## a NO contract is the other side of the same book: NO bid = 1 - YES ask
    return [
        {'event_id': event_id, 'exchange': exchange, 'side': 'YES',
         'bid': round(yes_bid, 4), 'ask': round(yes_ask, 4)},
        {'event_id': event_id, 'exchange': exchange, 'side': 'NO',
         'bid': round(1.0 - yes_ask, 4), 'ask': round(1.0 - yes_bid, 4)},
    ]


def generate_quotes(n_events: int, seed: int = 20312, planted: bool = True) -> list[dict]:
    rng    = random.Random(seed)
    quotes = []

    for i in range(n_events):
        event_id = f'SYNTH_{i:05d}'
        fair     = rng.uniform(0.05, 0.95)

        ## each exchange quotes around the same fair price with a spread of at least 1c,
        ## and polymarket drifts at most 0.4c -> no exchange's bid can beat the other's ask
        k_spread = rng.uniform(0.01, 0.03)
        p_spread = rng.uniform(0.01, 0.03)
        p_center = fair + rng.uniform(-0.004, 0.004)

        quotes += make_side_quotes(event_id, 'kalshi',     fair - k_spread,     fair + k_spread)
        quotes += make_side_quotes(event_id, 'polymarket', p_center - p_spread, p_center + p_spread)

    if planted: ## one mispriced event: buy YES on kalshi at .52, sell YES on polymarket at .58
        quotes += make_side_quotes(PLANTED_EVENT, 'kalshi',     0.50, 0.52)
        quotes += make_side_quotes(PLANTED_EVENT, 'polymarket', 0.58, 0.60)

    return quotes


def write_quotes(stream, quotes: list[dict]) -> None:
    writer = csv.DictWriter(stream, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(quotes)

# Main Execution

def main(args=None) -> None:
    if args is None:
        args = sys.argv[1:]

    n_events = int(args[0]) if args else 2000
    path     = args[1] if len(args) > 1 else 'data/synthetic_large.csv'

    with open(path, 'w', newline='') as stream:
        write_quotes(stream, generate_quotes(n_events))

if __name__ == '__main__':
    main()
