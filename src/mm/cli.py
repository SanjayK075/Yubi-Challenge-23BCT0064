"""Command-line entry point.

  python run.py              benchmark + arena + chart (the evaluation run)
  python run.py --quick      smaller benchmark (for a fast check)
  python run.py tune         re-tune parameters (about 6-7 minutes)
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import asdict
from pathlib import Path

from .agents import AdaptiveMarketMaker
from .backtest import DEFAULT_STEPS, run_arena, run_suite, summarise
from .market import HELD_OUT_REGIMES, REGIMES, TUNING_REGIMES, Market
from .risk import RiskLimits
from .tune import load_params, tune

ROOT = Path(__file__).resolve().parents[2]
PARAMS_FILE = ROOT / "configs" / "tuned_params.json"
TEST_SEEDS = range(1000, 1005)       # never used during tuning
AGENTS = ("fixed", "as_only", "adaptive")


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _table(summary: list[dict]) -> str:
    head = ("| Regime | Agent | Mean PnL | PnL std | Win rate | Sharpe | Worst drawdown "
            "| Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |")
    lines = [head, "|" + "---|" * 12]
    for s in summary:
        tag = "" if s["regime"] in TUNING_REGIMES else " (held out)"
        lines.append(
            f"| {s['regime']}{tag} | {s['agent']} | {s['mean_pnl']:.0f} | {s['pnl_std']:.0f} "
            f"| {s['win_rate']:.0%} | {s['mean_sharpe']:.1f} | {s['worst_drawdown']:.0f} "
            f"| {s['mean_abs_inv']:.1f} | {s['informed_share']:.0%} | {s['markout_20']:.2f} "
            f"| {s['kills']} | {s['limit_breaches']} |")
    return "\n".join(lines)


def _chart(params, out: Path, steps: int) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    agent = AdaptiveMarketMaker(params, record=True)
    m = Market(REGIMES["toxic"], 1000, steps, [agent]).run()
    h = agent.history
    x = [r["step"] for r in h]
    fig, ax = plt.subplots(4, 1, figsize=(11, 10), sharex=True)
    ax[0].plot(m.value[:steps], lw=0.8, label="true value (hidden)", color="#999999")
    ax[0].plot(x, [r["bid"] for r in h], lw=0.6, label="our bid", color="#2a7ab0")
    ax[0].plot(x, [r["ask"] for r in h], lw=0.6, label="our ask", color="#c0504d")
    ax[0].set_ylabel("price (ticks)")
    ax[0].legend(loc="upper left", fontsize=8)
    ax[1].plot(m.slots[agent.name].position, lw=0.8, color="#444444")
    ax[1].set_ylabel("position")
    ax[2].plot(m.slots[agent.name].mtm, lw=0.8, color="#2e7d32")
    ax[2].set_ylabel("PnL (ticks)")
    ax[3].plot(x, [r["toxicity"] for r in h], lw=0.8, label="toxicity", color="#8e44ad")
    ax3b = ax[3].twinx()
    ax3b.plot(x, [r["half"] for r in h], lw=0.6, color="#e67e22", label="half spread")
    ax[3].set_ylabel("toxicity")
    ax3b.set_ylabel("half spread (ticks)")
    ax[3].set_xlabel("step")
    fig.suptitle("Adaptive agent, toxic regime, seed 1000 (out of sample)")
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return True


def bench(args) -> int:
    t0 = time.time()
    params = load_params(PARAMS_FILE)
    limits = RiskLimits()
    seeds = range(1000, 1002) if args.quick else TEST_SEEDS
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print(f"Parameters: {PARAMS_FILE.name if PARAMS_FILE.exists() else 'defaults'}")
    print(f"Benchmark: {len(AGENTS)} agents x {len(REGIMES)} regimes x {len(seeds)} "
          f"out-of-sample seeds x {args.steps} steps")
    rows = run_suite(AGENTS, list(REGIMES), seeds, params, args.steps, limits)
    summary = summarise(rows)
    _write_csv(out / "benchmark_episodes.csv", [asdict(r) for r in rows])
    _write_csv(out / "benchmark_summary.csv", summary)

    print("Arena: all three agents trading in the same market")
    arena = [m for reg in ("toxic", "volatile", "spoof") for s in seeds
             for m in run_arena(params, reg, s, args.steps, limits)]
    arena_summary = summarise(arena)
    _write_csv(out / "arena_summary.csv", arena_summary)

    chart = _chart(params, out / "adaptive_toxic_episode.png", args.steps)

    breaches = sum(r.limit_breaches for r in rows + arena)
    report = [
        "# Benchmark results", "",
        f"Out-of-sample seeds {list(seeds)}, {args.steps} steps per episode. "
        f"Money in ticks (1 tick = 0.01). Tuned on regimes {list(TUNING_REGIMES)} with seeds 0-5; "
        f"regimes {list(HELD_OUT_REGIMES)} were never used for tuning.", "",
        "## Each agent alone in the market", "", _table(summary), "",
        "## Arena: three agents in one market", "", _table(arena_summary), "",
        f"Position-limit breaches across all runs: **{breaches}**", "",
        f"Runtime: {time.time() - t0:.1f} s",
    ]
    (out / "summary.md").write_text("\n".join(report) + "\n")
    print()
    print(_table(summary))
    print()
    print("Arena")
    print(_table(arena_summary))
    print()
    print(f"Position-limit breaches: {breaches}")
    print(f"Files written to {out}/ (summary.md, CSVs{', chart' if chart else ''})")
    print(f"Total time: {time.time() - t0:.1f} s")
    return 1 if breaches else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="run.py", description="Adversarial market-making agent")
    ap.add_argument("command", nargs="?", default="bench", choices=["bench", "tune"])
    ap.add_argument("--quick", action="store_true", help="fewer seeds")
    ap.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    ap.add_argument("--trials", type=int, default=60, help="tuning trials")
    ap.add_argument("--out", default=str(ROOT / "results"))
    args = ap.parse_args(argv)
    if args.command == "tune":
        best, s = tune(args.trials, steps=args.steps, out=PARAMS_FILE)
        print(f"Best score {s:.1f}; saved to {PARAMS_FILE}")
        return 0
    return bench(args)


if __name__ == "__main__":
    sys.exit(main())
