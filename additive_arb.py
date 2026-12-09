#!/usr/bin/env python3

from __future__ import annotations
from dataclasses import dataclass
from collections import defaultdict

# Types

Book    = dict[tuple[str, str], float]  ## (exchange, side) -> best ask
Grouped = dict[str, Book]               ## event_id -> book


@dataclass(frozen=True)
class ArbOpportunity:
    event_id: str
    yes_exchange: str
    no_exchange: str
    yes_ask: float
    no_ask: float
    total_cost: float
    guaranteed_profit: float  # 1.0 - total_cost

# Functions

def find_additive_arbitrage(
    contracts: list[dict], min_profit: float = 1e-6
) -> list[ArbOpportunity]:
    """Check cross-exchange YES + NO ask pairs for each event_id.

    Expected contract dict keys: event_id, exchange, side ('YES'|'NO'), price (float).
    """
    grouped: Grouped = defaultdict(dict)

    ## validate and hash every contract into its events book -> O(1) lookups later
    for contract in contracts:
        price = contract['price']
        if not 0.0 < price < 1.0:   ## a binary contract can never cost $0 or $1+
            raise ValueError(f'invalid price {price} for {contract["event_id"]}')

        key  = (contract['exchange'], contract['side'])
        book = grouped[contract['event_id']]
        book[key] = min(price, book.get(key, price)) ## keep the cheapest ask if we see it twice

    opportunities = []
    for event_id, book in grouped.items():
        exchanges = sorted({exchange for exchange, _ in book})

        ## try YES on one exchange + NO on a different one (both directions)
        for yes_exchange in exchanges:
            for no_exchange in exchanges:
                if yes_exchange == no_exchange:
                    continue
                if (yes_exchange, 'YES') not in book or (no_exchange, 'NO') not in book:
                    continue

                yes_ask    = book[(yes_exchange, 'YES')]
                no_ask     = book[(no_exchange, 'NO')]
                total_cost = yes_ask + no_ask

                if total_cost < 1.0 - min_profit: ## one of the two always pays $1
                    opportunities.append(ArbOpportunity(
                        event_id          = event_id,
                        yes_exchange      = yes_exchange,
                        no_exchange       = no_exchange,
                        yes_ask           = yes_ask,
                        no_ask            = no_ask,
                        total_cost        = total_cost,
                        guaranteed_profit = 1.0 - total_cost,
                    ))

    return opportunities
