"""Interest rate risk in the banking book for a bank calibrated to OSB Group at 31 December 2025.

1. Build the balance sheet from OSB's published figures, with the structural hedge at its last disclosed size.
2. Fit three behavioural assumptions to OSB's eight disclosed sensitivities and test the fit.
3. Check the fitted model against figures that played no part in the fit.
4. Re-run under the larger sterling shocks in force since 1 July 2026.
5. Size the structural hedge as a share of eligible equity, on regulatory and economic measures.
6. Test the assumptions that matter.

Usage: python run_analysis.py
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd

from src.irrbb import bank as B, calibrate as K, curve as C, eve as E, hedge as H, nii as N, shocks as S

OUT = Path(__file__).parent / "output"
RECOMMENDED_SHARE = 0.90          # of eligible equity: a margin so the hedge never exceeds the equity behind it
EVE_NOTIFICATION = 0.15           # PRA Rulebook, ICAA 9.4A
OSB_EAR_LIMIT = 0.04              # OSB's own limit: earnings at risk for +/-100bp as a share of NII, over one and three years


def main():
    zero, f, osb = C.load_curve(), B.load_figures(), B.load_disclosure()
    bp = lambda sizes: sizes["parallel"] / 10_000
    hedge_now = float(f.structural_hedge_disclosed)
    eligible = float(f.cet1 - f.share_buyback_announced)

    # 2. Fit
    cal = K.report(zero, f, osb)
    fitted = cal["parameters"]
    build = lambda hedge=None, equity=0.0, **kw: B.build(f, hedge, equity_as_liability=equity, **{**fitted, **kw})
    bank = build()
    compare = cal["table"].copy()
    compare["relative_error"] = compare.residual / compare.osb_published.abs()
    compare["residual_share_of_tier1"] = compare.residual.abs() / f.tier1

    # 3. Checks outside the fit
    implied = B.implied_structural_hedge(zero, osb.delta_eve_gbp_m["Parallel up"], S.LEGACY, f, **fitted)
    ear1 = abs(N.delta_nii(bank, -0.01).sum())
    ear3 = abs(N.delta_nii(bank, -0.01, 36).sum())
    checks = pd.DataFrame({
        "model": [implied, ear1, ear3],
        "osb_published": [hedge_now, 12.7, 41.5],
        "note": ["Hedge size at which the model matches OSB's parallel-up EVE exactly; OSB's figure is at 30 June 2025",
                 "Largest fall in 12-month NII for a 100bp parallel move; OSB note 41",
                 "Same over three years; OSB note 41"]},
        index=["Structural hedge notional", "Earnings at risk, 1 year", "Earnings at risk, 3 years"])
    checks["difference_pct"] = checks.model / checks.osb_published - 1

    # 4. Current shocks
    legacy = E.delta_eve(bank, zero, S.LEGACY)
    current = E.delta_eve(bank, zero, S.CURRENT)
    test_now = E.outlier_test(current, f.tier1)
    floor_binds = bool(any((S.shocked_curve(zero, s) > zero + S.shock(s) + 1e-12).any() for s in S.SCENARIOS))
    irrbb1 = pd.DataFrame({"eve_osb_published": osb.delta_eve_gbp_m, "eve_model_legacy_shocks": legacy.sum(), "eve_model_current_shocks": current.sum()})
    for s, sign in (("Parallel up", 1), ("Parallel down", -1)):
        irrbb1.loc[s, "nii_osb_published"] = osb.delta_nii_gbp_m[s]
        irrbb1.loc[s, "nii_model_legacy_shocks"] = N.delta_nii(bank, sign * bp(S.LEGACY)).sum()
        irrbb1.loc[s, "nii_model_current_shocks"] = N.delta_nii(bank, sign * bp(S.CURRENT)).sum()
    by_line = current.copy(); by_line.insert(0, "group", [p.group for p in bank])
    nii_lines = pd.DataFrame({"rates_up_1y": N.delta_nii(bank, bp(S.CURRENT)), "rates_down_1y": N.delta_nii(bank, -bp(S.CURRENT)),
                              "rates_down_3y": N.delta_nii(bank, -bp(S.CURRENT), 36)})
    nii_lines.insert(0, "group", [p.group for p in bank])
    gap = E.repricing_gap(bank)
    with_equity = E.delta_eve(build(equity=hedge_now), zero, S.CURRENT).sum()
    equity_view = pd.DataFrame({"regulatory_equity_excluded": current.sum(), "economic_hedged_equity_included": with_equity,
                                "effect_of_structural_hedge": current.sum() - E.delta_eve(build(0.0), zero, S.CURRENT).sum()})

    # 5. Sizing against eligible equity
    grid = np.round(np.arange(0.0, 1.0001, 0.05) * eligible, 1)
    front = H.frontier(lambda x, eq: build(x, eq), zero, f.tier1, f.net_interest_income, grid, eligible)
    recommended = float(round(RECOMMENDED_SHARE * eligible / 50) * 50)
    options = {"No hedge": 0.0, "Today": hedge_now, "Recommended": recommended, "All eligible equity": eligible}
    dec = H.frontier(lambda x, eq: build(x, eq), zero, f.tier1, f.net_interest_income, list(options.values()), eligible)
    dec.insert(0, "option", list(options))
    tenor_rows = []
    for months in (36, 60, 84):
        p = build(recommended, structural_hedge_months=months)
        t = E.outlier_test(E.delta_eve(p, zero, S.CURRENT), f.tier1)
        tenor_rows.append({"ladder_years": months // 12, "average_life_years": months / 24, "worst_eve_change": t["worst_change"],
                           "share_of_tier1": t["share_of_tier1"], "nii_1y_down_275": N.delta_nii(p, -bp(S.CURRENT)).sum(),
                           "nii_3y_down_275": N.delta_nii(p, -bp(S.CURRENT), 36).sum()})
    tenors = pd.DataFrame(tenor_rows).set_index("ladder_years")
    after = build(recommended)
    kr = pd.DataFrame({"today": E.key_rate_dv01(bank, zero), "recommended": E.key_rate_dv01(after, zero)})
    slope = lambda col: float((front[col].iloc[-1] - front[col].iloc[0]) / (grid[-1] - grid[0]) * 1000)

    # 6. Sensitivities around the fitted base, structural hedge at today's size
    cases = {
        "Base case": {},
        "Prepayment 1% a year": {"mortgage_prepayment": 0.01},
        "Prepayment 6% a year": {"mortgage_prepayment": 0.06},
        "Mortgage swaps 3% short": {"mortgage_swap_ratio": 0.97},
        "Mortgage swaps 3% over (pipeline falls through)": {"mortgage_swap_ratio": 1.03},
        "Unswapped fixed mortgages 6 months longer than matching savings": {"matched_mortgage_extra_months": 6.0},
        "Savings reprice at once": {"savings_repricing_months": 0.0},
        "Savings reprice after 3 months": {"savings_repricing_months": 3.0},
        "Savers get 80% of a rate move": {"savings_pass_through": 0.8},
        "20% of variable savings stable for 2.5 years, unhedged": {"savings_core_share": 0.2},
        "Early redemption of fixed savings 5% a year": {"deposit_early_redemption": 0.05},
        "Five-year fixes 70% of fixed stock": {"five_year_share_of_fixed_stock": 0.70},
    }
    sens = []
    for label, kw in cases.items():
        p = build(**kw)
        d = E.delta_eve(p, zero, S.CURRENT).sum()
        sens.append({"case": label, "eve_parallel_up": d["Parallel up"], "eve_parallel_down": d["Parallel down"], "worst_eve_change": d.min(),
                     "worst_scenario": d.idxmin(), "share_of_tier1": -min(d.min(), 0) / f.tier1,
                     "nii_1y_rates_down": N.delta_nii(p, -bp(S.CURRENT)).sum(), "nii_3y_rates_down": N.delta_nii(p, -bp(S.CURRENT), 36).sum()})
    sens = pd.DataFrame(sens).set_index("case")
    recon = B.swap_book_reconciliation(f)

    # Controls
    assert cal["signs_right"] and not floor_binds
    parallel_dv01 = E.net_cash_flows(bank) @ C.discount_factors(zero + 0.0001) - E.net_cash_flows(bank) @ C.discount_factors(zero)
    assert abs(E.key_rate_dv01(bank, zero).sum() / parallel_dv01 - 1) < 0.01
    assert recommended <= eligible and dec.regulatory_share_of_tier1.max() < EVE_NOTIFICATION
    assert abs(recon.nominal.iloc[:-1].sum() - f.swaps_total_nominal) < 1e-6

    OUT.mkdir(exist_ok=True)
    rec = lambda t, idx: t.reset_index().rename(columns={t.index.name or "index": idx}).to_dict("records")
    headline = {
        "valuation_date": "2025-12-31", "tier1": float(f.tier1), "cet1": float(f.cet1), "net_interest_income": float(f.net_interest_income),
        "eligible_equity": eligible, "structural_hedge_disclosed": hedge_now, "recommended_hedge": recommended,
        "fitted_parameters": fitted, "fit": {k: cal[k] for k in ("rmse_before", "rmse_fitted", "rmse_left_out", "condition_number", "signs_right")},
        "comparison": rec(compare, "target"), "checks": rec(checks, "measure"), "irrbb1": rec(irrbb1, "scenario"),
        "outlier_test_today": test_now, "floor_binds": floor_binds, "equity_view": rec(equity_view, "scenario"),
        "decision": rec(dec, "structural_hedge"), "tenors": rec(tenors, "ladder_years"),
        "per_bn": {"regulatory_eve": float((dec.regulatory_worst_eve_change.iloc[3] - dec.regulatory_worst_eve_change.iloc[1]) / (eligible - hedge_now) * 1000),
                   "nii_1y_down_275": slope("nii_1y_down_275"), "nii_3y_down_275": slope("nii_3y_down_275")},
        "sensitivity": rec(sens, "case"), "osb_ear_limit": OSB_EAR_LIMIT, "recommended_share": RECOMMENDED_SHARE,
        "swap_reconciliation": rec(recon, "line"), "assumptions": {**B.ASSUMPTIONS, **fitted},
    }
    (OUT / "headline.json").write_text(json.dumps(headline, indent=2, default=float))
    with pd.ExcelWriter(OUT / "irrbb_pack.xlsx", engine="openpyxl") as xw:
        for name, t in [("Fit_to_OSB", compare), ("Checks_outside_fit", checks), ("IRRBB1_style", irrbb1), ("Equity_view", equity_view),
                        ("EVE_by_line", by_line), ("NII_by_line", nii_lines), ("Repricing_gap", gap), ("Hedge_frontier", front),
                        ("Decision", dec), ("Hedge_tenor", tenors), ("Key_rate_DV01", kr), ("Sensitivity", sens), ("Swap_reconciliation", recon)]:
            t.to_excel(xw, sheet_name=name)
            ws = xw.sheets[name]
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(max(13, max(len(str(c.value or "")) for c in col) + 2), 70)
            for row in ws.iter_rows(min_row=2):
                for c in row[1:]:
                    if isinstance(c.value, float):
                        head = str(ws.cell(1, c.column).value)
                        c.number_format = "0.0%" if ("share" in head or "pct" in head or "relative" in head) else "#,##0.0"
            ws.freeze_panes = "B2"
    from make_charts import charts
    charts(compare, gap, front, kr, sens, headline, equity_view)
    pd.set_option("display.width", 250, "display.max_columns", 30)
    for t in (compare, checks.drop(columns="note"), irrbb1, equity_view, dec.T, tenors, sens):
        print(t.round(3).to_string(), "\n")
    print(fitted, headline["fit"], headline["per_bn"], "eligible", eligible, "floor binds", floor_binds)
    return headline


if __name__ == "__main__":
    main()
