# TODO:
To get better common support propensity scores: change features or propensity model.


Validate missing and zero values in bandwidth and uptime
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


Remove only constant features such as `flag_running` and `flag_valid`
- shouldn't make a diff with or w/out it

Add an advertised-versus-observed bandwidth feature
- would be practical

Match within the same year/month
- I think this is also already done.

Use a propensity caliper plus direct matching on bandwidth and uptime
- not sure if this is a good idea

Compare k=1, k=3, k=5 and k=10
- k=5: 
    - less worst matches in total
    - `os_OpenBSD` went completely out the wazoo, after matching: covariance ~1.5
- k=3:
    - it's not good.
    - big covariances in diff features: `flag_authority`, and the bandwidth ones as well.


Compare calipers 0.20, 0.10, 0.05 and 0.02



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
Maybe it's not good as it somehow reiterates `or_port`, which is already taken into account.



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



# Done:
- histogram (by day/month) for rejected nodes (show how long theyve been active before removal) + picture per histogram time unit
- visualisation for cg.
    -  PCA and t-SNE for m-D to 2D 

- "BadExit" if the router is believed to be useless as an exit node
             (because its ISP censors it, because it is behind a restrictive
             proxy, or for some similar reason).

# Testings
- removed `ipv4` and `log_bandwidth_observed` no much changes
