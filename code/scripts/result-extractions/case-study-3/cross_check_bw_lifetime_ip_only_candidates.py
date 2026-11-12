import pandas as pd

IP_CROSSCHECK = "../case-study-1/" "potentially_missed_restart_relays_ip_crosscheck.csv"

BANDWIDTH = "never_rejected_bandwidth_candidates.csv"

OUT = "restart_prefix_and_bandwidth_candidates.csv"


def as_bool(series):
    """
    Safely handle boolean columns loaded either as
    actual bools or strings such as 'True'/'False'.
    """
    if series.dtype == bool:
        return series

    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


# ============================================================
# Load data
# ============================================================

ip = pd.read_csv(IP_CROSSCHECK)

bandwidth = pd.read_csv(BANDWIDTH)


# ============================================================
# Keep only NEVER-REJECTED candidates that share a /24
# with their rejected restart group
# ============================================================

prefix_mask = as_bool(ip["candidate_prefix_in_group"])

if "is_rejected" in ip.columns:
    rejected_mask = as_bool(ip["is_rejected"])

    strict = ip[prefix_mask & ~rejected_mask].copy()

else:
    strict = ip[prefix_mask].copy()


strict_fps = set(strict["candidate_fingerprint"].dropna().unique())


# ============================================================
# Bandwidth candidates
# ============================================================

bandwidth_fps = set(bandwidth["fingerprint"].dropna().unique())


# ============================================================
# Intersection
#
# restart timing
# + same /24 as rejected restart group
# + never rejected
# + suspicious bandwidth candidate
# ============================================================

intersection = strict_fps & bandwidth_fps


# ============================================================
# Keep bandwidth evidence
# ============================================================

result = bandwidth[bandwidth["fingerprint"].isin(intersection)].copy()


# ============================================================
# Add restart / IP evidence
# ============================================================

restart_columns = [
    "candidate_fingerprint",
    "candidate_restart_time_utc",
    "candidate_ipv4",
    "candidate_prefix_24",
    "group",
    "group_prefixes_24",
    "matching_group_fingerprint_count",
    "matching_group_fingerprints",
]

restart_columns = [col for col in restart_columns if col in strict.columns]

restart_info = strict[restart_columns].drop_duplicates()


result = result.merge(
    restart_info,
    left_on="fingerprint",
    right_on="candidate_fingerprint",
    how="left",
)


# ============================================================
# Save
# ============================================================

result.to_csv(
    OUT,
    index=False,
)


# ============================================================
# Summary
# ============================================================

print("CANDIDATES MATCHING REJECTED RESTART GROUP /24")

print("=" * 70)

print(
    f"Unique never-rejected candidates sharing "
    f"a /24 with their rejected restart group: "
    f"{len(strict_fps):,}"
)

print(
    f"Also suspicious bandwidth candidates: "
    f"{len(intersection):,} / "
    f"{len(strict_fps):,} "
    f"("
    f"{len(intersection) / len(strict_fps) * 100 if strict_fps else 0:.2f}%"
    f")"
)


# ============================================================
# Extra information for the intersecting candidates
# ============================================================

if intersection:

    matched = bandwidth[bandwidth["fingerprint"].isin(intersection)].copy()

    # ----------------------------------------
    # Average / burst overlap
    # ----------------------------------------

    avg_fps = set(
        matched.loc[
            matched["metric"] == "average",
            "fingerprint",
        ]
    )

    burst_fps = set(
        matched.loc[
            matched["metric"] == "burst",
            "fingerprint",
        ]
    )

    both_fps = avg_fps & burst_fps

    print("")
    print("Bandwidth overlap:")

    print(f"  advertise selected average value: " f"{len(avg_fps):,}")

    print(f"  advertise selected burst value: " f"{len(burst_fps):,}")

    print(f"  advertise both: " f"{len(both_fps):,}")

    # ----------------------------------------
    # Same value in other months
    # ----------------------------------------

    if "seen_same_value_other_months" in matched.columns:

        repeated = matched[as_bool(matched["seen_same_value_other_months"])]

        repeated_fps = set(repeated["fingerprint"])

        print("")
        print("Use same selected bandwidth value " "again in other months:")

        print(
            f"  {len(repeated_fps):,} / "
            f"{len(intersection):,} "
            f"("
            f"{len(repeated_fps) / len(intersection) * 100:.2f}%"
            f")"
        )

    # ----------------------------------------
    # Print actual fingerprints + values
    # ----------------------------------------

    print("")
    print("Matching fingerprints and bandwidth values:")

    display_columns = [
        "fingerprint",
        "metric",
        "value",
        "rejected_relays",
        "control_relays",
        "rejected_percentage",
        "control_percentage",
        "prevalence_gap_percentage_points",
        "week_start_utc",
        "seen_same_value_other_months",
        "other_months_same_value",
    ]

    display_columns = [col for col in display_columns if col in matched.columns]

    print(
        matched[display_columns]
        .sort_values(
            [
                "fingerprint",
                "metric",
                "value",
            ]
        )
        .to_string(index=False)
    )


print("")
print(f"Saved: {OUT}")
