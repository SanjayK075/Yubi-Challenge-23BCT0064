# Adversarial Market-Making Agent

**Yubi Engineering Campus Challenge · Problem 3**
**SANJAY K · VIT Vellore · 23BCT0064**

This is a trading bot that acts as a market maker. It keeps a buy price and a sell price in the order book and earns the small gap between them. The hard part is not losing that money back, either by getting stuck with too much stock when the price moves, or by trading with people who already know where the price is heading.

To test it properly, I also built a small exchange simulator, a risk manager with hard limits, two simpler bots to compare against, and a benchmark that runs on data the agent never saw during tuning.

## Run it with one command

You only need Docker. From this folder:

```bash
docker build -t yubi-mm . ; docker run --rm yubi-mm
```

I used `;` instead of `&&` so the same line works in Windows PowerShell. If the build fails, the run will say "image not found", so fix the build first.

What happens:
- **Build** (~35 s): installs pinned dependencies and runs all 42 tests. If any safety rule is broken, the build stops.
- **Run** (~40 s): benchmarks the agents on unseen seeds and prints result tables, statistics and latency.

The whole thing finishes in well under 3 minutes (not counting the first download of the Python base image).

To keep the output files (CSVs, `summary.md`, chart) on your machine:

```bash
docker run --rm -v "$(pwd)/results:/app/results" yubi-mm     # Linux / macOS / Git Bash
docker run --rm -v "${PWD}/results:/app/results" yubi-mm     # Windows PowerShell
```

### Without Docker

With Python 3.12:

```bash
pip install -r requirements.txt
python -m pytest          # 42 tests: unit, edge-case, property-based and invariant
python run.py             # benchmark (~40 s)
python run.py --seeds 30  # more seeds, tighter confidence intervals (slower)
python run.py --quick     # small, fast benchmark
python run.py tune        # redo the parameter tuning (~6-7 min)
```

## How it works

**The three bots compared** (all go through the same risk manager):

| Bot | What it does |
|---|---|
| `fixed` | Always quotes mid ± 3 ticks. No inventory control. The simple baseline. |
| `as_only` | Avellaneda-Stoikov: leans quotes against inventory and widens the spread in volatile markets. |
| `adaptive` | My agent: `as_only` plus a micro-price and order-flow signal, and a toxicity score that widens and shrinks quotes when it keeps getting picked off. |

**What one simulation step looks like:**

```
background liquidity refreshes -> spoofer (spoof market only) -> noise traders
-> informed traders -> each agent: MarketView -> strategy -> RiskManager -> order book
```

**What `run.py` does:**

```
1. load the tuned parameters from configs/tuned_params.json
2. benchmark: 3 bots x 7 market types x 10 unseen seeds x 2000 steps,
   with 95% confidence intervals and seed-by-seed comparisons
3. arena: all 3 bots trading in the same market (toxic, volatile, spoof)
4. latency: timing of every decision and every simulation step (p50 / p99 / max)
5. write everything to results/; exit with code 1 if any position limit was broken
```

**Market types.** I tuned only on `calm`, `volatile` and `toxic`. The other four (`jumpy`, `thin`, `trend`, `spoof`) were kept aside purely for testing, so the results show whether the agent generalises rather than memorises.

## Safety rules (checked every step)

- Position never goes beyond ±50.
- The order book is never crossed, and no order fills more than its size.
- Cash and units always add up across everyone, fees included.
- If losses hit −3000 ticks, a kill switch allows only reducing the position, and stays on.
- Garbage input from a strategy (NaN, infinity, negative or huge sizes) is cleaned or rejected.

## Project layout

```
src/mm/
  orderbook.py   limit order book: price-time priority, self-trade prevention, integer ticks
  market.py      simulator: hidden true value, background, noise, informed and spoofing
                 traders, double-entry ledger, the 7 market types
  models.py      MarketView and Quote, the only contract between market and agent
  agents.py      the fixed baseline and my adaptive market maker
  risk.py        risk manager: position, size, price band, post-only, kill switch
  backtest.py    episodes, arena and metrics (PnL, Sharpe, drawdown, markout, ...)
  tune.py        random-search tuning on the tuning markets and seeds only
  stats.py       confidence intervals, paired bootstrap, sign test, latency percentiles
  cli.py         command-line runner and report writer
configs/         tuned parameters
tests/           unit, property-based (Hypothesis) and invariant tests
results/         latest benchmark report and chart
SUBMISSION.md    technical write-up
```

## Plugging into another exchange (for example, the tournament)

The strategy only depends on `MarketView` and `Quote` in `src/mm/models.py`. To connect it to a different exchange, write a small adapter that:

1. builds a `MarketView` from that exchange's data (best bid/ask and sizes without our own orders, recent trades, our position, cash and fills);
2. calls `agent.on_tick(view)` and passes the result through `RiskManager.approve`;
3. cancels our old orders and places the approved quotes as post-only limit orders.

The tournament's API wasn't published with the problem statement, so this adapter isn't included yet.

## Honest limitations

- Everything is tested in my own simulator. Real opponents may behave differently.
- Trading alone, the agent is much safer than the baseline (lower drawdown on 69 of 70 seeds), but not always more profitable. It is weakest in the `spoof` market, where fake orders move its micro-price.
- It is pure Python, chosen for readability. A C++ or Rust matching core would be the next step for speed.
