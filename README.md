# Kalshi vs. Polymarket Arbitrage Graph Engine

CSE 20312 Final Project

Kalshi and Polymarket often list the *same* real-world question (e.g. "Will J.D. Vance be the 2028
Republican nominee?") as separate binary contracts, and the two prices drift apart. This project
pulls quotes from both exchanges, models them as a weighted directed graph, and searches for
mispriced loops with Bellman-Ford negative-cycle detection. A second, hash-map-based check looks for
the simplest cross-exchange hedge (YES on one site + NO on the other for under $1). Every opportunity found is ranked with a max-heap.

## Running it

```bash
./arb_scanner.py data/kalshi_small.csv data/polymarket_small.csv     # small hand-made market, known arbitrage
./arb_scanner.py data/kalshi_large.csv data/polymarket_large.csv     # real snapshot (Dec 8, 2026)
./arb_scanner.py data/synthetic_large.csv                            # 2,000 synthetic events, one planted cycle

./fetch_markets.py 1000         # re-download the real snapshot (needs internet, ~1-2 min)
./synthetic.py 2000             # regenerate data/synthetic_large.csv
./benchmark.py                  # custom Bellman-Ford vs networkx -> plots/bf_latency.png (~3.5 min)

python3 -m unittest discover -s tests -t . -v
```

Requires Python 3.10+, `requests`; `networkx` and `matplotlib` for the benchmark and the networkx comparison test.

Example output (small market):

```
CYCLE  +10.79%  USD_KALSHI -> FED_CUT_JAN:YES -> USD_POLYMARKET -> USD_KALSHI
CYCLE   +8.34%  USD_POLYMARKET -> FED_CUT_JAN:NO -> USD_KALSHI -> USD_POLYMARKET
HEDGE   +5.00%  FED_CUT_JAN: YES@kalshi 0.420 + NO@polymarket 0.530 = 0.950
```

## How it works

### Graph model

| Vertex | Meaning |
|---|---|
| `USD_KALSHI`, `USD_POLYMARKET` | cash sitting on each exchange |
| `EVENT:YES`, `EVENT:NO` | holding one contract of that outcome |

| Edge | Rate |
|---|---|
| `USD_X -> EVENT:SIDE` (buy on exchange X) | `1 / ask` contracts per dollar |
| `EVENT:SIDE -> USD_X` (sell on exchange X) | `bid` dollars per contract |
| `USD_KALSHI <-> USD_POLYMARKET` (move cash) | `0.99` (assumed 1% transfer cost) |

A loop of trades is profitable when the product of its rates is > 1. Each edge stores
`weight = -ln(rate)`, so

    product > 1   <=>   sum of ln(rate) > 0   <=>   sum of -ln(rate) < 0

and a profitable loop is exactly a **negative-weight cycle**. Bellman-Ford finds it.

### Components

| File | What it does | Course topic |
|---|---|---|
| `graph.py` | `AdjacencyListGraph`: `dict[str, dict[str, float]]`, stores `-ln(rate)`, `keep_best` keeps the better of two quotes for the same edge | Graphs, adjacency lists, hash tables |
| `bellman_ford.py` | `find_negative_cycle` (virtual source, V-1 relaxation passes with early exit, a V-th pass to detect, walk predecessors back V steps to land on the cycle), `cycle_product` | Shortest paths, Bellman-Ford |
| `additive_arb.py` | Groups contracts by `event_id` in a dict for O(1) lookups and checks `YES_ask(A) + NO_ask(B) < 1` across exchanges | Hash tables |
| `ranker.py` | `OpportunityRanker`: max-heap via `heapq` on negated profit, with a counter as tie-breaker; `top_k` is non-destructive | Heaps, priority queues |
| `arb_scanner.py` | Reads quotes, builds the graph, finds up to 10 cycles (cuts the "buy" edge of each cycle found and reruns), runs the additive check, prints the top 10 | |
| `fetch_markets.py` | Pulls live quotes from the public Kalshi and Polymarket APIs | |
| `synthetic.py` | Generates large arbitrage-free markets with one optional planted mispricing | |
| `benchmark.py` | Times custom Bellman-Ford vs `networkx.negative_edge_cycle` | Big-O analysis |

### Bootstrap subproject

The bootstrap extends the graph homework: `AdjacencyListGraph` and Bellman-Ford negative-cycle
detection are implemented by hand (no libraries), then checked against and benchmarked against
`networkx` on the project's own market graphs (`tests/test_scanner.py::test_08`, `benchmark.py`).

## Data

| File | Source | Size | Purpose |
|---|---|---|---|
| `data/kalshi_small.csv`, `data/polymarket_small.csv` | hand-made | 3 events | one known arbitrage (`FED_CUT_JAN`) and two fair events, small enough to check by hand |
| `data/kalshi_large.csv`, `data/polymarket_large.csv` | real API snapshot, Dec 8, 2026 | 3,978 quotes, V = 2,202, E = 4,016 | realistic graph |
| `data/synthetic_large.csv` | `synthetic.py`, seed 20312 | 2,001 events, V = 4,004, E = 16,010 | large graph with a guaranteed answer |
| `data/event_map.csv` | built by matching names | 105 pairs (104 were live on both sites at snapshot time) | which Kalshi ticker and Polymarket slug are the same event |

**APIs** (public market data, no API key):
- Kalshi: `GET https://api.elections.kalshi.com/trade-api/v2/markets` (and `/markets/{ticker}`). Gives `yes_bid_dollars`, `yes_ask_dollars`, `no_bid_dollars`, `no_ask_dollars` as decimal strings.
- Polymarket: `GET https://gamma-api.polymarket.com/markets` (filter `slug=`). Gives `bestBid` / `bestAsk` for YES. Polymarket has a single order book per market, so the NO prices are derived: `NO bid = 1 - YES ask`, `NO ask = 1 - YES bid`.

**Matching events.** Matching titles automatically across the two sites is unreliable ("J.D. Vance" vs "JD Vance", different wording, different deadlines), so `event_map.csv` pairs up markets from series that are clearly the same question: 2028 Democratic and Republican nomination candidates (matched by candidate name) and five Dec 9 Champions League games (home / away / draw). Matched events share one `event_id`; every other market keeps its own id (`K_...` / `P_...`), which makes the graph bigger without creating fake links.

**Why a synthetic dataset.** A real snapshot can't be used to test "is the planted cycle found?" because nobody knows the right answer ahead of time, and the answer changes every time the data is re-downloaded. `synthetic.py` builds a large market where every event is quoted on both exchanges around the same fair price with at least a 1¢ spread and at most 0.4¢ drift, which makes it **provably arbitrage-free**. It then adds exactly one mispriced event (`SYNTH_PLANTED`: Kalshi YES ask 0.52, Polymarket YES bid 0.58). This gives a large test case with a known answer:
- the scanner must find cycles that touch **only** the planted event and the two cash vertices;
- with the plant turned off, it must find nothing.

The real snapshot is still tested, but for internal consistency and agreement with networkx, not for a fixed answer.

**Price band.** Quotes below $0.02 or above $0.98 are ignored. In the real data, long-shot candidates trade at $0.001-$0.007, where a single tick is most of the price: buying at 0.001 on one site and selling at 0.005 on the other looks like +400% but is a fraction of a cent on a nearly empty book.

## Results on the real snapshot

The scanner found two genuine cross-exchange gaps on Dec 8, 2026:

```
HEDGE   +3.60%  NOM28_GOP_J_VANCE: YES@kalshi 0.320 + NO@polymarket 0.644 = 0.964
HEDGE   +1.50%  NOM28_DEM_A_BESHEAR: YES@polymarket 0.033 + NO@kalshi 0.952 = 0.985
```

Both were checked by hand against the raw API responses (Kalshi J.D. Vance 0.31 / 0.32 vs Polymarket 0.356 / 0.357). For HEDGE lines the percentage is the profit per $1 payout: pay $0.964 now, collect $1.00 at resolution, so 3.6¢ profit (a 3.7% return on the $0.964). Gaps like this can last because the money is locked up until the 2028 nomination, trading and withdrawal fees eat into small gaps, and not every trader can use both exchanges (Polymarket marks many markets as restricted by region). So the "free" 3.6% is really a return spread over about a year and a half, before fees.

**Known limitation: the cycle percentages are inflated.** The graph treats a contract bought on Kalshi as if it could be sold on Polymarket. Economically that "sale" is a short, i.e. buying the NO side there, which ties up about $1 of extra capital per contract. Relative returns on cheap contracts also blow up: a 1.5¢ gap on a 3.3¢ contract is +45% per dollar. That's why the real-data cycles show +45-60% while the actual locked-in profit is the HEDGE number. A better model would charge the capital cost of the opposite side on the "sell" edge.

## Testing

`python3 -m unittest discover -s tests -t . -v` runs **34 tests**, all passing (~15 s).

Run from the project root:

```bash
python3 -m unittest discover -s tests -t . -v                                     # everything
python3 tests/test_graph.py                                                       # one file (any test_*.py)
python3 -m unittest -v tests.test_bellman_ford                                    # one file, as a module
python3 -m unittest -v tests.test_scanner.ScannerTests.test_03_small_finds_cycle  # one test
python3 -m unittest discover -s tests -t . -v -k synthetic                        # tests whose name matches
```

In VS Code, the Testing panel (flask icon) finds the same tests through `.vscode/settings.json`.
The two `synthetic` tests and the `real_snapshot` / `networkx` tests are the slow ones (~2-8 s each),
because they run Bellman-Ford on graphs with thousands of vertices.

| File | Tests | Covers |
|---|---|---|
| `test_graph.py` | 7 | empty graph, `-ln(rate)` storage, no `-0.0` for rate 1, neighbours / edges, `keep_best`, rejects 0 / negative / NaN / inf / bool rates without changing the graph, `remove_edge` |
| `test_bellman_ford.py` | 6 | empty and single vertex, DAG, break-even cycle (product exactly 1, must not be a false positive), losing cycle, a 3-currency arbitrage, a cycle with a tail plus a disconnected component (the tail must not be reported), edges come back in forward order |
| `test_additive_arb.py` | 6 | one-direction and two-direction hedges, exactly $1.00 is not arbitrage, different events are never mixed, invalid prices raise `ValueError`, empty market |
| `test_ranker.py` | 5 | max-heap ordering, ties come out in insertion order (no dataclass comparison crash), `top_k` doesn't pop, empty pop raises `IndexError`, cycles and hedges ranked together |
| `test_scanner.py` | 10 | CSV parsing, graph construction (vertex / edge counts, rates), penny quotes filtered, **small files: the known cycle is found with product 0.47 / 0.42 × 0.99**, one exchange alone finds nothing, **synthetic large: only the planted cycle is found**, synthetic without the plant finds nothing, real snapshot: every cycle closes, has product > 1 and recomputes to the same product, **custom Bellman-Ford agrees with networkx on small and real data**, `main()` output with mocked files and stdout |

## Performance

`benchmark.py` times `find_negative_cycle` against `networkx.negative_edge_cycle` on synthetic markets
(best of 3 runs, the two must agree before a time is recorded):

| V | E | arbitrage? | custom (s) | networkx (s) |
|---:|---:|:---:|---:|---:|
| 52 | 202 | no | 0.0000 | 0.0001 |
| 502 | 2,002 | no | 0.0004 | 0.0012 |
| 5,002 | 20,002 | no | 0.0047 | 0.0153 |
| 54 | 210 | yes | 0.0007 | 0.0026 |
| 504 | 2,010 | yes | 0.0622 | 0.2449 |
| 1,004 | 4,010 | yes | 0.2632 | 1.0092 |
| 2,004 | 8,010 | yes | 1.1497 | 4.3032 |
| 5,004 | 20,010 | yes | 7.9261 | 35.4638 |

![latency plot](plots/bf_latency.png)

- **No arbitrage: about O(E) in practice.** Every distance starts at 0 (virtual source), and in this graph shortest paths are only a few edges long, so a pass with no updates comes after a handful of passes and the early exit stops the search. Time grows about linearly with V.
- **Arbitrage present: Θ(V · E).** A negative cycle keeps lowering distances on every pass, so the early exit never fires and all V − 1 passes run. With E ≈ 4V that is O(V²): doubling V roughly quadruples the time (0.26 s → 1.15 s → 7.9 s), which is why the left panel of the plot curves upward while the right panel is a straight line.
- **Custom vs networkx.** The hand-written version is about 3-4× faster on these graphs. `networkx.negative_edge_cycle` temporarily adds a new node with an edge to every vertex (V extra edges), runs its general-purpose, queue-based Bellman-Ford from that node, then removes the node again. That version keeps a *list* of predecessors per vertex, looks up each weight through a function call, and counts how often each vertex is relaxed, so it does more work per relaxation than a plain loop over an edge list. Both are still Θ(V · E) in the worst case: the gap is a constant factor, not a better Big-O.
- The full scan on the real snapshot (V = 2,202) takes about 6 s, because finding up to 10 cycles reruns Bellman-Ford after each one, and every run with a cycle present costs the full V · E.
- Other parts are cheap: the additive check is O(n) with dict lookups, ranker push / pop are O(log n), and `top_k` is O(n log k).

## Possible extensions

- Charge the capital cost of the opposite side on "sell" edges so cycle returns match the hedge returns.
- Use real per-exchange fees instead of a flat 1% transfer cost.
- Match more events automatically (fuzzy title matching plus resolution-date checks).
- Rerun Bellman-Ford only near changed edges when new ticks arrive, instead of rebuilding the whole graph.
