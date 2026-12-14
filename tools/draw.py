"""Rebuild every README figure from public measurements and deterministic fixtures."""

import json
import re

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.ticker import MaxNLocator

from .measure import ROOT, calendar_fixture, model_inputs, replay_inputs, rolling

INK, BLUE, TEAL, RUST = "#182E43", "#24588A", "#117970", "#B14E32"
GOLD, GREY, GRID, PALE = "#B67D28", "#52677A", "#DFE5EB", "#E5EEF7"
OUT = ROOT / "figures"

mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "sans-serif"],
        "font.size": 10.5,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "axes.labelpad": 5,
        "axes.titlepad": 11,
        "axes.titlelocation": "left",
        "axes.edgecolor": "#9BABBA",
        "axes.linewidth": 0.7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.axisbelow": True,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.65,
        "axes.facecolor": "white",
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "xtick.color": GREY,
        "ytick.color": GREY,
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "xtick.major.size": 3,
        "ytick.major.size": 0,
        "ytick.major.pad": 5,
        "xtick.major.pad": 5,
        "axes.labelcolor": GREY,
        "text.color": INK,
        "axes.titlecolor": INK,
        "legend.frameon": False,
        "legend.fontsize": 9.7,
        "legend.handlelength": 1.8,
        "legend.columnspacing": 1.45,
        "legend.borderaxespad": 0.25,
        "lines.linewidth": 1.65,
        "lines.markersize": 5.2,
        "svg.fonttype": "none",
        "svg.hashsalt": "perplab-research-figures",
    }
)


def sheet(
    title,
    source,
    height,
    rows=1,
    cols=1,
    *,
    heights=None,
    widths=None,
    left=0.09,
    bottom=0.65,
    gap=0.48,
    across=0.30,
):
    f = plt.figure(figsize=(10.8, height))
    f.text(0.056, 1 - 0.30 / height, title, fontsize=15.2, weight="bold", va="center")
    f.text(
        0.97,
        1 - 0.30 / height,
        source,
        fontsize=9.8,
        color=GREY,
        ha="right",
        va="center",
    )
    grid = f.add_gridspec(
        rows,
        cols,
        left=left,
        right=0.966,
        bottom=bottom / height,
        top=1 - 1.02 / height,
        height_ratios=heights,
        width_ratios=widths,
        hspace=gap,
        wspace=across,
    )
    return f, grid


def save(fig, name):
    svg = OUT / (name + ".svg")
    fig.savefig(svg, metadata={"Date": None, "Creator": None})
    raw = svg.read_text(encoding="utf8")
    raw = re.sub(r"<!DOCTYPE[^>]+>|<metadata>.*?</metadata>", "", raw, flags=re.DOTALL)
    svg.write_text(raw, encoding="utf8", newline="\n")
    fig.savefig(OUT / (name + ".png"), dpi=300, metadata={"Software": None})
    plt.close(fig)


def horizontal(ax):
    ax.grid(False)
    ax.grid(axis="x")
    ax.tick_params(axis="x", length=0)
    ax.spines["bottom"].set_visible(False)


def steps(ax, label=True):
    ax.set_xticks(range(0, 145, 24))
    ax.set_xlim(0, 144)
    if label:
        ax.set_xlabel("Decision step")
    else:
        ax.tick_params(labelbottom=False, bottom=False)


def signed_area(ax, x, y):
    ax.axhline(y[0], color=GREY, lw=0.85)
    ax.fill_between(x, y[0], y, where=y >= y[0], interpolate=True, color="#CDE6E2")
    ax.fill_between(x, y[0], y, where=y <= y[0], interpolate=True, color="#F6DCD1")
    ax.plot(x, y, color=INK, lw=1.45)


def inventory(a):
    f, g = sheet(
        "Target inventory and realised fills",
        "Synthetic replay   /   144 decisions",
        5.15,
        rows=2,
        heights=[2.1, 1],
        gap=0.46,
    )
    x = np.arange(145)
    held = np.r_[0, a["inventory"]]
    gap = a["routed"] - a["filled"]
    target = held + np.r_[0, gap]
    ax = f.add_subplot(g[0])
    ax.set_title("a   Net inventory after each attempt")
    ax.step(
        x,
        target,
        where="post",
        label="Requested",
        color=RUST,
        lw=1.8,
        ls="--",
        zorder=4,
    )
    ax.step(x, held, where="post", label="Booked", color=BLUE, lw=2)
    ax.axhline(0, color=GREY, lw=0.8, zorder=1)
    ax.legend(loc="lower right", ncol=2, bbox_to_anchor=(1, 1.015))
    ax.set_ylabel("Signed lots")
    ax.set_yticks([-5, 0, 5])
    ax.set_ylim(-5.7, 5.7)
    steps(ax, False)
    ax = f.add_subplot(g[1])
    ax.set_title("b   Unfilled quantity by side")
    ax.bar(x[1:], gap, color=np.where(gap > 0, TEAL, RUST), width=0.88)
    ax.axhline(0, color=GREY, lw=0.85)
    ax.set_ylabel("Signed lots")
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    steps(ax)
    save(f, "01-tracking")


def coverage(d):
    feeds = d["feeds"]
    names = [k.capitalize() for k in feeds]
    f, g = sheet(
        "Missing observations and restricted intervals",
        "Archive audit   /   15 contracts",
        4.3,
        cols=2,
        widths=[1.55, 1],
        left=0.15,
        across=0.21,
    )
    ax = f.add_subplot(g[0])
    ax.set_title("a   Missing minutes by contract")
    y = np.arange(4)
    yt = []
    for i, (name, row) in enumerate(zip(names, feeds.values(), strict=True)):
        numbers = np.array(row["missing_per_million"])
        weighted = 100 * (1 - row["missing"] / d["contract_minutes"])
        yt.append(f"{name}\n{weighted:.4f}%")
        ax.boxplot(
            numbers,
            positions=[i],
            orientation="horizontal",
            widths=0.35,
            whis=(0, 100),
            manage_ticks=False,
            patch_artist=True,
            boxprops={"facecolor": PALE, "edgecolor": BLUE},
            medianprops={"color": INK, "linewidth": 2},
            whiskerprops={"color": BLUE},
            capprops={"color": BLUE},
        )
        ax.scatter(
            numbers,
            np.full_like(numbers, i, dtype=float) + 0.30,
            c=TEAL,
            marker="|",
            s=50,
            lw=1.35,
        )
    ax.set_yticks(y, yt)
    ax.set_xlim(-2, 88)
    ax.set_xlabel("Missing per million expected minutes")
    bx = f.add_subplot(g[1])
    bx.set_title("b   Blocked intervals")
    bars = bx.barh(
        y, [v["blocked_intervals"] for v in feeds.values()], color=BLUE, height=0.42
    )
    bx.bar_label(bars, padding=5, fontsize=10.5)
    bx.set_yticks(y, names)
    bx.set_xlim(0, 400)
    bx.set_xlabel("Intervals in the quality register")
    for axis in [ax, bx]:
        horizontal(axis)
        axis.set_ylim(3.6, -0.55)
    save(f, "02-coverage")


def features(raw, scaled):
    f, g = sheet(
        "What standardisation changes",
        "Synthetic sensor   /   first training block",
        5.5,
        rows=2,
        cols=2,
        widths=[1, 1.06],
        gap=0.75,
        across=0.28,
    )
    for j, (values, label, unit) in enumerate(
        [
            (raw, "a   Latest reading", "Sensor units"),
            (scaled, "b   After scaling", "Training standard deviations"),
        ]
    ):
        ax = f.add_subplot(g[j, 0])
        ax.set_title(label)
        v = values[:, -1]
        ax.hist(
            v,
            bins=np.linspace(-2, 2, 21),
            color=BLUE if j == 0 else TEAL,
            edgecolor="white",
            linewidth=0.8,
        )
        ax.set_xlim(-2, 2)
        ax.axvline(v.mean(), color=INK, ls="--", lw=1.1)
        ax.set_xlabel(unit)
        ax.set_ylabel("Windows")
        ax.yaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.text(
            1,
            0.98,
            f"Mean {v.mean() + 0.0:.2f}   SD {v.std():.2f}".replace("-0.00", "0.00"),
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=9.5,
        )
        ax.set_ylim(0, 20)
    ax = f.add_subplot(g[:, 1])
    ax.set_title("c   Pearson correlation across lags")
    mat = np.corrcoef(scaled.T)
    cmap = ListedColormap(
        ["#F1F5F9", "#D9E7F3", "#B2CDE3", "#76A5C7", "#3F739E", "#204D76"]
    )
    norm = BoundaryNorm([0, 0.70, 0.80, 0.88, 0.93, 0.98, 1.01], cmap.N)
    ax.pcolormesh(mat, cmap=cmap, norm=norm, edgecolors="white", linewidth=1)
    for (i, j), v in np.ndenumerate(mat):
        ax.text(
            j + 0.5,
            i + 0.5,
            f"{v:.2f}",
            ha="center",
            va="center",
            fontsize=9.7,
            color="white" if v >= 0.93 else INK,
        )
    ticks = np.arange(6) + 0.5
    ax.set_xticks(ticks, range(5, -1, -1))
    ax.set_yticks(ticks, range(5, -1, -1))
    ax.set(xlabel="Lag (steps)", ylabel="Lag (steps)", aspect="equal")
    ax.grid(False)
    ax.invert_yaxis()
    ax.tick_params(length=0)
    ax.spines["bottom"].set_visible(False)
    save(f, "03-features")


def learning(diag):
    path, n, m = diag
    f, g = sheet(
        "Convergence on the sensor task",
        f"Synthetic   /   {n} training and {m} validation windows",
        4.5,
        cols=2,
        widths=[1.6, 1],
        across=0.28,
    )
    x = np.arange(len(path))
    ax = f.add_subplot(g[0])
    ax.set_title("a   Loss by optimisation step")
    ax.plot(x, path[:, 0], color=BLUE, label="Training")
    ax.plot(
        x,
        path[:, 1],
        color=RUST,
        label="Validation",
        ls="--",
        marker="o",
        ms=4,
        markevery=4,
    )
    ax.legend(loc="upper right")
    ax.set_ylabel("Binary cross-entropy")
    bx = f.add_subplot(g[1])
    bx.set_title("b   Gradient magnitude")
    bx.plot(x, path[:, 2], color=TEAL, marker=".", ms=5)
    bx.set_ylabel("L2 norm before clipping")
    for axis in (ax, bx):
        axis.set_xticks(range(0, 33, 8))
        axis.set_xlim(-0.3, 32.3)
        axis.set_ylim(bottom=0)
        axis.set_xlabel("Completed updates")
    save(f, "04-learning")


def validation(folds):
    f, g = sheet(
        "Walk-forward evaluation",
        "Synthetic sensor   /   three sequential fits",
        4.3,
        cols=2,
        widths=[1.6, 1],
        across=0.31,
    )
    ax = f.add_subplot(g[0])
    ax.set_title("a   Expanding training history")
    bx = f.add_subplot(g[1])
    bx.set_title("b   Held-out classification")
    for i, (start, end, purged, n, loss, accuracy) in enumerate(folds):
        ax.barh(
            i,
            start - purged,
            height=0.47,
            color=BLUE,
            label="Eligible" if not i else None,
        )
        ax.barh(
            i,
            purged,
            left=start - purged,
            height=0.47,
            color=GOLD,
            label="Purged" if not i else None,
        )
        ax.barh(
            i,
            end - start,
            left=start,
            height=0.47,
            color=TEAL,
            label="Test" if not i else None,
        )
        ax.text(
            start + (end - start) / 2,
            i,
            str(end - start),
            ha="center",
            va="center",
            color="white",
            fontsize=10.5,
        )
        bx.barh(i, loss, color=BLUE, height=0.38)
        bx.text(loss + 0.012, i, f"{loss:.3f}   ({n} scored)", va="center", fontsize=10)
    ax.set_xlabel("Decision index")
    ax.set_xticks(range(0, 241, 48))
    ax.set_xlim(0, 240)
    ax.legend(loc="upper left", ncol=3, columnspacing=1.1, handlelength=1.3)
    bx.set_xlabel("Binary cross-entropy")
    bx.set_xlim(0, 0.77)
    bx.axvline(np.log(2), color=GREY, ls="--", lw=1.25)
    bx.text(0.67, -0.62, "Constant p = 0.5", color=GREY, ha="right", fontsize=9.5)
    for axis in (ax, bx):
        axis.set_yticks(range(3), ["Fit 1", "Fit 2", "Fit 3"])
        axis.set_ylim(2.45, -1.02)
        horizontal(axis)
    save(f, "05-folds")


def backtest():
    nav, months = calendar_fixture()
    f, g = sheet(
        "A fixed-lot accounting benchmark",
        "Synthetic calendar   /   1,095 daily marks",
        7.1,
        rows=3,
        cols=2,
        widths=[1.7, 1],
        heights=[1.2, 0.87, 1.03],
        gap=0.78,
        across=0.26,
    )
    x = np.arange(len(nav))
    ax = f.add_subplot(g[0, 0])
    ax.set_title("a   Cumulative net return")
    ax.plot(x, 100 * (nav / nav[0] - 1), color=BLUE, lw=1.18)
    ax.axhline(0, color=GREY, lw=0.8)
    bx = f.add_subplot(g[1, 0])
    bx.set_title("b   Drawdown from peak")
    dd = 100 * (nav / np.maximum.accumulate(nav) - 1)
    bx.fill_between(x, dd, 0, color="#F3D6CA")
    bx.plot(x, dd, color=RUST, lw=1.0)
    for axis in (ax, bx):
        axis.set_xlim(0, len(x) - 1)
        axis.set_xticks([0, 365, 730, 1095])
        axis.set_ylabel("Percent")
        axis.yaxis.set_major_locator(MaxNLocator(4))
    ax.tick_params(bottom=False, labelbottom=False)
    bx.set_xlabel("Synthetic day")
    cx = f.add_subplot(g[0:2, 1])
    cx.set_title("c   Daily return distribution")
    r = np.diff(nav) / nav[:-1] * 10000
    cx.hist(r, bins=18, color=BLUE, edgecolor="white", lw=0.7)
    cx.axvline(0, color=INK, ls="--", lw=1.0)
    cx.set(xlabel="Return (basis points)", ylabel="Days")
    dx = f.add_subplot(g[2, :])
    dx.set_title("d   Compounded monthly return (%)")
    shades = [
        "#B45139",
        "#D98C71",
        "#F3DACF",
        "#F1F4F7",
        "#C6E4DE",
        "#66A99F",
        "#137466",
    ]
    cmap = ListedColormap(shades)
    bins = BoundaryNorm([-1, -0.45, -0.25, -0.05, 0.05, 0.25, 0.45, 1], len(shades))
    dx.grid(False)
    dx.pcolormesh(months * 100, cmap=cmap, norm=bins, edgecolors="white", linewidth=1)
    for (i, j), v in np.ndenumerate(months * 100):
        dx.text(
            j + 0.5,
            i + 0.5,
            f"{v:+.2f}",
            ha="center",
            va="center",
            fontsize=10,
            color="white" if abs(v) >= 0.45 else INK,
        )
    dx.set_xticks(
        np.arange(12) + 0.5,
        [
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        ],
    )
    dx.set_yticks(np.arange(3) + 0.5, ["Year 1", "Year 2", "Year 3"])
    dx.invert_yaxis()
    dx.spines["bottom"].set_visible(False)
    dx.tick_params(length=0)
    save(f, "06-backtest")


def portfolio(a):
    f, g = sheet(
        "Capital, exposure and contribution",
        "Synthetic book   /   marked after each step",
        6.15,
        rows=2,
        cols=2,
        heights=[1.12, 1],
        gap=0.61,
        across=0.29,
    )
    ax = f.add_subplot(g[0, :])
    ax.set_title("a   Position value relative to equity")
    x = np.arange(1, 145)
    ax.step(x, a["gross"], where="post", color=BLUE, label="Gross across books")
    ax.step(x, a["net"], where="post", color=TEAL, ls="--", label="Signed net")
    ax.axhline(0, color=GREY, lw=0.8)
    ax.set_ylabel("Exposure (%)")
    ax.legend(ncol=2, loc="lower right", bbox_to_anchor=(1, 1.01))
    steps(ax)
    bx = f.add_subplot(g[1, 0])
    bx.set_title("b   Share of marked equity")
    a_share = a["a"] / (a["a"] + a["b"]) * 100
    for i, v in enumerate((60, a_share[-1])):
        bx.barh(i, v, height=0.46, color=BLUE)
        bx.barh(i, 100 - v, height=0.46, left=v, color=TEAL)
        bx.text(
            v / 2,
            i,
            f"Sensor   {v:.1f}%",
            ha="center",
            va="center",
            color="white",
            fontsize=10,
        )
        bx.text(
            v + (100 - v) / 2,
            i,
            f"Clock   {100 - v:.1f}%",
            ha="center",
            va="center",
            color="white",
            fontsize=10,
        )
    bx.set_yticks([0, 1], ["Start", "End"])
    bx.set_xlim(0, 100)
    bx.invert_yaxis()
    bx.set_xlabel("Equity share (%)")
    horizontal(bx)
    cx = f.add_subplot(g[1, 1])
    cx.set_title("c   Contribution to net return")
    cx.plot(x, (a["a"] - 600) / 10, color=BLUE, label="Sensor")
    cx.plot(x, (a["b"] - 400) / 10, color=TEAL, label="Clock", ls="--")
    cx.axhline(0, color=GREY, lw=0.8)
    cx.set_ylabel("Percentage points")
    cx.legend(ncol=2, loc="upper right")
    cx.margins(y=0.22)
    steps(cx)
    save(f, "07-portfolio")


def risk(nav):
    f, g = sheet(
        "Short-horizon risk and drawdown",
        "Synthetic replay   /   24-step rolling window",
        5.4,
        rows=2,
        heights=[1, 1],
        gap=0.49,
    )
    t, sd, q, _ = rolling(nav)
    ax = f.add_subplot(g[0])
    ax.set_title("a   Dispersion and left tail")
    ax.plot(t, sd * 100, color=BLUE, label="Sample SD")
    ax.plot(t, q * 100, color=RUST, ls="--", label="10th percentile")
    ax.axhline(0, color=GREY, lw=0.85)
    ax.set_ylabel("Basis points")
    ax.axvspan(0, t[0], color="#EDF1F4")
    ax.text(
        12,
        0.5,
        "Warm-up",
        ha="center",
        va="center",
        transform=ax.get_xaxis_transform(),
        color=GREY,
        fontsize=9.3,
        bbox={"facecolor": "#EDF1F4", "edgecolor": "none", "pad": 1},
    )
    ax.legend(loc="lower right", ncol=2, bbox_to_anchor=(1, 1.01))
    steps(ax, False)
    bx = f.add_subplot(g[1])
    bx.set_title("b   Decline from the running high")
    dd = 100 * (nav / np.maximum.accumulate(nav) - 1)
    x = np.arange(len(nav))
    bx.fill_between(x, dd, 0, color="#F3D6CA")
    bx.plot(x, dd, color=RUST, lw=1.25)
    low = np.argmin(dd)
    high = np.argmax(nav[: low + 1])
    bx.scatter([high, low], [0, dd[low]], color=INK, s=25, zorder=4)
    bx.annotate(
        f"{dd[low]:.2f}% at step {low}",
        (low, dd[low]),
        xytext=(-8, 2),
        textcoords="offset points",
        ha="right",
        va="bottom",
        fontsize=10,
    )
    bx.set_ylabel("Drawdown (%)")
    steps(bx)
    save(f, "08-risk")


def execution(a, bench):
    f, g = sheet(
        "Fill quality and account checks",
        "Synthetic orders   /   measured local timings",
        6.3,
        rows=2,
        cols=2,
        heights=[1.2, 1],
        gap=0.59,
        left=0.098,
        across=0.32,
    )
    ax = f.add_subplot(g[0, 0])
    ax.set_title("a   Route outcomes by size")
    q = np.abs(a["routed"])
    fill = np.abs(a["filled"])
    masks = [q == 1, q == 2, q >= 3]
    categories = [
        ("Full", q == fill, BLUE),
        ("Partial", (fill > 0) & (fill < q), TEAL),
        ("None", fill == 0, RUST),
    ]
    left = np.zeros(3)
    for name, event, colour in categories:
        rates = 100 * np.array([event[mask].mean() for mask in masks])
        ax.barh(range(3), rates, left=left, height=0.5, label=name, color=colour)
        for i, v in enumerate(rates):
            if v >= 13:
                ax.text(
                    left[i] + v / 2,
                    i,
                    f"{v:.0f}%",
                    ha="center",
                    va="center",
                    color="white",
                    fontsize=9.6,
                )
        left += rates
    ax.set_yticks(
        range(3),
        [
            f"{lab}\nn = {np.sum(mask)}"
            for lab, mask in zip(["1 lot", "2 lots", "3+ lots"], masks, strict=True)
        ],
    )
    ax.set_xlim(0, 100)
    ax.set_ylim(2.5, -1.08)
    ax.legend(loc="upper left", ncol=3, handlelength=1.3, columnspacing=1.12)
    ax.set_xlabel("Share of routes (%)")
    horizontal(ax)
    bx = f.add_subplot(g[0, 1])
    bx.set_title("b   Local order processing")
    thresholds = np.array([0, 12, 16, 20, 32, 50, 100])
    idx = np.searchsorted(bench["bin_lower"], thresholds)
    counts = np.add.reduceat(np.array(bench["counts"]), idx)
    pct = counts / counts.sum() * 100
    bx.barh(range(len(pct)), pct, color=BLUE, height=0.62)
    bx.set_yticks(
        range(7), ["<12", "12–16", "16–20", "20–32", "32–50", "50–100", "≥100"]
    )
    bx.set_ylabel("Elapsed time (µs)")
    bx.invert_yaxis()
    bx.set_xlabel("Share of local calls (%)")
    horizontal(bx)
    cx = f.add_subplot(g[1, :])
    cx.set_title("c   Equity reconciliation residuals")
    for k, label, colour, marker in [
        ("sleeve_error", "Books − net", BLUE, "o"),
        ("cash_error", "Replica − net", RUST, "x"),
    ]:
        cx.scatter(
            np.arange(1, 145),
            a[k] * 1e12,
            s=15,
            marker=marker,
            color=colour,
            label=label,
            lw=1,
        )
    cx.set_ylabel("10⁻¹² units")
    cx.axhline(0, color=INK, lw=0.7, zorder=0)
    cx.legend(loc="lower right", ncol=2, bbox_to_anchor=(1, 1.01))
    steps(cx)
    save(f, "09-execution")


def load_tests(loads):
    f, g = sheet(
        "Resource use during two load tests",
        "VPS measurements   /   generated workload",
        5.65,
        rows=2,
        cols=2,
        left=0.131,
        across=0.39,
        gap=0.70,
    )
    for j, (title, key, units, groups) in enumerate(
        [
            (
                "a   Host CPU busy time",
                "cpu_busy_pct",
                "Percent of sampled CPU time",
                [],
            ),
            ("b   Process group peak memory", "peak_group_gib", "GiB", []),
            ("c   Host disk traffic", "disk_mib", "MiB per test", ["Read", "Written"]),
            (
                "d   Host network traffic",
                "network_kib",
                "KiB per test",
                ["Received", "Sent"],
            ),
        ]
    ):
        ax = f.add_subplot(g[j // 2, j % 2])
        ax.set_title(title)
        numbers = np.array([run[key] for run in loads]).reshape(2, -1)
        for k, series in enumerate(numbers.T):
            label = groups[k] if groups else None
            y = np.arange(2) + (k - 0.5) * 0.30 if groups else np.arange(2)
            bars = ax.barh(
                y,
                series,
                height=0.23 if groups else 0.40,
                color=[BLUE, TEAL][k],
                label=label,
            )
            ax.bar_label(
                bars,
                labels=[f"{v:.3f}" if j == 1 else f"{v:.2f}" for v in series],
                fontsize=9.7,
                padding=4,
                color=INK,
            )
        ax.set_yticks(
            [0, 1],
            [
                f"Test {k}\n{d['window_s']:.2f} s"
                for k, d in zip(("A", "B"), loads, strict=True)
            ],
        )
        ax.set_ylim(1.48, -0.98 if groups else -0.48)
        ax.set_xlim(0, [100, 1.8, 295, 82][j])
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.set_xlabel(units)
        horizontal(ax)
        if groups:
            ax.legend(loc="upper left", ncol=2, handlelength=1.2)
    save(f, "10-cloud")


def monitoring(d):
    f, g = sheet(
        "Probe latency and recovery tests",
        "VPS measurements   /   separate test windows",
        6.15,
        rows=2,
        cols=2,
        heights=[1.1, 1],
        left=0.115,
        across=0.38,
        gap=0.68,
    )
    ax = f.add_subplot(g[0, 0])
    ax.set_title("a   Public API round trips")
    data = [d["successful_calls_rtt_ms"][k] for k in ("clock", "catalog", "bars")]
    for i, row in enumerate(data):
        ax.plot(
            [row["p50"], row["p95"], row["p99"]],
            [i + 0.17, i, i - 0.17],
            color=GREY,
            lw=0.9,
            zorder=1,
        )
    for key, m, c in [("p50", "o", BLUE), ("p95", "|", TEAL), ("p99", "x", RUST)]:
        ax.scatter(
            [r[key] for r in data],
            np.arange(3) + {"p50": 0.17, "p95": 0, "p99": -0.17}[key],
            s=48 if m == "|" else 29,
            marker=m,
            color=c,
            label=key.upper(),
            lw=1.9 if m == "|" else 1.35,
        )
    ax.set_yticks(range(3), ["Clock", "Catalogue", "Bars"])
    ax.set_xlim(100, 720)
    ax.set_ylim(2.5, -1.05)
    horizontal(ax)
    ax.set_xlabel("Successful requests (ms)")
    ax.legend(loc="upper left", ncol=3, handletextpad=0.35, columnspacing=0.75)
    bx = f.add_subplot(g[0, 1])
    bx.set_title("b   Used request weight")
    values = d["weight_header"]
    bx.plot(range(1, 5), values, marker="o", color=BLUE)
    bx.set_xticks(range(1, 5))
    bx.set_yticks(range(110, 151, 10))
    bx.set(
        xlabel="Public quote probe",
        ylabel="Header value (weight units)",
        ylim=(107, 154),
        xlim=(0.75, 4.25),
    )
    cx = f.add_subplot(g[1, 0])
    cx.set_title("c   Scheduled five-minute probes")
    slots = np.ones(d["scheduled_slots"], dtype=int)
    slots[d["missing_slot_index"]] = 0
    hourly = slots.reshape(3, 24, 12).sum(axis=2)
    cx.grid(False)
    cx.pcolormesh(
        hourly,
        cmap=ListedColormap([RUST, "#89B7B7"]),
        vmin=11,
        vmax=12,
        edgecolors="white",
        linewidth=0.7,
    )
    cx.set_yticks([0.5, 1.5, 2.5], ["Day 1", "Day 2", "Day 3"])
    cx.set_xticks(range(0, 25, 4))
    cx.set_xlim(0, 24)
    cx.set_ylim(3, -0.98)
    cx.set_xlabel("Elapsed hour within each test day")
    cx.text(
        0, -0.43, "12/12 healthy", va="center", color=TEAL, weight="bold", fontsize=9.6
    )
    cx.text(
        23.9,
        -0.43,
        "11/12  ·  one missing",
        va="center",
        ha="right",
        color=RUST,
        fontsize=9.6,
    )
    cx.tick_params(length=0)
    cx.spines["bottom"].set_visible(False)
    dx = f.add_subplot(g[1, 1])
    dx.set_title("d   Controlled recovery time")
    values = [d["stream_reconnect_s"], d["watcher_restart_s"]]
    dx.hlines([0, 1], 0, values, color=TEAL, lw=2)
    dx.scatter(values, [0, 1], s=48, c=TEAL)
    for i, v in enumerate(values):
        dx.text(v + 0.16, i, f"{v:.3f}", va="center", fontsize=10.3)
    dx.set_yticks([0, 1], ["Stream\nreconnect", "Watcher\nrestart"])
    dx.set_ylim(1.52, -0.52)
    dx.set_xlim(0, 5.3)
    dx.set_xlabel("Seconds to recover")
    horizontal(dx)
    save(f, "11-monitoring")


def paper(nav, a):
    f, g = sheet(
        "Marked equity and trading costs",
        "Synthetic paper replay   /   no venue data",
        5.9,
        rows=2,
        cols=2,
        heights=[1.48, 1],
        gap=0.62,
        across=0.27,
    )
    x = np.arange(len(nav))
    ax = f.add_subplot(g[0, :])
    ax.set_title("a   Account value through the replay")
    signed_area(ax, x, nav)
    ax.yaxis.set_major_formatter(lambda v, p: f"{v:,.0f}")
    ax.set_ylabel("Virtual units")
    ax.set_xlim(0, 144)
    steps(ax)
    ax.text(
        1,
        1.08,
        f"{nav[0]:,.2f} to {nav[-1]:,.2f}    ({(nav[-1] / nav[0] - 1) * 100:+.2f}%)",
        ha="right",
        va="bottom",
        color=INK,
        transform=ax.transAxes,
    )
    bx = f.add_subplot(g[1, 0])
    bx.set_title("b   Cumulative cost components")
    for key, lab, c, ls in [
        ("fees", "Fees", BLUE, "-"),
        ("slippage", "Slippage", TEAL, "--"),
        ("funding", "Funding", RUST, ":"),
    ]:
        bx.plot(x, np.r_[0, a[key]], color=c, label=lab, ls=ls, lw=1.85)
    bx.set_ylabel("Virtual units")
    bx.legend(loc="upper left", fontsize=9.3)
    steps(bx)
    cx = f.add_subplot(g[1, 1])
    cx.set_title("c   Net change by evaluation block")
    edges = [0, 48, 96, 144]
    changes = np.diff(nav[edges])
    bars = cx.bar(
        [1, 2, 3], changes, width=0.53, color=np.where(changes >= 0, TEAL, RUST)
    )
    cx.axhline(0, color=INK, lw=0.8)
    cx.bar_label(bars, fmt="%+.2f", padding=4, fontsize=10)
    cx.set_xticks([1, 2, 3], ["1–48", "49–96", "97–144"])
    cx.set_xlabel("Decision steps")
    cx.set_ylabel("Virtual units")
    cx.margins(y=0.25)
    save(f, "12-paper")


def main():
    OUT.mkdir(exist_ok=True)
    data = json.loads((ROOT / "evidence/engineering.json").read_text(encoding="utf8"))
    bench = json.loads((ROOT / "evidence/matcher.json").read_text(encoding="utf8"))
    report, arrays, routes, inputs = replay_inputs()
    if len(routes) != bench["routes"] or sum(bench["counts"]) != bench["passes"] * len(
        routes
    ):
        raise ValueError("Timing evidence refers to a different route count")
    nav = np.array(report["equity"])
    raw, scaled, diag, folds = model_inputs(*inputs)
    inventory(arrays)
    coverage(data["coverage"])
    features(raw, scaled)
    learning(diag)
    validation(folds)
    backtest()
    portfolio(arrays)
    risk(nav)
    execution(arrays, bench)
    load_tests(data["load_tests"])
    monitoring(data["monitor"])
    paper(nav, arrays)


if __name__ == "__main__":
    main()
