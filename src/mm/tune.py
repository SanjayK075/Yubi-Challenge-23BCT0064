"""Random-search tuning of the adaptive agent's parameters.

Objective = 0.5 x score trading alone + 0.5 x score in an arena against the
two baseline agents (the tournament is head-to-head, so tuning alone was not
enough: an agent that widens its spread looks safe alone but loses all its
flow to competitors).

Tuning uses only the TUNING_REGIMES and TUNING_SEEDS. The benchmark later
reports results on different seeds and on regimes never seen here, so the
reported numbers are not the numbers we optimised.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .agents import MMParams
from .backtest import run_arena, run_suite, score
from .market import TUNING_REGIMES

TUNING_SEEDS = range(0, 6)
ARENA_SEEDS = range(0, 3)
SEARCH_SPACE = {
    # name: (low, high, kind)
    "gamma": (0.005, 0.08, "log"),
    "horizon": (10.0, 60.0, "float"),
    "k": (0.2, 1.5, "float"),
    "min_half_spread": (1.0, 3.0, "float"),
    "max_half_spread": (6.0, 20.0, "float"),
    "micro_weight": (0.0, 1.0, "float"),
    "micro_cap": (0.5, 3.0, "float"),
    "flow_alpha": (0.05, 0.4, "float"),
    "flow_coef": (0.0, 3.0, "float"),
    "tox_widen": (0.0, 3.0, "float"),
    "tox_size_cut": (0.0, 0.8, "float"),
    "tox_flow_weight": (0.2, 0.8, "float"),
    "base_size": (3, 10, "int"),
    "inventory_soft_limit": (15, 50, "int"),
}


def sample(rng: np.random.Generator) -> MMParams:
    d = {}
    for name, (lo, hi, kind) in SEARCH_SPACE.items():
        if kind == "log":
            d[name] = float(math.exp(rng.uniform(math.log(lo), math.log(hi))))
        elif kind == "int":
            d[name] = int(rng.integers(lo, hi + 1))
        else:
            d[name] = float(rng.uniform(lo, hi))
    return MMParams.from_dict(d)


def objective(params: MMParams, steps: int) -> float:
    alone = run_suite(["adaptive"], TUNING_REGIMES, TUNING_SEEDS, params, steps)
    arena = [m for regime in TUNING_REGIMES for s in ARENA_SEEDS
             for m in run_arena(params, regime, s, steps) if m.agent == "adaptive"]
    return 0.5 * score(alone) + 0.5 * score(arena)


def tune(trials: int = 60, seed: int = 11, steps: int = 2000,
         out: Path | None = None, verbose: bool = True) -> tuple[MMParams, float]:
    rng = np.random.default_rng(seed)
    candidates = [MMParams()] + [sample(rng) for _ in range(trials - 1)]
    best, best_score = None, -math.inf
    for i, params in enumerate(candidates):
        s = objective(params, steps)
        if s > best_score:
            best, best_score = params, s
        if verbose:
            print(f"trial {i:3d}  score {s:9.1f}  best {best_score:9.1f}")
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        rounded = {k: (round(v, 4) if isinstance(v, float) else v)
                   for k, v in best.to_dict().items()}
        out.write_text(json.dumps({"score": round(best_score, 1), "trials": trials,
                                   "tuning_regimes": list(TUNING_REGIMES),
                                   "tuning_seeds": list(TUNING_SEEDS),
                                   "arena_seeds": list(ARENA_SEEDS),
                                   "objective": "0.5*alone + 0.5*arena",
                                   "params": rounded}, indent=2) + "\n")
    return best, best_score


def load_params(path: Path) -> MMParams:
    if not path.exists():
        return MMParams()
    return MMParams.from_dict(json.loads(path.read_text())["params"])
