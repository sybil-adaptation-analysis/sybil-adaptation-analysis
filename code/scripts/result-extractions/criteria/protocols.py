import re
import sqlite3

import numpy as np
import pandas as pd

from config import (
    DB_PATH,
    CONTROL_GROUPS_PATH,
    RESULTS_DIR,
)

# ============================================================
# Protocol parsing
# ============================================================


def expand_versions(version_string):
    """
    Convert protocol version specifications into individual
    integer versions.

    Examples:
        "1"     -> {1}
        "1-3"   -> {1, 2, 3}
        "1,3"   -> {1, 3}
        "1-2,4" -> {1, 2, 4}
    """

    versions = set()

    for part in version_string.split(","):

        part = part.strip()

        if not part:
            continue

        if "-" in part:
            start, end = part.split("-", 1)

            try:
                start = int(start)
                end = int(end)

                versions.update(range(start, end + 1))

            except ValueError:
                continue

        else:
            try:
                versions.add(int(part))
            except ValueError:
                continue

    return versions


def parse_protocols(protocol_string):
    """
    Parse modern Tor protocol representation.

    Example:
        Cons=1-2 Desc=1-2 LinkAuth=1,3 Relay=1-3

    Legacy representation:
        Link 1 2 Circuit 1

    is deliberately rejected.
    """

    if pd.isna(protocol_string):
        return None

    protocol_string = str(protocol_string).strip()

    if not protocol_string:
        return None

    # Reject all legacy representations.
    if "=" not in protocol_string:
        return None

    protocols = {}

    # Each modern entry has:
    #
    # ProtocolName=version-specification
    #
    # e.g.
    # Relay=1-3
    # LinkAuth=1,3

    matches = re.findall(
        r"([A-Za-z0-9]+)=([0-9,\-]+)",
        protocol_string,
    )

    if not matches:
        return None

    for name, version_string in matches:

        versions = expand_versions(version_string)

        if versions:
            protocols[name] = versions

    if not protocols:
        return None

    return protocols


# ============================================================
# Load control groups
# ============================================================


def load_control_groups():

    controls = pd.read_csv(CONTROL_GROUPS_PATH)

    return controls


# ============================================================
# Database helpers
# ============================================================


def get_month_range(year, month):

    start = pd.Timestamp(
        year=int(year),
        month=int(month),
        day=1,
        tz="UTC",
    )

    end = start + pd.offsets.MonthBegin(1)

    return (
        int(start.timestamp()),
        int(end.timestamp()),
    )


def load_latest_descriptors(
    conn,
    year,
    month,
    fingerprints,
):
    """
    Load the latest descriptor published during the requested
    month for every requested fingerprint.
    """

    fingerprints = list(set(fingerprints))

    if not fingerprints:
        return pd.DataFrame()

    start_ts, end_ts = get_month_range(
        year,
        month,
    )

    # Query in batches to avoid SQLite's parameter limit.
    batch_size = 500

    frames = []

    for i in range(
        0,
        len(fingerprints),
        batch_size,
    ):

        batch = fingerprints[i : i + batch_size]

        placeholders = ",".join("?" for _ in batch)

        query = f"""
            SELECT
                fingerprint,
                published,
                protocols
            FROM server_descriptors
            WHERE published >= ?
              AND published < ?
              AND fingerprint IN ({placeholders})
            ORDER BY fingerprint, published
        """

        params = [start_ts, end_ts] + batch

        frame = pd.read_sql_query(
            query,
            conn,
            params=params,
        )

        frames.append(frame)

    if not frames:
        return pd.DataFrame()

    descriptors = pd.concat(
        frames,
        ignore_index=True,
    )

    if descriptors.empty:
        return descriptors

    # Latest descriptor for each fingerprint
    # during this month.
    descriptors = (
        descriptors.sort_values("published")
        .groupby(
            "fingerprint",
            as_index=False,
        )
        .tail(1)
    )

    return descriptors


# ============================================================
# Analyse one month
# ============================================================


def analyse_month(
    conn,
    year,
    month,
    case_fps,
    control_fps,
):

    fingerprints = set(case_fps) | set(control_fps)

    descriptors = load_latest_descriptors(
        conn,
        year,
        month,
        fingerprints,
    )

    if descriptors.empty:
        return pd.DataFrame()

    rows = []

    for _, row in descriptors.iterrows():

        fingerprint = row["fingerprint"]

        if fingerprint in case_fps:
            label = "rejected"
        else:
            label = "benign"

        raw_protocols = row["protocols"]

        parsed = parse_protocols(raw_protocols)

        # Determine whether exclusion was legacy,
        # missing, or malformed.
        if pd.isna(raw_protocols):
            protocol_format = "missing"

        elif "=" not in str(raw_protocols):
            protocol_format = "legacy"

        elif parsed is None:
            protocol_format = "malformed"

        else:
            protocol_format = "modern"

        result = {
            "year": year,
            "month": month,
            "fingerprint": fingerprint,
            "label": label,
            "published": row["published"],
            "protocol_format": protocol_format,
            "protocols_raw": raw_protocols,
        }

        if parsed is None:

            result["protocol_family_count"] = np.nan
            result["protocol_version_count"] = np.nan
            result["protocol_profile"] = None

            rows.append(result)

            continue

        # ----------------------------------------------------
        # Family diversity
        # ----------------------------------------------------

        families = sorted(parsed.keys())

        result["protocol_family_count"] = len(families)

        # ----------------------------------------------------
        # Version diversity
        #
        # Count protocol/version pairs.
        #
        # Example:
        # Cons={1,2}
        # Relay={1,2,3}
        #
        # -> 5 protocol/version combinations
        # ----------------------------------------------------

        result["protocol_version_count"] = sum(
            len(versions) for versions in parsed.values()
        )

        # ----------------------------------------------------
        # Complete protocol-family profile
        # ----------------------------------------------------

        result["protocol_profile"] = "|".join(families)

        # ----------------------------------------------------
        # Store family presence and versions
        # dynamically.
        # ----------------------------------------------------

        for family, versions in parsed.items():

            result[f"family_{family}"] = 1

            result[f"versions_{family}"] = ",".join(str(v) for v in sorted(versions))

        rows.append(result)

    return pd.DataFrame(rows)


# ============================================================
# Summary report
# ============================================================


def write_report(results):

    report_path = RESULTS_DIR / "protocols.txt"

    modern = results[results["protocol_format"] == "modern"].copy()

    with open(report_path, "w") as f:

        f.write("PROTOCOL DIVERSITY ANALYSIS\n")

        f.write("===========================\n\n")

        # ----------------------------------------------------
        # Format/exclusion statistics
        # ----------------------------------------------------

        f.write("PROTOCOL FORMAT STATISTICS\n")

        f.write("--------------------------\n")

        format_stats = (
            results.groupby(["label", "protocol_format"]).size().unstack(fill_value=0)
        )

        f.write(format_stats.to_string())

        f.write("\n\n")

        f.write(f"Total observations: " f"{len(results)}\n")

        f.write(f"Modern observations analysed: " f"{len(modern)}\n")

        excluded = len(results) - len(modern)

        f.write(f"Excluded observations: " f"{excluded}\n")

        f.write("\n")

        # ----------------------------------------------------
        # Family-count diversity
        # ----------------------------------------------------

        f.write("PROTOCOL FAMILY COUNT\n")

        f.write("---------------------\n")

        family_stats = modern.groupby("label")["protocol_family_count"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )

        f.write(family_stats.to_string())

        f.write("\n\n")

        # ----------------------------------------------------
        # Version diversity
        # ----------------------------------------------------

        f.write("PROTOCOL VERSION DIVERSITY\n")

        f.write("--------------------------\n")

        version_stats = modern.groupby("label")["protocol_version_count"].agg(
            [
                "count",
                "mean",
                "median",
                "std",
                "min",
                "max",
            ]
        )

        f.write(version_stats.to_string())

        f.write("\n\n")

        # ----------------------------------------------------
        # Protocol-family frequencies
        # ----------------------------------------------------

        f.write("PROTOCOL FAMILY FREQUENCY (%)\n")

        f.write("-----------------------------\n")

        family_columns = sorted(
            column for column in modern.columns if column.startswith("family_")
        )

        frequency_rows = []

        for column in family_columns:

            family = column.replace(
                "family_",
                "",
                1,
            )

            for label in [
                "benign",
                "rejected",
            ]:

                group = modern[modern["label"] == label]

                present = group[column].fillna(0).sum()

                total = len(group)

                percentage = present / total * 100 if total else np.nan

                frequency_rows.append(
                    {
                        "family": family,
                        "label": label,
                        "present": int(present),
                        "total": total,
                        "percentage": percentage,
                    }
                )

        frequency = pd.DataFrame(frequency_rows)

        frequency_pivot = frequency.pivot(
            index="family",
            columns="label",
            values="percentage",
        )

        f.write(frequency_pivot.to_string(float_format=lambda x: f"{x:.3f}"))

        f.write("\n\n")

        # ----------------------------------------------------
        # Most common protocol profiles
        # ----------------------------------------------------

        f.write("MOST COMMON PROTOCOL FAMILY PROFILES\n")

        f.write("------------------------------------\n")

        for label in [
            "benign",
            "rejected",
        ]:

            f.write(f"\n{label.upper()}\n")

            profiles = (
                modern[modern["label"] == label]["protocol_profile"]
                .value_counts()
                .head(20)
            )

            f.write(profiles.to_string())

            f.write("\n")

        # ----------------------------------------------------
        # Yearly family/version diversity
        # ----------------------------------------------------

        f.write("\nYEARLY DIVERSITY\n")

        f.write("----------------\n")

        yearly = (
            modern.groupby(["year", "label"])
            .agg(
                observations=(
                    "fingerprint",
                    "count",
                ),
                mean_family_count=(
                    "protocol_family_count",
                    "mean",
                ),
                median_family_count=(
                    "protocol_family_count",
                    "median",
                ),
                mean_version_count=(
                    "protocol_version_count",
                    "mean",
                ),
                median_version_count=(
                    "protocol_version_count",
                    "median",
                ),
            )
            .reset_index()
        )

        f.write(
            yearly.to_string(
                index=False,
                float_format=lambda x: f"{x:.3f}",
            )
        )

        f.write("\n")

    print(f"Saved report: {report_path}")


# ============================================================
# Main entry point
# ============================================================


def run():

    print("\n--- Protocol Diversity Analysis ---")

    controls = load_control_groups()

    conn = sqlite3.connect(DB_PATH)

    all_results = []

    for (year, month), group in controls.groupby(["year", "month"]):

        year = int(year)
        month = int(month)

        print(f"Processing " f"{year}-{month:02d}...")

        case_fps = set(group["case_fingerprint"])

        control_fps = set(group["control_fingerprint"])

        monthly = analyse_month(
            conn,
            year,
            month,
            case_fps,
            control_fps,
        )

        if not monthly.empty:
            all_results.append(monthly)

    conn.close()

    if not all_results:
        print("No protocol observations generated.")
        return

    results = pd.concat(
        all_results,
        ignore_index=True,
    )

    # All dynamically generated family columns
    # should be zero when that family was absent.
    family_columns = [
        column for column in results.columns if column.startswith("family_")
    ]

    results[family_columns] = results[family_columns].fillna(0).astype(int)

    csv_path = RESULTS_DIR / "protocols.csv"

    results.to_csv(
        csv_path,
        index=False,
    )

    print(f"\nSaved data: {csv_path}")

    write_report(results)

    print("\nProtocol diversity analysis complete.")
