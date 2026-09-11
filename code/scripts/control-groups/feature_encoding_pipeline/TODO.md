# TODO:
To get better common support propensity scores (overlap): change features or propensity model.

## Validate missing and zero values in bandwidth and uptime
- multiple have `bandwidth_observed` = 0.
```
SELECT rejected, COUNT(*) AS count
FROM joined_dataset
WHERE bandwidth_observed = 0
GROUP BY rejected;
rejected  count
--------  -----
0         3859
1         349
```
with 
total rejected: 924
total benign: 107647


## Remove only constant features such as `flag_running` and `flag_valid`
- shouldn't make a diff with or w/out it

## Add an advertised-versus-observed bandwidth feature
```
Largest logistic-regression coefficients:
or_443                        1.067
flag_fast                    -0.724
flag_v2_dir                   0.695
tunnelled_dir_server          0.679
os_FreeBSD                   -0.571
or_9001                       0.542
flag_stable                  -0.429
proto_Conflux                -0.365
os_OpenBSD                   -0.290
advertised-versus-observed    0.281
flag_stale_desc              -0.264
has_ipv6                     -0.189
flag_bad_exit                -0.186
flag_authority               -0.177
proto_Relay                  -0.166
Name: coefficient, dtype: float64

Positive = pushes prediction toward rejected; negative = pushes prediction toward benign.

Largest raw feature-mean differences:
label                             benign_mean  ...               gap
advertised-versus-observed   579378823.203814  ...  250942364.094887
log_uptime                          12.099648  ...          2.663989
flag_fast                            0.901753  ...          0.669069
flag_stable                          0.817255  ...          0.583488
proto_Relay                          3.962154  ...          0.508691
proto_FlowCtrl                       1.962154  ...          0.508691
or_443                               0.290449  ...          0.436823
flag_guard                            0.48817  ...          0.352888
flag_hs_dir                          0.464332  ...          0.340956
exit_policy_rule_has_accept          0.284764  ...          0.209007
flag_exit                            0.270421  ...          0.201157
proto_Conflux                        0.285823  ...          0.200325
flag_v2_dir                          0.825922  ...          0.171914
has_ipv6                                0.442  ...          0.163862
tunnelled_dir_server                 0.835267  ...          0.162568
```
Big gap at newly introduced feature, and introduces new bad features in love-plot.
Overlap in propensity scores is not better its similar than original plot.

## TODO: Use a propensity caliper AND another caliper on bandwidth covariates.
This is still buggy. I set the covariate caliper to 0.02 for 
`log_bandwidth_burst`, `log_bandwidth_avg`, `log_bandwidth_observed` 
and observed no changes in the love plot.


## Compare k=1, k=3, k=5 and k=10
- k=5: 
    - less worst matches in total
    - `os_OpenBSD` went completely out the wazoo, after matching: covariance ~1.5
- k=3:
    - it's not good.
    - big covariances in diff features: `flag_authority`, and the bandwidth ones as well.


## Added additional exit policy features
```
Largest logistic-regression coefficients:
or_443                           1.088
flag_fast                       -0.808
flag_v2_dir                      0.704
tunnelled_dir_server             0.687
or_9001                          0.548
os_FreeBSD                      -0.510
flag_stable                     -0.479
proto_Conflux                   -0.402
os_OpenBSD                      -0.270
flag_stale_desc                 -0.263
log_bandwidth_avg                0.247
exit_policy_accept_rule_count    0.185
flag_authority                  -0.183
flag_bad_exit                   -0.178
proto_Relay                     -0.177
Name: coefficient, dtype: float64

Positive = pushes prediction toward rejected; negative = pushes prediction toward benign.

Largest raw feature-mean differences:
label                         benign_mean rejected_mean       gap
log_bandwidth_observed          15.144349      8.360542  6.783807
exit_policy_accept_rule_count     9.30979      3.862554  5.447236
log_uptime                      12.099648      9.435659  2.663989
exit_policy_reject_rule_count    4.156372      1.598485  2.557887
log_bandwidth_avg               18.362684     19.175619  0.812935
flag_fast                        0.901753      0.232684  0.669069
flag_stable                      0.817255      0.233766  0.583488
log_bandwidth_burst             18.800359     19.339545  0.539186
proto_Relay                      3.962154      3.453463  0.508691
proto_FlowCtrl                   1.962154      1.453463  0.508691
or_443                           0.290449      0.727273  0.436823
flag_guard                        0.48817      0.135281  0.352888
flag_hs_dir                      0.464332      0.123377  0.340956
exit_policy_rule_has_accept      0.284764      0.075758  0.209007
flag_exit                        0.270421      0.069264  0.201157
```
The love plot looks horrendous and the propensity overlap has not gotten siognificantly better.


# TODO: Compare calipers 0.20, 0.10, 0.05 and 0.02
I don't know how much I should play around with this.
Moreover, this will not alter propensity overlap, afaik.


## Features
verify validity or bugs for features:

### `log_bandwidth_observed`
huge raw difference, huge raw difference, check zeros
multiple have `bandwidth_observed` = 0.
```
SELECT rejected, COUNT(*) AS count
FROM joined_dataset
WHERE bandwidth_observed = 0
GROUP BY rejected;
rejected  count
--------  -----
0         3859
1         349
```
with 
total rejected: 924
total benign: 107647

### `log_uptime`
verify resets, missing values and whether descriptor uptime is correctly parsed.
However, after matching `log_uptime` smd is just < 0.2, so no prob?

### `flag_v2_dir`
why almost all rejected observations have it
```
SELECT rejected, COUNT(*) AS count
FROM joined_dataset
WHERE flag_v2_dir = 1
GROUP BY rejected;
rejected  count
--------  -----
0         88908
1         922
```
with 
total rejected: 924
total benign: 107647

However, many benigns have it as well, this appears to be a common flag.

### `or_443` and `or_9001`:
Definition: Boolean based on original `or_port`
```
# Most common OR ports.
     f["or_443"] = (df["or_port"] == 443).astype(int)
     f["or_9001"] = (df["or_port"] == 9001).astype(int)
```
Not present in db as it gets constructed at runtime when creating cg.
But definition seems correct.


### `or_port`
```
SELECT or_port, COUNT(*) AS count
FROM joined_dataset
GROUP BY or_port
ORDER BY or_port DESC;
```
Definition: ORPort is a port at which this OR accepts TLS connections for the main OR protocol; SOCKSPort is deprecated and should always be 0; and DirPort is the port at which this OR accepts directory-related HTTP connections.
Observation: 
- values seem healthy. 
- No port "0" reported. 
- Greatest port number observed: 65535, with count: 45. Nothing unreal.
- Most prevalent ports:
```
port    count
----    -----
9002     2522
9100     2696
9000     3487
443      31938
9001     38744
```

### `tunnelled_dir_server`
check whether absence and missingness are both encoded as zero
```
SELECT tunnelled_dir_server, COUNT(*) AS count
FROM joined_dataset
GROUP BY tunnelled_dir_server
ORDER BY tunnelled_dir_server;
tunnelled_dir_server  count
--------------------  -----
0                     17735
1                     90836
```
Definition `tunnelled_dir_server`: Present if the router accepts "tunneled" directory requests using a
       `BEGIN_DIR` cell over the router's OR port.
Observation: It doesn't seem like there is anything buggy with `tunnelled_dir_server`.

## Testings
- removed `log_bandwidth_observed` no much changes
