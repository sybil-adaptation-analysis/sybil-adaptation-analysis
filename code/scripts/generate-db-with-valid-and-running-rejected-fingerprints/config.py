from datetime import datetime, timezone

# remove years when working with full data set
# YEAR = 2023

# START_TS = int(datetime(YEAR, 1, 1, tzinfo=timezone.utc).timestamp())

# END_TS = int(datetime(YEAR + 1, 1, 1, tzinfo=timezone.utc).timestamp())


FLAG_COLUMNS = {
    "Authority": "flag_authority",
    "BadExit": "flag_bad_exit",
    "Exit": "flag_exit",
    "Fast": "flag_fast",
    "Guard": "flag_guard",
    "HSDir": "flag_hs_dir",
    "MiddleOnly": "flag_middle_only",
    "NoEdConsensus": "flag_no_ed_consensus",
    "Stable": "flag_stable",
    "StaleDesc": "flag_stale_desc",
    "Running": "flag_running",
    "Valid": "flag_valid",
    "V2Dir": "flag_v2_dir",
}
