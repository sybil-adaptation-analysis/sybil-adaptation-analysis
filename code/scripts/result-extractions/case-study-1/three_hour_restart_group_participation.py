import sqlite3
from pathlib import Path

import pandas as pd

CONTROL_GROUPS_PATH = Path("../control_groups_2018-2026_min5.csv")


THREE_HOUR_DB = "../results/three_hour_nodes.sqlite"

RESTART_DIR = Path("../restart-analysis")

GROUP_FILES = {
    1: RESTART_DIR / "all_restart_groups_1min.csv",
}

MISSED_FILE = "potentially_missed_benign_only_1min.csv"

OUT_DIR = Path(".")

OUT_FILE = OUT_DIR / "three_hour_restart_group_participation_1min.txt"

PARTICIPATION_FILE = OUT_DIR / "three_hour_restart_group_participation_1min.csv"

MISSED_OUT_FILE = OUT_DIR / "missed_relays_three_hour_status_1min.csv"

PREFIX_MATCH_OUT_FILE = OUT_DIR / "prefix_matching_candidates_three_hour_status.csv"


def load_three_hour_publishers():
    with sqlite3.connect(THREE_HOUR_DB) as conn:
        df = pd.read_sql_query(
            """
            SELECT DISTINCT fingerprint
            FROM three_hour_nodes
        """,
            conn,
        )

    return set(df["fingerprint"])


def load_populations():
    matching = pd.read_csv(CONTROL_GROUPS_PATH)

    rejected = set(matching["case_fingerprint"].dropna().unique())

    controls = set(matching["control_fingerprint"].dropna().unique())

    return rejected, controls


def load_group_participants():
    participants = {}

    for minutes, path in GROUP_FILES.items():
        df = pd.read_csv(path)

        rejected = set(
            df.loc[
                df["population"] == "rejected",
                "fingerprint",
            ]
            .dropna()
            .unique()
        )

        controls = set(
            df.loc[
                df["population"] == "control",
                "fingerprint",
            ]
            .dropna()
            .unique()
        )

        participants[minutes] = {
            "rejected": rejected,
            "control": controls,
        }

    return participants


def pct(n, total):
    if total == 0:
        return 0.0

    return n / total * 100


def as_bool(series):
    """
    Handles CSV boolean columns whether pandas loaded
    them as bool or strings such as 'True'/'False'.
    """
    if series.dtype == bool:
        return series

    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def build_participation_table(
    rejected,
    controls,
    three_hour,
    participants,
):
    rejected_3h = rejected & three_hour

    rejected_non3h = rejected - three_hour

    control_3h = controls & three_hour

    control_non3h = controls - three_hour

    rows = []

    populations = {
        "rejected_3h": rejected_3h,
        "rejected_non3h": rejected_non3h,
        "controls_all": controls,
        "controls_3h": control_3h,
        "controls_non3h": control_non3h,
    }

    for minutes in [1]:

        rejected_group_fps = participants[minutes]["rejected"]

        control_group_fps = participants[minutes]["control"]

        for name, population in populations.items():

            if name.startswith("control"):
                participating = population & control_group_fps
            else:
                participating = population & rejected_group_fps

            rows.append(
                {
                    "window_minutes": minutes,
                    "population": name,
                    "population_fingerprints": len(population),
                    "participating_fingerprints": len(participating),
                    "participation_percentage": pct(
                        len(participating),
                        len(population),
                    ),
                }
            )

    return pd.DataFrame(rows)


def analyse_missed_relays(
    three_hour,
):
    missed = pd.read_csv(MISSED_FILE)

    columns = ["candidate_fingerprint"]

    for col in [
        "is_control",
        "is_rejected",
        "candidate_prefix_in_group",
    ]:
        if col in missed.columns:
            columns.append(col)

    unique = missed[columns].drop_duplicates("candidate_fingerprint").copy()

    unique["is_three_hour_publisher"] = unique["candidate_fingerprint"].isin(three_hour)

    return unique


def analyse_prefix_matching_candidates(
    three_hour,
):
    """
    NEW SECTION

    Only candidates that:
        1. matched a rejected restart-group window, and
        2. share a /24 with at least one rejected relay
           in that restart group.

    Each candidate fingerprint is counted once.
    """

    df = pd.read_csv(MISSED_FILE)

    if "candidate_prefix_in_group" not in df.columns:
        raise ValueError("candidate_prefix_in_group not found in " f"{MISSED_FILE}")

    prefix_mask = as_bool(df["candidate_prefix_in_group"])

    prefix_matches = df[prefix_mask].copy()

    # Keep each FP only once for fingerprint-level
    # statistics.
    columns = ["candidate_fingerprint"]

    for col in [
        "is_control",
        "is_rejected",
        "candidate_ipv4",
        "candidate_prefix_24",
    ]:
        if col in prefix_matches.columns:
            columns.append(col)

    unique = prefix_matches[columns].drop_duplicates("candidate_fingerprint").copy()

    unique["is_three_hour_publisher"] = unique["candidate_fingerprint"].isin(three_hour)

    return unique


def add_participation_summary(
    lines,
    table,
):
    lines.append("RESTART-GROUP PARTICIPATION")
    lines.append("=" * 70)

    for minutes in [1]:

        lines.append("")
        lines.append(f"{minutes}-MINUTE RESTART GROUPS")
        lines.append("-" * 70)

        subset = table[table["window_minutes"] == minutes]

        labels = {
            "rejected_3h": "Rejected 3h publishers",
            "rejected_non3h": "Rejected non-3h publishers",
            "controls_all": "All matched controls",
            "controls_3h": "Control 3h publishers",
            "controls_non3h": "Control non-3h publishers",
        }

        for key in [
            "rejected_3h",
            "rejected_non3h",
            "controls_all",
            "controls_3h",
            "controls_non3h",
        ]:

            row = subset[subset["population"] == key].iloc[0]

            lines.append(f"{labels[key]}:")

            lines.append(
                f"  "
                f"{int(row['participating_fingerprints']):,} / "
                f"{int(row['population_fingerprints']):,} "
                f"({row['participation_percentage']:.2f}%)"
            )


def add_missed_summary(
    lines,
    missed,
):
    lines.append("")
    lines.append("")
    lines.append("POTENTIALLY MISSED RELAYS")
    lines.append("=" * 70)

    total = len(missed)

    three_h = int(missed["is_three_hour_publisher"].sum())

    lines.append(f"Unique potentially missed relays: " f"{total:,}")

    lines.append(
        f"3h publishers: "
        f"{three_h:,} / "
        f"{total:,} "
        f"({pct(three_h, total):.2f}%)"
    )

    non_three_h = total - three_h

    lines.append(
        f"Non-3h publishers: "
        f"{non_three_h:,} / "
        f"{total:,} "
        f"({pct(non_three_h, total):.2f}%)"
    )

    if "is_control" in missed.columns:

        mask = as_bool(missed["is_control"])

        controls = missed[mask]

        control_3h = int(controls["is_three_hour_publisher"].sum())

        lines.append("")
        lines.append("Among missed relays that are matched controls:")

        lines.append(
            f"  3h publishers: "
            f"{control_3h:,} / "
            f"{len(controls):,} "
            f"({pct(control_3h, len(controls)):.2f}%)"
        )

    if "is_rejected" in missed.columns:

        mask = as_bool(missed["is_rejected"])

        rejected = missed[mask]

        rejected_3h = int(rejected["is_three_hour_publisher"].sum())

        lines.append("")
        lines.append("Among missed relays that are rejected:")

        lines.append(
            f"  3h publishers: "
            f"{rejected_3h:,} / "
            f"{len(rejected):,} "
            f"({pct(rejected_3h, len(rejected)):.2f}%)"
        )


def add_prefix_match_summary(
    lines,
    prefix_candidates,
):
    """
    NEW OUTPUT SECTION
    """

    lines.append("")
    lines.append("")
    lines.append("CANDIDATES SHARING /24 WITH " "THEIR REJECTED RESTART GROUP")
    lines.append("=" * 70)

    total = len(prefix_candidates)

    three_h = int(prefix_candidates["is_three_hour_publisher"].sum())

    lines.append(
        "Unique candidates sharing a /24 with "
        "their rejected restart group: "
        f"{total:,}"
    )

    lines.append(
        f"3h publishers: "
        f"{three_h:,} / "
        f"{total:,} "
        f"({pct(three_h, total):.2f}%)"
    )

    lines.append(
        f"Non-3h publishers: "
        f"{total - three_h:,} / "
        f"{total:,} "
        f"({pct(total - three_h, total):.2f}%)"
    )

    if "is_control" in prefix_candidates.columns:

        controls = prefix_candidates[as_bool(prefix_candidates["is_control"])]

        control_3h = int(controls["is_three_hour_publisher"].sum())

        lines.append("")
        lines.append("Matched controls among these candidates:")

        lines.append(f"  relays: {len(controls):,}")

        lines.append(
            f"  3h publishers: "
            f"{control_3h:,} / "
            f"{len(controls):,} "
            f"({pct(control_3h, len(controls)):.2f}%)"
        )

    if "is_rejected" in prefix_candidates.columns:

        rejected = prefix_candidates[as_bool(prefix_candidates["is_rejected"])]

        lines.append("")
        lines.append("Already-rejected fingerprints among " "these candidates:")

        lines.append(f"  {len(rejected):,}")

        benign = prefix_candidates[~as_bool(prefix_candidates["is_rejected"])]

        benign_3h = int(benign["is_three_hour_publisher"].sum())

        lines.append("")
        lines.append("Never-rejected candidates:")

        lines.append(f"  relays: {len(benign):,}")

        lines.append(
            f"  3h publishers: "
            f"{benign_3h:,} / "
            f"{len(benign):,} "
            f"({pct(benign_3h, len(benign)):.2f}%)"
        )


def main():
    print("Loading 3h publishers...")

    three_hour = load_three_hour_publishers()

    print(f"3h publishers: " f"{len(three_hour):,}")

    print("Loading rejected/control populations...")

    rejected, controls = load_populations()

    print(f"Rejected: " f"{len(rejected):,}")

    print(f"Controls: " f"{len(controls):,}")

    print("Loading restart-group memberships...")

    participants = load_group_participants()

    participation = build_participation_table(
        rejected,
        controls,
        three_hour,
        participants,
    )

    participation.to_csv(
        PARTICIPATION_FILE,
        index=False,
    )

    print("Analysing potentially missed relays...")

    missed = analyse_missed_relays(three_hour)

    missed.to_csv(
        MISSED_OUT_FILE,
        index=False,
    )

    # ==================================================
    # NEW:
    # strict restart + /24 candidates
    # ==================================================

    print("Analysing candidates sharing /24 " "with rejected restart group...")

    prefix_candidates = analyse_prefix_matching_candidates(three_hour)

    prefix_candidates.to_csv(
        PREFIX_MATCH_OUT_FILE,
        index=False,
    )

    # ==================================================
    # Text output
    # ==================================================

    lines = []

    lines.append("CASE STUDY: 3H PUBLISHING " "AND SYNCHRONISED RESTARTS")

    lines.append("=" * 70)

    lines.append(
        "A fingerprint participates when it occurs "
        "in at least one restart group of the given "
        "wall-clock interval."
    )

    lines.append(
        "Rejected fingerprints are compared only "
        "against rejected restart groups; controls "
        "only against control restart groups."
    )

    lines.append("")

    add_participation_summary(
        lines,
        participation,
    )

    add_missed_summary(
        lines,
        missed,
    )

    # NEW section
    add_prefix_match_summary(
        lines,
        prefix_candidates,
    )

    text = "\n".join(lines)

    OUT_FILE.write_text(text)

    print("")
    print(text)

    print("")
    print(f"Saved summary: " f"{OUT_FILE}")

    print(f"Saved participation table: " f"{PARTICIPATION_FILE}")

    print(f"Saved missed-relay status: " f"{MISSED_OUT_FILE}")

    print(f"Saved /24-matching candidates: " f"{PREFIX_MATCH_OUT_FILE}")


if __name__ == "__main__":
    main()
