"""Economic value of equity and its change under the supervisory shocks.

EVE is the present value of every interest-sensitive cash flow, on a run-off
balance sheet and with the bank's own equity left out. The supervisory outlier
test compares the largest fall across the six scenarios with 15% of Tier 1
capital; a bank above that must notify the PRA.
"""
import numpy as np
import pandas as pd

from .curve import T, discount_factors
from .shocks import SCENARIOS, CURRENT, PREPAYMENT_SCALAR, EARLY_REDEMPTION_SCALAR, shocked_curve

OUTLIER_THRESHOLD = 0.15


def exit_multiplier(position, scenario) -> float:
    if scenario is None or not position.exit_scalar:
        return 1.0
    table = PREPAYMENT_SCALAR if position.exit_scalar == "prepayment" else EARLY_REDEMPTION_SCALAR
    return table[scenario]


def present_values(positions, zero, scenario=None, sizes=CURRENT) -> pd.Series:
    curve = zero if scenario is None else shocked_curve(zero, scenario, sizes)
    df = discount_factors(curve)
    return pd.Series({p.name: float(p.cash_flows(exit_multiplier(p, scenario)) @ df) for p in positions})


def delta_eve(positions, zero, sizes=CURRENT) -> pd.DataFrame:
    """Change in present value by position (rows) and scenario (columns)."""
    base = present_values(positions, zero)
    return pd.DataFrame({s: present_values(positions, zero, s, sizes) - base for s in SCENARIOS})


def outlier_test(d_eve: pd.DataFrame, tier1: float) -> dict:
    total = d_eve.sum()
    worst = total.idxmin()
    return {"worst_scenario": worst, "worst_change": float(total[worst]),
            "share_of_tier1": float(-min(total[worst], 0.0) / tier1),
            "notify_pra": bool(-total[worst] / tier1 > OUTLIER_THRESHOLD)}


def net_cash_flows(positions, scenario=None) -> np.ndarray:
    return sum((p.cash_flows(exit_multiplier(p, scenario)) for p in positions), np.zeros(len(T)))


BUCKETS = [("Overnight", 0, 0), ("To 1m", 1, 1), ("1-3m", 2, 3), ("3-6m", 4, 6), ("6-9m", 7, 9), ("9-12m", 10, 12),
           ("1-1.5y", 13, 18), ("1.5-2y", 19, 24), ("2-3y", 25, 36), ("3-4y", 37, 48), ("4-5y", 49, 60),
           ("5-6y", 61, 72), ("6-7y", 73, 84), ("7-8y", 85, 96), ("8-9y", 97, 108), ("9-10y", 109, 120),
           ("10-15y", 121, 180), ("15-20y", 181, 240), ("Over 20y", 241, 360)]


def repricing_gap(positions) -> pd.DataFrame:
    """Net cash flows in the 19 standard time buckets, split into assets, liabilities and swaps."""
    out = {}
    for group in ("Assets", "Liabilities", "Swaps"):
        cf = net_cash_flows([p for p in positions if p.group == group])
        out[group] = [cf[a:b + 1].sum() for _, a, b in BUCKETS]
    gap = pd.DataFrame(out, index=[b[0] for b in BUCKETS])
    gap["Net gap"] = gap.sum(axis=1)
    return gap


KEY_TENORS = [0.25, 0.5, 1, 2, 3, 4, 5, 7, 10, 15, 20, 25]


def key_rate_dv01(positions, zero) -> pd.Series:
    """Change in EVE for a 1 basis point rise at each key tenor (triangular bumps that sum to a parallel move)."""
    base = float(net_cash_flows(positions) @ discount_factors(zero))
    cf = net_cash_flows(positions)
    out = {}
    for i, k in enumerate(KEY_TENORS):
        left = KEY_TENORS[i - 1] if i > 0 else None
        right = KEY_TENORS[i + 1] if i < len(KEY_TENORS) - 1 else None
        w = np.zeros_like(T)
        if left is None:
            w[T <= k] = 1.0
        else:
            m = (T > left) & (T <= k)
            w[m] = (T[m] - left) / (k - left)
        if right is None:
            w[T > k] = 1.0
        else:
            m = (T > k) & (T < right)
            w[m] = (right - T[m]) / (right - k)
        out[f"{k:g}y"] = float(cf @ discount_factors(zero + 0.0001 * w)) - base
    return pd.Series(out)
