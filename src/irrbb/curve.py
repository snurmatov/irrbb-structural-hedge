"""Sterling SONIA OIS zero curve on a monthly grid.

Bank of England spot yields are continuously compounded, so the discount factor
is exp(-z t). Rates between published tenors are interpolated in a straight line
and held flat beyond the first and last tenor.
"""
from pathlib import Path

import numpy as np
import pandas as pd

MONTHS = 360
T = np.arange(MONTHS + 1) / 12.0          # time in years at each month end; T[0] = today
DATA = Path(__file__).resolve().parents[2] / "data"


def load_curve(path=None) -> np.ndarray:
    """Zero rates on the monthly grid, interpolated so that forward rates are flat between published points.

    Interpolating rate x time linearly is the same as interpolating log discount factors.
    Below the first point (one month) the zero rate is held flat.
    """
    c = pd.read_csv(path or DATA / "ois_spot_20251231.csv")
    t, z = c.tenor_years.to_numpy(), c.zero_rate_pct.to_numpy() / 100.0
    zt = np.interp(T, np.r_[0.0, t], np.r_[0.0, z * t])
    out = np.full(len(T), z[0])
    out[1:] = zt[1:] / T[1:]
    return out


def flat_curve(rate: float) -> np.ndarray:
    return np.full(MONTHS + 1, rate)


def discount_factors(zero: np.ndarray) -> np.ndarray:
    return np.exp(-zero * T)
