# Interest rate risk in the banking book: how large should an equity structural hedge be?

A Python model of interest rate risk in the banking book (IRRBB) for a specialist mortgage lender, built from the published accounts of OSB Group at 31 December 2025. It measures how economic value (EVE) and net interest income (NII) move under the six supervisory shock scenarios in the PRA Rulebook, tests itself against OSB's own disclosures, and then asks how much of the bank's equity a structural hedge should cover.

The balance sheet is an OSB-calibrated stylised one. It uses OSB's published totals and my assumptions where the accounts are silent. It is not OSB's internal model and nobody at OSB has reviewed it.

## Validation against OSB's disclosures

OSB last disclosed its structural hedge at 30 June 2025: £1.41bn of receive-fixed swaps with a weighted average life of 2.5 years. I hold the hedge at that size on a five-year ladder, which has the same average life. Three behavioural assumptions that OSB does not publish are then fitted by least squares to its six EVE figures and two NII figures (UK IRRBB1, 250/300/150 basis point shocks).

| £m | OSB disclosed | Model | Residual | Predicted when left out of the fit |
|---|---|---|---|---|
| EVE, parallel up | (52.0) | (47.2) | 4.8 | (45.4) |
| EVE, parallel down | 28.2 | 30.6 | 2.4 | 35.8 |
| EVE, steepener | 5.6 | 7.9 | 2.3 | 8.6 |
| EVE, flattener | (20.5) | (16.5) | 4.0 | (14.6) |
| EVE, short rates up | (35.7) | (30.2) | 5.5 | (28.7) |
| EVE, short rates down | 18.8 | 24.9 | 6.1 | 26.2 |
| NII, rates up 250bp | 30.0 | 28.9 | (1.1) | 28.0 |
| NII, rates down 250bp | (31.5) | (28.9) | 2.6 | (26.5) |

Every sign is right. The root-mean-square error is £4.0m, and £5.9m when each figure is predicted from the other seven. The largest miss is £6.1m (0.28% of Tier 1), but relative errors on the smaller scenarios reach 42%. The model overstates gains when short rates fall and understates losses when they rise, which points to short-end behaviour it does not capture: mortgage pipeline, product transfers and the timing of savings repricing. The six EVE scenarios are combinations of a few curve movements, so agreement across them is weaker evidence than eight independent tests would be.

The fitted values are prepayment of 2.9% a year, variable savings repricing after 15 days (OSB reports 21 days for OSB and 36 for CCFS) and a 5-day mismatch between unswapped fixed mortgages and the fixed savings that fund them.

Three figures played no part in the fit:

| | Model | OSB | Difference |
|---|---|---|---|
| Structural hedge notional | 1,493.7 | 1,409.7 | +6% |
| Earnings at risk, 1 year | 11.6 | 12.7 | -9% |
| Earnings at risk, 3 years | 38.0 | 41.5 | -8% |

The first row turns the question round: if the hedge size were unknown, the size at which the model matches OSB's parallel-up EVE exactly is £1.49bn, 6% above the disclosed figure. The other two are OSB's own earnings-at-risk measures for a 100 basis point move (note 41 of its 2025 results).

![Model against OSB](output/chart_model_vs_osb.png)

## What the hedge does to each measure

Under the sterling shocks in force since 1 July 2026 (275/425/250 basis points) the worst fall in EVE is £51.7m, or 2.4% of Tier 1, against the 15% level at which a firm must notify the PRA (ICAA 9.4A). The post-shock floor does not bind at these rate levels.

That loss comes from the hedge. The regulatory measure leaves equity out, so receive-fixed swaps bought to steady the return on equity appear as a loss when rates rise, with nothing set against them. The hedge alone accounts for £89.2m of loss in the parallel-up scenario; without it the bank would gain £37.4m. When the hedged equity is treated as a liability that reprices on the hedge ladder, the largest loss is £63.8m (3.0% of Tier 1), it arises when rates fall, and it does not change with the size of the hedge. PRA SS31/15 (2.9P) asks firms that hedge equity to show their measures with and without that treatment.

![Equity view](output/chart_equity_view.png)

## Sizing

Only equity is stable enough to hedge here. OSB's variable savings reprice within weeks, so they give no case for a longer hedge, and a hedge larger than equity would be an outright position on rates. I take eligible equity as CET1 capital less the £100m buyback announced for 2026, which is £1.88bn.

| Option | Hedge | Share of eligible equity | Worst ΔEVE, £m | Share of Tier 1 | 1-year NII, rates down 275bp, £m | 3-year NII, rates down 275bp, £m | 3-year earnings at risk for 100bp, share of 3-year NII |
|---|---|---|---|---|---|---|---|
| No hedge | £0.00bn | 0% | (63.8) | 3.0% | (67.0) | (186.8) | 3.3% |
| Today | £1.41bn | 75% | (51.7) | 2.4% | (31.8) | (104.5) | 1.9% |
| Recommended | £1.70bn | 91% | (70.1) | 3.3% | (24.5) | (87.5) | 1.6% |
| All eligible equity | £1.88bn | 100% | (81.2) | 3.8% | (20.1) | (77.2) | 1.4% |

Each extra £1bn of hedge reduces the three-year loss of income from a 275 basis point fall by about £58.4m (£25.0m in the first year) and adds about £63.2m to the regulatory EVE loss. I recommend raising the hedge from £1.41bn to £1.70bn, about 91% of eligible equity. The margin below 100% keeps the hedge smaller than the equity behind it if capital falls. The regulatory measure rises from 2.4% to 3.3% of Tier 1 and the three-year income loss falls from £104m to £87.5m. Both options sit well inside OSB's published earnings limit of 4% of NII, so this is a choice about appetite and no limit forces it.

A swap struck at the market rate has no value on day one, so the hedge has no cost in that sense. What the bank gives up is income if rates rise, and headroom on the regulatory EVE measure.

Ladder length matters as much as size. At £1.70bn, a three-year ladder gives 2.0% of Tier 1 and a three-year income loss of £115m; five years gives 3.3% and £87.5m; seven years gives 5.0% and £75.8m.

![Hedge frontier](output/chart_hedge_frontier.png)

## How it works

Every balance becomes a vector of monthly cash flows over 30 years. Floating balances return their principal at the next repricing date. Fixed balances pay a coupon until they reprice, and a share leaves early each year. A swap is a fixed leg against a floating leg. EVE is the value of those cash flows discounted on the Bank of England's SONIA OIS curve for 31 December 2025, and each scenario is a full revaluation on the shocked curve. Equity is excluded, the balance sheet runs off, and commercial margins are left out of both cash flows and discount rates (SS31/15 2.9B). NII is measured on a constant balance sheet over one and three years after an instantaneous parallel move.

The scenarios are the six in ICAA 9.7, with the shapes in 9.9 and 9.10 and the sterling sizes in 9.11: 250/300/150 basis points until 30 June 2026 and 275/425/250 from 1 July 2026. Prepayment and early redemption are scaled by scenario with the multipliers of the standardised framework (0.8 and 1.2). OSB uses its own behavioural models, so these are a proxy.

Swaps are revalued in full. Multiplying a five-year swap's DV01 by 275 would overstate its change in value by about 7%, and a test checks this.

## The swap book

| OSB's published swap nominal, £m | |
|---|---|
| Mortgage swaps in the portfolio fair value hedge (pay fixed) | 17,275.9 |
| Savings swaps in hedge accounting (receive fixed) | 8,313.1 |
| Structural hedge (receive fixed), as last disclosed at 30 June 2025 | 1,409.7 |
| Mortgage swaps de-designated against it (pay fixed), assumed equal | 1,409.7 |
| Swaps on senior and subordinated debt | 765.0 |
| Swaps on investment securities | 276.0 |
| Remainder: mortgage pipeline and other swaps, assumed matched by offers to lend | 2,815.4 |
| Total published nominal | 32,264.8 |

OSB did not designate the structural hedge for hedge accounting and de-designated an equal amount of mortgage swaps. The model carries both. The remainder of £2.82bn is my attribution to mortgage pipeline and other swaps; the model assumes those are matched by offers to lend and leaves both out.

## What the result depends on

![Sensitivity](output/chart_sensitivity_nii.png)

Savings behaviour matters most. If savers received 80% of a rate cut, the three-year income loss would be £285m; if savings rates followed after three months it would be £168m. A six-month mismatch between unswapped fixed mortgages and the savings behind them would take the parallel-up EVE loss to £113m (5.3% of Tier 1). Treating 20% of variable savings as stable for 2.5 years would reverse the direction of the risk, with a loss of £115m when rates fall.

## Limits

The maturity profile inside each published band is assumed. The hedge notional is the 30 June 2025 figure, the last I could find. I read OSB's IRRBB1 table as showing declines in value as positive numbers; that reading agrees with its "Maximum" row and with NII rising when rates rise. OSB also reports an internal economic value measure (maximum decrease £13.0m against a limit of 1.5% of Tier 1), but it does not publish the shock sizes, so I do not compare the model with it. NII is linear in the shock and symmetric, with no floors on savings rates and no margin compression. Basis risk between SONIA, Bank Rate and administered rates is outside the model, as are currency positions, credit spread risk and the pipeline. I have not estimated deposit pass-through from data. The 15% test is a notification trigger and says nothing about Pillar 2A capital.

## Run it

```
pip install -r requirements.txt
python run_analysis.py     # tables, charts, output/irrbb_pack.xlsx, output/headline.json
python make_docs.py        # this README and output/ALCO_memo.pdf
pytest                     # 26 tests, including closed-form checks on a flat 4% curve
```

## Sources

OSB Group results for 2025 and its Pillar 3 disclosures at 31 December 2025; OSB interim results for June 2025 (structural hedge); Bank of England OIS spot curve; PRA Rulebook, Internal Capital Adequacy Assessment Part, chapter 9; PRA SS31/15. `data/README.md` gives the links.

Shukurullo Nurmatov, December 2026
