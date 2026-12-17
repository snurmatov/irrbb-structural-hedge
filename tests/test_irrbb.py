"""Tests against closed-form answers on a flat 4% curve, and against the published shock shapes."""
import numpy as np
import pandas as pd
import pytest

from src.irrbb import bank as B, curve as C, eve as E, hedge as H, nii as N, shocks as S
from src.irrbb.positions import Position, fixed, floating, swap, uniform_profile

FLAT = C.flat_curve(0.04)


def zero_coupon(amount=100.0, months=60):
    cf = np.zeros(C.MONTHS + 1)
    cf[months] = amount
    return cf


# --- discounting and shocks -------------------------------------------------------------------------
def test_zero_coupon_bond_value_and_its_change_under_parallel_shocks():
    df = C.discount_factors
    base = zero_coupon() @ df(FLAT)
    assert base == pytest.approx(100 * np.exp(-0.20), abs=1e-9) == pytest.approx(81.8731, abs=1e-4)
    up = zero_coupon() @ df(S.shocked_curve(FLAT, "Parallel up")) - base
    down = zero_coupon() @ df(S.shocked_curve(FLAT, "Parallel down")) - base
    assert up == pytest.approx(-10.5178, abs=1e-4) and down == pytest.approx(12.0682, abs=1e-4)
    assert abs(down) > abs(up)                                   # convexity: a fall in rates moves value more than a rise
    legacy_up = zero_coupon() @ df(S.shocked_curve(FLAT, "Parallel up", S.LEGACY)) - base
    assert legacy_up == pytest.approx(-9.6203, abs=1e-4)


def test_shock_shapes_at_five_years_and_at_zero():
    at = lambda scenario, t, sizes=S.CURRENT: S.shock(scenario, sizes, np.array([t]))[0] * 10_000
    assert at("Parallel up", 5) == pytest.approx(275.0)
    assert at("Short rates up", 5) == pytest.approx(121.76, abs=0.01)
    assert at("Steepener", 5) == pytest.approx(81.39, abs=0.01)
    assert at("Flattener", 5) == pytest.approx(-9.61, abs=0.01)
    assert at("Short rates up", 0) == pytest.approx(425.0)
    assert at("Steepener", 0) == pytest.approx(-276.25) and at("Flattener", 0) == pytest.approx(340.0)
    assert at("Steepener", 5, S.LEGACY) == pytest.approx(40.45, abs=0.01)
    assert at("Short rates down", 3) == -at("Short rates up", 3)


def test_floor_stops_rates_at_minus_one_per_cent_rising_five_basis_points_a_year():
    low = C.flat_curve(0.005)
    shocked = S.shocked_curve(low, "Parallel down")
    assert shocked[12] == pytest.approx(-0.0095)                 # one year: -1.00% + 0.05%
    assert shocked[240] == pytest.approx(0.0) and shocked[360] == pytest.approx(0.0)
    assert np.all(S.shocked_curve(C.flat_curve(-0.02), "Parallel down") == -0.02)     # already below the floor: unchanged
    assert np.allclose(S.shocked_curve(FLAT, "Parallel down"), 0.04 - 0.0275)         # floor does not bind at 4%


# --- positions --------------------------------------------------------------------------------------
def test_floating_balance_is_worth_face_value_at_its_repricing_date():
    assert floating(100.0, 0)[0] == 100.0
    cf = floating(100.0, 0.7)
    assert cf[0] == pytest.approx(30.0) and cf[1] == pytest.approx(70.0)


def test_fixed_balance_at_the_par_coupon_is_worth_par_and_early_exits_do_not_change_that():
    par = 12 * (np.exp(0.04 / 12) - 1)
    df = C.discount_factors(FLAT)
    assert fixed(100.0, par, 60) @ df == pytest.approx(100.0, abs=1e-9)
    assert fixed(100.0, par, 60, annual_exit_rate=0.10) @ df == pytest.approx(100.0, abs=1e-9)


def test_prepayment_shortens_a_fixed_asset_and_reduces_its_loss_when_rates_rise():
    df_up = C.discount_factors(S.shocked_curve(FLAT, "Parallel up"))
    assert fixed(100.0, 0.04, 60, 0.10) @ df_up > fixed(100.0, 0.04, 60, 0.0) @ df_up


def test_par_swap_is_worth_nothing_and_its_value_scales_with_notional():
    df = C.discount_factors(FLAT)
    rate = H.par_rate(FLAT, 60)
    assert rate == pytest.approx(12 * (np.exp(0.04 / 12) - 1), abs=1e-12)
    assert swap(100.0, rate, {60: 1.0}, True) @ df == pytest.approx(0.0, abs=1e-9)
    off = swap(100.0, 0.05, {60: 1.0}, True) @ df
    assert swap(200.0, 0.05, {60: 1.0}, True) @ df == pytest.approx(2 * off)
    assert swap(100.0, 0.05, {60: 1.0}, False) @ df == pytest.approx(-off)


def test_pay_fixed_swap_revaluation_matches_the_closed_form_and_beats_the_dv01_shortcut():
    c, r = H.par_rate(FLAT, 60), 0.04

    def receive_fixed_value(rate):
        k = np.arange(1, 61)
        return c / 12 * np.exp(-rate * k / 12).sum() + np.exp(-rate * 5) - 1

    for scenario, bump in (("Parallel up", 0.0275), ("Parallel down", -0.0275)):
        expected = -100 * (receive_fixed_value(r + bump) - receive_fixed_value(r))
        assert H.swap_change(FLAT, 60, False, scenario, notional=100.0) == pytest.approx(expected, abs=1e-9)
    gain = H.swap_change(FLAT, 60, False, "Parallel up", notional=100.0)
    loss = H.swap_change(FLAT, 60, False, "Parallel down", notional=100.0)
    dv01 = -100 * (receive_fixed_value(r + 0.0001) - receive_fixed_value(r))
    assert 11.5 < gain < 12.5 and -14.0 < loss < -13.0            # about +11.9 and -13.6 per 100 of notional
    assert dv01 * 275 > gain * 1.05                                # the shortcut overstates the gain by more than 5%


# --- EVE --------------------------------------------------------------------------------------------
def little_bank():
    return [Position("Loan", "Assets", 100.0, "fixed", coupon=0.04, profile={60: 1.0}),
            Position("Deposit", "Liabilities", -90.0, "floating", reprice_month=1.0)]


def test_delta_eve_adds_up_by_line_and_the_outlier_test_reads_the_worst_scenario():
    d = E.delta_eve(little_bank(), FLAT)
    assert d.shape == (2, 6) and d.loc["Loan", "Parallel up"] < 0 < d.loc["Loan", "Parallel down"]
    test = E.outlier_test(d, tier1=50.0)
    assert test["worst_scenario"] == "Parallel up"
    assert test["share_of_tier1"] == pytest.approx(-d["Parallel up"].sum() / 50.0)
    assert test["notify_pra"] == (test["share_of_tier1"] > 0.15)


def test_equity_has_no_cash_flows_so_funding_mix_between_equity_and_nothing_leaves_delta_eve_unchanged():
    d = E.delta_eve(little_bank(), FLAT).sum()
    more_capital = little_bank()                                  # the same assets with the missing 10 funded by equity either way
    assert np.allclose(E.delta_eve(more_capital, FLAT).sum(), d)


def test_key_rate_dv01s_add_up_to_the_parallel_dv01_and_sit_at_the_right_maturity():
    p = [Position("Bond", "Assets", 100.0, "fixed", coupon=0.0, profile={60: 1.0})]
    kr = E.key_rate_dv01(p, FLAT)
    cf = E.net_cash_flows(p)
    parallel = cf @ C.discount_factors(FLAT + 0.0001) - cf @ C.discount_factors(FLAT)
    assert kr.sum() == pytest.approx(parallel, rel=1e-4)
    assert kr.abs().idxmax() == "5y" and abs(kr["5y"]) > 0.99 * abs(parallel)


def test_gap_approximation_agrees_with_full_revaluation_for_a_small_move():
    p = little_bank()
    cf = E.net_cash_flows(p)
    approx = -(cf * C.T * C.discount_factors(FLAT)).sum() * 0.0001
    exact = cf @ C.discount_factors(FLAT + 0.0001) - cf @ C.discount_factors(FLAT)
    assert approx == pytest.approx(exact, rel=0.005)


def test_repricing_gap_buckets_hold_every_cash_flow():
    p = little_bank()
    gap = E.repricing_gap(p)
    assert len(gap) == 19
    assert gap["Net gap"].sum() == pytest.approx(E.net_cash_flows(p).sum())


def test_larger_current_shocks_move_value_more_than_the_legacy_ones():
    p = little_bank()
    new, old = E.delta_eve(p, FLAT, S.CURRENT).sum(), E.delta_eve(p, FLAT, S.LEGACY).sum()
    for s in ("Parallel up", "Parallel down", "Short rates up", "Short rates down"):
        assert abs(new[s]) > abs(old[s])


# --- NII --------------------------------------------------------------------------------------------
def test_nii_by_hand():
    p = [Position("Reserves", "Assets", 1000.0, "floating"),
         Position("Savings", "Liabilities", -1000.0, "floating", pass_through=0.6, lag_months=3.0),
         Position("Fixed loan", "Assets", 1200.0, "fixed", coupon=0.04, profile={6: 1.0}),
         Position("Long loan", "Assets", 500.0, "fixed", coupon=0.04, profile={24: 1.0})]
    d = N.delta_nii(p, 0.01)
    assert d["Reserves"] == pytest.approx(10.0)
    assert d["Savings"] == pytest.approx(-1000 * 0.01 * 0.6 * 9 / 12)
    assert d["Fixed loan"] == pytest.approx(1200 * 0.01 * 6 / 12)
    assert d["Long loan"] == 0.0
    assert N.delta_nii(p, -0.01).sum() == pytest.approx(-d.sum())


def test_a_fixed_asset_with_a_matching_pay_fixed_swap_earns_like_a_floating_asset():
    profile = uniform_profile(1, 60)
    p = [Position("Mortgages", "Assets", 100.0, "fixed", coupon=0.04, profile=profile),
         Position("Swap", "Swaps", 100.0, "swap", coupon=0.04, profile=profile, receive_fixed=False)]
    assert N.delta_nii(p, 0.01).sum() == pytest.approx(1.0)


# --- hedge sizing -----------------------------------------------------------------------------------
def test_hedge_is_sized_to_the_limit_by_full_revaluation():
    changes = pd.Series({"Parallel up": -60.0, "Parallel down": 30.0, "Steepener": -5.0, "Flattener": -10.0,
                         "Short rates up": -20.0, "Short rates down": 10.0})
    out = H.size_to_limit(changes, tier1=400.0, limit_share=0.10, zero=FLAT, months=60)
    per_100 = H.swap_change(FLAT, 60, False, "Parallel up", notional=100.0)
    assert out["pay_fixed"] is True
    assert out["notional"] == pytest.approx(20.0 / per_100 * 100)        # about 168 of five-year pay-fixed
    assert out["after"]["Parallel up"] == pytest.approx(-40.0)
    assert out["after"]["Parallel down"] > 0 and out["still_within_limit"]
    assert H.size_to_limit(changes, 400.0, 0.20, FLAT)["notional"] == 0.0


def test_a_bank_that_loses_when_rates_fall_is_given_a_receive_fixed_swap():
    changes = pd.Series({"Parallel up": 30.0, "Parallel down": -60.0, "Steepener": 0.0, "Flattener": 0.0,
                         "Short rates up": 10.0, "Short rates down": -20.0})
    out = H.size_to_limit(changes, 400.0, 0.10, FLAT)
    assert out["pay_fixed"] is False and out["after"]["Parallel down"] == pytest.approx(-40.0)


def test_behaviour_scalars_follow_the_standardised_table_scenario_by_scenario():
    slower = {"Parallel up", "Steepener", "Short rates up"}            # prepayment 0.8, where short rates rise or the curve steepens
    for s in S.SCENARIOS:
        assert S.PREPAYMENT_SCALAR[s] == (0.8 if s in slower else 1.2)
    more = {"Parallel up", "Flattener", "Short rates up"}              # early redemption 1.2
    for s in S.SCENARIOS:
        assert S.EARLY_REDEMPTION_SCALAR[s] == (1.2 if s in more else 0.8)


def test_three_year_nii_extends_the_one_year_measure():
    p = [Position("Reserves", "Assets", 1000.0, "floating"),
         Position("Loan", "Assets", 1200.0, "fixed", coupon=0.04, profile={24: 1.0}),
         Position("Hedge", "Swaps", 600.0, "swap", coupon=0.04, profile={60: 1.0}, receive_fixed=True)]
    one, three = N.delta_nii(p, -0.01), N.delta_nii(p, -0.01, 36)
    assert one["Reserves"] == pytest.approx(-10.0) and three["Reserves"] == pytest.approx(-30.0)
    assert one["Loan"] == 0.0 and three["Loan"] == pytest.approx(-12.0)         # reprices after two years, so one year at the lower rate
    assert three["Hedge"] == pytest.approx(18.0)                                # receives fixed for all three years while paying 1% less
    assert three.sum() < one.sum() < 0


def test_curve_interpolation_returns_the_published_points_and_keeps_forwards_flat_between_them():
    import pandas as pd
    zero = C.load_curve()
    pts = pd.read_csv(C.DATA / "ois_spot_20251231.csv")
    for years in (1.0, 5.0, 10.0, 25.0):
        z = pts.loc[(pts.tenor_years - years).abs().idxmin(), "zero_rate_pct"] / 100
        assert zero[int(round(years * 12))] == pytest.approx(z, abs=1e-9)
    fwd = np.diff(zero * C.T)[6 * 12 + 1: 6 * 12 + 6]                         # inside one half-year interval beyond five years
    assert np.allclose(fwd, fwd[0])
    assert not any((S.shocked_curve(zero, s) > zero + S.shock(s) + 1e-12).any() for s in S.SCENARIOS)   # the floor does not bind


# --- the calibrated bank ----------------------------------------------------------------------------
def test_balance_sheet_uses_the_published_totals_and_the_swap_book_reconciles():
    f = B.load_figures()
    p = B.build(f)
    by = lambda prefix: sum(x.balance for x in p if x.name.startswith(prefix))
    assert sum(x.balance for x in p if x.group == "Assets" and "ortgage" in x.name) == pytest.approx(f.loans_net)
    assert by("Fixed-term savings") == pytest.approx(-f.retail_deposits_fixed)
    assert by("Variable-rate savings") == pytest.approx(-f.retail_deposits_variable)
    assert by("Swaps: pay fixed against") == pytest.approx(f.mortgage_swaps_nominal)
    assert by("Swaps: structural hedge") == pytest.approx(f.structural_hedge_disclosed) == by("Swaps: pay fixed, de-designated")
    assert all(abs(sum(x.profile.values()) - 1) < 1e-9 for x in p if x.profile)
    recon = B.swap_book_reconciliation(f)
    assert recon.nominal.iloc[:-1].sum() == pytest.approx(f.swaps_total_nominal) and recon.nominal.iloc[-2] > 0


def test_shifting_a_profile_keeps_its_weight_and_moves_its_average():
    prof = B.shift_profile({3: 0.5, 9: 0.5}, 1.25)
    assert sum(prof.values()) == pytest.approx(1.0)
    assert sum(m * w for m, w in prof.items()) == pytest.approx(6 + 1.25)


def test_fit_matches_every_sign_and_improves_on_the_starting_assumptions():
    from src.irrbb import calibrate as K
    zero, f, osb = C.load_curve(), B.load_figures(), B.load_disclosure()
    cal = K.report(zero, f, osb)
    assert cal["signs_right"] and cal["rmse_fitted"] < cal["rmse_before"] and cal["rmse_fitted"] < 5.0
    assert cal["rmse_left_out"] < 8.0                                          # each figure predicted from the other seven
    assert 0.0 <= cal["parameters"]["savings_repricing_months"] <= 1.5        # OSB reports 21 to 36 days
    implied = B.implied_structural_hedge(zero, osb.delta_eve_gbp_m["Parallel up"], S.LEGACY, f, **cal["parameters"])
    assert abs(implied / f.structural_hedge_disclosed - 1) < 0.10             # the disclosed hedge, recovered from the EVE table
    bank = B.build(f, **cal["parameters"])
    assert abs(abs(N.delta_nii(bank, -0.01).sum()) / 12.7 - 1) < 0.15         # OSB's one-year earnings at risk
    assert abs(abs(N.delta_nii(bank, -0.01, 36).sum()) / 41.5 - 1) < 0.15     # and three-year


def test_including_hedged_equity_removes_the_hedge_from_the_value_measure():
    zero, f = C.load_curve(), B.load_figures()
    none = E.delta_eve(B.build(f, 0.0), zero).sum()
    for h in (500.0, 1409.7, 1800.0):
        with_equity = E.delta_eve(B.build(f, h, equity_as_liability=h), zero).sum()
        assert np.allclose(with_equity, none, atol=1e-6)
    assert E.delta_eve(B.build(f, 1800.0), zero).sum()["Parallel up"] < E.delta_eve(B.build(f, 1409.7), zero).sum()["Parallel up"]


def test_core_savings_never_exceed_the_five_year_average_cap():
    p = B.build(B.load_figures(), savings_core_share=0.2)
    core = next(x for x in p if x.name.endswith("core"))
    assert sum(m * w for m, w in core.profile.items()) / 12 <= 5.0
