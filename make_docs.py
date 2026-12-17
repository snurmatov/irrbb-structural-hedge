"""Writes README.md and the ALCO memo from output/headline.json, so no figure is typed by hand."""
import json
from pathlib import Path
from PIL import Image as PI
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Table, TableStyle, PageBreak, Spacer

ROOT = Path(__file__).parent
OUT = ROOT / "output"
h = json.loads((OUT / "headline.json").read_text())
cmp_ = {r["target"]: r for r in h["comparison"]}
chk = {r["measure"]: r for r in h["checks"]}
cur = {r["scenario"]: r for r in h["irrbb1"]}
eq = {r["scenario"]: r for r in h["equity_view"]}
dec = {r["option"]: r for r in h["decision"]}
ten = {r["ladder_years"]: r for r in h["tenors"]}
sen = {r["case"]: r for r in h["sensitivity"]}
fp, fit, t1, nii_y = h["fitted_parameters"], h["fit"], h["tier1"], h["net_interest_income"]
m = lambda v: f"£{abs(v):,.0f}m" if abs(v) >= 100 else f"£{abs(v):,.1f}m"
sg = lambda v: f"({abs(v):,.1f})" if v < 0 else f"{v:,.1f}"
pc = lambda v, d=1: f"{v:.{d}%}"
bn = lambda v: f"£{v/1000:,.2f}bn"
now, rec_, allq = dec["Today"], dec["Recommended"], dec["All eligible equity"]
EVE_T = ["Parallel up", "Parallel down", "Steepener", "Flattener", "Short rates up", "Short rates down"]
worst_rel = max(abs(cmp_[s]["relative_error"]) for s in EVE_T)
worst_abs = max(abs(cmp_[s]["residual"]) for s in cmp_)
F = dict(
    hedge=bn(h["structural_hedge_disclosed"]), rec=bn(h["recommended_hedge"]), elig=bn(h["eligible_equity"]),
    add=m(h["recommended_hedge"] - h["structural_hedge_disclosed"]),
    now_sh=pc(now["share_of_eligible_equity"], 0), rec_sh=pc(rec_["share_of_eligible_equity"], 0),
    implied=bn(chk["Structural hedge notional"]["model"]), implied_pc=pc(chk["Structural hedge notional"]["difference_pct"], 0),
    ear1=m(chk["Earnings at risk, 1 year"]["model"]), ear3=m(chk["Earnings at risk, 3 years"]["model"]),
    rmse=m(fit["rmse_fitted"]), rmse_loo=m(fit["rmse_left_out"]), rmse0=m(fit["rmse_before"]),
    worst_abs=m(worst_abs), worst_abs_pc=pc(worst_abs / t1, 2), worst_rel=pc(worst_rel, 0),
    cpr=pc(fp["mortgage_prepayment"]), lag=f"{fp['savings_repricing_months'] * 30.4:.0f}", mis=f"{fp['matched_mortgage_extra_months'] * 30.4:.0f}",
    eve_now=m(now["regulatory_worst_eve_change"]), eve_now_pc=pc(now["regulatory_share_of_tier1"]),
    eve_rec=m(rec_["regulatory_worst_eve_change"]), eve_rec_pc=pc(rec_["regulatory_share_of_tier1"]),
    eve_all_pc=pc(allq["regulatory_share_of_tier1"]),
    eco=m(now["economic_worst_eve_change"]), eco_pc=pc(now["economic_share_of_tier1"]),
    hedge_up=m(eq["Parallel up"]["effect_of_structural_hedge"]), nohedge_up=m(eq["Parallel up"]["economic_hedged_equity_included"]),
    n1_now=m(now["nii_1y_down_275"]), n1_rec=m(rec_["nii_1y_down_275"]), n3_now=m(now["nii_3y_down_275"]), n3_rec=m(rec_["nii_3y_down_275"]),
    n1_pc=pc(abs(now["nii_1y_down_275"]) / nii_y), n1_t1=pc(abs(now["nii_1y_down_275"]) / t1),
    e3_now=pc(now["ear_3y_share_of_3y_nii"]), e3_rec=pc(rec_["ear_3y_share_of_3y_nii"]),
    per_eve=m(h["per_bn"]["regulatory_eve"]), per_n1=m(h["per_bn"]["nii_1y_down_275"]), per_n3=m(h["per_bn"]["nii_3y_down_275"]),
    t3=pc(ten[3]["share_of_tier1"]), t5=pc(ten[5]["share_of_tier1"]), t7=pc(ten[7]["share_of_tier1"]),
    t3n=m(ten[3]["nii_3y_down_275"]), t5n=m(ten[5]["nii_3y_down_275"]), t7n=m(ten[7]["nii_3y_down_275"]),
    lag3_n3=m(sen["Savings reprice after 3 months"]["nii_3y_rates_down"]), beta_n3=m(sen["Savers get 80% of a rate move"]["nii_3y_rates_down"]),
    mis6=m(sen["Unswapped fixed mortgages 6 months longer than matching savings"]["eve_parallel_up"]),
    mis6_pc=pc(sen["Unswapped fixed mortgages 6 months longer than matching savings"]["share_of_tier1"]),
    core=m(sen["20% of variable savings stable for 2.5 years, unhedged"]["eve_parallel_down"]),
    core_pc=pc(sen["20% of variable savings stable for 2.5 years, unhedged"]["share_of_tier1"]),
    rest=bn(next(r["nominal"] for r in h["swap_reconciliation"] if r["line"].startswith("Remainder"))),
)
REPO = "https://github.com/snurmatov/irrbb-structural-hedge"
LAB = {"Parallel up": "EVE, parallel up", "Parallel down": "EVE, parallel down", "Steepener": "EVE, steepener", "Flattener": "EVE, flattener",
       "Short rates up": "EVE, short rates up", "Short rates down": "EVE, short rates down", "NII, rates up": "NII, rates up 250bp", "NII, rates down": "NII, rates down 250bp"}
fit_rows = "\n".join(f"| {LAB[k]} | {sg(r['osb_published'])} | {sg(r['model_fitted'])} | {sg(r['residual'])} | {sg(r['predicted_when_left_out'])} |" for k, r in cmp_.items())
chk_rows = "\n".join(f"| {k} | {r['model']:,.1f} | {r['osb_published']:,.1f} | {r['difference_pct']:+.0%} |" for k, r in chk.items())
dec_rows = "\n".join(f"| {k} | {bn(r['structural_hedge'])} | {pc(r['share_of_eligible_equity'], 0)} | {sg(r['regulatory_worst_eve_change'])} | {pc(r['regulatory_share_of_tier1'])} | {sg(r['nii_1y_down_275'])} | {sg(r['nii_3y_down_275'])} | {pc(r['ear_3y_share_of_3y_nii'])} |" for k, r in dec.items())
rec_rows = "\n".join(f"| {r['line']} | {r['nominal']:,.1f} |" for r in h["swap_reconciliation"])

readme = f"""# Interest rate risk in the banking book: how large should an equity structural hedge be?

A Python model of interest rate risk in the banking book (IRRBB) for a specialist mortgage lender, built from the published accounts of OSB Group at 31 December 2025. It measures how economic value (EVE) and net interest income (NII) move under the six supervisory shock scenarios in the PRA Rulebook, tests itself against OSB's own disclosures, and then asks how much of the bank's equity a structural hedge should cover.

The balance sheet is an OSB-calibrated stylised one. It uses OSB's published totals and my assumptions where the accounts are silent. It is not OSB's internal model and nobody at OSB has reviewed it.

## Validation against OSB's disclosures

OSB last disclosed its structural hedge at 30 June 2025: {F['hedge']} of receive-fixed swaps with a weighted average life of 2.5 years. I hold the hedge at that size on a five-year ladder, which has the same average life. Three behavioural assumptions that OSB does not publish are then fitted by least squares to its six EVE figures and two NII figures (UK IRRBB1, 250/300/150 basis point shocks).

| £m | OSB disclosed | Model | Residual | Predicted when left out of the fit |
|---|---|---|---|---|
{fit_rows}

Every sign is right. The root-mean-square error is {F['rmse']}, and {F['rmse_loo']} when each figure is predicted from the other seven. The largest miss is {F['worst_abs']} ({F['worst_abs_pc']} of Tier 1), but relative errors on the smaller scenarios reach {F['worst_rel']}. The model overstates gains when short rates fall and understates losses when they rise, which points to short-end behaviour it does not capture: mortgage pipeline, product transfers and the timing of savings repricing. The six EVE scenarios are combinations of a few curve movements, so agreement across them is weaker evidence than eight independent tests would be.

The fitted values are prepayment of {F['cpr']} a year, variable savings repricing after {F['lag']} days (OSB reports 21 days for OSB and 36 for CCFS) and a {F['mis']}-day mismatch between unswapped fixed mortgages and the fixed savings that fund them.

Three figures played no part in the fit:

| | Model | OSB | Difference |
|---|---|---|---|
{chk_rows}

The first row turns the question round: if the hedge size were unknown, the size at which the model matches OSB's parallel-up EVE exactly is {F['implied']}, {F['implied_pc']} above the disclosed figure. The other two are OSB's own earnings-at-risk measures for a 100 basis point move (note 41 of its 2025 results).

![Model against OSB](output/chart_model_vs_osb.png)

## What the hedge does to each measure

Under the sterling shocks in force since 1 July 2026 (275/425/250 basis points) the worst fall in EVE is {F['eve_now']}, or {F['eve_now_pc']} of Tier 1, against the 15% level at which a firm must notify the PRA (ICAA 9.4A). The post-shock floor does not bind at these rate levels.

That loss comes from the hedge. The regulatory measure leaves equity out, so receive-fixed swaps bought to steady the return on equity appear as a loss when rates rise, with nothing set against them. The hedge alone accounts for {F['hedge_up']} of loss in the parallel-up scenario; without it the bank would gain {F['nohedge_up']}. When the hedged equity is treated as a liability that reprices on the hedge ladder, the largest loss is {F['eco']} ({F['eco_pc']} of Tier 1), it arises when rates fall, and it does not change with the size of the hedge. PRA SS31/15 (2.9P) asks firms that hedge equity to show their measures with and without that treatment.

![Equity view](output/chart_equity_view.png)

## Sizing

Only equity is stable enough to hedge here. OSB's variable savings reprice within weeks, so they give no case for a longer hedge, and a hedge larger than equity would be an outright position on rates. I take eligible equity as CET1 capital less the £100m buyback announced for 2026, which is {F['elig']}.

| Option | Hedge | Share of eligible equity | Worst ΔEVE, £m | Share of Tier 1 | 1-year NII, rates down 275bp, £m | 3-year NII, rates down 275bp, £m | 3-year earnings at risk for 100bp, share of 3-year NII |
|---|---|---|---|---|---|---|---|
{dec_rows}

Each extra £1bn of hedge reduces the three-year loss of income from a 275 basis point fall by about {F['per_n3']} ({F['per_n1']} in the first year) and adds about {F['per_eve']} to the regulatory EVE loss. I recommend raising the hedge from {F['hedge']} to {F['rec']}, about {F['rec_sh']} of eligible equity. The margin below 100% keeps the hedge smaller than the equity behind it if capital falls. The regulatory measure rises from {F['eve_now_pc']} to {F['eve_rec_pc']} of Tier 1 and the three-year income loss falls from {F['n3_now']} to {F['n3_rec']}. Both options sit well inside OSB's published earnings limit of 4% of NII, so this is a choice about appetite and no limit forces it.

A swap struck at the market rate has no value on day one, so the hedge has no cost in that sense. What the bank gives up is income if rates rise, and headroom on the regulatory EVE measure.

Ladder length matters as much as size. At {F['rec']}, a three-year ladder gives {F['t3']} of Tier 1 and a three-year income loss of {F['t3n']}; five years gives {F['t5']} and {F['t5n']}; seven years gives {F['t7']} and {F['t7n']}.

![Hedge frontier](output/chart_hedge_frontier.png)

## How it works

Every balance becomes a vector of monthly cash flows over 30 years. Floating balances return their principal at the next repricing date. Fixed balances pay a coupon until they reprice, and a share leaves early each year. A swap is a fixed leg against a floating leg. EVE is the value of those cash flows discounted on the Bank of England's SONIA OIS curve for 31 December 2025, and each scenario is a full revaluation on the shocked curve. Equity is excluded, the balance sheet runs off, and commercial margins are left out of both cash flows and discount rates (SS31/15 2.9B). NII is measured on a constant balance sheet over one and three years after an instantaneous parallel move.

The scenarios are the six in ICAA 9.7, with the shapes in 9.9 and 9.10 and the sterling sizes in 9.11: 250/300/150 basis points until 30 June 2026 and 275/425/250 from 1 July 2026. Prepayment and early redemption are scaled by scenario with the multipliers of the standardised framework (0.8 and 1.2). OSB uses its own behavioural models, so these are a proxy.

Swaps are revalued in full. Multiplying a five-year swap's DV01 by 275 would overstate its change in value by about 7%, and a test checks this.

## The swap book

| OSB's published swap nominal, £m | |
|---|---|
{rec_rows}

OSB did not designate the structural hedge for hedge accounting and de-designated an equal amount of mortgage swaps. The model carries both. The remainder of {F['rest']} is my attribution to mortgage pipeline and other swaps; the model assumes those are matched by offers to lend and leaves both out.

## What the result depends on

![Sensitivity](output/chart_sensitivity_nii.png)

Savings behaviour matters most. If savers received 80% of a rate cut, the three-year income loss would be {F['beta_n3']}; if savings rates followed after three months it would be {F['lag3_n3']}. A six-month mismatch between unswapped fixed mortgages and the savings behind them would take the parallel-up EVE loss to {F['mis6']} ({F['mis6_pc']} of Tier 1). Treating 20% of variable savings as stable for 2.5 years would reverse the direction of the risk, with a loss of {F['core']} when rates fall.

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
"""
(ROOT / "README.md").write_text(readme)

# ---------------------------------------------------------------- memo
B = ParagraphStyle("b", fontName="Helvetica", fontSize=10.2, leading=14.6, spaceAfter=6)
H = ParagraphStyle("h", parent=B, fontName="Helvetica-Bold", fontSize=12, spaceBefore=7, spaceAfter=3, textColor=colors.HexColor("#1f3a5f"))
TT = ParagraphStyle("t", parent=B, fontName="Helvetica-Bold", fontSize=16, leading=20, spaceAfter=2)
G = ParagraphStyle("g", parent=B, textColor=colors.HexColor("#555555"), fontSize=9.3)


def img(n, w):
    a, b = PI.open(OUT / n).size
    return Image(str(OUT / n), width=w * mm, height=w * mm * b / a)


def table(data, widths):
    t = Table(data, colWidths=[w * mm for w in widths])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 9.3), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9.3),
                           ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#1f3a5f")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f6f8")]),
                           ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    return t


LINK = f'<link href="{REPO}" color="#1155cc"><u>{REPO.replace("https://", "")}</u></link>'
col = lambda key, f_: [f_(dec[o][key]) for o in ("Today", "Recommended", "All eligible equity")]
dtab = [["", "Today", "Recommended", "All eligible equity"],
        ["Structural hedge"] + col("structural_hedge", bn),
        ["Share of eligible equity"] + col("share_of_eligible_equity", lambda v: pc(v, 0)),
        ["Worst change in EVE, regulatory measure, £m"] + col("regulatory_worst_eve_change", sg),
        ["Share of Tier 1 (PRA notification at 15%)"] + col("regulatory_share_of_tier1", pc),
        ["Worst change in EVE, hedged equity included, £m"] + col("economic_worst_eve_change", sg),
        ["1-year NII if rates fall 275bp, £m"] + col("nii_1y_down_275", sg),
        ["3-year NII if rates fall 275bp, £m"] + col("nii_3y_down_275", sg),
        ["3-year earnings at risk, 100bp (limit 4%)"] + col("ear_3y_share_of_3y_nii", pc)]
ctab = [["£m", "OSB disclosed", "Model", "Residual"]] + [[LAB[k], sg(r["osb_published"]), sg(r["model_fitted"]), sg(r["residual"])] for k, r in cmp_.items()]
S = [Paragraph(f"Structural hedge: proposal to raise it from {F['hedge']} to {F['rec']}", TT),
     Paragraph(f"Memo to the Asset and Liability Committee. Shukurullo Nurmatov, December 2026. Position at 31 December 2025, on an OSB-calibrated stylised balance sheet. Code and workings: {LINK}", G),
     Paragraph("Recommendation", H),
     Paragraph(f"I recommend adding {F['add']} of receive-fixed SONIA swaps on the existing five-year ladder, which takes the equity structural hedge to {F['rec']}, about {F['rec_sh']} of eligible equity. Eligible equity is CET1 capital less the £100m buyback announced for 2026, {F['elig']}. The hedge covers {F['now_sh']} of it today. I do not recommend hedging beyond equity: variable savings reprice within weeks, so nothing else on the balance sheet is stable enough to hedge, and the excess would be an outright position on rates.", B),
     table(dtab, [70, 26, 28, 34]), Spacer(1, 4),
     Paragraph("What the committee gains and gives up", H),
     Paragraph(f"Each extra £1bn of hedge reduces the three-year loss of income from a 275 basis point fall in rates by about {F['per_n3']} and adds about {F['per_eve']} to the regulatory EVE loss when rates rise. The proposal cuts the three-year income loss from {F['n3_now']} to {F['n3_rec']} and moves the regulatory measure from {F['eve_now_pc']} to {F['eve_rec_pc']} of Tier 1. Earnings at risk is inside the 4% limit before and after, so no limit forces this decision. The case rests on appetite: about a quarter of eligible equity still earns a floating rate.", B),
     Paragraph(f"The regulatory EVE loss is produced by the hedge. That measure leaves equity out, so the swaps that fix the return on equity show a loss when rates rise with nothing set against them. With hedged equity treated as repricing on the hedge ladder, the largest loss is {F['eco']}, it arises when rates fall, and it is the same at every hedge size in the table. A swap struck at the market rate has no value on day one. What the bank gives up is income if rates rise, and headroom on the regulatory measure.", B),
     img("chart_hedge_frontier.png", 128),
     PageBreak(),
     Paragraph("Can the model be trusted?", H),
     Paragraph(f"The hedge is held at the {F['hedge']} OSB disclosed at 30 June 2025. Three behavioural assumptions were fitted to OSB's eight disclosed sensitivities. Every sign is right and the root-mean-square error is {F['rmse']}; relative errors on the smaller scenarios reach {F['worst_rel']}, and the model is weakest at the short end of the curve. Three figures outside the fit agree more closely: the hedge size implied by OSB's parallel-up figure is {F['implied']} against {F['hedge']} disclosed, and earnings at risk for 100 basis points is {F['ear1']} over one year and {F['ear3']} over three, against OSB's £12.7m and £41.5m.", B),
     table(ctab, [58, 30, 30, 30]), Spacer(1, 5),
     Paragraph("Ladder length", H),
     Paragraph(f"At {F['rec']}, a three-year ladder uses {F['t3']} of Tier 1 on the regulatory measure and leaves a three-year income loss of {F['t3n']}. Five years gives {F['t5']} and {F['t5n']}; seven years gives {F['t7']} and {F['t7n']}. I would keep five years, which matches the 2.5-year average life of the existing programme.", B),
     Paragraph("What could change the answer", H),
     Paragraph(f"Savings behaviour matters most. If savers received only 80% of a rate cut, the three-year income loss would be {F['beta_n3']} and the bank would be far more exposed to falling rates than the base case shows. A six-month mismatch between unswapped fixed mortgages and the savings behind them would take the parallel-up EVE loss to {F['mis6']}, or {F['mis6_pc']} of Tier 1. I would confirm both from internal data before trading.", B),
     img("chart_sensitivity_nii.png", 122),
     Paragraph("Limits of this work", H),
     Paragraph("The balance sheet uses OSB's published totals with my assumptions about maturities inside each band, and the hedge notional is the June 2025 figure. Basis risk, the mortgage pipeline, currency positions and credit spread risk are outside the model. The 15% test is a notification trigger and does not determine Pillar 2A capital. Nobody at OSB has seen or reviewed this memo.", B)]
SimpleDocTemplate(str(OUT / "ALCO_memo.pdf"), pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=16 * mm, bottomMargin=14 * mm,
                  title="Structural hedge proposal", author="Shukurullo Nurmatov").build(S)
print(json.dumps(F, indent=1, ensure_ascii=False))
