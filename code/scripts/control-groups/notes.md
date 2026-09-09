# Database

File name: `tor_2023_joined.sqlite`

```
PRAGMA table_info(joined_dataset);
cid  name                    type     notnull  dflt_value  pk
---  ----------------------  -------  -------  ----------  --
0    id                      INTEGER  0                    0
1    fingerprint             TEXT     0                    0
2    ipv4_address            TEXT     0                    0
3    or_port                 INTEGER  0                    0
4    socks_port              INTEGER  0                    0
5    dir_port                INTEGER  0                    0
6    platform                TEXT     0                    0
7    protocols               TEXT     0                    0
8    published               INTEGER  0                    0
9    consensus_time          INTEGER  0                    0
10   uptime                  INTEGER  0                    0
11   bandwidth_avg           INTEGER  0                    0
12   bandwidth_burst         INTEGER  0                    0
13   bandwidth_observed      INTEGER  0                    0
14   or_address              TEXT     0                    0
15   or_address_port         REAL     0                    0
16   allow_single_hop_exits  INTEGER  0                    0
17   hidden_service_dir      INTEGER  0                    0
18   hibernating             INTEGER  0                    0
19   caches_extra_info       INTEGER  0                    0
20   tunnelled_dir_server    INTEGER  0                    0
21   source_descriptor_file  TEXT     0                    0
22   flag_authority          INTEGER  0                    0
23   flag_bad_exit           INTEGER  0                    0
24   flag_exit               INTEGER  0                    0
25   flag_fast               INTEGER  0                    0
26   flag_guard              INTEGER  0                    0
27   flag_hs_dir             INTEGER  0                    0
28   flag_middle_only        INTEGER  0                    0
29   flag_no_ed_consensus    INTEGER  0                    0
30   flag_stable             INTEGER  0                    0
31   flag_stale_desc         INTEGER  0                    0
32   flag_running            INTEGER  0                    0
33   flag_valid              INTEGER  0                    0
34   flag_v2_dir             INTEGER  0                    0
35   exit_policy_rules       TEXT     0                    0
36   ipv6_policy_rules       TEXT     0                    0
37   rejected                INTEGER  0                    0
38   period_year             INTEGER  0                    0
39   period_month            INTEGER  0                    0
```


