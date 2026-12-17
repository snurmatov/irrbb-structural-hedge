"""Change in net interest income after an instant parallel move in rates, over 12 months or longer.

The balance sheet is held constant: whatever matures is replaced like for like
at the new level of rates. Each line then earns or pays the rate change from its
repricing date to the end of the year:

    change = balance x shock x pass-through x share of the year left after repricing

A fixed-rate line reprices cohort by cohort as it matures. A swap's floating leg
reprices at once and its fixed leg reprices as each swap matures and is replaced.
Customer rates on managed savings follow with a lag and may pass on less than
the full move.
"""
import numpy as np
import pandas as pd

HORIZON = 12


def year_share_after(profile: dict, horizon: int = HORIZON) -> float:
    """Years of the horizon that fall after repricing, averaged over a maturity profile."""
    return sum(w * max(horizon - m, 0) / 12 for m, w in profile.items())


def delta_nii(positions, shock_decimal: float, horizon: int = HORIZON) -> pd.Series:
    """Cumulative change in NII over `horizon` months (12 by default; 36 gives the three-year view)."""
    out = {}
    for p in positions:
        if p.kind == "floating":
            share = max(horizon - p.reprice_month - p.lag_months, 0) / 12
            out[p.name] = p.balance * shock_decimal * p.pass_through * share
        elif p.kind == "fixed":
            out[p.name] = p.balance * shock_decimal * p.pass_through * year_share_after(p.profile, horizon)
        else:
            sign = 1.0 if p.receive_fixed else -1.0
            fixed_leg = sign * p.balance * shock_decimal * year_share_after(p.profile, horizon)
            floating_leg = -sign * p.balance * shock_decimal * horizon / 12
            out[p.name] = fixed_leg + floating_leg
    return pd.Series(out)
