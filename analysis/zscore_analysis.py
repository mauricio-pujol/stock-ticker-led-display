"""Exhaustive analysis of the USD/CLP cheap/expensive z-score indicator.

This is an *analysis* tool, separate from the LED display app. It reuses the
same z-score definition (`indicators.zscore`, population std, window ending at
the current day) so the conclusions match what the panel shows.

It produces four figures under ``analysis/output/``:

  1. price_and_z.png     price + rolling z-score (diverging fill)
  2. z_distribution.png  histogram of z-scores (how often cheap vs expensive)
  3. window_compare.png  z-score under 20 / 60 / 120-day windows
  4. forward_returns.png does a low z ("cheap") actually precede USD gains?

Run:  python analysis/zscore_analysis.py [--years N]
"""
import argparse
import os
import sys

# Allow running from the repo root or the analysis/ folder.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import yfinance as yf

import indicators
from rate_source import TICKER, LOOKBACK_DAYS

# Shared palette (matches the display's cheap/expensive axis).
CHEAP = "#1f9bd6"       # blue
EXPENSIVE = "#e0632f"   # orange
PRICE_LINE = "#1b3a6b"
GRID = "#cccccc"

# Category order + colors for grouped charts.
CATS = [
    indicators.VERY_CHEAP,
    indicators.CHEAP,
    indicators.FAIR,
    indicators.EXPENSIVE,
    indicators.VERY_EXPENSIVE,
]
CAT_LABELS = {
    indicators.VERY_CHEAP: "muy barato\n(z<=-2)",
    indicators.CHEAP: "barato\n(-2..-1)",
    indicators.FAIR: "normal\n(-1..1)",
    indicators.EXPENSIVE: "caro\n(1..2)",
    indicators.VERY_EXPENSIVE: "muy caro\n(z>=2)",
}
CAT_COLORS = {
    indicators.VERY_CHEAP: "#0c7fb8",
    indicators.CHEAP: "#5cb8e0",
    indicators.FAIR: "#b0b0b0",
    indicators.EXPENSIVE: "#f0a35e",
    indicators.VERY_EXPENSIVE: "#d64a1e",
}

OUTDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")


def fetch_daily(years: int) -> pd.Series:
    """Daily USD/CLP closes for the last `years` years."""
    period = f"{years}y"
    hist = yf.Ticker(TICKER).history(period=period, interval="1d")
    closes = hist["Close"].dropna()
    closes.index = pd.to_datetime(closes.index).tz_localize(None)
    return closes.astype(float)


def rolling_zscore(prices: pd.Series, window: int) -> pd.Series:
    """Rolling z-score matching indicators.zscore (population std, inclusive)."""
    mean = prices.rolling(window).mean()
    std = prices.rolling(window).std(ddof=0)
    z = (prices - mean) / std
    return z.where(std != 0, 0.0)


def categorize(z: pd.Series) -> pd.Series:
    return z.apply(lambda v: indicators.category(v) if pd.notna(v) else indicators.UNKNOWN)


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #
def plot_price_and_z(prices: pd.Series, z: pd.Series, years: int) -> str:
    fig, (ax_p, ax_z) = plt.subplots(
        2, 1, figsize=(13, 7.5), sharex=True, gridspec_kw={"height_ratios": [2, 1.4]}
    )
    fig.suptitle(f"USD/CLP - precio y z-score (ventana {LOOKBACK_DAYS}d) - {years} anios",
                 fontsize=13)

    ax_p.plot(prices.index, prices.values, color=PRICE_LINE, lw=1.2)
    ax_p.fill_between(prices.index, prices.values, prices.min(), color=PRICE_LINE, alpha=0.06)
    ax_p.set_ylabel("USD/CLP")
    ax_p.grid(True, color=GRID, alpha=0.5)

    zx, zy = z.index, z.values
    ax_z.axhline(0, color="#888", lw=0.9)
    for lvl in (-2, -1, 1, 2):
        ax_z.axhline(lvl, color=GRID, lw=0.7, ls="--", alpha=0.8)
    ax_z.fill_between(zx, zy, 0, where=zy < 0, interpolate=True, color=CHEAP, alpha=0.55)
    ax_z.fill_between(zx, zy, 0, where=zy >= 0, interpolate=True, color=EXPENSIVE, alpha=0.55)
    ax_z.plot(zx, zy, color="#2b2b2b", lw=0.8)
    ax_z.set_ylabel("z-score")
    ax_z.set_ylim(-3.2, 3.2)
    ax_z.text(0.004, 0.94, "caro", transform=ax_z.transAxes, color=EXPENSIVE, va="top", fontweight="bold")
    ax_z.text(0.004, 0.06, "barato", transform=ax_z.transAxes, color=CHEAP, va="bottom", fontweight="bold")

    loc = mdates.AutoDateLocator()
    ax_z.xaxis.set_major_locator(loc)
    ax_z.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    path = os.path.join(OUTDIR, "price_and_z.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_distribution(z: pd.Series) -> str:
    zz = z.dropna().values
    fig, ax = plt.subplots(figsize=(9, 5))
    n, bins, patches = ax.hist(zz, bins=50, edgecolor="white", linewidth=0.3)
    # Color bars by sign (cheap=blue, expensive=orange).
    for patch, left in zip(patches, bins[:-1]):
        patch.set_facecolor(CHEAP if left < 0 else EXPENSIVE)
    for lvl in (-2, -1, 1, 2):
        ax.axvline(lvl, color=GRID, ls="--", lw=0.8)
    ax.axvline(0, color="#888", lw=1)
    ax.set_title(f"Distribucion del z-score (ventana {LOOKBACK_DAYS}d)")
    ax.set_xlabel("z-score"); ax.set_ylabel("dias")
    pct_cheap = (zz <= -1).mean() * 100
    pct_exp = (zz >= 1).mean() * 100
    ax.text(0.02, 0.95, f"barato (z<=-1): {pct_cheap:.0f}% dias\ncaro (z>=1): {pct_exp:.0f}% dias",
            transform=ax.transAxes, va="top", fontsize=10,
            bbox=dict(boxstyle="round", fc="white", ec="#ccc"))
    plt.tight_layout()
    path = os.path.join(OUTDIR, "z_distribution.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_window_compare(prices: pd.Series, windows=(20, 60, 120)) -> str:
    # Show the most recent year for readability.
    recent = prices.index >= (prices.index.max() - pd.Timedelta(days=365))
    fig, ax = plt.subplots(figsize=(13, 5))
    colors = ["#d64a1e", "#2b2b2b", "#0c7fb8"]
    for w, c in zip(windows, colors):
        z = rolling_zscore(prices, w)[recent]
        ax.plot(z.index, z.values, lw=1.1, color=c, label=f"{w}d")
    for lvl in (-2, -1, 0, 1, 2):
        ax.axhline(lvl, color=GRID, ls="--", lw=0.7, alpha=0.8)
    ax.set_title("z-score segun ventana de lookback (ultimo anio)")
    ax.set_ylabel("z-score"); ax.set_ylim(-3.2, 3.2)
    ax.legend(title="ventana", loc="upper left")
    loc = mdates.AutoDateLocator()
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    plt.tight_layout()
    path = os.path.join(OUTDIR, "window_compare.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return path


def plot_forward_returns(prices: pd.Series, z: pd.Series, horizons=(5, 20, 60)) -> tuple:
    """Does a low z ('cheap') precede USD gains? Bucket days by z-category and
    measure the mean forward return over each horizon."""
    cats = categorize(z)
    df = pd.DataFrame({"price": prices, "z": z, "cat": cats})
    for k in horizons:
        df[f"fwd{k}"] = prices.shift(-k) / prices - 1.0

    # --- Bar chart: mean forward return by category ---
    fig, (ax_bar, ax_sc) = plt.subplots(1, 2, figsize=(14, 5.5))
    width = 0.25
    x = np.arange(len(CATS))
    summary_lines = []
    for j, k in enumerate(horizons):
        means = []
        for cat in CATS:
            vals = df.loc[df["cat"] == cat, f"fwd{k}"].dropna()
            means.append(vals.mean() * 100 if len(vals) else np.nan)
        ax_bar.bar(x + (j - 1) * width, means, width, label=f"{k}d",
                   color=plt.cm.viridis(j / max(1, len(horizons) - 1)))
    ax_bar.axhline(0, color="#333", lw=0.8)
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels([CAT_LABELS[c] for c in CATS], fontsize=8)
    ax_bar.set_ylabel("retorno futuro promedio del USD (%)")
    ax_bar.set_title("Retorno futuro segun cuan barato/caro estaba")
    ax_bar.legend(title="horizonte")
    ax_bar.grid(True, axis="y", alpha=0.3)

    # --- Scatter: z vs forward 20d return + correlation ---
    k = 20 if 20 in horizons else horizons[len(horizons) // 2]
    sc = df[["z", f"fwd{k}"]].dropna()
    ax_sc.scatter(sc["z"], sc[f"fwd{k}"] * 100, s=8, alpha=0.35,
                  c=np.where(sc["z"] < 0, CHEAP, EXPENSIVE))
    if len(sc) > 2:
        m, b = np.polyfit(sc["z"], sc[f"fwd{k}"] * 100, 1)
        xs = np.linspace(sc["z"].min(), sc["z"].max(), 50)
        ax_sc.plot(xs, m * xs + b, color="#111", lw=1.5)
        corr = sc["z"].corr(sc[f"fwd{k}"])
        ax_sc.text(0.03, 0.95, f"corr = {corr:+.2f}\npendiente = {m:+.2f}%/z",
                   transform=ax_sc.transAxes, va="top",
                   bbox=dict(boxstyle="round", fc="white", ec="#ccc"))
    ax_sc.axhline(0, color="#888", lw=0.8)
    ax_sc.axvline(0, color="#888", lw=0.8)
    ax_sc.set_xlabel("z-score (hoy)")
    ax_sc.set_ylabel(f"retorno USD proximos {k}d (%)")
    ax_sc.set_title(f"z vs retorno futuro a {k} dias")
    ax_sc.grid(True, alpha=0.3)

    plt.tight_layout()
    path = os.path.join(OUTDIR, "forward_returns.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)

    # Text summary for the console.
    for cat in CATS:
        row = [f"{CAT_LABELS[cat].splitlines()[0]:>10}"]
        for k in horizons:
            vals = df.loc[df["cat"] == cat, f"fwd{k}"].dropna()
            row.append(f"{k}d: {vals.mean()*100:+5.2f}% (n={len(vals):>4})" if len(vals) else f"{k}d:   n/a")
        summary_lines.append("  ".join(row))
    return path, summary_lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", type=int, default=5, help="years of history (default 5)")
    args = parser.parse_args()

    os.makedirs(OUTDIR, exist_ok=True)
    print(f"Fetching {args.years}y of {TICKER} daily closes...")
    prices = fetch_daily(args.years)
    print(f"  {len(prices)} trading days: {prices.index.min():%Y-%m-%d} -> {prices.index.max():%Y-%m-%d}")

    z = rolling_zscore(prices, LOOKBACK_DAYS)
    latest_z = z.dropna().iloc[-1]
    print(f"  latest price {prices.iloc[-1]:.2f}, z={latest_z:+.2f} ({indicators.category(latest_z)})")

    paths = [
        plot_price_and_z(prices, z, args.years),
        plot_distribution(z),
        plot_window_compare(prices),
    ]
    fwd_path, summary = plot_forward_returns(prices, z)
    paths.append(fwd_path)

    print("\nRetorno futuro promedio del USD segun categoria (barato -> caro):")
    for line in summary:
        print("  " + line)
    print("\nSaved figures:")
    for p in paths:
        print("  " + p)


if __name__ == "__main__":
    main()
