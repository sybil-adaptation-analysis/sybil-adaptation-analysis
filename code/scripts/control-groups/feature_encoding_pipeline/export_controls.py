def export_control_groups(
    matches_final,
    fp_map,
    output_path="control_groups.csv",
):
    """
    Convert matched DataFrame indices back to relay fingerprints and export CSV.

    This reproduces STEP 10.1 of the original script.
    """
    out = matches_final.copy()

    out["case_fingerprint"] = (
        out["case_idx"].map(fp_map)
    )

    out["control_fingerprint"] = (
        out["control_idx"].map(fp_map)
    )

    out = (
        out[
            [
                "year",
                "month",
                "case_fingerprint",
                "control_fingerprint",
                "ps_distance",
            ]
        ]
        .sort_values(
            [
                "year",
                "month",
                "case_fingerprint",
                "ps_distance",
            ]
        )
        .reset_index(drop=True)
    )

    out.to_csv(
        output_path,
        index=False,
    )

    print(
        f"exported {len(out)} case-control pairs "
        f"-> {output_path}"
    )

    print(out.head(12))

    return out
