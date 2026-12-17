"""A stylised balance sheet calibrated to OSB Group's published figures at 31 December 2025.

Balances come from OSB's results and Pillar 3 report (data/osb_2025.csv). The
maturity profiles and behaviour are my assumptions, listed in ASSUMPTIONS, and
are not OSB's. The structural hedge defaults to the last figure OSB disclosed
(1,409.7m of receive-fixed swaps with a 2.5-year average life at 30 June 2025).
OSB did not designate that hedge for accounting and de-designated an equal
amount of mortgage swaps, so the model carries both sets of swaps.
"""
from pathlib import Path

import pandas as pd

from .positions import Position, uniform_profile, mix

DATA = Path(__file__).resolve().parents[2] / "data"

ASSUMPTIONS = {
    "five_year_share_of_fixed_stock": 0.82,   # 5-year fixes are about two thirds of new lending, so more of the stock
    "mortgage_prepayment": 0.03,              # a year inside the fixed period; early repayment charges keep it low
    "deposit_early_redemption": 0.02,         # a year; most fixed bonds allow none
    "longest_fixed_deposit_months": 36,       # deposits in the 1 to 5 year band are spread over months 13 to 36
    "savings_repricing_months": 0.7,          # OSB: easy-access savings reprice in 21 days on average
    "savings_pass_through": 1.0,              # share of a rate move passed to variable-rate savers
    "variable_mortgage_repricing_months": 1.0,
    "wholesale_repricing_months": 1.5,        # three-month resets, half way through on average
    "structural_hedge_months": 60,            # receive-fixed swaps in an even five-year ladder
    "matched_mortgage_extra_months": 0.0,     # months by which unswapped fixed mortgages outlast the savings that offset them
    "mortgage_swap_ratio": 1.0,               # pay-fixed swaps as a share of the published notional
    "savings_core_share": 0.0,                # share of variable savings treated as stable ("core")
    "savings_core_months": 30,                # behavioural life of core savings, if any
}


def load_figures() -> pd.Series:
    return pd.read_csv(DATA / "osb_2025.csv").set_index("item").amount_gbp_m


def load_disclosure() -> pd.DataFrame:
    return pd.read_csv(DATA / "osb_irrbb1_dec2025.csv").set_index("scenario")


def shift_profile(profile: dict, months: float) -> dict:
    """Move a maturity profile later by a whole or fractional number of months."""
    lo = int(months // 1)
    w = months - lo
    out = {}
    for m, wt in profile.items():
        out[m + lo] = out.get(m + lo, 0.0) + wt * (1 - w)
        if w > 0:
            out[m + lo + 1] = out.get(m + lo + 1, 0.0) + wt * w
    return out


def build(f: pd.Series = None, structural_hedge: float = None, equity_as_liability: float = 0.0, **overrides) -> list:
    """Positions of the bank.

    structural_hedge: notional of receive-fixed swaps; None uses OSB's last disclosed figure.
    equity_as_liability: for the economic view only, an amount of equity treated as a fixed-rate
        liability repricing on the hedge ladder. The regulatory measure leaves equity out (0).
    """
    f = load_figures() if f is None else f
    structural_hedge = f.structural_hedge_disclosed if structural_hedge is None else structural_hedge
    a = {**ASSUMPTIONS, **overrides}
    c = f.swap_average_fixed_rate_pct / 100.0
    s5 = a["five_year_share_of_fixed_stock"]
    mortgage_profile = mix((1 - s5, uniform_profile(1, 24)), (s5, uniform_profile(1, 60)))
    notice = f.retail_deposits_variable - f.retail_deposits_on_demand
    fixed_under_3m = f.retail_deposits_under_3m - notice
    deposit_profile = mix((fixed_under_3m / f.retail_deposits_fixed, uniform_profile(1, 3)),
                          (f.retail_deposits_3_to_12m / f.retail_deposits_fixed, uniform_profile(4, 12)),
                          (f.retail_deposits_1_to_5y / f.retail_deposits_fixed, uniform_profile(13, a["longest_fixed_deposit_months"])))
    total = sum(deposit_profile.values())
    deposit_profile = {m: w / total for m, w in deposit_profile.items()}
    unhedged_fixed_deposits = f.retail_deposits_fixed - f.hedged_deposits
    # OSB describes fixed mortgages that are not swapped as offset by fixed savings; the model gives them the same profile.
    unhedged_fixed_mortgages = unhedged_fixed_deposits
    # Mortgage swaps taken out of hedge accounting when the structural hedge began: same size as the disclosed hedge.
    dedesignated = f.structural_hedge_disclosed
    variable_mortgages = f.loans_net - f.hedged_mortgages - unhedged_fixed_mortgages - dedesignated
    core = a["savings_core_share"]
    w = a["wholesale_repricing_months"]
    cpr, red = a["mortgage_prepayment"], a["deposit_early_redemption"]
    p = [
        Position("Fixed mortgages, swapped", "Assets", f.hedged_mortgages, "fixed", coupon=c, profile=mortgage_profile,
                 exit_rate=cpr, exit_scalar="prepayment"),
        Position("Fixed mortgages, matched by fixed savings", "Assets", unhedged_fixed_mortgages, "fixed", coupon=c,
                 profile=shift_profile(deposit_profile, a["matched_mortgage_extra_months"]),
                 exit_rate=cpr, exit_scalar="prepayment"),
        Position("Fixed mortgages, swapped outside hedge accounting", "Assets", dedesignated, "fixed", coupon=c, profile=mortgage_profile,
                 exit_rate=cpr, exit_scalar="prepayment"),
        Position("Variable-rate mortgages", "Assets", variable_mortgages, "floating",
                 reprice_month=a["variable_mortgage_repricing_months"]),
        Position("Bank of England reserves and bank balances", "Assets", f.bank_of_england_and_banks, "floating"),
        Position("Investment securities", "Assets", f.investment_securities, "floating", reprice_month=w),
        Position("Fixed-term savings", "Liabilities", -f.retail_deposits_fixed, "fixed", coupon=c, profile=deposit_profile,
                 exit_rate=red, exit_scalar="redemption"),
        Position("Variable-rate savings", "Liabilities", -f.retail_deposits_variable * (1 - core), "floating",
                 reprice_month=a["savings_repricing_months"], pass_through=a["savings_pass_through"]),
        Position("Bank of England ILTR", "Liabilities", -f.iltr, "floating"),
        Position("Repo and other customers", "Liabilities", -(f.repo + f.other_customers), "floating", reprice_month=1.0),
        Position("Asset-backed notes", "Liabilities", -f.debt_securities, "floating", reprice_month=w),
        Position("Senior and subordinated debt (swapped to floating)", "Liabilities", -f.senior_and_sub_debt, "floating", reprice_month=w),
        Position("Swaps: pay fixed against mortgages", "Swaps", f.mortgage_swaps_nominal * a["mortgage_swap_ratio"], "swap", coupon=c,
                 profile=mortgage_profile, receive_fixed=False),
        Position("Swaps: pay fixed, de-designated mortgage swaps", "Swaps", dedesignated * a["mortgage_swap_ratio"], "swap", coupon=c,
                 profile=mortgage_profile, receive_fixed=False),
        Position("Swaps: receive fixed against savings", "Swaps", f.deposit_swaps_nominal, "swap", coupon=c,
                 profile=deposit_profile, receive_fixed=True),
    ]
    if core > 0:
        p.append(Position("Variable-rate savings, core", "Liabilities", -f.retail_deposits_variable * core, "fixed", coupon=c,
                          profile=uniform_profile(1, 2 * a["savings_core_months"] - 1), pass_through=0.0))
    if equity_as_liability:
        p.append(Position("Equity invested on the hedge ladder (economic view)", "Liabilities", -equity_as_liability, "fixed", coupon=c,
                          profile=uniform_profile(1, a["structural_hedge_months"]), pass_through=0.0))
    if structural_hedge:
        p.append(Position("Swaps: structural hedge (receive fixed)", "Swaps", structural_hedge, "swap", coupon=c,
                          profile=uniform_profile(1, a["structural_hedge_months"]), receive_fixed=True))
    return p


def implied_structural_hedge(zero, target_change: float, sizes: dict, f: pd.Series = None, **overrides) -> float:
    """Structural hedge notional at which the model's parallel-up change in EVE equals OSB's published figure.

    A cross-check against the disclosed notional, not an input. EVE is linear in the notional,
    so two evaluations are enough.
    """
    from .eve import delta_eve
    at0 = delta_eve(build(f, 0.0, **overrides), zero, sizes)["Parallel up"].sum()
    at1 = delta_eve(build(f, 1000.0, **overrides), zero, sizes)["Parallel up"].sum()
    return float((target_change - at0) / (at1 - at0) * 1000.0)


def swap_book_reconciliation(f: pd.Series = None) -> pd.DataFrame:
    """Published swap nominal split into what the accounts name and what is left over."""
    f = load_figures() if f is None else f
    named = {"Mortgage swaps in the portfolio fair value hedge (pay fixed)": f.mortgage_swaps_nominal,
             "Savings swaps in hedge accounting (receive fixed)": f.deposit_swaps_nominal,
             "Structural hedge (receive fixed), as last disclosed at 30 June 2025": f.structural_hedge_disclosed,
             "Mortgage swaps de-designated against it (pay fixed), assumed equal": f.structural_hedge_disclosed,
             "Swaps on senior and subordinated debt": f.micro_hedged_debt_swaps,
             "Swaps on investment securities": f.securities_hedge_swaps}
    rows = [{"line": k, "nominal": v, "in_model": k.startswith(("Mortgage", "Savings", "Structural"))} for k, v in named.items()]
    rest = f.swaps_total_nominal - sum(named.values())
    rows.append({"line": "Remainder: mortgage pipeline and other swaps, assumed matched by offers to lend", "nominal": rest, "in_model": False})
    rows.append({"line": "Total published nominal", "nominal": f.swaps_total_nominal, "in_model": None})
    return pd.DataFrame(rows).set_index("line")
