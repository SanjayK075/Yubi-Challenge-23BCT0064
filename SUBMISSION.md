**Submission Header:** Problem 3 – Adversarial Market-Making Agent
**Candidate Name:** SANJAY K
**Institution & Roll Identifier:** VIT Vellore | 23BCT0064
**GitHub Repository Link:** https://github.com/SanjayK075/Yubi-Challenge-23BCT0064
**Target Commit Hash:** [SHA]

## 1. Problem Definition
Continuously quote a bid and an ask to earn the spread while surviving inventory risk and adverse selection (informed traders filling us just before the price moves against us).

## 2. Solution Approach with Use Case
1. Each step the agent sees the book (minus its own orders), trades, its position and fills.
2. It estimates fair value, skews quotes towards flat inventory, sets its spread from volatility, and reacts to toxic flow.
3. A risk manager clips every quote before the exchange.
4. One command tests and benchmarks on unseen data.

**Trade-offs:** 17 tuned formula parameters instead of reinforcement learning: explainable and harder to over-fit. Passive-only orders keep the invariants simple.

## 3. User Interface
Command line plus a report: `results/summary.md`, CSVs and a chart.

## 4. System Architecture & Technical Approach
**Simulator:** hidden value is a random walk with jumps/drift. Background liquidity quotes a lagged value; noise traders trade randomly; informed traders see the value 20 steps ahead; a spoofer posts fake size. Seven regimes: three tune, four held out.

**Order book:** integer ticks, price-time priority, self-trade prevention, double-entry ledger.

**Agent:**
- Fair value = mid + 0.59 × capped micro-price tilt + flow tilt.
- Avellaneda-Stoikov with a rolling horizon T: reservation r = fair − q·γσ²T; half spread = ½γσ²T + (1/γ)ln(1+γ/k).
- Toxicity ∈ [0,1] = EWMA of order-flow imbalance and adverse fills (5-step markout < −1 tick); widens spread, cuts size, decays.

**Tuning:** random search (60 trials) on 0.5 × alone + 0.5 × arena score (PnL − ½ drawdown − kill penalty), seeds 0–5. Single-agent-only tuning lost on validation seeds 500–504.

## 5. Invariants, Concurrency & Edge Conditions
Checked every step in full simulations (`check_invariants=True`):
- |position| ≤ 50: old quotes are cancelled before new ones; bid size ≤ 50 − q, ask size ≤ 50 + q.
- Book never crossed; no order fills beyond its size; agents never take liquidity.
- Units and cash conserved across all participants, fees included.
- Kill switch at −3000 ticks: reduce-only, latched. A jump can overshoot the threshold; the guarantee is that exposure stops growing.

Adversarial tests: a chaos agent sending NaN/∞/negative/oversized quotes, a crashing strategy, empty and one-sided books, spoofing, jumps, tight limits with fees. Hypothesis property tests cover the book and risk manager. 42 tests; seeded, deterministic runs.

## 6. Empirical Benchmarks & Performance Metrics
Unseen seeds 1000–1009 (10 per regime), 2000 steps, money in ticks (0.01), max position 50, taker fee 0.2. Python 3.12, CPU only. Benchmark ≈ 36 s (`--seeds 30` for tighter intervals).

**Statistics:** agents share seeds, so comparisons are paired (adaptive − baseline per seed): bootstrap 95% intervals, exact sign test.

| Arena (one market) | Adaptive PnL ± 95% CI / Sharpe | AS-only | Fixed |
|---|---|---|---|
| toxic | **3116 ± 216** / 10.9 | 1500 / 4.9 | −421 / −0.3 |
| volatile | **524 ± 732** / 1.7 | −976 / −2.3 | −104 / −0.1 |
| spoof (held out) | **3433 ± 184** / 13.3 | 2161 / 8.6 | 834 / 1.4 |

In the arena, adaptive beats AS-only on all 30 seeds (p = 0.002 per regime). Trading alone, its drawdown is lower than fixed on 69/70 seeds (p ≤ 0.021 in every regime), but PnL is mixed: significantly higher in toxic, lower in spoof, otherwise not significant. Alone in spoof it loses to AS-only on all 10 seeds: fake size moves its micro-price.

**Latency** (median / p99, machine-dependent): decision ≈ 12 / 27 µs; full simulated step ≈ 63 / 142 µs (≈ 15,000 steps/s). Zero position-limit breaches.

## 7. Trade-Off Analysis & Scalability Limits
- Pure Python: readability over speed.
- Re-quoting each step loses queue priority but makes the position bound provable.
- My simulator shows robustness, not proof against unknown opponents.

**At 10× scale:** `best()` sorts levels per call and every agent receives every trade. Remedy: cached best prices or a C++/Rust matching core, parallel episodes.

## 8. AI Assistance Audit Log
Tools: Claude (Anthropic) for design, code and debugging.
- **Volatility feedback loop (flawed logic):** the generated agent used a mid that included its own quotes, so its own skew looked like market movement. Estimated volatility rose to ≈18 ticks² (true ≈ 1) and the agent dumped inventory into the kill switch. Fixed by using other participants' mid only.
- **Wrong assumption:** informed flow was only ≈8% of volume, so the naive baseline won everywhere; informed traders were strengthened.
- **Flaky test (subtle bug):** a generated property test assumed resting orders keep their full size, so partly-filled orders failed it at random. Fixed; Hypothesis is now seeded.
- **Tuning target:** single-agent tuning lost head-to-head; the objective now includes arena results.
