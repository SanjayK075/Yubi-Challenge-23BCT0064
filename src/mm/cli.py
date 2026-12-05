"""Command-line entry point.

  python run.py              benchmark + arena + chart (the evaluation run)
  python run.py --quick      smaller benchmark (for a fast check)
  python run.py --seeds 30   more seeds, tighter confidence intervals (slower)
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
from .backtest import DEFAULT_STEPS, make_agent, run_arena, run_suite, summarise
from .market import HELD_OUT_REGIMES, REGIMES, TUNING_REGIMES, Market
from .risk import RiskLimits
from .stats import mean_ci, paired_compare, percentiles
from .tune import load_params, tune

ROOT = Path(__file__).resolve().parents[2]
PARAMS_FILE = ROOT / "configs" / "tuned_params.json"
DEFAULT_SEEDS = 10                   # seeds 1000.. are never used during tuning
AGENTS = ("fixed", "as_only", "adaptive")


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _table(summary: list[dict]) -> str:
    head = ("| Regime | Agent | Mean PnL ± 95% CI | PnL std | Win rate | Sharpe | Worst drawdown "
            "| Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |")
    lines = [head, "|" + "---|" * 12]
    for s in summary:
        tag = "" if s["regime"] in TUNING_REGIMES else " (held out)"
        lines.append(
            f"| {s['regime']}{tag} | {s['agent']} | {s['mean_pnl']:.0f} ± {s['ci95']:.0f} | {s['pnl_std']:.0f} "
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


def _add_ci(summary: list[dict], rows) -> None:
    for s in summary:
        pnls = [r.pnl for r in rows if r.agent == s["agent"] and r.regime == s["regime"]]
        s["ci95"] = mean_ci(pnls)[1]


def _paired(rows, regimes) -> list[dict]:
    """Adaptive vs each baseline on the same seeds, for PnL and worst drawdown."""
    out = []
    for regime in regimes:
        by = {}
        for r in rows:
            if r.regime == regime:
                by.setdefault(r.agent, {})[r.seed] = r
        if "adaptive" not in by:
            continue
        seeds = sorted(by["adaptive"])
        for base in ("fixed", "as_only"):
            if base not in by:
                continue
            for metric, higher in (("pnl", True), ("max_drawdown", False)):
                a = [getattr(by["adaptive"][s], metric) for s in seeds]
                b = [getattr(by[base][s], metric) for s in seeds]
                out.append(dict(regime=regime, vs=base, metric=metric,
                                **paired_compare(a, b, higher_is_better=higher)))
    return out


def _paired_table(comp: list[dict]) -> str:
    lines = ["| Regime | Adaptive vs | Metric | Mean difference [95% CI] | Adaptive better | p-value |",
             "|---|---|---|---|---|---|"]
    for c in comp:
        tag = "" if c["regime"] in TUNING_REGIMES else " (held out)"
        name = "PnL (higher better)" if c["metric"] == "pnl" else "drawdown (lower better)"
        sig = " *" if c["p_value"] < 0.05 else ""
        lines.append(f"| {c['regime']}{tag} | {c['vs']} | {name} | {c['mean_diff']:+.0f} "
                     f"[{c['ci_low']:+.0f}, {c['ci_high']:+.0f}] | {c['wins']}/{c['n']} "
                     f"| {c['p_value']:.3f}{sig} |")
    return "\n".join(lines)


def _latency(params, steps: int) -> list[dict]:
    """Time every decision (strategy + risk check) and every simulation step."""
    out = []
    for kind in ("fixed", "as_only", "adaptive"):
        decide, step = [], []
        for regime in ("calm", "toxic", "jumpy"):
            m = Market(REGIMES[regime], 1000, steps, [make_agent(kind, params)]).run()
            decide += next(iter(m.slots.values())).decide_ns
            step += m.step_ns
        d, st = percentiles(decide), percentiles(step)
        out.append(dict(agent=kind, decisions=d["n"], decide_p50_us=d["p50"],
                        decide_p99_us=d["p99"], decide_max_us=d["max"],
                        step_p50_us=st["p50"], step_p99_us=st["p99"],
                        steps_per_sec=1e6 / max(st["p50"], 1e-9)))
    return out


def _latency_table(lat: list[dict]) -> str:
    lines = ["| Agent | Decisions timed | Decision p50 (µs) | p99 (µs) | max (µs) "
             "| Full step p50 (µs) | Step p99 (µs) | Steps/s (at p50) |",
             "|---|---|---|---|---|---|---|---|"]
    for r in lat:
        lines.append(f"| {r['agent']} | {r['decisions']} | {r['decide_p50_us']:.1f} "
                     f"| {r['decide_p99_us']:.1f} | {r['decide_max_us']:.0f} | {r['step_p50_us']:.1f} "
                     f"| {r['step_p99_us']:.1f} | {r['steps_per_sec']:,.0f} |")
    return "\n".join(lines)


def bench(args) -> int:
    t0 = time.time()
    params = load_params(PARAMS_FILE)
    limits = RiskLimits()
    n = 3 if args.quick else args.seeds
    seeds = range(1000, 1000 + n)
    arena_seeds = seeds
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    print(f"Parameters: {PARAMS_FILE.name if PARAMS_FILE.exists() else 'defaults'}")
    print(f"Benchmark: {len(AGENTS)} agents x {len(REGIMES)} regimes x {len(seeds)} "
          f"out-of-sample seeds x {args.steps} steps")
    rows = run_suite(AGENTS, list(REGIMES), seeds, params, args.steps, limits)
    summary = summarise(rows)
    _add_ci(summary, rows)
    comparison = _paired(rows, list(REGIMES))
    _write_csv(out / "benchmark_episodes.csv", [asdict(r) for r in rows])
    _write_csv(out / "benchmark_summary.csv", summary)
    _write_csv(out / "paired_comparison.csv", comparison)

    print("Arena: all three agents trading in the same market")
    arena = [m for reg in ("toxic", "volatile", "spoof") for s in arena_seeds
             for m in run_arena(params, reg, s, args.steps, limits)]
    arena_summary = summarise(arena)
    _add_ci(arena_summary, arena)
    arena_comparison = _paired(arena, ["toxic", "volatile", "spoof"])
    _write_csv(out / "arena_paired_comparison.csv", arena_comparison)

    print("Latency: timing every decision and every simulation step")
    latency = _latency(params, args.steps)
    _write_csv(out / "latency.csv", latency)
    _write_csv(out / "arena_summary.csv", arena_summary)

    chart = _chart(params, out / "adaptive_toxic_episode.png", args.steps)

    breaches = sum(r.limit_breaches for r in rows + arena)
    report = [
        "# Benchmark results", "",
        f"Out-of-sample seeds {seeds.start}-{seeds.stop - 1} ({len(seeds)} per regime, alone "
        f"and in the arena), {args.steps} steps per episode. "
        f"Money in ticks (1 tick = 0.01). Tuned on regimes {list(TUNING_REGIMES)} with seeds 0-5; "
        f"regimes {list(HELD_OUT_REGIMES)} were never used for tuning.", "",
        "## Each agent alone in the market", "", _table(summary), "",
        "## Paired comparison (same seeds), each agent alone", "",
        "Mean difference = adaptive minus baseline, with a bootstrap 95% interval. "
        "'Adaptive better' counts seeds where adaptive won. p-value: exact two-sided sign test "
        "(* = below 0.05).", "", _paired_table(comparison), "",
        "## Arena: three agents in one market", "", _table(arena_summary), "",
        "### Arena paired comparison", "", _paired_table(arena_comparison), "",
        "## Latency", "",
        f"Timed with time.perf_counter_ns over {args.steps}-step runs in calm, toxic and jumpy "
        "regimes (seed 1000). 'Decision' = strategy + risk check; 'full step' = all "
        "participants plus matching. Single-threaded CPython; machine-dependent.", "",
        _latency_table(latency), "",
        f"Position-limit breaches across all runs: **{breaches}**", "",
        f"Runtime: {time.time() - t0:.1f} s",
    ]
    (out / "summary.md").write_text("\n".join(report) + "\n")
    print()
    print(_table(summary))
    print()
    print("Paired comparison (adaptive minus baseline, same seeds)")
    print(_paired_table(comparison))
    print()
    print("Arena")
    print(_table(arena_summary))
    print()
    print("Arena paired comparison")
    print(_paired_table(arena_comparison))
    print()
    print("Latency")
    print(_latency_table(latency))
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
    ap.add_argument("--seeds", type=int, default=DEFAULT_SEEDS,
                    help="out-of-sample seeds per regime (default 10; e.g. 30 for tighter intervals)")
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
