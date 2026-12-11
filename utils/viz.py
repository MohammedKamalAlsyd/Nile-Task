"""Reusable visualization and BeautifulTable helpers for the ELLIPSE data audit."""

from __future__ import annotations

from pathlib import Path
import textwrap
from typing import Any, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from beautifultable import BeautifulTable
from matplotlib.figure import Figure

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.dpi"] = 120


# =============================================================================
# 0. Table Formatting Helper (BeautifulTable)
# =============================================================================


def _fmt_cell(val: Any, precision: int, wrap_width: int) -> str:
    """Format numbers to fixed precision (no -0.000) and wrap long text on word boundaries."""
    if isinstance(val, (float, np.floating)):
        clean = 0.0 if abs(float(val)) < 0.5 * (10 ** -precision) else float(val)
        return f"{clean:.{precision}f}"
    if isinstance(val, (int, np.integer)):
        return str(int(val))
    text = str(val)
    return textwrap.fill(text, width=wrap_width) if len(text) > wrap_width else text


def show_table(
    data: pd.DataFrame | Sequence[Sequence[Any]],
    headers: Sequence[str] | None = None,
    title: str | None = None,
    precision: int = 3,
    wrap_width: int = 58,
) -> None:
    """Print a DataFrame or list of rows as a clean rounded BeautifulTable."""
    table = BeautifulTable(maxwidth=200)
    table.detect_numerics = False
    table.set_style(getattr(BeautifulTable, "STYLE_BOX_ROUNDED"))
    align_right = getattr(BeautifulTable, "ALIGN_RIGHT")
    align_left = getattr(BeautifulTable, "ALIGN_LEFT")

    if isinstance(data, pd.DataFrame):
        df = data.reset_index() if data.index.name is not None else data.copy()
        cols = list(df.columns)
        table.columns.header = [str(c) for c in cols]
        for row in df.itertuples(index=False, name=None):
            table.rows.append([_fmt_cell(v, precision, wrap_width) for v in row])
        for i, col in enumerate(cols):
            if pd.api.types.is_numeric_dtype(df[col]):
                table.columns.alignment[i] = align_right
            else:
                table.columns.alignment[i] = align_left
    else:
        if headers is not None:
            table.columns.header = [str(h) for h in headers]
        for row in data:
            table.rows.append([_fmt_cell(v, precision, wrap_width) for v in row])
        if data:
            for i, sample_val in enumerate(data[0]):
                is_num = isinstance(sample_val, (int, float, np.number))
                table.columns.alignment[i] = align_right if is_num else align_left

    if title:
        print(f"\n{title}")
    print(table)


def _finalize_figure(fig: Figure, save_path: str | Path | None = None) -> None:
    """Tighten layout, optionally save to disk, and display once in Jupyter."""
    fig.tight_layout()
    if save_path is not None:
        out = Path(save_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=200, bbox_inches="tight")
    plt.show()


# =============================================================================
# 1. MFRM Filtering & Rater Severity Plots
# =============================================================================


def plot_mfrm_and_raters(
    sum_excl: pd.DataFrame,
    rater_stats: pd.DataFrame,
    save_path: str | Path | None = None,
) -> None:
    """Plot exclusion rate vs. total disagreement and rater harshness vs. exclusion rate."""
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.4))

    # --- Panel A: Exclusion rate rises with sum_diff (100% excluded at >= 10) ---
    plot_sd = sum_excl.loc[sum_excl.index <= 12]
    axes[0].bar(plot_sd.index.astype(str), plot_sd["excl_rate"], color="#546E7A", width=0.68)
    axes[0].axhline(100, color="#C62828", ls="--", lw=1, alpha=0.65)
    axes[0].set_title("MFRM Exclusion Rate vs. Total Disagreement (Train + Excluded)")
    axes[0].set_xlabel("Sum of |Rater_1 - Rater_2| Across All 7 Scores")
    axes[0].set_ylabel("Excluded Share (%)")
    axes[0].set_ylim(0, 112)

    # --- Panel B: Rater harshness vs. exclusion rate across all 27 raters ---
    axes[1].scatter(
        rater_stats["mean_overall"],
        rater_stats["excluded_pct"],
        s=rater_stats["essays"] * 0.25,
        c=rater_stats["mean_overall"],
        cmap="coolwarm",
        edgecolors="#263238",
        alpha=0.85,
    )
    highlight_offsets = {
        "rater_9": (0.018, 0.4),
        "rater_8": (-0.088, -1.6),
        "rater_11": (0.022, 0.9),
        "rater_27": (0.018, 0.4),
        "rater_5": (0.016, 0.5),
        "rater_6": (0.022, 0.9),
        "rater_19": (-0.045, 2.2),
    }
    for name, row in rater_stats.iterrows():
        key = str(name)
        if key in highlight_offsets:
            dx, dy = highlight_offsets[key]
            axes[1].annotate(
                key,
                (row["mean_overall"] + dx, row["excluded_pct"] + dy),
                fontsize=8.5,
            )
    axes[1].set_xlim(rater_stats["mean_overall"].min() - 0.05, rater_stats["mean_overall"].max() + 0.05)
    axes[1].set_title("Human Rater Harshness vs. Exclusion Rate (size = essays)")
    axes[1].set_xlabel("Mean Overall Score Assigned (Train + Excluded)")
    axes[1].set_ylabel("Excluded Share Among Non-Test Pool (%)")

    _finalize_figure(fig, save_path)


# =============================================================================
# 2. Score Distribution, Baselines & Grammar Paradox Plots
# =============================================================================


def plot_scores_and_grammar_paradox(
    train: pd.DataFrame,
    bench_df: pd.DataFrame,
    raw_stats: pd.DataFrame,
    traits: list[str],
    n_raw: int,
    save_path: str | Path | None = None,
) -> None:
    """Show train score clustering, MAE-vs-QWK floor/ceiling, and the Grammar Paradox."""
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 4.6))

    # --- Panel A: Score distribution (central tendency + integer spiking) ---
    melted = train[traits].melt(var_name="Criterion", value_name="Score")
    pct_grid = pd.crosstab(melted["Score"], melted["Criterion"], normalize="columns") * 100
    pct_grid.plot(kind="bar", ax=axes[0], width=0.82, colormap="tab10")
    axes[0].set_title(f"Train Score Distribution (n = {len(train):,})")
    axes[0].set_ylabel("Share of Essays (%)")
    axes[0].set_xlabel("Score Band (0.5 Increments)")
    axes[0].tick_params(axis="x", rotation=0)
    axes[0].legend(fontsize=7.5, ncol=2)

    # --- Panel B: 5-Fold CV Mean MAE ~= Human MAE while QWK separates chance from humans ---
    x = np.arange(len(traits))
    w = 0.27
    axes[1].bar(x - w, bench_df["CV_Mean_MAE"], width=w, label="5-Fold CV Mean MAE", color="#90A4AE")
    axes[1].bar(x, bench_df["Train_Human_MAE"], width=w, label="Train Human MAE", color="#455A64")
    axes[1].bar(x + w, bench_df["Train_Human_QWK"], width=w, label="Train Human QWK (Mean=0)", color="#1E88E5")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(traits, rotation=22, ha="right", fontsize=8.5)
    axes[1].set_title("Train Set (5-Fold CV): Why QWK Must Be Primary")
    axes[1].set_ylabel("Metric Value")
    axes[1].set_ylim(0, 0.68)
    axes[1].legend(fontsize=7.8, loc="upper center", ncol=1)

    # --- Panel C: Grammar Kappa Variance Paradox (Raw Train + Excluded) ---
    sc = axes[2].scatter(
        raw_stats["Raw_MAE"],
        raw_stats["Raw_QWK"],
        s=(raw_stats["Raw_Std"] ** 2) * 300,
        c=raw_stats["Raw_Std"],
        cmap="viridis",
        edgecolors="#263238",
        alpha=0.9,
    )
    offsets = {
        "Vocabulary": (0.005, 0.003),
        "Syntax": (-0.020, 0.006),
        "Conventions": (-0.026, 0.005),
        "Phraseology": (-0.018, 0.006),
        "Cohesion": (-0.018, -0.015),
        "Grammar": (-0.018, 0.006),
    }
    for trait, row in raw_stats.iterrows():
        dx, dy = offsets.get(str(trait), (0.004, 0.004))
        axes[2].annotate(
            f"{trait}\n(std={row['Raw_Std']:.2f})",
            (row["Raw_MAE"] + dx, row["Raw_QWK"] + dy),
            fontsize=8,
        )
    axes[2].set_title(f"Grammar Paradox (Non-Test Raw n = {n_raw:,})")
    axes[2].set_xlabel("Raw Human MAE (Higher = Worse Agreement)")
    axes[2].set_ylabel("Raw Human QWK (Inflated by Wider Std)")
    axes[2].set_xlim(raw_stats["Raw_MAE"].min() - 0.014, raw_stats["Raw_MAE"].max() + 0.024)
    axes[2].set_ylim(raw_stats["Raw_QWK"].min() - 0.018, raw_stats["Raw_QWK"].max() + 0.024)
    plt.colorbar(sc, ax=axes[2], fraction=0.046, pad=0.04, label="Raw Score Std")

    _finalize_figure(fig, save_path)


# =============================================================================
# 3. Halo Effect & Within-Essay Spread Plots
# =============================================================================


def plot_halo_and_spread(
    final: pd.DataFrame,
    traits: list[str],
    all_scores: list[str],
    save_path: str | Path | None = None,
) -> None:
    """Plot human inter-trait correlation heatmap and within-essay trait spread."""
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.6))

    # --- Panel A: Pearson correlation heatmap across Overall + 6 traits ---
    sns.heatmap(
        pd.DataFrame(final[all_scores]).corr(),
        annot=True,
        fmt=".2f",
        cmap="YlGnBu",
        vmin=0.55,
        vmax=1.0,
        square=True,
        ax=axes[0],
    )
    axes[0].set_title(f"Train Inter-Trait Pearson Correlation (n = {len(final):,})")

    # --- Panel B: Within-essay score spread (max - min) ---
    spread = final[traits].max(axis=1) - final[traits].min(axis=1)
    spread_pct = spread.value_counts(normalize=True).sort_index() * 100
    bars = axes[1].bar(spread_pct.index.astype(str), spread_pct.values, color="#3949AB", width=0.6)
    axes[1].set_title("Within-Essay Score Spread Across the 6 Criteria (max - min)")
    axes[1].set_xlabel("Score Spread Within One Essay")
    axes[1].set_ylabel("Share of Essays (%)")
    for bar, val in zip(bars, spread_pct.values):
        axes[1].text(bar.get_x() + bar.get_width() / 2, val + 0.8, f"{val:.1f}%", ha="center", fontsize=9)
    axes[1].set_ylim(0, spread_pct.max() + 8)

    _finalize_figure(fig, save_path)


# =============================================================================
# 4. Multi-Axis Class Imbalance & Length Bias Plots
# =============================================================================


def plot_imbalance_and_length(
    final: pd.DataFrame,
    traits: list[str],
    save_path: str | Path | None = None,
) -> None:
    """4-panel overview of length bias, prompt imbalance, grade dip, and demographic skew."""
    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.2))

    # --- Panel A: Weak word-count correlation across the 6 criteria ---
    wc_s = pd.Series(final["wc_actual"], dtype=float)
    wc_corrs = pd.Series({t: wc_s.corr(pd.Series(final[t], dtype=float)) for t in traits})
    bars = axes[0, 0].barh(wc_corrs.index, wc_corrs.values, color="#26A69A")
    axes[0, 0].set_xlim(0, 0.35)
    axes[0, 0].set_title("Weak Word-Count Correlation with Human Scores")
    axes[0, 0].set_xlabel("Pearson r (Word Count vs. Score)")
    for bar, val in zip(bars, wc_corrs.values):
        axes[0, 0].text(val + 0.006, bar.get_y() + bar.get_height() / 2, f"{val:.3f}", va="center", fontsize=8.5)

    # --- Panel B: Prompt count imbalance (top 6 vs. bottom 6 of 44) ---
    p_cnt = final["prompt"].value_counts()
    p_show = pd.concat([p_cnt.head(6), p_cnt.tail(6)])
    colors = ["#1E88E5"] * 6 + ["#FF7043"] * 6
    axes[0, 1].barh(p_show.index[::-1], p_show.values[::-1], color=colors[::-1])
    axes[0, 1].set_title("15.6x Prompt Imbalance in Train (Top 6 vs. Bottom 6 of 44)")
    axes[0, 1].set_xlabel("Essay Count")
    axes[0, 1].tick_params(axis="y", labelsize=8)

    # --- Panel C: Grade 8 > Grade 12 Grammar dip & Grade 9 rarity ---
    g_stats = final.groupby("grade").agg(
        n=("Overall", "count"), Overall=("Overall", "mean"), Grammar=("Grammar", "mean")
    )
    gx = np.arange(len(g_stats))
    axes[1, 0].bar(gx - 0.18, g_stats["Overall"], width=0.35, label="Overall", color="#5C6BC0")
    axes[1, 0].bar(gx + 0.18, g_stats["Grammar"], width=0.35, label="Grammar", color="#EF5350")
    axes[1, 0].set_xticks(gx)
    axes[1, 0].set_xticklabels([f"G{g}\n(n={int(n)})" for g, n in zip(g_stats.index, g_stats["n"])])
    axes[1, 0].set_ylim(2.75, 3.30)
    axes[1, 0].set_title("Grade 8 > Grade 12 Grammar Dip & Grade 9 Rarity")
    axes[1, 0].set_ylabel("Mean Score")
    axes[1, 0].legend(fontsize=8.5)

    # --- Panel D: Demographic and grade sampling skew ---
    demo = pd.Series({
        "Hispanic/Latino": (final["race_ethnicity"] == "Hispanic/Latino").mean() * 100,
        "Economically Disadv.": (final["SES"] == "Economically disadvantaged").mean() * 100,
        "Grades 11-12": final["grade"].isin([11, 12]).mean() * 100,
        "Male": (final["gender"] == "Male").mean() * 100,
        "Asian/Pac. Islander": (final["race_ethnicity"] == "Asian/Pacific Islander").mean() * 100,
        "Grade 9 Only": (final["grade"] == 9).mean() * 100,
    })
    d_bars = axes[1, 1].barh(demo.index[::-1], demo.values[::-1], color="#78909C")
    axes[1, 1].set_xlim(0, 88)
    axes[1, 1].set_title("Train Sampling & Demographic Skew (%)")
    axes[1, 1].set_xlabel("Share of Train Split (%)")
    for bar, val in zip(d_bars, demo.values[::-1]):
        axes[1, 1].text(val + 1.2, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=8.5)

    _finalize_figure(fig, save_path)
