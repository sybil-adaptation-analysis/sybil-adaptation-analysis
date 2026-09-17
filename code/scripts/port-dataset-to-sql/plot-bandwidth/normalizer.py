import numpy as np
import pandas as pd

GRID = np.linspace(0, 100, 101)

# changed min_obs to at least 5
def normalise_trajectories(df, value_col, min_observations=5):
    trajectories = []

    stats = {
        "fingerprints": df["fingerprint"].nunique(),
        "included": 0,
        "too_few_observations": 0,
        "zero_lifetime": 0,
    }

    for fingerprint, g in df.groupby("fingerprint"):
        g = g[["timestamp", value_col]].dropna().copy()
        g = g.sort_values("timestamp")

        # one value per timestamp
        g = (
            g.groupby("timestamp", as_index=False)[value_col]
            .median()
        )

        if len(g) < min_observations:
            stats["too_few_observations"] += 1
            continue

        # seconds rather than days, for raw temporal resolution of the data
        # loader makes this to_datetime
        elapsed = (
            g["timestamp"] - g["timestamp"].iloc[0]
        ).dt.total_seconds().to_numpy()

        lifetime = elapsed[-1]

        if lifetime <= 0:
            stats["zero_lifetime"] += 1
            continue

        # normalizing
        x = 100.0 * elapsed / lifetime
        y = g[value_col].to_numpy(dtype=float)

        # interpolate onto common 0–100% lifetime grid
        yi = np.interp(GRID, x, y)

        trajectories.append(yi)
        stats["included"] += 1

    return np.asarray(trajectories), stats


def summarise_trajectories(trajectories):
    return {
        "median": np.median(trajectories, axis=0),
        "q25": np.quantile(trajectories, 0.25, axis=0),
        "q75": np.quantile(trajectories, 0.75, axis=0),
    }
