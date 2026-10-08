from pathlib import Path

DB_PATH = Path("tor_2018_2026_full.sqlite")
CONTROL_GROUPS_PATH = Path("control_groups_2018-2026_min5.csv")

RESULTS_DIR = Path("results")
PLOTS_DIR = Path("plots")

RESULTS_DIR.mkdir(exist_ok=True)
PLOTS_DIR.mkdir(exist_ok=True)
