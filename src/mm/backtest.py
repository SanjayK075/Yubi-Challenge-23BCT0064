"""Run episodes and compute metrics. All money values are in ticks."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .agents import AdaptiveMarketMaker, FixedSpreadAgent, MMParams, as_only_params
from .market import REGIMES, Fees, Market
from .risk import RiskLimits

DEFAULT_STEPS = 2000


@dataclass
class EpisodeMetrics:
    agent: str
    regime: str
    seed: int
    pnl: float                 # final PnL, position valued at the true value
    sharpe: float              # mean / std of per-step PnL change x sqrt(steps); not annualised
    max_drawdown: float
    mean_abs_inventory: float
    max_abs_inventory: int
    volume: int
    informed_share: float      # share of our volume traded against informed traders
    markout_20: float           # average ticks gained per unit, 20 steps after each fill
    killed: bool
    limit_breaches: int        # steps with |position| > max_position (must be 0)


def make_agent(kind: str, params: MMParams, record: bool = False):
    if kind == "fixed":
        return FixedSpreadAgent(name="fixed")
    if kind == "as_only":
        return AdaptiveMarketMaker(as_only_params(params), name="as_only", record=record)
    if kind == "adaptive":
        return AdaptiveMarketMaker(params, name="adaptive", record=record)
    raise ValueError(kind)


def episode_metrics(market: Market, name: str, limits: RiskLimits) -> EpisodeMetrics:
    slot = market.slots[name]
    mtm = np.asarray(slot.mtm)
    pos = np.asarray(slot.position)
    changes = np.diff(mtm, prepend=0.0)
    std = changes.std()
    sharpe = float(changes.mean() / std * math.sqrt(len(changes))) if std > 0 else 0.0
    drawdown = float(np.max(np.maximum.accumulate(mtm) - mtm)) if len(mtm) else 0.0
    volume = sum(slot.volume_by_counterparty.values())
    informed = slot.volume_by_counterparty.get("informed", 0)
    mids = market.mid_series
    marks = [f.side * (mids[min(f.step + 20, len(mids) - 1)] - f.price) * f.qty
             for f in slot.fills]
    return EpisodeMetrics(
        agent=name, regime=market.regime.name, seed=-1,
        pnl=market.final_pnl(name), sharpe=sharpe, max_drawdown=drawdown,
        mean_abs_inventory=float(np.abs(pos).mean()) if len(pos) else 0.0,
        max_abs_inventory=int(np.abs(pos).max()) if len(pos) else 0,
        volume=volume, informed_share=informed / volume if volume else 0.0,
        markout_20=sum(marks) / volume if volume else 0.0,
        killed=slot.risk.killed,
        limit_breaches=int((np.abs(pos) > limits.max_position).sum()),
    )


def run_episode(kind: str, regime: str, seed: int, params: MMParams,
                steps: int = DEFAULT_STEPS, limits: RiskLimits = RiskLimits(),
                fees: Fees = Fees()) -> EpisodeMetrics:
    agent = make_agent(kind, params)
    market = Market(REGIMES[regime], seed, steps, [agent], limits, fees).run()
    m = episode_metrics(market, agent.name, limits)
    m.seed = seed
    return m


def run_suite(kinds, regimes, seeds, params: MMParams, steps: int = DEFAULT_STEPS,
              limits: RiskLimits = RiskLimits(), fees: Fees = Fees()) -> list[EpisodeMetrics]:
    # Each agent trades alone in the same market (same seed), so differences
    # come from the strategy, not from a different market path.
    return [run_episode(k, r, s, params, steps, limits, fees)
            for r in regimes for s in seeds for k in kinds]


def run_arena(params: MMParams, regime: str, seed: int, steps: int = DEFAULT_STEPS,
              limits: RiskLimits = RiskLimits()) -> list[EpisodeMetrics]:
    """All three agents in ONE market, competing for the same order flow."""
    agents = [make_agent(k, params) for k in ("fixed", "as_only", "adaptive")]
    market = Market(REGIMES[regime], seed, steps, agents, limits).run()
    out = []
    for a in agents:
        m = episode_metrics(market, a.name, limits)
        m.seed = seed
        out.append(m)
    return out


def summarise(rows: list[EpisodeMetrics]) -> list[dict]:
    """Average metrics per (agent, regime)."""
    groups: dict[tuple[str, str], list[EpisodeMetrics]] = {}
    for r in rows:
        groups.setdefault((r.agent, r.regime), []).append(r)
    out = []
    for (agent, regime), g in groups.items():
        pnls = np.array([r.pnl for r in g])
        out.append(dict(
            agent=agent, regime=regime, episodes=len(g),
            mean_pnl=float(pnls.mean()),
            pnl_std=float(pnls.std(ddof=1)) if len(g) > 1 else 0.0,
            win_rate=float((pnls > 0).mean()),
            mean_sharpe=float(np.mean([r.sharpe for r in g])),
            worst_drawdown=float(max(r.max_drawdown for r in g)),
            mean_abs_inv=float(np.mean([r.mean_abs_inventory for r in g])),
            max_abs_inv=int(max(r.max_abs_inventory for r in g)),
            informed_share=float(np.mean([r.informed_share for r in g])),
            markout_20=float(np.mean([r.markout_20 for r in g])),
            kills=int(sum(r.killed for r in g)),
            limit_breaches=int(sum(r.limit_breaches for r in g)),
        ))
    return out


def score(rows: list[EpisodeMetrics]) -> float:
    """Objective used for tuning: average PnL minus half the average drawdown,
    with a large penalty for hitting the kill switch."""
    return float(np.mean([r.pnl - 0.5 * r.max_drawdown - (5000 if r.killed else 0)
                          for r in rows]))
