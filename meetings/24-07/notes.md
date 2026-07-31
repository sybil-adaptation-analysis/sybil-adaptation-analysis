# Notes for meeting 24-07

## Progress
reached step 3. Created separate db for debugging (reflects df from your notebook)

### Table: `joined_dataset`
```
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
9    uptime                  REAL     0                    0
10   bandwidth_avg           REAL     0                    0
11   bandwidth_burst         REAL     0                    0
12   bandwidth_observed      REAL     0                    0
13   or_address              TEXT     0                    0
14   or_address_port         REAL     0                    0
15   allow_single_hop_exits  REAL     0                    0
16   hidden_service_dir      REAL     0                    0
17   hibernating             REAL     0                    0
18   caches_extra_info       REAL     0                    0
19   tunnelled_dir_server    REAL     0                    0
20   source_descriptor_file  TEXT     0                    0
21   flag_authority          INTEGER  0                    0
22   flag_bad_exit           INTEGER  0                    0
23   flag_exit               INTEGER  0                    0
24   flag_fast               INTEGER  0                    0
25   flag_guard              INTEGER  0                    0
26   flag_hs_dir             INTEGER  0                    0
27   flag_middle_only        INTEGER  0                    0
28   flag_no_ed_consensus    INTEGER  0                    0
29   flag_stable             INTEGER  0                    0
30   flag_stale_desc         INTEGER  0                    0
31   flag_running            INTEGER  0                    0
32   flag_valid              INTEGER  0                    0
33   flag_v2_dir             INTEGER  0                    0
34   exit_policy_rules       TEXT     0                    0
35   ipv6_policy_rules       TEXT     0                    0
36   rejected                INTEGER  0                    0
```

I was wondering why some cols were converted from INTEGER to REAL by numpy. This is done because whenever numpy sees empty value, it converts column type it to real. Thus, there exist entries in the original db, that shouldn't be null that are null.  

For example:
I looked at protocol and in fact all entries before 2020 don't have protocol.  
My parser is wrong: they changed the protocol representation after 2020-08, and I only parse new protocol formats.  
old protocol:
- protocols Link 1 2 Circuit 1
new protocol:
- proto Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2

Some other are easy fixes, like hibernating, chaches-extra-info, ...  
if it's missing it's null, but I should fill it with 0.

## TODO:
fix all columns that have empty entries, that shouldn't.
continue step 4 + 5 + 6 of control groups
If everything is properly done, the final remaining steps should be smooth sailing, if I understood correctly.


## Discussion
After pruning the db, 1'139'231 descriptors that would remain for control-group creation (with 1 descriptor per month per fingerprint). Hopefully this is enough data for control grouping. If not enough, maybe inflate data by looking at 1 descriptor per week per fingerprint? (x4 db entries) fix should be easy I reckon.

Have a look together at columns that could be dropped due to _identifier_ or _leakage_ from the above described table `joined_dataset`. (Step 3, 5)

for IP lookups datasets:
- CAIDA Prefix-to-AS (historical monthly snapshots) → ASN
- CAIDA AS Organizations → ASN → organization
- DB-IP Lite monthly archives → country (very small smhow: 4.2MB compressed)
- MaxMind GeoLite2 only as a fallback when no historical DB-IP snapshot is available

I have massive space back on the VM, as I deleted all the clutter and unused DBs that were irrelevant for ctrl-groups.
I reckon that these datasets shouldn't be a problem to store locally, as pyasn just performs local lookups based on the loaded DBs.
