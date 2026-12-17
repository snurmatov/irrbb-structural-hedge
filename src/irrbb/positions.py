"""Cash flows of each balance sheet line and swap on the monthly grid.

Only the risk-free part of each customer rate is modelled and everything is
discounted on the SONIA curve, so commercial margins are left out of both the
cash flows and the discount rates (PRA SS31/15 2.9B(viii)). A floating-rate
item is worth its face value at its next repricing date, so its whole balance
is slotted there. Assets are positive and liabilities negative. Equity and
non-interest-bearing items have no cash flows here.
"""
from dataclasses import dataclass, field

import numpy as np

from .curve import MONTHS


def floating(balance: float, reprice_month: float = 0.0) -> np.ndarray:
    """Face value at the next repricing date (months may be fractional; split between neighbours)."""
    cf = np.zeros(MONTHS + 1)
    lo = int(np.floor(reprice_month))
    w = reprice_month - lo
    cf[lo] += balance * (1 - w)
    if w > 0:
        cf[lo + 1] += balance * w
    return cf


def fixed(balance: float, coupon: float, months: int, annual_exit_rate: float = 0.0) -> np.ndarray:
    """A fixed-rate balance repaying at `months`, with monthly coupons and early exits at par.

    `annual_exit_rate` is mortgage prepayment or early redemption of a term deposit.
    """
    cf = np.zeros(MONTHS + 1)
    stay = (1 - annual_exit_rate) ** (1 / 12)
    bal = balance
    for m in range(1, months + 1):
        cf[m] += bal * coupon / 12 + bal * (1 - stay)
        bal *= stay
    cf[months] += bal
    return cf


def ladder(balance: float, coupon: float, profile: dict, annual_exit_rate: float = 0.0) -> np.ndarray:
    """Fixed-rate balances spread over remaining terms: profile maps months to weights summing to 1."""
    cf = np.zeros(MONTHS + 1)
    for months, weight in profile.items():
        if weight:
            cf += fixed(balance * weight, coupon, int(months), annual_exit_rate)
    return cf


def uniform_profile(first_month: int, last_month: int) -> dict:
    n = last_month - first_month + 1
    return {m: 1.0 / n for m in range(first_month, last_month + 1)}


def mix(*parts) -> dict:
    """Combine (weight, profile) pairs into one profile."""
    out = {}
    for weight, profile in parts:
        for m, w in profile.items():
            out[m] = out.get(m, 0.0) + weight * w
    return out


def swap(notional: float, fixed_rate: float, profile: dict, receive_fixed: bool) -> np.ndarray:
    """SONIA swaps spread over remaining maturities.

    Receiving fixed is a fixed-rate bond held against a floating-rate note owed:
    coupons and the notional at maturity come in, and the notional goes out today,
    because a note that resets daily is worth its face value.
    """
    leg = ladder(notional, fixed_rate, profile) - floating(notional, 0.0)
    return leg if receive_fixed else -leg


@dataclass
class Position:
    name: str
    group: str                      # "Assets", "Liabilities" or "Swaps"
    balance: float                  # signed: liabilities negative; swaps hold the notional
    kind: str                       # "floating", "fixed" or "swap"
    reprice_month: float = 0.0      # floating only
    coupon: float = 0.0
    profile: dict = field(default_factory=dict)
    exit_rate: float = 0.0          # prepayment (assets) or early redemption (deposits), a year
    exit_scalar: str = ""           # "prepayment" or "redemption": which scenario scalar applies
    receive_fixed: bool = True      # swaps only
    pass_through: float = 1.0       # share of a rate change passed to the customer (NII)
    lag_months: float = 0.0         # delay before a managed rate changes (NII)

    def cash_flows(self, exit_multiplier: float = 1.0) -> np.ndarray:
        if self.kind == "floating":
            return floating(self.balance, self.reprice_month)
        if self.kind == "fixed":
            return ladder(self.balance, self.coupon, self.profile, self.exit_rate * exit_multiplier)
        return swap(self.balance, self.coupon, self.profile, self.receive_fixed)
