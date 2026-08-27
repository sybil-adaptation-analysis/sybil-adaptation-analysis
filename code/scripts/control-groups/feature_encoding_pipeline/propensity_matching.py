import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors


K = 10


def match_propensity(
    Xs,
    labels,
    strata,
    k=K,
    threshold=0.2,
    replacement=True,
):
    """
    Compute propensity scores with LogisticRegression, then perform
    k-nearest-neighbour matching within each year/month stratum.

    This is STEP 7 of the original script.
    """
    lr = LogisticRegression(max_iter=1000).fit(
        Xs.values,
        labels.values,
    )

    print("Dataset columns", Xs.columns)
    print("Dataset shape", Xs.shape)
    print("Labels", labels.value_counts())

    prediction = lr.predict_proba(Xs.values)

    print(
        "Prediction proba raw",
        prediction.shape,
        prediction,
    )
    print(
        "Prediction proba for class 1",
        prediction[:, 1],
    )

    ps = pd.Series(
        prediction[:, 1],
        index=Xs.index,
    )

    out = []

    for (yr, mo), sub in strata.groupby(
        ["period_year", "period_month"]
    ):
        idx = sub.index
        lab = labels.loc[idx]

        # Separate benign and rejected propensity scores.
        c0 = ps.loc[idx][lab == 0]
        c1 = ps.loc[idx][lab == 1]

        print("Propensity for c0", c0)
        print("Propensity for c1", c1)

        if len(c1) == 0 or len(c0) < 1:
            continue

        if replacement:
            # WITH replacement:
            # each rejected case chooses from the full benign pool.
            kk = min(k, len(c0))

            nn = NearestNeighbors(
                n_neighbors=kk
            ).fit(c0.values.reshape(-1, 1))

            dist, nbr = nn.kneighbors(
                c1.values.reshape(-1, 1)
            )

            for qi, (ds, ns) in enumerate(zip(dist, nbr)):
                for distance, neighbour in zip(ds, ns):
                    if threshold and distance > threshold:
                        continue

                    out.append(
                        {
                            "case_idx": c1.index[qi],
                            "control_idx": c0.index[neighbour],
                            "ps_distance": distance,
                            "year": yr,
                            "month": mo,
                        }
                    )

        else:
            # WITHOUT replacement:
            # each benign relay can be used at most once.
            avail = c0.copy()

            for case_idx, case_ps in c1.items():
                if len(avail) == 0:
                    break

                distance = (avail - case_ps).abs()

                if threshold:
                    distance = distance[
                        distance <= threshold
                    ]

                chosen = (
                    distance
                    .sort_values()
                    .head(k)
                )

                for ctrl_idx, dist in chosen.items():
                    out.append(
                        {
                            "case_idx": case_idx,
                            "control_idx": ctrl_idx,
                            "ps_distance": dist,
                            "year": yr,
                            "month": mo,
                        }
                    )

                avail = avail.drop(chosen.index)

    return pd.DataFrame(out), ps
