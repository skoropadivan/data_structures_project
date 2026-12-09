#!/usr/bin/env python3

import sys
import time

import matplotlib
matplotlib.use('Agg')   ## no window, just write the png
import matplotlib.pyplot as plt
import networkx

from arb_scanner import build_graph
from bellman_ford import find_negative_cycle
from synthetic import generate_quotes

# Constants

SIZES   = [25, 50, 100, 250, 500, 1000, 2500]   ## events -> V = 2 * events + 2 (YES + NO per event, plus 2 cash vertices)
REPEATS = 3
PLOT    = 'plots/bf_latency.png'

# Functions

def best_time(function, *args) -> float:
    ## best of a few runs, the first one is usually slower
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        function(*args)
        times.append(time.perf_counter() - start)
    return min(times)


def to_networkx(graph) -> networkx.DiGraph:
    nx_graph = networkx.DiGraph()
    nx_graph.add_weighted_edges_from(graph.edges())
    return nx_graph


def run(sizes: list[int]) -> list[dict]:
    rows = []
    for n_events in sizes:
        for planted in (False, True):
            quotes   = [{**q, 'bid': float(q['bid']), 'ask': float(q['ask'])}
                        for q in generate_quotes(n_events, planted=planted)]
            graph    = build_graph(quotes)
            nx_graph = to_networkx(graph)

            ## both must agree before the timing means anything
            assert (find_negative_cycle(graph) is not None) == networkx.negative_edge_cycle(nx_graph)

            row = {
                'events':   n_events,
                'planted':  planted,
                'V':        len(graph),
                'E':        graph.num_edges(),
                'custom':   best_time(find_negative_cycle, graph),
                'networkx': best_time(networkx.negative_edge_cycle, nx_graph),
            }
            rows.append(row)
            print(f'{row["V"]:6d} {row["E"]:7d} {"yes" if planted else "no":>7} '
                  f'{row["custom"]:10.4f} {row["networkx"]:10.4f}', flush=True)
    return rows


def plot(rows: list[dict], path: str) -> None:
    ## two panels with their own y axis: on one linear axis the no-arbitrage times (ms)
    ## would be squashed flat at 0 next to the arbitrage times (tens of seconds)
    figure, axes = plt.subplots(1, 2, figsize=(12, 5))

    for axis, planted in zip(axes, (True, False)):
        subset = [row for row in rows if row['planted'] == planted]
        if planted:
            title = 'Arbitrage present: all V - 1 passes, Θ(V·E)'
        else:
            title = 'No arbitrage: early exit after a few passes'

        axis.plot([r['V'] for r in subset], [r['custom'] for r in subset],
                  marker='o', color='tab:blue', label='custom Bellman-Ford')
        axis.plot([r['V'] for r in subset], [r['networkx'] for r in subset],
                  marker='s', color='tab:orange', label='networkx')

        axis.set_xlim(left=0)
        axis.set_ylim(bottom=0)
        axis.set_xlabel('vertices V (contracts + cash nodes), E ≈ 4V')
        axis.set_ylabel('seconds (best of 3)')
        axis.set_title(title)
        axis.grid(True, alpha=0.3)
        axis.legend()

    figure.suptitle('Negative cycle detection latency')
    figure.tight_layout()
    figure.savefig(path, dpi=150)

# Main Execution

def main(args=None) -> None:
    if args is None:
        args = sys.argv[1:]

    sizes = [int(arg) for arg in args] if args else SIZES

    print('     V       E planted     custom   networkx')
    rows = run(sizes)
    plot(rows, PLOT)
    print(f'saved {PLOT}')

if __name__ == '__main__':
    main()
