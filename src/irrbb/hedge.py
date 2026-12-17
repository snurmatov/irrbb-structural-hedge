"""Sizing SONIA swaps against an economic value limit, by full revaluation.

A hedge is sized by revaluing the swap under the shocked curve, not by
multiplying its DV01 by the shock: over 275 basis points the discounting is
curved enough for the shortcut to overstate a five-year swap's benefit by about 7%.
"""
import numpy as np
import pandas as pd

from .curve import discount_factors
from .eve import delta_eve, outlier_test
from .nii import delta_nii
from .positions import Position, swap, uniform_profile
from .shocks import CURRENT, SCENARIOS, shocked_curve


def par_rate(zero: np.ndarray, months: int) -> float:
    """Fixed rate at which a swap with monthly payments starts with zero value."""
    df = discount_factors(zero)
    return float((1 - df[months]) / (df[1:months + 1].sum() / 12))


def swap_change(zero, months: int, receive_fixed: bool, scenario: str, sizes=CURRENT, notional: float = 1.0) -> float:
    """Change in value of a new par swap of one maturity under a scenario."""
    cf = swap(notional, par_rate(zero, months), {months: 1.0}, receive_fixed)
    return float(cf @ discount_factors(shocked_curve(zero, scenario, sizes)) - cf @ discount_factors(zero))


def size_to_limit(bank_changes: pd.Series, tier1: float, limit_share: float, zero, months: int = 60, sizes=CURRENT) -> dict:
    """Smallest notional of one swap that brings the worst scenario back to the limit.

    The swap pays fixed if the bank loses when rates rise and receives fixed if it
    loses when they fall. The other scenarios are then rechecked with the hedge on.
    """
    worst = bank_changes.idxmin()
    excess = -bank_changes[worst] - limit_share * tier1
    if excess <= 0:
        return {"notional": 0.0, "pay_fixed": None, "worst_scenario": worst, "after": bank_changes}
    receive = swap_change(zero, months, True, worst, sizes) > 0
    per_unit = swap_change(zero, months, receive, worst, sizes)
    notional = excess / per_unit
    after = bank_changes + pd.Series({s: swap_change(zero, months, receive, s, sizes, notional) for s in SCENARIOS})
    return {"notional": float(notional), "pay_fixed": not receive, "worst_scenario": worst, "after": after,
            "still_within_limit": bool(-after.min() <= limit_share * tier1 + 1e-6)}


def frontier(build, zero, tier1: float, annual_nii: float, notionals, eligible_equity: float, sizes=CURRENT) -> pd.DataFrame:
    """EVE and NII measures for each size of structural hedge.

    `build(notional, equity)` returns the positions. The regulatory measure leaves equity out.
    The economic measure treats hedged equity (up to the eligible amount) as a liability that
    reprices on the hedge ladder, which PRA SS31/15 2.9P asks firms to show alongside.
    """
    rows = []
    for x in notionals:
        p = build(x, 0.0)
        reg = outlier_test(delta_eve(p, zero, sizes), tier1)
        eco = outlier_test(delta_eve(build(x, min(x, eligible_equity)), zero, sizes), tier1)
        row = {"structural_hedge": x, "share_of_eligible_equity": x / eligible_equity,
               "regulatory_worst_eve_change": reg["worst_change"], "regulatory_worst_scenario": reg["worst_scenario"],
               "regulatory_share_of_tier1": reg["share_of_tier1"],
               "economic_worst_eve_change": eco["worst_change"], "economic_share_of_tier1": eco["share_of_tier1"]}
        for label, bp, months in (("nii_1y_down_275", -sizes["parallel"], 12), ("nii_3y_down_275", -sizes["parallel"], 36),
                                  ("nii_1y_down_100", -100, 12), ("nii_3y_down_100", -100, 36)):
            row[label] = float(delta_nii(p, bp / 10_000, months).sum())
        row["ear_1y_share_of_nii"] = abs(row["nii_1y_down_100"]) / annual_nii
        row["ear_3y_share_of_3y_nii"] = abs(row["nii_3y_down_100"]) / (3 * annual_nii)
        rows.append(row)
    return pd.DataFrame(rows).set_index("structural_hedge")
