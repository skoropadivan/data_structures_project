#!/usr/bin/env python3

import csv
import sys

from additive_arb import ArbOpportunity, find_additive_arbitrage
from bellman_ford import CycleOpportunity, cycle_product, find_negative_cycle
from graph import AdjacencyListGraph
from ranker import Opportunity, OpportunityRanker

# Types

Quote  = dict[str, str | float]   ## event_id, exchange, side, bid, ask
Quotes = list[Quote]

# Constants

TRANSFER_RATE = 0.99    ## moving cash between kalshi and polymarket loses ~1% to fees
MAX_CYCLES    = 10      ## bellman-ford finds one cycle per run, so cap how many times we rerun it
TOP_K         = 10
MIN_PRICE     = 0.02    ## under 2c (or over 98c) the tick size is the whole price, e.g. buy at .001
MAX_PRICE     = 0.98    ## sell at .005 looks like +400% but its a fraction of a cent on an empty book

# Functions

def tradable(price: float) -> bool:
    return MIN_PRICE <= price <= MAX_PRICE


def read_quotes(stream) -> Quotes:
    quotes: Quotes = []
    for row in csv.DictReader(stream):
        quotes.append({
            'event_id': row['event_id'],
            'exchange': row['exchange'],
            'side':     row['side'],
            'bid':      float(row['bid']),
            'ask':      float(row['ask']),
        })
    return quotes


def cash_vertex(exchange: str) -> str:
    return f'USD_{exchange.upper()}'


def contract_vertex(event_id: str, side: str) -> str:
    return f'{event_id}:{side}'


def build_graph(quotes: Quotes, transfer_rate: float = TRANSFER_RATE) -> AdjacencyListGraph:
    graph = AdjacencyListGraph()
    cash_vertices = set()

    for quote in quotes:
        cash     = cash_vertex(quote['exchange'])
        contract = contract_vertex(quote['event_id'], quote['side'])
        cash_vertices.add(cash)
        graph.add_vertex(cash)

        if tradable(quote['ask']):  ## buy: $1 gets you 1/ask contracts
            graph.add_edge(cash, contract, 1.0 / quote['ask'], keep_best=True)
        if tradable(quote['bid']):  ## sell: 1 contract gets you $bid
            graph.add_edge(contract, cash, quote['bid'], keep_best=True)

    ## cash can move between exchanges but it costs a fee
    for u in sorted(cash_vertices):     ## sorted so the edge order (and the output) is the same every run
        for v in sorted(cash_vertices):
            if u != v:
                graph.add_edge(u, v, transfer_rate)

    return graph


def cut_edge(cycle: list[str]) -> tuple[str, str]:
    ## cut the "buy" edge so the same loop isnt found again but the transfer edges stay usable
    for u, v in zip(cycle, cycle[1:]):
        if u.startswith('USD_') and not v.startswith('USD_'):
            return u, v
    return cycle[0], cycle[1]


def start_at_cash(cycle: list[str]) -> list[str]:
    ## rotate [a, USD, b, c, a] -> [USD, b, c, a, USD] so it reads like a trade:
    ## start at the cash vertex that is used to BUY something (USD -> contract)
    loop = cycle[:-1]
    for i, vertex in enumerate(loop):
        following = loop[(i + 1) % len(loop)]
        if vertex.startswith('USD_') and not following.startswith('USD_'):
            loop = loop[i:] + loop[:i]
            break
    return loop + [loop[0]]


def find_cycles(graph: AdjacencyListGraph, max_cycles: int = MAX_CYCLES) -> list[CycleOpportunity]:
    cycles = []
    while len(cycles) < max_cycles:     ## note: this removes edges from graph as it goes
        cycle = find_negative_cycle(graph)
        if cycle is None:
            break

        product = cycle_product(graph, cycle)
        cycles.append(CycleOpportunity(tuple(start_at_cash(cycle)), product, product - 1.0))

        u, v = cut_edge(cycle)
        graph.remove_edge(u, v)

    return cycles


def quotes_to_contracts(quotes: Quotes) -> list[dict]:
    contracts = []
    for quote in quotes:
        if tradable(quote['ask']):  ## no ask on the book (or a penny ask) -> skip it
            contracts.append({
                'event_id': quote['event_id'],
                'exchange': quote['exchange'],
                'side':     quote['side'],
                'price':    quote['ask'],
            })
    return contracts


def scan(quotes: Quotes, transfer_rate: float = TRANSFER_RATE) -> OpportunityRanker:
    ranker = OpportunityRanker()

    graph = build_graph(quotes, transfer_rate)
    for opp in find_cycles(graph):
        ranker.push(opp)

    for opp in find_additive_arbitrage(quotes_to_contracts(quotes)):
        ranker.push(opp)

    return ranker


def format_opportunity(opp: Opportunity) -> str:
    if isinstance(opp, CycleOpportunity):
        return f'CYCLE  {opp.guaranteed_profit:+7.2%}  ' + ' -> '.join(opp.cycle)

    return (f'HEDGE  {opp.guaranteed_profit:+7.2%}  {opp.event_id}: '
            f'YES@{opp.yes_exchange} {opp.yes_ask:.3f} + NO@{opp.no_exchange} {opp.no_ask:.3f} '
            f'= {opp.total_cost:.3f}')

# Main Execution

def main(args=None) -> None:
    if args is None:
        args = sys.argv[1:]

    if not args:
        print(f'usage: {sys.argv[0]} QUOTES.csv [QUOTES.csv ...]')
        sys.exit(1)

    quotes: Quotes = []
    for path in args:
        with open(path, 'r') as stream:
            quotes.extend(read_quotes(stream))

    ranker = scan(quotes)
    if not ranker:
        print('no arbitrage found')
        return

    for opp in ranker.top_k(TOP_K):
        print(format_opportunity(opp))

if __name__ == '__main__':
    main()
