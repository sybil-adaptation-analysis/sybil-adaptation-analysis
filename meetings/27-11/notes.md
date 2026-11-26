## groups on bw
some have very high PR (prevalence ratio), meaning that high in rejected and low in benign
underlining potential missed candidate belonging to that sybil

TODO:
sort by highest PR
small script that lists top 20 PRs

1. pick the one with high PR (interesting candidates) 
2. see if the rejected advertising similar bw with high PR lived at same time (hinting a sybil)
3. see if the benigns also lived at a similar date (hinting missed candidate)


### top 20 PR per bw with 10+ rejected members
```
bandwidth_avg
| Rank |      Value | Rejected | Benign |     PR |
|-----:|-----------:|---------:|-------:|-------:|
|    1 |     302080 |       10 |      1 | 122.22 |<-- 
|    2 |   12500000 |     8889 |   1288 |  84.35 |<-- special case, many in both
|    3 |     353280 |       10 |      2 |  61.11 |<--
|    4 |     250880 |       10 |      3 |  40.74 |<-- 
|    5 |     199680 |       10 |      4 |  30.56 |<-- 
|    6 |   10485760 |      543 |   4655 |   1.43 |
|    7 |   39321600 |       19 |    235 |   0.99 |
|    8 |  104857600 |      212 |   3554 |   0.73 |
|    9 | 1073741824 |     8155 | 143011 |   0.70 |
|   10 |   20971520 |       44 |   2150 |   0.25 |
|   11 |    3145728 |       27 |   2021 |   0.16 |
|   12 |   31457280 |       17 |   1477 |   0.14 |
|   13 |    6291456 |       12 |   1104 |   0.13 |
|   14 |   13107200 |       24 |   2302 |   0.13 |
|   15 |   52428800 |       18 |   1780 |   0.12 |
|   16 |   15728640 |       13 |   1449 |   0.11 |
|   17 |     102400 |       34 |   6213 |   0.07 |
|   18 |    1048576 |       10 |   4907 |   0.02 |
|   19 |    5242880 |       14 |  11105 |   0.02 |
|   20 |    4194304 |       21 |  19175 |   0.01 |

bandwidth_burst
| Rank |      Value | Rejected | Benign |     PR |
|-----:|-----------:|---------:|-------:|-------:|
|    1 |     607232 |       10 |      1 | 122.22 |<-- 
|    2 |   12500000 |     8889 |   1285 |  84.55 |<-- 
|    3 |   20971520 |      349 |   2591 |   1.65 |
|    4 |   13107200 |      191 |   1442 |   1.62 |
|    5 |  125829120 |       18 |    207 |   1.06 |
|    6 |  209715200 |       72 |   1157 |   0.76 |
|    7 | 1073741824 |     8248 | 145952 |   0.69 |
|    8 |   36700160 |       12 |    234 |   0.63 |
|    9 |   52428800 |       47 |   1511 |   0.38 |
|   10 |    7340032 |       15 |    525 |   0.35 |
|   11 |  104857600 |       82 |   3130 |   0.32 |
|   12 |   41943040 |       11 |    821 |   0.16 |
|   13 |     204800 |       33 |   5891 |   0.07 |
|   14 |   10485760 |       23 |  10944 |   0.03 |
|   15 |    6291456 |       19 |  18442 |   0.01 |

bandwidth_observed
| Rank | Value | Rejected | Benign |    PR |
|-----:|------:|---------:|-------:|------:|
|    1 |  3637 |       37 |      6 | 75.37 |
|    2 |  3630 |       61 |     10 | 74.56 |
|    3 |  3635 |       40 |      7 | 69.84 |
|    4 |  3633 |       38 |      7 | 66.35 |
|    5 |  3628 |       58 |     11 | 64.44 |
|    6 |  4020 |       56 |     12 | 57.04 |
|    7 |  3636 |       40 |      9 | 54.32 |
|    8 |  4015 |       67 |     17 | 48.17 |
|    9 |  3629 |       63 |     16 | 48.13 |
|   10 |  3631 |       49 |     13 | 46.07 |
|   11 |  4014 |       59 |     16 | 45.07 |
|   12 |  5007 |       22 |      6 | 44.81 |
|   13 |  3713 |       14 |      4 | 42.78 |
|   14 |  4022 |       38 |     11 | 42.22 |
|   15 |  5055 |       33 |     10 | 40.33 |
|   16 |  5092 |       26 |      8 | 39.72 |
|   17 |  3634 |       35 |     11 | 38.89 |
|   18 |  3638 |       35 |     11 | 38.89 |
|   19 |  3663 |       19 |      6 | 38.70 |
|   20 |  5183 |       42 |     14 | 36.67 |
```
will skip `bandwidth_observed`, as no real outstanders / I don't really know how to interprete these.

results
```
====================================================================================================
bandwidth_avg = 302080
PR = 122.22
====================================================================================================
Rejected: 10
Benign:   1
Rejected first-seen range: 2023-06-23 16:45:41+00:00 -> 2023-06-23 17:42:24+00:00
Rejected max concurrent: 10/10 (100.0%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_avg_302080_combined.csv

====================================================================================================
bandwidth_avg = 12500000
PR = 84.35
====================================================================================================
Rejected: 8889
Benign:   1288
Rejected first-seen range: 2026-02-03 11:21:08+00:00 -> 2026-02-26 14:06:27+00:00
Rejected max concurrent: 6585/8889 (74.1%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_avg_12500000_combined.csv

====================================================================================================
bandwidth_avg = 353280
PR = 61.11
====================================================================================================
Rejected: 10
Benign:   2
Rejected first-seen range: 2023-06-27 07:22:35+00:00 -> 2023-06-27 08:03:36+00:00
Rejected max concurrent: 10/10 (100.0%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_avg_353280_combined.csv

====================================================================================================
bandwidth_avg = 250880
PR = 40.74
====================================================================================================
Rejected: 10
Benign:   3
Rejected first-seen range: 2023-06-24 10:15:16+00:00 -> 2023-06-24 10:53:28+00:00
Rejected max concurrent: 10/10 (100.0%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_avg_250880_combined.csv

====================================================================================================
bandwidth_avg = 199680
PR = 30.56
====================================================================================================
Rejected: 10
Benign:   4
Rejected first-seen range: 2023-06-22 11:36:24+00:00 -> 2023-06-22 12:41:50+00:00
Rejected max concurrent: 10/10 (100.0%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_avg_199680_combined.csv

====================================================================================================
bandwidth_burst = 607232
PR = 122.22
====================================================================================================
Rejected: 10
Benign:   1
Rejected first-seen range: 2023-06-27 07:22:35+00:00 -> 2023-06-27 08:03:36+00:00
Rejected max concurrent: 10/10 (100.0%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_burst_607232_combined.csv

====================================================================================================
bandwidth_burst = 12500000
PR = 84.55
====================================================================================================
Rejected: 8889
Benign:   1285
Rejected first-seen range: 2026-02-03 11:21:08+00:00 -> 2026-02-26 14:06:27+00:00
Rejected max concurrent: 6585/8889 (74.1%)
Combined CSV: selected-bandwidth-temporal-analysis/bandwidth_burst_12500000_combined.csv

====================================================================================================
OUTPUT
====================================================================================================
Master summary: selected-bandwidth-temporal-analysis/selected_bandwidth_temporal_summary.csv
Combined relay files: selected-bandwidth-temporal-analysis/<metric>_<value>_combined.csv
```
