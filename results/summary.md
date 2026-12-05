# Benchmark results

Out-of-sample seeds 1000-1009 (10 per regime, alone and in the arena), 2000 steps per episode. Money in ticks (1 tick = 0.01). Tuned on regimes ['calm', 'volatile', 'toxic'] with seeds 0-5; regimes ['jumpy', 'thin', 'trend', 'spoof'] were never used for tuning.

## Each agent alone in the market

| Regime | Agent | Mean PnL ± 95% CI | PnL std | Win rate | Sharpe | Worst drawdown | Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |
|---|---|---|---|---|---|---|---|---|---|---|---|
| calm | fixed | 8318 ± 735 | 1185 | 100% | 7.2 | 795 | 25.5 | 4% | 2.81 | 0 | 0 |
| calm | as_only | 8188 ± 275 | 444 | 100% | 19.4 | 125 | 7.5 | 4% | 2.52 | 0 | 0 |
| calm | adaptive | 8124 ± 291 | 470 | 100% | 19.8 | 120 | 7.1 | 4% | 2.44 | 0 | 0 |
| volatile | fixed | 4801 ± 1749 | 2822 | 90% | 2.3 | 4382 | 25.9 | 13% | 2.05 | 0 | 0 |
| volatile | as_only | 5511 ± 528 | 852 | 100% | 7.1 | 434 | 7.3 | 12% | 1.56 | 0 | 0 |
| volatile | adaptive | 5472 ± 487 | 785 | 100% | 7.6 | 317 | 6.8 | 12% | 1.53 | 0 | 0 |
| toxic | fixed | 3953 ± 1223 | 1974 | 100% | 2.1 | 2099 | 31.4 | 29% | 1.66 | 0 | 0 |
| toxic | as_only | 6165 ± 380 | 613 | 100% | 9.1 | 286 | 8.8 | 25% | 1.82 | 0 | 0 |
| toxic | adaptive | 6245 ± 327 | 527 | 100% | 10.4 | 288 | 8.0 | 25% | 1.80 | 0 | 0 |
| jumpy (held out) | fixed | 2267 ± 2156 | 3478 | 80% | 0.8 | 5279 | 19.9 | 11% | 1.01 | 2 | 0 |
| jumpy (held out) | as_only | 534 ± 722 | 1165 | 70% | 0.4 | 2572 | 5.6 | 10% | 0.27 | 0 | 0 |
| jumpy (held out) | adaptive | 987 ± 721 | 1163 | 70% | 0.9 | 1943 | 5.1 | 10% | 0.37 | 0 | 0 |
| thin (held out) | fixed | 2343 ± 1031 | 1664 | 90% | 1.9 | 2165 | 26.3 | 18% | 1.85 | 0 | 0 |
| thin (held out) | as_only | 2885 ± 421 | 679 | 100% | 4.9 | 504 | 8.2 | 17% | 1.69 | 0 | 0 |
| thin (held out) | adaptive | 2920 ± 391 | 631 | 100% | 5.1 | 533 | 7.8 | 17% | 1.64 | 0 | 0 |
| trend (held out) | fixed | 3179 ± 2469 | 3984 | 80% | 2.2 | 3776 | 32.0 | 10% | 2.58 | 0 | 0 |
| trend (held out) | as_only | 7185 ± 400 | 645 | 100% | 13.9 | 184 | 7.7 | 10% | 2.26 | 0 | 0 |
| trend (held out) | adaptive | 7101 ± 340 | 548 | 100% | 14.8 | 161 | 7.2 | 10% | 2.17 | 0 | 0 |
| spoof (held out) | fixed | 9142 ± 1126 | 1816 | 100% | 6.4 | 661 | 26.3 | 5% | 2.57 | 0 | 0 |
| spoof (held out) | as_only | 8496 ± 254 | 409 | 100% | 17.4 | 174 | 7.2 | 6% | 2.20 | 0 | 0 |
| spoof (held out) | adaptive | 7030 ± 285 | 460 | 100% | 12.8 | 146 | 6.8 | 6% | 1.81 | 0 | 0 |

## Paired comparison (same seeds), each agent alone

Mean difference = adaptive minus baseline, with a bootstrap 95% interval. 'Adaptive better' counts seeds where adaptive won. p-value: exact two-sided sign test (* = below 0.05).

| Regime | Adaptive vs | Metric | Mean difference [95% CI] | Adaptive better | p-value |
|---|---|---|---|---|---|
| calm | fixed | PnL (higher better) | -194 [-762, +483] | 4/10 | 0.754 |
| calm | fixed | drawdown (lower better) | -347 [-444, -275] | 10/10 | 0.002 * |
| calm | as_only | PnL (higher better) | -64 [-102, -28] | 2/10 | 0.109 |
| calm | as_only | drawdown (lower better) | -9 [-16, -2] | 7/10 | 0.344 |
| volatile | fixed | PnL (higher better) | +671 [-707, +2312] | 6/10 | 0.754 |
| volatile | fixed | drawdown (lower better) | -1382 [-2097, -858] | 10/10 | 0.002 * |
| volatile | as_only | PnL (higher better) | -39 [-119, +55] | 3/10 | 0.344 |
| volatile | as_only | drawdown (lower better) | -26 [-53, -3] | 8/10 | 0.109 |
| toxic | fixed | PnL (higher better) | +2292 [+1409, +3232] | 9/10 | 0.021 * |
| toxic | fixed | drawdown (lower better) | -905 [-1144, -721] | 10/10 | 0.002 * |
| toxic | as_only | PnL (higher better) | +80 [+0, +150] | 8/10 | 0.109 |
| toxic | as_only | drawdown (lower better) | -22 [-37, -11] | 9/10 | 0.021 * |
| jumpy (held out) | fixed | PnL (higher better) | -1280 [-2791, +315] | 3/10 | 0.344 |
| jumpy (held out) | fixed | drawdown (lower better) | -2030 [-2747, -1236] | 9/10 | 0.021 * |
| jumpy (held out) | as_only | PnL (higher better) | +453 [+281, +625] | 9/10 | 0.021 * |
| jumpy (held out) | as_only | drawdown (lower better) | -277 [-400, -160] | 10/10 | 0.002 * |
| thin (held out) | fixed | PnL (higher better) | +577 [-223, +1470] | 6/10 | 0.754 |
| thin (held out) | fixed | drawdown (lower better) | -850 [-1126, -623] | 10/10 | 0.002 * |
| thin (held out) | as_only | PnL (higher better) | +35 [-50, +137] | 5/10 | 1.000 |
| thin (held out) | as_only | drawdown (lower better) | -9 [-31, +9] | 6/10 | 0.508 |
| trend (held out) | fixed | PnL (higher better) | +3922 [+1710, +5819] | 8/10 | 0.109 |
| trend (held out) | fixed | drawdown (lower better) | -1543 [-2275, -895] | 10/10 | 0.002 * |
| trend (held out) | as_only | PnL (higher better) | -84 [-186, +17] | 4/10 | 0.754 |
| trend (held out) | as_only | drawdown (lower better) | -24 [-32, -15] | 10/10 | 0.002 * |
| spoof (held out) | fixed | PnL (higher better) | -2111 [-3078, -1057] | 1/10 | 0.021 * |
| spoof (held out) | fixed | drawdown (lower better) | -375 [-433, -318] | 10/10 | 0.002 * |
| spoof (held out) | as_only | PnL (higher better) | -1466 [-1596, -1340] | 0/10 | 0.002 * |
| spoof (held out) | as_only | drawdown (lower better) | -0 [-9, +7] | 5/10 | 1.000 |

## Arena: three agents in one market

| Regime | Agent | Mean PnL ± 95% CI | PnL std | Win rate | Sharpe | Worst drawdown | Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |
|---|---|---|---|---|---|---|---|---|---|---|---|
| toxic | fixed | -421 ± 943 | 1521 | 30% | -0.3 | 3530 | 27.7 | 38% | 0.17 | 1 | 0 |
| toxic | as_only | 1500 ± 174 | 281 | 100% | 4.9 | 376 | 5.8 | 31% | 1.06 | 0 | 0 |
| toxic | adaptive | 3116 ± 216 | 348 | 100% | 10.9 | 272 | 5.4 | 26% | 1.81 | 0 | 0 |
| volatile | fixed | -104 ± 1421 | 2293 | 60% | -0.1 | 4630 | 21.6 | 13% | -0.70 | 3 | 0 |
| volatile | as_only | -976 ± 535 | 863 | 10% | -2.3 | 2998 | 4.1 | 12% | -0.60 | 0 | 0 |
| volatile | adaptive | 524 ± 732 | 1181 | 60% | 1.7 | 2296 | 3.6 | 11% | 0.27 | 0 | 0 |
| spoof (held out) | fixed | 834 ± 740 | 1194 | 80% | 1.4 | 2282 | 24.5 | 8% | 1.23 | 0 | 0 |
| spoof (held out) | as_only | 2161 ± 138 | 223 | 100% | 8.6 | 161 | 5.3 | 9% | 1.34 | 0 | 0 |
| spoof (held out) | adaptive | 3433 ± 184 | 298 | 100% | 13.3 | 150 | 5.7 | 5% | 1.69 | 0 | 0 |

### Arena paired comparison

| Regime | Adaptive vs | Metric | Mean difference [95% CI] | Adaptive better | p-value |
|---|---|---|---|---|---|
| toxic | fixed | PnL (higher better) | +3537 [+2758, +4277] | 10/10 | 0.002 * |
| toxic | fixed | drawdown (lower better) | -1782 [-2315, -1326] | 10/10 | 0.002 * |
| toxic | as_only | PnL (higher better) | +1616 [+1394, +1846] | 10/10 | 0.002 * |
| toxic | as_only | drawdown (lower better) | -63 [-118, -16] | 8/10 | 0.109 |
| volatile | fixed | PnL (higher better) | +629 [-499, +1644] | 7/10 | 0.344 |
| volatile | fixed | drawdown (lower better) | -1603 [-2218, -1037] | 10/10 | 0.002 * |
| volatile | as_only | PnL (higher better) | +1501 [+1128, +1923] | 10/10 | 0.002 * |
| volatile | as_only | drawdown (lower better) | -505 [-632, -372] | 10/10 | 0.002 * |
| spoof (held out) | fixed | PnL (higher better) | +2599 [+1918, +3370] | 10/10 | 0.002 * |
| spoof (held out) | fixed | drawdown (lower better) | -1026 [-1368, -725] | 10/10 | 0.002 * |
| spoof (held out) | as_only | PnL (higher better) | +1272 [+988, +1487] | 10/10 | 0.002 * |
| spoof (held out) | as_only | drawdown (lower better) | -24 [-41, -6] | 7/10 | 0.344 |

## Latency

Timed with time.perf_counter_ns over 2000-step runs in calm, toxic and jumpy regimes (seed 1000). 'Decision' = strategy + risk check; 'full step' = all participants plus matching. Single-threaded CPython; machine-dependent.

| Agent | Decisions timed | Decision p50 (µs) | p99 (µs) | max (µs) | Full step p50 (µs) | Step p99 (µs) | Steps/s (at p50) |
|---|---|---|---|---|---|---|---|
| fixed | 6000 | 4.9 | 8.4 | 150 | 51.0 | 105.9 | 19,600 |
| as_only | 6000 | 11.4 | 27.0 | 183 | 61.4 | 116.4 | 16,292 |
| adaptive | 6000 | 11.6 | 26.6 | 2991 | 63.0 | 141.9 | 15,884 |

Position-limit breaches across all runs: **0**

Runtime: 35.6 s
