# Adversarial Market-Making Agent (Yubi Challenge, Problem 3)

A market-making agent that quotes buy and sell prices, earns the spread, and
protects itself from inventory risk and informed ("toxic") traders. It comes
with its own order-book exchange simulator, a risk manager with tested hard
limits, two baseline agents for comparison, and a reproducible benchmark.

## One-command run

Needs Docker. From this folder:

```bash
docker build -t yubi-mm . ; docker run --rm yubi-mm
```

(Written with `;` so it also works in Windows PowerShell, which has no `&&`. If the
build fails, the run step fails with "image not found"; fix the build error first.)

The build installs pinned dependencies and **runs the full
test suite** (it fails if any invariant is broken); the run executes the
benchmark on out-of-sample data and prints the results tables, paired statistical
comparisons and latency. Measured time: about 35 s build + 40 s run (excluding the
first download of the base image).

To keep the output files (CSV tables, `summary.md`, chart) on your machine:

```bash
docker run --rm -v "$(pwd)/results:/app/results" yubi-mm          # Linux / macOS / Git Bash
docker run --rm -v "${PWD}/results:/app/results" yubi-mm          # Windows PowerShell
```

### Without Docker

Python 3.12:

```bash
pip install -r requirements.txt
python -m pytest        # 42 tests: unit, edge-case, property-based and invariant tests
python run.py           # benchmark (about 40 s)
python run.py --seeds 30  # more seeds, tighter confidence intervals (slower)
python run.py --quick   # smaller benchmark
python run.py tune      # re-run parameter tuning (about 6-7 min)
```

## Execution flow

```
run.py -> mm.cli
  1. load configs/tuned_params.json (produced by `python run.py tune`)
  2. benchmark: 3 agents x 7 market regimes x 10 unseen seeds x 2000 steps,
     with 95% confidence intervals and paired comparisons on identical seeds
  3. arena: all 3 agents trading in the same market (toxic, volatile, spoof)
  4. latency: time of every decision and every simulation step (p50 / p99 / max)
  5. write results/ (summary.md, CSVs, chart); exit code 1 if any position-limit breach

Every simulation step (mm.market.Market.run):
  background liquidity refreshes  ->  spoofer (spoof regime)  ->  noise traders
  ->  informed traders  ->  each agent: MarketView -> strategy -> RiskManager -> book
```

## Repository layout

```
src/mm/
  orderbook.py   price-time priority limit order book, self-trade prevention, integer ticks
  market.py      simulator: hidden true value, background liquidity, noise, informed
                 and spoofing traders; double-entry ledger; 7 market regimes
  models.py      MarketView / Quote: the only contract between market and agent
  agents.py      FixedSpreadAgent (baseline) and AdaptiveMarketMaker (main agent)
  risk.py        RiskManager: position, size, price-band, post-only, kill switch
  backtest.py    episodes, arena, metrics (PnL, Sharpe, drawdown, markout, ...)
  tune.py        random-search tuning on tuning regimes/seeds only
  stats.py       confidence intervals, paired bootstrap, sign test, latency percentiles
  cli.py         command-line runner and report
configs/tuned_params.json   tuned parameters (output of `python run.py tune`)
tests/                      unit, property-based (Hypothesis) and system invariant tests
SUBMISSION.md               technical write-up
```

## Plugging into another exchange (e.g. the tournament)

The strategy only depends on `MarketView` and `Quote` in `src/mm/models.py`.
To connect to a different exchange, write an adapter that:

1. builds a `MarketView` from that exchange's data (best bid/ask and sizes
   excluding our own orders, recent public trades, our position, cash and fills);
2. calls `agent.on_tick(view)` and passes the result through `RiskManager.approve`;
3. cancels our old orders and places the approved quote as post-only limit orders.

The tournament's interface was not published with the problem statement, so
this adapter is not included.

## Agents compared

| Agent | What it does |
|---|---|
| `fixed` | mid +/- 3 ticks, fixed size, no inventory control |
| `as_only` | Avellaneda-Stoikov quotes (inventory skew + volatility spread) |
| `adaptive` | `as_only` + capped micro-price + order-flow skew + toxicity score |

All three go through the same risk manager.
