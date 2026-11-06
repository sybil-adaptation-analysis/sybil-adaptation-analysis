# Case study 1: restarts analysis
I found fingerprints, that have restart that fall in same restart window as rejected groups.
AND that share and IP prefix present in the rejected group.


# Case study 2: 
take aways:


Rejected status and 3h publishing:
- strong positive association: 91.99% rejected vs 66.94% controls

3h publishing and ≤24h lifetime:
- strong negative association -> 3h publishers are much less frequently short-lived than non-3h publishers.

Rejected status and shorter lifetime among 3h publishers:
- very strong association (median [23.06 vs 394.41] descriptor days and [1.54 vs 440.83] consensus days)

Rejected 3h publishing and role:
- strongly skewed toward Middle and Exit: controls are much more frequently Guard/Guard+Exit

3h publishing is not inherently suspicious:
- we have 93,120 3h publishers overall, including 66,199 that are neither rejected nor one of your matched controls
- So the behaviour is common outside the rejected population too


matched with potentially missed from case study 1:
```
POTENTIALLY MISSED RELAYS
======================================================================
Unique potentially missed relays: 130
3h publishers: 123 / 130 (94.62%)
Non-3h publishers: 7 / 130 (5.38%)

Among missed relays that are matched controls:
  3h publishers: 83 / 89 (93.26%)
```

# case study 3:

10 rejected-specific `bandwidth_avg` values + 10 rejected-specific `bandwidth_burst`

```
Selected rejected-specific values:
 metric      value  rejected_relays  control_relays  rejected_percentage  control_percentage  prevalence_gap_percentage_points
average 1073741824             3452           21233            77.677768           62.252258                         15.425510
average   12500000              233             514             5.243024            1.506978                          3.736046
average  104857600              209            1035             4.702970            3.034479                          1.668492
average   10485760              234            1665             5.265527            4.881553                          0.383974
average     302080               10               1             0.225023            0.002932                          0.222091
average     353280               10               1             0.225023            0.002932                          0.222091
average     199680               10               2             0.225023            0.005864                          0.219159
average     250880               10               2             0.225023            0.005864                          0.219159
average     286720                7               4             0.157516            0.011727                          0.145788
average   39321600               19              97             0.427543            0.284391                          0.143152
  burst 1073741824             3545           21711            79.770477           63.653688                         16.116789
  burst   12500000              233             511             5.243024            1.498182                          3.744842
  burst   13107200              191             477             4.297930            1.398499                          2.899431
  burst  209715200               69             395             1.552655            1.158086                          0.394569
  burst  125829120               18              55             0.405041            0.161252                          0.243788
  burst     463872               10               0             0.225023            0.000000                          0.225023
  burst     494592               10               0             0.225023            0.000000                          0.225023
  burst     504832               10               0             0.225023            0.000000                          0.225023
  burst     607232               10               0             0.225023            0.000000                          0.225023
  burst     389120                7               4             0.157516            0.011727                          0.145788


prevalence_gap = rejected_percentage - control_percentage

positive: more prevalent among rejected relays
negative:  more prevalent among controls
```


Benign restart/IP candidates: 130
Also bandwidth candidates: 96
Percentage: 73.85%
Saved: `restart_prefix_and_bandwidth_candidates.csv`


# GLOBAL TLDR
We found benign relays that have `restart + IP prefix + bandwidth` overlaps
