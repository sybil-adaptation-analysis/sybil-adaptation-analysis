import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors

K = 10

COVARIATE_CALIPERS = {
    "log_bandwidth_avg": 0.05,
    "log_bandwidth_burst": 0.05,
    "log_bandwidth_observed": 0.05,
}


def match_propensity(
    Xs,
    labels,
    strata,
    raw_features=None,
    k=K,
    threshold=0.2,
    replacement=True,
    covariate_calipers=COVARIATE_CALIPERS,
):
    # Step 7
    lr = LogisticRegression(max_iter=1000).fit(
        Xs.values,
        labels.values,
    )

    prediction = lr.predict_proba(Xs.values)

    ps = pd.Series(
        prediction[:, 1],
        index=Xs.index,
    )

    out = []

    # Helper: check optional direct covariate calipers
    def passes_covariate_calipers(case_idx, control_idx):

        if covariate_calipers is None:
            return True

        if raw_features is None:
            raise ValueError(
                "raw_features must be provided when " "covariate_calipers are enabled."
            )

        for feature, max_difference in covariate_calipers.items():

            case_value = raw_features.loc[case_idx, feature]
            control_value = raw_features.loc[control_idx, feature]

            # Reject if either value is missing
            if pd.isna(case_value) or pd.isna(control_value):
                return False

            difference = abs(case_value - control_value)

            if difference > max_difference:
                return False

        return True

    for (yr, mo), sub in strata.groupby(["period_year", "period_month"]):
        idx = sub.index
        lab = labels.loc[idx]

        c0 = ps.loc[idx][lab == 0]
        c1 = ps.loc[idx][lab == 1]

        if len(c1) == 0 or len(c0) < 1:
            continue

        if replacement:

            nn = NearestNeighbors(n_neighbors=len(c0)).fit(c0.values.reshape(-1, 1))

            dist, nbr = nn.kneighbors(c1.values.reshape(-1, 1))

            for qi, (ds, ns) in enumerate(zip(dist, nbr)):

                case_idx = c1.index[qi]
                selected = 0

                for distance, neighbour in zip(ds, ns):

                    if threshold and distance > threshold:
                        break

                    control_idx = c0.index[neighbour]

                    # covariate calipers
                    if not passes_covariate_calipers(
                        case_idx,
                        control_idx,
                    ):
                        continue

                    out.append(
                        {
                            "case_idx": case_idx,
                            "control_idx": control_idx,
                            "ps_distance": distance,
                            "year": yr,
                            "month": mo,
                        }
                    )

                    selected += 1

                    if selected >= k:
                        break

        else:

            avail = c0.copy()

            for case_idx, case_ps in c1.items():

                if len(avail) == 0:
                    break

                distance = (avail - case_ps).abs()

                if threshold:
                    distance = distance[distance <= threshold]

                candidates = distance.sort_values()

                chosen = []

                for control_idx, dist in candidates.items():

                    if not passes_covariate_calipers(
                        case_idx,
                        control_idx,
                    ):
                        continue

                    chosen.append(
                        (
                            control_idx,
                            dist,
                        )
                    )

                    if len(chosen) >= k:
                        break

                for control_idx, dist in chosen:

                    out.append(
                        {
                            "case_idx": case_idx,
                            "control_idx": control_idx,
                            "ps_distance": dist,
                            "year": yr,
                            "month": mo,
                        }
                    )

                if chosen:
                    avail = avail.drop([x[0] for x in chosen])

    return pd.DataFrame(out), ps
