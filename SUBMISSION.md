# Submission Header: Problem 3 – Adversarial Market-Making Agent

## Candidate Name: SANJAY K

## Institution & Roll Identifier: VIT Vellore | 23BCT0064

**GitHub Repository Link:** https://github.com/SanjayK075/Yubi-Challenge-23BCT0064

**Target Commit Hash:** [f947e0f77ca0f76f8b50f67d76695e102529b46b](https://github.com/SanjayK075/Yubi-Challenge-23BCT0064/commit/f46040e6121a48502670f3aba92e504032718fcd)
---

## 1. Problem Definition
A market maker keeps a buy and a sell quote live and earns the gap. It can lose by holding too much stock when the price moves (inventory risk), or by trading with people who know where the price is going (adverse selection). Goal: earn the spread and stay safe, even against other bots.

## 2. Solution Approach with Use Case
1. One Docker command builds, runs 42 tests, then benchmarks.
2. Each step the agent sees the book (without its own orders), trades, its position and fills.
3. It estimates a fair price, leans quotes back towards zero inventory, widens when volatile, and backs off when flow looks toxic.
4. A risk manager checks every quote before the exchange.
5. The report covers seeds and markets never used in tuning.

**Why:** Avellaneda-Stoikov with 17 tuned parameters instead of reinforcement learning: explainable and hard to over-fit. Passive-only quotes keep the safety rules provable.

## 3. User Interface
Command line, plus `results/summary.md`, CSVs and a chart.

## 4. System Architecture & Technical Approach
**Simulator:** a hidden true value random-walks with jumps and drift. Background traders quote a stale copy, noise traders trade randomly, informed traders see 20 steps ahead, a spoofer posts fake size. Seven regimes: three for tuning, four held out (jumpy, thin, trend, spoof).

**Order book:** integer ticks, price-time priority, self-trade prevention, double-entry ledger.

**Agent:**
- Fair price = mid + capped micro-price tilt + flow tilt.
- Reservation r = fair − q·γσ²T; half-spread = ½γσ²T + (1/γ)ln(1+γ/k), rolling horizon T.
- Toxicity score in [0,1]: EWMA of flow imbalance and fills that lost money within 5 steps. It widens the spread, cuts size, then decays.

**Tuning:** 60-trial random search on seeds 0–5, scored half alone and half in a shared arena (PnL − ½ drawdown − kill penalty).

## 5. Invariants, Concurrency & Edge Conditions
Checked at every step of full simulations:
- Position stays within ±50: old quotes are cancelled first and sizes are capped by remaining room.
- Book never crossed; no order overfills.
- Cash and units balance across all traders, fees included.
- Kill switch at −3000 ticks: reduce-only and latched. A jump can overshoot the line, but exposure cannot grow.

Tested edge cases: a chaos agent sending NaN, infinity, negative and oversized quotes; a crashing strategy; empty and one-sided books; spoofing; jumps. Hypothesis property tests cover the book and risk manager. All runs are seeded.

## 6. Empirical Benchmarks & Performance Metrics
Unseen seeds 1000–1009, 2000 steps, money in ticks (1 tick = 0.01), max position 50, taker fee 0.2, Python 3.12, CPU. Benchmark ≈ 30–40 s. Agents share seeds, so comparisons are paired: bootstrap 95% intervals and exact sign test.

| Arena (one market) | Adaptive PnL ± 95% CI / Sharpe | AS-only | Fixed |
|---|---|---|---|
| toxic | **3116 ± 216** / 10.9 | 1500 / 4.9 | −421 / −0.3 |
| volatile | **524 ± 732** / 1.7 | −976 / −2.3 | −104 / −0.1 |
| spoof (held out) | **3433 ± 184** / 13.3 | 2161 / 8.6 | 834 / 1.4 |

In the arena my agent beat AS-only on all 30 seeds (p = 0.002 per regime). Alone, its drawdown beat the fixed baseline on 69/70 seeds. Alone PnL is mixed: better in toxic, worse in spoof (fake size moves its micro-price), otherwise not significant.

**Latency** (median / p99, my laptop): decision ≈ 13 / 36 µs; full step ≈ 60 / 197 µs (~16,000 steps/s). Zero limit breaches.

## 7. Trade-Off Analysis & Scalability Limits
- Pure Python: readable and defensible, slower than C++.
- Re-quoting each step loses queue priority but makes the position limit provable.
- Tested in my simulator only; unknown opponents may differ.

**At 10× scale:** `best()` sorts levels per call and every agent gets every trade. Fix: cache best prices, C++/Rust matching core, parallel episodes.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic) for design, code, debugging.
- **Volatility feedback loop:** the AI's agent used a mid including its own quotes, so its own skew looked like market movement. Volatility read ≈18 ticks² (true ≈1), driving it into the kill switch. Fix: agents see other traders' mid only.
- **Wrong assumption:** informed flow was ≈8% of volume, so the naive baseline won; I strengthened informed traders.
- **Flaky test:** an AI-written property test assumed resting orders keep full size, so partial fills failed randomly. Fixed, and Hypothesis is seeded.
- **Tuning target:** single-agent tuning lost head-to-head, so arena results joined the objective.
