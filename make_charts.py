"""Charts for the README and memo. Legends sit above the plot, outside the data."""
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = Path(__file__).parent / "output"
NAVY, TEAL, GREY, RED, SAND = "#1f3a5f", "#2a9d8f", "#9aa5b1", "#c8553d", "#e9c46a"


def finish(fig, ax, title, name, ncol=2, legend=True):
    fig.suptitle(title, x=0.01, ha="left", weight="bold", fontsize=11.5)
    if legend:
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=ncol, borderaxespad=0.2)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT / name, dpi=170)
    plt.close(fig)


def charts(compare, gap, front, kr, sens, h, equity_view):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e6e9ed", "axes.axisbelow": True})

    fig, ax = plt.subplots(figsize=(7.8, 4.0))
    x = np.arange(len(compare))
    ax.bar(x - 0.2, compare.osb_published, 0.38, color=GREY, label="OSB's published figure")
    ax.bar(x + 0.2, compare.model_fitted, 0.38, color=NAVY, label="This model")
    ax.axhline(0, color="#444", lw=0.8); ax.axvline(5.5, color="#bbb", lw=0.8, ls=":")
    span = max(compare.osb_published.abs().max(), compare.model_fitted.abs().max())
    for i, (s, r) in enumerate(compare.iterrows()):
        for dx, v in ((-0.2, r.osb_published), (0.2, r.model_fitted)):
            ax.text(i + dx, v + (span * 0.03 if v >= 0 else -span * 0.03), f"{v:.0f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=9)
    labels = {"Parallel up": "EVE\nparallel\nup", "Parallel down": "EVE\nparallel\ndown", "Steepener": "EVE\nsteepener", "Flattener": "EVE\nflattener",
              "Short rates up": "EVE\nshort\nup", "Short rates down": "EVE\nshort\ndown", "NII, rates up": "NII\nrates\nup", "NII, rates down": "NII\nrates\ndown"}
    ax.set_xticks(x, [labels[s] for s in compare.index])
    ax.set_ylabel("Change, £m"); ax.set_ylim(-span * 1.25, span * 1.25)
    finish(fig, ax, "Model against OSB's eight disclosed sensitivities (250/300/150 basis point shocks)", "chart_model_vs_osb.png")

    fig, ax = plt.subplots(figsize=(7.8, 4.0))
    g = gap.iloc[:11]
    x = np.arange(len(g))
    ax.bar(x, g.Assets / 1000, 0.7, color=TEAL, label="Assets")
    ax.bar(x, g.Liabilities / 1000, 0.7, color=RED, label="Liabilities")
    ax.plot(x, (g.Assets + g.Liabilities) / 1000, color=GREY, marker="o", ms=3, lw=1.2, label="Gap before swaps")
    ax.plot(x, g["Net gap"] / 1000, color=NAVY, marker="o", ms=4, lw=2, label="Gap after swaps")
    ax.axhline(0, color="#444", lw=0.8)
    ax.set_xticks(x, g.index, rotation=30, ha="right"); ax.set_ylabel("£bn repricing in the bucket")
    finish(fig, ax, "When the balance sheet reprices, before and after swaps", "chart_repricing_gap.png", ncol=4)

    fig, ax = plt.subplots(figsize=(7.8, 4.2))
    sh = front.share_of_eligible_equity
    ax.plot(sh, front.regulatory_share_of_tier1, color=NAVY, lw=2, label="Worst fall in EVE, regulatory measure (equity excluded), share of Tier 1")
    ax.plot(sh, front.economic_share_of_tier1, color=NAVY, lw=1.6, ls="--", label="Same with hedged equity included, share of Tier 1")
    ax.plot(sh, front.ear_3y_share_of_3y_nii, color=TEAL, lw=2, label="Three-year earnings at risk for 100bp, share of three-year NII")
    ax.axhline(h["osb_ear_limit"], color=TEAL, ls=":", lw=1)
    ax.text(0.01, h["osb_ear_limit"] + 0.001, "OSB's earnings limit 4%", ha="left", color=TEAL, fontsize=8.5)
    top = max(front.regulatory_share_of_tier1.max(), front.ear_3y_share_of_3y_nii.max(), front.economic_share_of_tier1.max(), 0.04) * 1.25
    for xv, lab, col in ((h["structural_hedge_disclosed"] / h["eligible_equity"], "today", GREY), (h["recommended_hedge"] / h["eligible_equity"], "recommended", "#444")):
        ax.axvline(xv, color=col, ls="--", lw=1)
        ax.text(xv - 0.012, top * 0.93, lab, color=col, fontsize=8.5, va="center", ha="right", bbox=dict(facecolor="white", edgecolor="none", pad=1))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}"); ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.set_ylim(0, top); ax.set_xlim(0, 1.0); ax.set_xlabel("Structural hedge as a share of eligible equity (CET1 less the announced buyback)")
    finish(fig, ax, "A larger equity hedge steadies earnings and raises the regulatory EVE measure", "chart_hedge_frontier.png", ncol=1)

    fig, ax = plt.subplots(figsize=(7.8, 3.9))
    x = np.arange(len(equity_view))
    ax.bar(x - 0.2, equity_view.regulatory_equity_excluded, 0.38, color=NAVY, label="Regulatory measure, equity excluded")
    ax.bar(x + 0.2, equity_view.economic_hedged_equity_included, 0.38, color=SAND, label="With hedged equity repricing on the hedge ladder")
    ax.axhline(0, color="#444", lw=0.8)
    ax.set_xticks(x, [s.replace(" rates", "\nrates").replace("Parallel ", "Parallel\n") for s in equity_view.index]); ax.set_ylabel("Change in economic value, £m")
    finish(fig, ax, "The same balance sheet with and without the equity treatment (275/425/250 shocks)", "chart_equity_view.png")

    fig, ax = plt.subplots(figsize=(7.8, 3.8))
    k = kr.iloc[:8]
    x = np.arange(len(k))
    ax.bar(x - 0.2, k.today * 1000, 0.38, color=GREY, label="Today")
    ax.bar(x + 0.2, k.recommended * 1000, 0.38, color=NAVY, label="With the recommended hedge")
    ax.axhline(0, color="#444", lw=0.8)
    ax.set_xticks(x, k.index); ax.set_ylabel("£000 per basis point"); ax.set_xlabel("Point on the SONIA curve")
    finish(fig, ax, "Change in economic value for a 1 basis point rise at each maturity", "chart_key_rate_dv01.png")

    s = sens.drop(index="Base case")
    base = sens.loc["Base case"]
    for col, title, colour, name in (("eve_parallel_up", "Change in economic value when rates rise, by assumption (£m)", NAVY, "chart_sensitivity_eve.png"),
                                     ("nii_3y_rates_down", "Change in three-year NII when rates fall, by assumption (£m)", TEAL, "chart_sensitivity_nii.png")):
        fig, ax = plt.subplots(figsize=(7.8, 4.4))
        y = np.arange(len(s))[::-1]
        ax.barh(y, s[col] - base[col], 0.6, left=base[col], color=colour)
        ax.axvline(base[col], color="#444", lw=0.8)
        lo, hi = min(s[col].min(), base[col]), max(s[col].max(), base[col])
        pad = (hi - lo) * 0.08
        for yi, v in zip(y, s[col]):
            ax.text(v + (pad * 0.25 if v >= base[col] else -pad * 0.25), yi, f"{v:.0f}", va="center", ha="left" if v >= base[col] else "right", fontsize=8.5)
        ax.set_xlim(lo - pad * 1.6, hi + pad * 1.6)
        ax.set_yticks(y, list(s.index), fontsize=8.5)
        ax.grid(axis="y", visible=False); ax.grid(axis="x", visible=True, color="#e6e9ed")
        ax.set_xlabel(f"£m (base case {base[col]:.0f}, shown by the vertical line)")
        fig.suptitle(title, x=0.01, ha="left", weight="bold", fontsize=11.5)
        fig.tight_layout(rect=(0, 0, 1, 0.95)); fig.savefig(OUT / name, dpi=170); plt.close(fig)
