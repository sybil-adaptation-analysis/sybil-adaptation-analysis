from load_data import (
    load_data,
    drop_unused_columns,
)
from feature_engineering import build_features
from leakage_check import remove_leaky_features
from scale_features import encode_and_scale
from propensity_matching import match_propensity
from caliper_analysis import evaluate_calipers
from balance_verification import (
    DEFAULT_CAL,
    verify_balance,
)
from correlation_analysis import analyse_correlations
from debug_propensity import debug_propensity_model

from visualize_balance import plot_love_plot
from visualize_similarity import plot_matched_projection
from visualize_propensity_score_evaluation import plot_propensity_scores
from visualize_distance_rejected_control import plot_match_distances
from visualize_control_group_reusage_count import plot_control_reuse

from export_controls import export_control_groups

# from propensity_covariates_matching import match_propensity


DB_PATH = "../tor_2018_2026_joined.sqlite"
TABLE = "joined_dataset"
OUTPUT_CSV = "control_groups_2018-2026.csv"

# K = 10 is too much, reduce to 5, or 7 
# K = 10
K = 7
INITIAL_THRESHOLD = 0.2


def main():
    # load_data.py
    # STEP 1 / 2: read joined SQLite dataset.
    df, fp_map = load_data(
        db_path=DB_PATH,
        table=TABLE,
    )

    # STEP 3: remove identifiers / currently unused fields.
    df = drop_unused_columns(df)

    # feature_engineering.py
    # STEP 4: feature engineering.
    f = build_features(df)

    # leakage_check.py
    # STEP 5: automatic leakage detection.
    feat_cols, leak = remove_leaky_features(f)

    # correlation_analysis.py
    # STEP 5.1: inspect relationships between covariates.
    corr, correlation_pairs = analyse_correlations(
        f,
        feat_cols,
        threshold=0.7,
    )

    # scale_features.py
    # STEP 6: fill missing values and scale.
    Xs, labels, strata = encode_and_scale(
        f,
        feat_cols,
    )

    # debug propensity
    importance, group_means = debug_propensity_model(
        Xs=Xs,
        labels=labels,
        feat_cols=feat_cols,
        raw_features=f,
        top_n=15,
    )

    # propensity_matching.py
    # STEP 7: initial propensity matching.
    matches_p, ps = match_propensity(
        Xs,
        labels,
        strata,
        k=K,
        threshold=INITIAL_THRESHOLD,
        replacement=False,
    )

    # STEP 7: propensity and covariates matching
    # matches_p, ps = match_propensity(
    #    Xs,
    #    labels,
    #    strata,
    #    raw_features=f,
    #    k=K,
    #    threshold=INITIAL_THRESHOLD,
    # )

    print(
        f"Propensity (threshold {INITIAL_THRESHOLD}): "
        f"{len(matches_p)} pairs | "
        f"{matches_p.case_idx.nunique()} cases matched"
    )

    print(matches_p.head())

    # caliper_analysis.py
    # STEP 8: threshold / caliper trade-off.
    caliper_results = evaluate_calipers(
        Xs,
        labels,
        strata,
        K,
        feat_cols,
    )

    # balance_verification.py
    # STEP 9: final balance verification.
    matches_final, bal = verify_balance(
        Xs,
        labels,
        strata,
        K,
        feat_cols,
        cal=DEFAULT_CAL,
    )

    # visualize_balance.py
    # STEP 10.0: visualisation.
    plot_love_plot(
        bal,
        DEFAULT_CAL,
    )

    # plot propensity validation
    plot_propensity_scores(ps, labels)

    # plot distance between rejected and control
    plot_match_distances(matches_final, DEFAULT_CAL)

    # plot ctrl group reuse
    plot_control_reuse(matches_final)

    # STEP 10.1: PCA
    #    plot_matched_projection(
    #        Xs,
    #        matches_final,
    #        method="pca",
    #    )
    #
    #
    #    # STEP 10.2: t-SNE
    #    plot_matched_projection(
    #        Xs,
    #        matches_final,
    #        method="tsne",
    #    )

    # export_controls.py
    # STEP 11: export control groups.
   # out = export_control_groups(
   #     matches_final,
   #     fp_map,
   #     output_path=OUTPUT_CSV,
   # )

    return {
        "features": f,
        "feature_columns": feat_cols,
        "leakage": leak,
        "scaled_features": Xs,
        "labels": labels,
        "strata": strata,
        "propensity_scores": ps,
        "initial_matches": matches_p,
        "caliper_results": caliper_results,
        "final_matches": matches_final,
        "balance": bal,
        # "output": out,
    }


if __name__ == "__main__":
    main()
