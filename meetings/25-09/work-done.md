# 1 FP/month database (2018 - 2026)
couldn't run 1-block script due to disk limitations.

- created a 2 step main script
```
python3 main-split.py     --phase descriptors     --descriptors server-descriptors/     --output tor_2018_2026.sqlite && rm -rf server-descriptors/* && python3 main-split.py     --phase finish     --consensuses consensuses/     --rejected rejected-fingerprints/all-rejected-fingerprints.json     --output tor_2018_2026.sqlite
```

- A few consensuses / consensus lines didn't parse:
```
server-descriptors/server-descriptors-2019-02/2/7/2725b2fc6bd211c1733b249776b9e9cfc6190fad  ValueError  Malformed router line in server-descriptors/server-descriptors-2019-02/2/7/2725b2fc6bd211c1733b249776b9e9    cfc6190fad: 'router HappyNode11 45.79.13@uploaded-at 2019-02-10 00:00:02'
  2 server-descriptors/server-descriptors-2019-02/6/2/623ad9a8ed777e6afe2384d1a593e6a62d732bc9  ValueError  invalid literal for int() with base 10: '5@uploaded-at'
  3 server-descriptors/server-descriptors-2019-02/4/5/452113d4f394c323254e4f44f814351d227d2a97  ValueError  invalid literal for int() with base 10: '1048576@uploaded-at'
  4 server-descriptors/server-descriptors-2019-02/2/7/2725b2fc6bd211c1733b249776b9e9cfc6190fad  ValueError  Malformed router line in server-descriptors/server-descriptors-2019-02/2/7/2725b2fc6bd211c1733b249776b9e9    cfc6190fad: 'router HappyNode11 45.79.13@uploaded-at 2019-02-10 00:00:02'
  5 server-descriptors/server-descriptors-2019-02/6/2/623ad9a8ed777e6afe2384d1a593e6a62d732bc9  ValueError  invalid literal for int() with base 10: '5@uploaded-at'
  6 server-descriptors/server-descriptors-2019-02/4/5/452113d4f394c323254e4f44f814351d227d2a97  ValueError  invalid literal for int() with base 10: '1048576@uploaded-at'
```
very few. so can be considered non-critical.

Resulting database `tor_2018_2026.sqlite`:
```
SELECT
   ...>     strftime('%Y', consensus_time, 'unixepoch') AS year,
   ...>     COUNT(*) AS snapshots,
   ...>     COUNT(DISTINCT fingerprint) AS fingerprints
   ...> FROM server_descriptors
   ...> GROUP BY year
   ...> ORDER BY year;
year  snapshots  fingerprints
----  ---------  ------------
2018  118689     31973
2019  123166     30230
2020  110899     27478
2021  105776     23663
2022  105843     24165
2023  108579     23340
2024  111708     21346
2025  129939     28340
2026  43932      23387
```
Seems correctly populated.

TODO:
verify if all cols are correctly populated
`tor_2018_2026.sqlite`
```
SELECT protocols,
       COUNT(*) as count,
       MIN(datetime(published, 'unixepoch')) as min_published,
       MAX(datetime(published, 'unixepoch')) as max_published,
       datetime(AVG(published), 'unixepoch') as avg_published
FROM server_descriptors
GROUP BY protocols
ORDER BY count DESC
LIMIT 10;
protocols                                                     count   min_published        max_published        avg_published
------------------------------------------------------------  ------  -------------------  -------------------  -------------------
Conflux=1 Cons=1-2 Desc=1-2 DirCache=2 FlowCtrl=1-2 HSDir=2   293404  2023-04-30 09:14:18  2026-03-31 22:57:06  2025-01-24 09:17:54
HSIntro=4-5 HSRend=1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 P
adding=2 Relay=1-4

Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2 HSIntro=3-4 HSRend=  201431  2018-02-04 10:52:10  2022-10-29 14:49:58  2019-08-20 19:05:01
1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Relay=1-2

Cons=1-2 Desc=1-2 DirCache=2 FlowCtrl=1-2 HSDir=2 HSIntro=4-  128756  2022-02-26 12:25:33  2026-03-31 22:27:33  2023-03-13 04:50:30
5 HSRend=1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Padding=2 R
elay=1-4

Cons=1-2 Desc=1-2 DirCache=2 FlowCtrl=1 HSDir=1-2 HSIntro=3-  95762   2021-02-16 10:05:48  2024-02-27 16:15:49  2021-12-15 23:31:44
5 HSRend=1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Padding=2 R
elay=1-3

Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2 HSIntro=3-5 HSRend=  63037   2019-09-20 23:35:28  2022-05-12 08:43:49  2020-08-05 20:29:39
1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Relay=1-2 Padding=2
FlowCtrl=1

Cons=1-2 Desc=1-2 DirCache=1 HSDir=1 HSIntro=3 HSRend=1-2 Li  35726   2018-01-01 01:01:44  2020-05-20 09:36:04  2018-12-29 18:19:41
nk=1-4 LinkAuth=1 Microdesc=1-2 Relay=1-2

Cons=1-2 Desc=1-2 DirCache=1-2 FlowCtrl=1 HSDir=1-2 HSIntro=  30598   2020-02-29 04:52:11  2022-05-09 20:57:51  2021-02-02 14:56:53
3-5 HSRend=1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Padding=2
 Relay=1-2

                                                              21090   2018-01-01 01:26:24  2020-08-13 12:23:45  2018-10-23 04:23:42

Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2 HSIntro=3-4 HSRend=  20608   2019-08-22 17:53:47  2021-11-27 09:13:43  2020-01-18 02:29:56
1-2 Link=1-5 LinkAuth=1,3 Microdesc=1-2 Relay=1-2 Padding=2
FlowCtrl=1

Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2 HSIntro=3-4 HSRend=  15982   2018-01-01 00:02:04  2020-05-20 09:27:00  2018-04-23 07:14:36
1-2 Link=1-4 LinkAuth=1,3 Microdesc=1-2 Relay=1-2
```
There appear to be a lot with no protocol values from 2018-01-01 01:26:24 - 2020-08-13 12:23:45
Due to old tor version.
sample of old protocol parsing:
`protocols Link 1 2 Circuit 1`

server-descriptors$ grep -r "^protocols " . | grep -v "Link 1 2 Circuit 1"
returns nothing: all old protocols have proto "Link 1 2 Circuit 1".

# Join the db
Requires joined DB to produce control groups

- `python3 joiner.py`
```
Rows: 958,531
Fingerprints: 163,596
Rejected rows: 30,021
Rejected fingerprints: 18,111
Non-rejected fingerprints: 145,485
Saved to: tor_2018_2026_joined.sqlite
```

AFTER CORRECTION OF PROTOCOLS:

- main-split
```
74,700 consensus files processed

Importing rejected fingerprints...

Creating indexes...

Condensing dataset...
Selecting last Valid + Running consensus per fingerprint/month...
Selected descriptor snapshots: 964,201

Done.
Descriptors: 964,201
Fingerprints: 164,857
```
```
SELECT
    strftime('%Y', consensus_time, 'unixepoch') AS year,
    COUNT(*) AS snapshots,
    COUNT(DISTINCT fingerprint) AS fingerprints
FROM server_descriptors
GROUP BY year
ORDER BY year;
year  snapshots  fingerprints
----  ---------  ------------
2018  124359     33255
2019  123166     30230
2020  110899     27478
2021  105776     23663
2022  105843     24165
2023  108579     23340
2024  111708     21346
2025  129939     28340
2026  43932      23387
```

- `python3 joiner.py`
```
python3 joiner.py
Rows: 964,201
Fingerprints: 164,857
Rejected rows: 30,027
Rejected fingerprints: 18,111
Non-rejected fingerprints: 146,746
Saved to: tor_2018_2026_joined.sqlite
```

# Generate control groups

## Features:
remove high correlates:
    from 2023 plots:
    ```
    - proto_FlowCtrl - proto_Relay
    - exit_policy_rule_has_accept - flag_exit
    - flag_bad_exit - flag_middle_only
    - flag_v2_dir - tunnelled_dir_server
    ```


First run with constant, to verify is still constant accross 2018-2026
2023-plot constants:
    ```
    - proto_Link
    - proto_LinkAuth
    - proto_DirCache
    - proto_HSDir
    - proto_HSIntro
    - proto_HSRend
    - proto_Desc
    - proto_Microdesc
    - proto_Cons
    - proto_padding
    - proto_has_ipv6_policy_rule
    - minor
    - os_Windows
    - flag_no_ed_consensus
    - flag_running
    - flag_valid
    - allow_single_hop_exit
    - hidden_service_dir
    - hibernating
    ```

First run with full db to see resulting correlates and constants with full dataset.
