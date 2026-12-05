# Benchmark results

Out-of-sample seeds [1000, 1001, 1002, 1003, 1004], 2000 steps per episode. Money in ticks (1 tick = 0.01). Tuned on regimes ['calm', 'volatile', 'toxic'] with seeds 0-5; regimes ['jumpy', 'thin', 'trend', 'spoof'] were never used for tuning.

## Each agent alone in the market

| Regime | Agent | Mean PnL | PnL std | Win rate | Sharpe | Worst drawdown | Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |
|---|---|---|---|---|---|---|---|---|---|---|---|
| calm | fixed | 8596 | 1603 | 100% | 7.4 | 795 | 25.3 | 4% | 2.89 | 0 | 0 |
| calm | as_only | 8311 | 251 | 100% | 19.6 | 125 | 7.7 | 4% | 2.58 | 0 | 0 |
| calm | adaptive | 8244 | 236 | 100% | 20.0 | 113 | 7.2 | 4% | 2.49 | 0 | 0 |
| volatile | fixed | 5307 | 3882 | 80% | 2.8 | 4382 | 24.9 | 13% | 2.15 | 0 | 0 |
| volatile | as_only | 5647 | 188 | 100% | 7.1 | 434 | 7.3 | 12% | 1.60 | 0 | 0 |
| volatile | adaptive | 5555 | 204 | 100% | 7.6 | 317 | 6.8 | 12% | 1.59 | 0 | 0 |
| toxic | fixed | 3999 | 2000 | 100% | 2.0 | 2099 | 32.3 | 27% | 1.69 | 0 | 0 |
| toxic | as_only | 6135 | 508 | 100% | 8.8 | 286 | 8.8 | 24% | 1.77 | 0 | 0 |
| toxic | adaptive | 6244 | 428 | 100% | 10.1 | 288 | 8.0 | 24% | 1.77 | 0 | 0 |
| jumpy (held out) | fixed | 4012 | 2185 | 100% | 1.3 | 5279 | 23.1 | 10% | 1.18 | 0 | 0 |
| jumpy (held out) | as_only | 821 | 1367 | 80% | 0.7 | 2076 | 5.9 | 10% | 0.28 | 0 | 0 |
| jumpy (held out) | adaptive | 1364 | 1329 | 80% | 1.2 | 1578 | 5.3 | 10% | 0.36 | 0 | 0 |
| thin (held out) | fixed | 2550 | 1792 | 80% | 2.0 | 2165 | 26.8 | 17% | 1.91 | 0 | 0 |
| thin (held out) | as_only | 3006 | 582 | 100% | 5.1 | 374 | 8.0 | 17% | 1.64 | 0 | 0 |
| thin (held out) | adaptive | 3010 | 499 | 100% | 5.2 | 336 | 7.7 | 16% | 1.61 | 0 | 0 |
| trend (held out) | fixed | 3350 | 3707 | 100% | 2.0 | 2760 | 32.9 | 10% | 2.64 | 0 | 0 |
| trend (held out) | as_only | 7298 | 604 | 100% | 14.2 | 184 | 7.8 | 10% | 2.30 | 0 | 0 |
| trend (held out) | adaptive | 7184 | 570 | 100% | 14.9 | 161 | 7.2 | 10% | 2.19 | 0 | 0 |
| spoof (held out) | fixed | 9186 | 2482 | 100% | 6.3 | 614 | 27.2 | 5% | 2.56 | 0 | 0 |
| spoof (held out) | as_only | 8429 | 398 | 100% | 17.2 | 174 | 7.2 | 5% | 2.19 | 0 | 0 |
| spoof (held out) | adaptive | 6995 | 406 | 100% | 12.9 | 146 | 6.8 | 6% | 1.80 | 0 | 0 |

## Arena: three agents in one market

| Regime | Agent | Mean PnL | PnL std | Win rate | Sharpe | Worst drawdown | Mean abs inv | Informed share | Markout(20) | Kills | Limit breaches |
|---|---|---|---|---|---|---|---|---|---|---|---|
| toxic | fixed | -24 | 2058 | 60% | 0.2 | 3530 | 26.9 | 37% | 0.30 | 1 | 0 |
| toxic | as_only | 1473 | 358 | 100% | 4.9 | 376 | 5.7 | 31% | 1.08 | 0 | 0 |
| toxic | adaptive | 2997 | 474 | 100% | 10.5 | 272 | 5.2 | 26% | 1.73 | 0 | 0 |
| volatile | fixed | -225 | 2839 | 60% | -0.3 | 4630 | 20.8 | 14% | -0.68 | 2 | 0 |
| volatile | as_only | -1222 | 1010 | 0% | -2.8 | 2998 | 4.1 | 11% | -0.71 | 0 | 0 |
| volatile | adaptive | 460 | 1474 | 60% | 1.7 | 2296 | 3.5 | 11% | 0.22 | 0 | 0 |
| spoof (held out) | fixed | 1048 | 1627 | 80% | 1.9 | 2282 | 24.7 | 8% | 1.25 | 0 | 0 |
| spoof (held out) | as_only | 2140 | 217 | 100% | 8.4 | 150 | 5.3 | 9% | 1.20 | 0 | 0 |
| spoof (held out) | adaptive | 3408 | 146 | 100% | 12.9 | 146 | 5.6 | 5% | 1.71 | 0 | 0 |

Position-limit breaches across all runs: **0**

Runtime: 18.3 s
