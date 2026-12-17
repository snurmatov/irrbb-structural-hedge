"""Fitting three behavioural assumptions to OSB's eight disclosed sensitivities.

The structural hedge is held at the last notional OSB disclosed. Three numbers
the accounts do not give are then chosen by least squares so that the model is
as close as possible to OSB's six EVE figures and two NII figures:

    mortgage_prepayment            a year, inside the fixed period
    savings_repricing_months       how fast variable savings rates follow the market
    matched_mortgage_extra_months  how much longer unswapped fixed mortgages run than the savings behind them

Eight targets and three parameters leave five degrees of freedom. The six EVE
scenarios are built from a few curve movements and are far from independent,
so the fit is reported with its residuals, a leave-one-out test and checks
against three figures that play no part in it.
"""
import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from . import bank as B
from .eve import delta_eve
from .nii import delta_nii
from .shocks import LEGACY, SCENARIOS

PARAMETERS = ["mortgage_prepayment", "savings_repricing_months", "matched_mortgage_extra_months"]
START = [0.03, 0.7, 0.0]
BOUNDS = ([0.0, 0.0, 0.0], [0.15, 3.0, 12.0])
TARGETS = SCENARIOS + ["NII, rates up", "NII, rates down"]


def targets(osb: pd.DataFrame) -> np.ndarray:
    return np.r_[osb.delta_eve_gbp_m[SCENARIOS].to_numpy(), osb.delta_nii_gbp_m.dropna().to_numpy()]


def model_values(x, zero, f, hedge=None) -> np.ndarray:
    p = B.build(f, hedge, **dict(zip(PARAMETERS, x)))
    bp = LEGACY["parallel"] / 10_000
    return np.r_[delta_eve(p, zero, LEGACY).sum()[SCENARIOS].to_numpy(), delta_nii(p, bp).sum(), delta_nii(p, -bp).sum()]


def fit(zero, f, osb, keep=None) -> dict:
    y = targets(osb)
    keep = list(range(len(y))) if keep is None else keep
    r = least_squares(lambda x: (model_values(x, zero, f) - y)[keep], START, bounds=BOUNDS)
    scale = np.array([0.01, 0.25, 1.0])                    # one point of prepayment, a week of lag, a month of mismatch
    return {"x": r.x, "parameters": dict(zip(PARAMETERS, map(float, r.x))), "values": model_values(r.x, zero, f),
            "condition_number": float(np.linalg.cond(r.jac * scale))}


def report(zero, f, osb) -> dict:
    y = targets(osb)
    full = fit(zero, f, osb)
    unfitted = model_values(START, zero, f)
    loo = [fit(zero, f, osb, [j for j in range(len(y)) if j != i])["values"][i] for i in range(len(y))]
    table = pd.DataFrame({"osb_published": y, "model_before_fit": unfitted, "model_fitted": full["values"],
                          "residual": full["values"] - y, "predicted_when_left_out": loo}, index=TARGETS)
    table["left_out_error"] = table.predicted_when_left_out - table.osb_published
    rmse = lambda v: float(np.sqrt(np.mean((v - y) ** 2)))
    return {"table": table, "parameters": full["parameters"], "condition_number": full["condition_number"],
            "rmse_before": rmse(unfitted), "rmse_fitted": rmse(full["values"]), "rmse_left_out": rmse(np.array(loo)),
            "signs_right": bool((np.sign(full["values"]) == np.sign(y)).all())}
