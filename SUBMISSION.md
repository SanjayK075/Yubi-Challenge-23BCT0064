# Problem 3 – Adversarial Market-Making Agent

**Candidate Name:** SANJAY K
**Institution & Roll Identifier:** VIT Vellore | 23BCT0064
**GitHub Repository Link:** [https://github.com/SanjayK075/Yubi-Challenge-23BCT0064.git]
**Target Commit Hash:** [127a4ba4c6b816169f1dbe9346e740039a2fe6ff]

## 1. Problem Definition
Continuously quote a bid and an ask to earn the spread while surviving inventory risk and adverse selection (informed traders filling us just before the price moves against us).

## 2. Solution Approach with Use Case
1. Each step the agent sees the book (excluding its own orders), public trades, its position and fills.
2. It estimates fair value, skews quotes towards flat inventory, sets its spread from volatility, and reacts to toxic flow.
3. A risk manager clips every quote before it reaches the exchange.
4. One command tests everything and benchmarks on unseen data.

**Trade-offs:** a formula-based agent with 17 tuned parameters, not reinforcement learning: faster to build, explainable line by line, harder to over-fit. Passive-only orders: no crossing the spread, simpler invariants.

## 3. User Interface
Command line plus a generated report: `results/summary.md`, CSVs and a chart of quotes, inventory, PnL and toxicity over time.

## 4. System Architecture & Technical Approach
**Simulator:** hidden value follows a random walk with jumps/drift. Background liquidity quotes around a lagged value; noise traders pay up to a random distance from mid; informed traders see the value 20 steps ahead; a spoofer posts fake size. Seven regimes: three for tuning, four held out.

**Order book:** integer ticks, price-time priority, self-trade prevention, double-entry ledger.

**Agent:**
- Fair value = mid + 0.59 × capped micro-price tilt (±2.6 ticks) + flow tilt.
- Avellaneda-Stoikov with a rolling horizon T: reservation r = fair − q·γσ²T; half spread = ½γσ²T + (1/γ)ln(1+γ/k).
- Toxicity ∈ [0,1] = weighted EWMA of order-flow imbalance and fills whose 5-step markout is worse than −1 tick; it widens spread and cuts size, then decays.

**Tuning:** random search (60 trials) on 0.5 × alone + 0.5 × arena score (PnL − ½ drawdown − kill penalty), seeds 0–5. A single-agent-only version was rejected on validation seeds 500–504.

## 5. Invariants, Concurrency & Edge Conditions
Checked every step in full simulations (`check_invariants=True`):
- |position| ≤ 50: old quotes are cancelled before new ones; bid size ≤ 50 − q, ask size ≤ 50 + q.
- Book never crossed; no order fills beyond its size; agents never take liquidity.
- Units and cash conserved across all participants, fees included.
- Kill switch at −3000 ticks: reduce-only, latched. A jump can overshoot the threshold; the guarantee is that exposure stops growing.

Adversarial tests: a chaos agent sending NaN/∞/negative/oversized quotes, a crashing strategy, empty and one-sided books, spoofing, jumps, tight limits with fees. Hypothesis property tests cover the book and risk manager. 36 tests; seeded, deterministic runs.

## 6. Empirical Benchmarks & Performance Metrics
Out-of-sample seeds 1000–1004, 2000 steps, money in ticks (0.01), max position 50, taker fee 0.2 ticks. Python 3.12, CPU only. Benchmark runtime ≈ 17 s.

| Arena (3 agents, one market) | Adaptive PnL / Sharpe | AS-only | Fixed |
|---|---|---|---|
| toxic | **2997** / 10.5 | 1473 / 4.9 | −24 / 0.2 |
| volatile | **460** / 1.7 | −1222 / −2.8 | −225 / −0.3 |
| spoof (held out) | **3408** / 12.9 | 2140 / 8.4 | 1048 / 1.9 |

Trading alone, adaptive has the lowest worst drawdown in 6 of 7 regimes (e.g. toxic 288 vs fixed 2099) and 0 kills. The fixed baseline earns more raw PnL in calm, jumpy and spoof regimes, with 3–30× the drawdown. Alone, adaptive and AS-only are close; the extra layers mainly pay off against competitors. Zero position-limit breaches in all runs.

## 7. Trade-Off Analysis & Scalability Limits
- Pure Python: readability over speed (≈0.13 s per episode).
- Re-quoting every step loses queue priority but makes the position bound provable.
- My own simulator shows robustness across regimes, not proof against unknown opponents.

**At 10× scale:** `best()` sorts levels per call and every agent receives every trade. Remedy: cached best prices or a C++/Rust matching core, incremental updates, parallel episodes.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) for design discussion, code generation and debugging.
- **Volatility feedback loop (flawed logic):** the generated agent used a mid that included its own quotes, so its own skew looked like market movement. Estimated volatility rose to about 18 ticks² (true ≈ 1), the skew exploded, and the agent dumped inventory into the kill switch. Diagnosed by logging per-step state; fixed by using other participants' mid only.
- **Misleading simulator (wrong assumption):** informed flow was only about 8% of volume, so the naive baseline won everywhere. Informed traders were strengthened before tuning.
- **Bug:** a generated `types.py` shadowed Python's standard library; renamed.
- **Tuning target:** single-agent tuning produced an agent that lost head-to-head. The objective was changed to include arena results.
