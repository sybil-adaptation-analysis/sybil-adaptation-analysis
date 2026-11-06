# report
plots in ctrls are sanity checks to ensure that data is not completely out the wazoo

Why do control grps make sense in my case
-> add in intro


# Results

## Restarts
- see restarts within the 1.5 days for controls.
changed to first 40h as 1,5 days is 36h and default publishing is every 18h: 2*18 = 36 , so adapted to 40h to get a bit a of leeway
All following analysis is based on the first 40h of an FP.

saved to:
`restart-analysis/three_hour_first40h_restarts.txt`

for 3h publihsinngs.
    A lot more had 1 restart compared ot their control groups that tend to 0 restarts


- are those restarts at the same time for multiple nodes (bulk restart / scripted at specific times)
confirm that scripted restarts . how close are restarts in controls vs rejected

created csv's based on wall-clock restart time windows (1min timeframe, 5min, 15min)  
(sorts fps based on inferred restart time and groups them based on timeframe (1min,5min,15min) and keeps only groups with >=2 fps)

for 3h publishers and for all rejected and their controls.

```
population: whether this row is from rejected or control
group: the restart-batch ID, e.g. rejected_3
group_fingerprints: number of unique fingerprints in that batch
fingerprint: the actual relay fingerprint
restart_time_utc: inferred actual restart time, calculated as descriptor published time - descriptor uptime
group_start_utc: earliest restart_time_utc in that group
group_end_utc: latest restart_time_utc in that group
group_span_seconds: difference between group start and end
lifetime_before_restart_hours: estimated relay lifetime from its inferred original process start until this restart
hours_after_first_descriptor: time between the first observed descriptor publication and this restart
lifetime_hour: integer/floored lifetime hour, mainly for quick grouping like “restart around hour 8”
descriptor_published_utc: publication time of the descriptor that revealed the restart
descriptor_uptime_seconds: uptime reported in that descriptor
```
this is for wall-clock time restarts.

tldr top groups using 3h pub 5min span csv: (looks similar for all nodes)
```
groups = pd.read_csv("restart-analysis/all_restart_groups_5min.csv")
...
... print(
...     groups.groupby(["population", "group"])["fingerprint"]
...     .nunique()
...     .sort_values(ascending=False)
...     .head(10)
... )
...
```
```
population  group           count       date
rejected    rejected_28     233         2022-03-17 20:08:42+00:00
            rejected_27     183         2022-03-17 11:54:47+00:00
            rejected_17      62         2021-12-09 01:34:56+00:00
control     control_1050     54         2025-03-09 15:33:02+00:00
            control_948      40         2024-06-06 06:34:03+00:00
rejected    rejected_19      30
control     control_1020     29
            control_166      27
rejected    rejected_242     25
control     control_1032     23
```

now check for relative time to restart
The controls share the biggest groups...
```
groups = pd.read_csv(
...     "restart-analysis/all_relative_restart_groups_5min.csv"
... )
...
... print(
...     groups.groupby("group")["fingerprint"]
...     .nunique()
...     .sort_values(ascending=False)
...     .head(10)
... )
...
group
control_2     580
control_1     535
control_3     489
control_4     300
control_5     230
control_6     169
control_7     169
control_25    142
control_8     124
control_9     119
```


TODO:
- check which are the most group-reoccuring FPs and get their label (for wall-clock restart times dataset)
- check their IP prefix

There are actually so many things that can be done with this but there is no way I have enough time to check it all out.



## Bandwidth
consensus:
similar flow thorughout the first 24hours for rejected and conrtorls

avg + burst
presented as percentage as a group 
count total value on fingerprints not on descriptor 
for script `bandwidth_2pow30_changes`

3 hours relays are more on exit / middle / entry ? compared to their controls

research:
look for configs on github and stuff.


## Ports
just on exit nodes
find the biggest gaps
plot the amounts of ports as low ampunt of % may indicate a lot of different ports in accepts
per node or avg or smth 
during lifetime, how many times it changed the exit policies
are they advertising multiple ports since start or spamming different ports over lifetime


## Prefixes
check how to link it to ctrl groups.
blocks of IPs from known attack or havent been reported and this is their relation to ctrl groups

IP prefix - cloud provider 
link chatgpt agent prefers this cloud provider
if agents prefer some providers

maxmind use it to look up ASN and location for ip block

# General
november 2025 : disclosed attack
see link shared in element

anything that looks like a trend can be traced back to subils



