def remove_leaky_features(f):
    """
    Detect binary features that are strongly associated with the rejected label
    according to the same rule used in the original script.

    Returns:
        feat_cols: feature names retained for matching
        leak: list of (feature, benign_probability, rejected_probability)
    """
    feat_cols = [
        c
        for c in f.columns
        if c not in ("label", "period_year", "period_month")
    ]

    leak = []

    print("Features columns:", feat_cols)
    print("Len feature cols:", len(feat_cols))

    for column in feat_cols:
        values = set(f[column].dropna().unique())

        if values <= {0, 1}:
            p0 = f.loc[f.label == 0, column].mean()
            p1 = f.loc[f.label == 1, column].mean()

            if p0 < 0.005 and p1 > 0.05:
                leak.append(
                    (
                        column,
                        round(p0, 4),
                        round(p1, 4),
                    )
                )

    print(
        "Leakage suspects  "
        "(feature, P(=1|benign), P(=1|rejected)):"
    )

    for column, benign, rejected in leak:
        print(
            f"   {column:20s}  "
            f"benign={benign}   rejected={rejected}"
        )

    leaky = [column for column, _, _ in leak]
    feat_cols = [column for column in feat_cols if column not in leaky]

    print("\nDropped:", leaky)
    print("Features used for matching:", len(feat_cols))

    for column in f:
        print("COL " + column + ": ", f[column].dtype)

    return feat_cols, leak
