# Index CFD replication • 20 December 2026

**Decision: stop.** No primary contrast passed. Keep 2025 closed. No parameter search, live deployment or generalization to CME. The CFD study sits outside the cash FX register.

[Plan](INDEX_PLAN.md) frozen at f0283f49349c07bf0b67bb3ef330c6bc99458acf. [Code](indices.py) and [checks](check_indices.py) at 3165892d08bf66b18381e0a6d744a6f4c1d4fe26. [Raw aggregate output](index_results.txt). Run python check_indices.py and python indices.py in this directory with private normalized USATECH and USA500 archives named NQ.zip and ES.zip. Archive hashes are checked before parsing 2022–24. The 2025 portion is included only in file integrity verification. Prior STOIC123-WP-20260723-01 trade dates span 2022–25 on both feeds. No fresh holdout claim.

## Strategy

Net R per entry is after a hypothetical round-trip deduction of 2 USATECH or 0.5 USA500 points. Stress doubles it. R uses the initial signal risk distance. Both development means were negative (−0.045 and −0.113). Validation 2024 follows.

| Proxy | Trades | Gross R | Net R | Stress R | Average gross points |
|---|---:|---:|---:|---:|---:|
| USATECH | 57 | −0.072 | −0.124 | −0.176 | −4.444 |
| USA500 | 55 | −0.121 | −0.196 | −0.271 | −0.727 |

Neither can absorb a positive fixed cost in 2024. The exploratory USATECH variant dropping IFVG had +0.013R net but −0.050R stressed, −0.069R development net and negative validation gross points at constant size. Dropping IFVG also changes entry frequency and stop placement.

## Matched 30-minute events

2024 mean net index points. Compare within each column only. C–G overlap. The matching test uses event excess versus controls for A and B, and differences in excess between subgroups for C–G. Net movement alone cannot pass the test.

| Event | USATECH | USA500 |
|---|---:|---:|
| A IFVG | −3.052 | +0.309 |
| B SMT | −6.065 | +0.793 |
| C Reclaim | −3.336 | +0.706 |
| D Strong inversion | −5.549 | +1.029 |
| E Trend alignment | −2.820 | +0.955 |
| F Range location | −0.278 | +0.208 |
| G Session sweep | −1.652 | +2.244 |

USA500 D had positive adjusted lower bound +0.388 points on the interaction, but only 32 unflagged controls versus 50 required, 100 flagged events, negative development net and no primary replication. G had 45 unflagged and negative adjusted bound. No relaxed thresholds. Descriptive only.

## Verification and limits

Two identical aggregate runs. Twelve execution cases, 1000 zero-cost comparisons with the FX simulator, stale-minute boundary checks and prefix invariance at one cutoff on each symbol passed. Self-check only. Use of future session coverage for quality screening can select days. Partial active bars, missing ask, indicative CFD volume, 12 validation months, retrospective matching and unobserved intraminute paths limit inference. Cost deductions do not change triggers. This tests the corrected reconstruction, not TradingView runtime parity.