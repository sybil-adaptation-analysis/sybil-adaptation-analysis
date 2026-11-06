import pandas as pd

MISSED = "../case-study-1/potentially_missed_benign_only.csv"
BANDWIDTH = "never_rejected_bandwidth_candidates.csv"

OUT = "restart_prefix_and_bandwidth_candidates.csv"


missed = pd.read_csv(MISSED)
bandwidth = pd.read_csv(BANDWIDTH)

# Unique benign restart/IP candidates
missed_fps = set(
    missed["candidate_fingerprint"]
    .dropna()
    .unique()
)

# Unique bandwidth candidates
bandwidth_fps = set(
    bandwidth["fingerprint"]
    .dropna()
    .unique()
)

# Fingerprints appearing in BOTH analyses
intersection = missed_fps & bandwidth_fps

# Keep bandwidth evidence for matching fingerprints
result = bandwidth[
    bandwidth["fingerprint"].isin(intersection)
].copy()

# Add useful restart/IP information
restart_info = (
    missed[
        [
            "candidate_fingerprint",
            "candidate_restart_time_utc",
            "candidate_ipv4",
            "candidate_prefix_24",
            "group",
        ]
    ]
    .drop_duplicates()
)

result = result.merge(
    restart_info,
    left_on="fingerprint",
    right_on="candidate_fingerprint",
    how="left",
)

result.to_csv(
    OUT,
    index=False,
)

print(
    f"Benign restart/IP candidates: {len(missed_fps):,}"
)

print(
    f"Also bandwidth candidates: {len(intersection):,}"
)

print(
    f"Percentage: "
    f"{len(intersection) / len(missed_fps) * 100:.2f}%"
)

print(
    f"Saved: {OUT}"
)
