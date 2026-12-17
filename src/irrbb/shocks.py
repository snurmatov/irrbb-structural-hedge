"""The six supervisory rate shocks for sterling and the post-shock floor.

Shapes (PRA Rulebook, Internal Capital Adequacy Assessment 9.9; BCBS SRP31), t in years:
    short(t) = S x exp(-t/4)            long(t) = L x (1 - exp(-t/4))
    steepener = -0.65 x short + 0.9 x long
    flattener = +0.80 x short - 0.6 x long

Sizes in basis points (parallel, short, long):
    250 / 300 / 150  in force until 30 June 2026; the basis of every December 2025 disclosure
    275 / 425 / 250  from 1 July 2026 (BCBS July 2024 recalibration, adopted by the PRA in October 2025)

Floor (PRA SS31/15 2.9B): a shocked rate may not fall below -1% at t = 0, rising
5 basis points a year to 0% at 20 years, unless today's rate is already lower.

The Basel standardised framework also scales behaviour by scenario (the scalars below are
its values, used here as a modelling choice): mortgages prepay more
slowly when rates rise and faster when they fall, and savers break fixed terms
more often when rates rise.
"""
import numpy as np

from .curve import T

LEGACY = {"parallel": 250, "short": 300, "long": 150}
CURRENT = {"parallel": 275, "short": 425, "long": 250}
SCENARIOS = ["Parallel up", "Parallel down", "Steepener", "Flattener", "Short rates up", "Short rates down"]
PREPAYMENT_SCALAR = {"Parallel up": 0.8, "Parallel down": 1.2, "Steepener": 0.8, "Flattener": 1.2,
                     "Short rates up": 0.8, "Short rates down": 1.2}
EARLY_REDEMPTION_SCALAR = {"Parallel up": 1.2, "Parallel down": 0.8, "Steepener": 0.8, "Flattener": 1.2,
                           "Short rates up": 1.2, "Short rates down": 0.8}


def shock(scenario: str, sizes: dict = CURRENT, t: np.ndarray = T) -> np.ndarray:
    """Change in the zero rate at each time, as a decimal."""
    short = sizes["short"] * np.exp(-t / 4.0)
    long = sizes["long"] * (1 - np.exp(-t / 4.0))
    bp = {"Parallel up": np.full_like(t, sizes["parallel"], dtype=float),
          "Parallel down": np.full_like(t, -sizes["parallel"], dtype=float),
          "Steepener": -0.65 * short + 0.9 * long,
          "Flattener": 0.8 * short - 0.6 * long,
          "Short rates up": short,
          "Short rates down": -short}[scenario]
    return bp / 10_000.0


def floor(zero: np.ndarray, t: np.ndarray = T) -> np.ndarray:
    return np.minimum(zero, -0.01 + 0.0005 * np.minimum(t, 20.0))


def shocked_curve(zero: np.ndarray, scenario: str, sizes: dict = CURRENT) -> np.ndarray:
    return np.maximum(zero + shock(scenario, sizes), floor(zero))
