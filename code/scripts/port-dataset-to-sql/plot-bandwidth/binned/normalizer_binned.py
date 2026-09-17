import numpy as np
import pandas as pd


def bin_actual_trajectories(
    df,
    value_col,
    bin_width=5,
    min_observations=5,
):
    # normalise each fingerprint's observed lifetime to 0-100% 
    # and assign its ACTUAL observations to lifetime bins.
    # NO interpolation
    # Within each fingerprint-bin combination, multiple observations are reduced to their 
    # median so that frequently observed fingerprints do not receive more weight.

    rows = []

    stats = {
        "fingerprints": df["fingerprint"].nunique(),
        "included": 0,
        "too_few_observations": 0,
        "zero_lifetime": 0,
    }

    for fingerprint, g in df.groupby("fingerprint"):

        g = g[["timestamp", value_col]].dropna().copy()
        g = g.sort_values("timestamp")

        # Collapse duplicate timestamps.
        g = (
            g.groupby("timestamp", as_index=False)[value_col]
            .median()
        )

        if len(g) < min_observations:
            stats["too_few_observations"] += 1
            continue

        elapsed = (
            g["timestamp"] - g["timestamp"].iloc[0]
        ).dt.total_seconds()

        lifetime = elapsed.iloc[-1]

        if lifetime <= 0:
            stats["zero_lifetime"] += 1
            continue

        g["lifetime_pct"] = 100.0 * elapsed / lifetime

        # 0, 5, 10 ... 95
        g["bin_start"] = (
            np.floor(g["lifetime_pct"] / bin_width) * bin_width
        )

        # make the observation at exactly 100% part of the final bin.
        g.loc[g["bin_start"] >= 100, "bin_start"] = 100 - bin_width

        # each fingerprint contributes at most ONE value to each bin.
        fp_bins = (
            g.groupby("bin_start", as_index=False)[value_col]
            .median()
        )

        fp_bins["fingerprint"] = fingerprint

        rows.append(fp_bins)
        stats["included"] += 1

    if not rows:
        return pd.DataFrame(), stats

    return pd.concat(rows, ignore_index=True), stats


def summarise_bins(binned_df, value_col, bin_width=5):

    summary = (
        binned_df
        .groupby("bin_start")
        .agg(
            median=(value_col, "median"),
            q25=(value_col, lambda x: x.quantile(0.25)),
            q75=(value_col, lambda x: x.quantile(0.75)),
            fingerprints=("fingerprint", "nunique"),
        )
        .reset_index()
    )

    # plot at bin midpoint:
    # 0-5 -> 2.5
    # 5-10 -> 7.5
    # etc.
    summary["bin_mid"] = summary["bin_start"] + bin_width / 2

    return summary
