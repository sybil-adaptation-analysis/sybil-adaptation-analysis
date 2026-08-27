Feature encoding / propensity matching pipeline
===============================================

This folder is a modularized version of feature-encoding.py.

Files
-----

load_data.py
    STEP 1-3:
    - read joined_dataset from corrected_joined.sqlite
    - preserve index -> fingerprint mapping
    - drop identifier and currently unused columns

feature_engineering.py
    STEP 4:
    - year/month
    - log bandwidth
    - log uptime
    - Tor minor version
    - OS flags
    - consensus flags
    - OR-port flags
    - boolean descriptor values
    - IPv6 presence
    - rejected label

leakage_check.py
    STEP 5:
    - detect and remove suspected leaking binary features

scale_features.py
    STEP 6:
    - median fill
    - StandardScaler
    - labels and time strata

propensity_matching.py
    STEP 7:
    - LogisticRegression propensity scores
    - month/year-stratified k-NN matching
    - matching with or without replacement

caliper_analysis.py
    STEP 8:
    - evaluate several caliper thresholds
    - calculate mean absolute SMD

balance_verification.py
    STEP 9:
    - final matching
    - SMD before / after matching

visualize_balance.py
    STEP 10.0:
    - Love plot

export_controls.py
    STEP 10.1:
    - map DataFrame indices back to fingerprints
    - export control_groups.csv

main.py
    Runs all steps in the same order as the original script.

Run
---

Keep all Python files in the same directory, then run:

    python main.py

Required packages:

    pip install numpy pandas matplotlib scikit-learn

The SQLite database is expected by default at:

    corrected_joined.sqlite

and main.py reads:

    joined_dataset

You can change DB_PATH, TABLE, OUTPUT_CSV, K, and INITIAL_THRESHOLD
near the top of main.py.
