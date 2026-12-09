#!/usr/bin/env python3
"""Snapshot live quotes from Kalshi and Polymarket into data/*.csv.

Both endpoints are public market data, no API key needed:
  Kalshi      https://api.elections.kalshi.com/trade-api/v2/markets
  Polymarket  https://gamma-api.polymarket.com/markets

Events listed on BOTH exchanges come from data/event_map.csv and share one event_id,
so the scanner can link them. Every other market gets its own id (K_... / P_...)
and only makes the graph bigger.
"""

import csv
import json
import sys
import time

import requests

from synthetic import write_quotes

# Constants

KALSHI_URL     = 'https://api.elections.kalshi.com/trade-api/v2'
POLYMARKET_URL = 'https://gamma-api.polymarket.com'
TIMEOUT        = 20
PAUSE          = 0.2    ## seconds between requests so we stay under the rate limits

# Functions

def get_json(url: str, params: dict | None = None):
    response = requests.get(url, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    time.sleep(PAUSE)
    return response.json()


def read_event_map(path: str) -> list[dict]:
    with open(path, 'r') as stream:
        return list(csv.DictReader(stream))


def to_price(value) -> float:
    ## kalshi sends prices as strings like "0.4200", polymarket can send null
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


# Kalshi

def kalshi_quotes(market: dict, event_id: str) -> list[dict]:
    ## kalshi gives both sides directly, in dollars
    return [
        {'event_id': event_id, 'exchange': 'kalshi', 'side': 'YES',
         'bid': to_price(market.get('yes_bid_dollars')), 'ask': to_price(market.get('yes_ask_dollars'))},
        {'event_id': event_id, 'exchange': 'kalshi', 'side': 'NO',
         'bid': to_price(market.get('no_bid_dollars')), 'ask': to_price(market.get('no_ask_dollars'))},
    ]


def fetch_kalshi_market(ticker: str) -> dict:
    return get_json(f'{KALSHI_URL}/markets/{ticker}')['market']


def fetch_kalshi_markets(limit: int) -> list[dict]:
    markets = []
    cursor  = None
    while len(markets) < limit:
        params = {'status': 'open', 'limit': 1000, 'mve_filter': 'exclude'} ## skip multi-leg parlay markets
        if cursor:
            params['cursor'] = cursor
        page = get_json(f'{KALSHI_URL}/markets', params)
        markets += page.get('markets', [])
        cursor = page.get('cursor')
        if not cursor:
            break
    return markets[:limit]


# Polymarket

def parse_list(value) -> list:
    ## gamma sends outcomes / outcomePrices as JSON encoded strings: '["Yes", "No"]'
    if isinstance(value, str):
        return json.loads(value)
    return value or []


def polymarket_quotes(market: dict, event_id: str) -> list[dict]:
    yes_bid = to_price(market.get('bestBid'))
    yes_ask = to_price(market.get('bestAsk'))

    ## one shared order book: buying NO at p is the same as selling YES at 1 - p
    no_bid = 1.0 - yes_ask if yes_ask > 0.0 else 0.0
    no_ask = 1.0 - yes_bid if yes_bid > 0.0 else 0.0

    return [
        {'event_id': event_id, 'exchange': 'polymarket', 'side': 'YES',
         'bid': round(yes_bid, 4), 'ask': round(yes_ask, 4)},
        {'event_id': event_id, 'exchange': 'polymarket', 'side': 'NO',
         'bid': round(no_bid, 4), 'ask': round(no_ask, 4)},
    ]


def fetch_polymarket_market(slug: str) -> dict | None:
    markets = get_json(f'{POLYMARKET_URL}/markets', {'slug': slug})
    return markets[0] if markets else None


def fetch_polymarket_markets(limit: int) -> list[dict]:
    markets = []
    offset  = 0
    while len(markets) < limit:
        page = get_json(f'{POLYMARKET_URL}/markets', {
            'active': 'true', 'closed': 'false', 'limit': 100, 'offset': offset,
            'order': 'volume24hr', 'ascending': 'false',
        })
        if not page:
            break
        markets += page
        offset  += len(page)
    return markets[:limit]


def is_binary(market: dict) -> bool:
    ## only plain Yes/No markets map onto a YES and a NO contract
    return [o.lower() for o in parse_list(market.get('outcomes'))] == ['yes', 'no']


# Snapshot

def snapshot(event_map: list[dict], n_extra: int) -> tuple[list[dict], list[dict]]:
    kalshi, polymarket = [], []
    seen_tickers, seen_slugs = set(), set()

    ## 1. matched events: same event_id on both exchanges
    for row in event_map:
        try:
            k_market = fetch_kalshi_market(row['kalshi_ticker'])
            p_market = fetch_polymarket_market(row['polymarket_slug'])
        except requests.RequestException as error:
            print(f'skipping {row["event_id"]}: {error}', file=sys.stderr)
            continue
        if p_market is None:
            print(f'skipping {row["event_id"]}: polymarket slug not found', file=sys.stderr)
            continue

        kalshi     += kalshi_quotes(k_market, row['event_id'])
        polymarket += polymarket_quotes(p_market, row['event_id'])
        seen_tickers.add(row['kalshi_ticker'])
        seen_slugs.add(row['polymarket_slug'])

    ## 2. unmatched markets: make the graph realistically big
    for market in fetch_kalshi_markets(n_extra):
        if market['ticker'] not in seen_tickers:
            kalshi += kalshi_quotes(market, f'K_{market["ticker"]}')

    for market in fetch_polymarket_markets(n_extra):
        if market['slug'] not in seen_slugs and is_binary(market):
            polymarket += polymarket_quotes(market, f'P_{market["slug"]}')

    return kalshi, polymarket

# Main Execution

def main(args=None) -> None:
    if args is None:
        args = sys.argv[1:]

    n_extra   = int(args[0]) if args else 1000
    event_map = read_event_map('data/event_map.csv')

    kalshi, polymarket = snapshot(event_map, n_extra)

    with open('data/kalshi_large.csv', 'w', newline='') as stream:
        write_quotes(stream, kalshi)
    with open('data/polymarket_large.csv', 'w', newline='') as stream:
        write_quotes(stream, polymarket)

    print(f'kalshi: {len(kalshi)} quotes, polymarket: {len(polymarket)} quotes')

if __name__ == '__main__':
    main()
