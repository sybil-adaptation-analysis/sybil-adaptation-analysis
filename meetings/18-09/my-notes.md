# TODO
## 1. Create plot of bandwidth(s) of rejected nodes over time.
- if low close to rejection -> predictive.
- data is based on full db.
- make 2 graphs:
    - based on relay descriptors (after data debugging - keep only observed bw)
        -> median rises → ~70k and stabilises
        -> large variability between relays
    - based on consensus measured bandwidth
        -> median ≈ 1 throughout lifetime
I would leave out conensus bandwidth from covariates


Binned results:
```
Consensus binned: {'fingerprints': 8506, 'included': 7680, 'too_few_observations': 826, 'zero_lifetime': 0}
 bin_start  median  q25     q75  fingerprints
       0.0     1.0  1.0   1.000          7680
       5.0     1.0  1.0   1.000          5595
      10.0     1.0  1.0   1.000          6229
      15.0     1.0  1.0   5.000          4587
      20.0     1.0  1.0   1.000          5681
      25.0     1.0  1.0   1.000          6155
      30.0     1.0  1.0   1.000          5187
      35.0     1.0  1.0   1.000          5184
      40.0     1.0  1.0   1.000          6063
      45.0     1.0  1.0 290.000          4236
      50.0     1.0  1.0   1.000          6493
      55.0     1.0  1.0  35.000          5217
      60.0     1.0  1.0   1.000          6040
      65.0     1.0  1.0 155.000          5005
      70.0     1.0  1.0  96.000          5411
      75.0     1.0  1.0  47.000          5790
      80.0     1.0  1.0 659.000          5391
      85.0     1.0  1.0 216.500          5959
      90.0     1.0  1.0 337.500          5698
      95.0     1.0  1.0   7.625          7680
Descriptor observed binned: {'fingerprints': 18116, 'included': 14562, 'too_few_observations': 3554, 'zero_lifetime': 0}
 bin_start  median      q25        q75  fingerprints
       0.0     0.0     0.00       0.00         14562
       5.0 66560.0     0.00 1530043.00         11329
      10.0 75741.0 39936.00 2157640.00         11389
      15.0 84992.0 57344.00 2270261.00         11647
      20.0 90268.5 60295.00 2654887.00         11376
      25.0 82944.0 59830.50 2165601.50         11307
      30.0 77824.0 58544.00 1938432.00         11209
      35.0 77556.0 60193.00 1747162.50         10928
      40.0 77824.0 60433.50 1859255.00         11167
      45.0 77824.0 60612.00 1861705.00         11147
      50.0 76789.0 59957.00 1566143.25         11151
      55.0 75203.5 58845.00 1231779.25         11224
      60.0 69838.0 58368.00  271126.00         11123
      65.0 70656.0 59246.00  198656.00         11114
      70.0 68608.0 59392.00   97280.00         11144
      75.0 68608.0 59200.00   95058.00         11293
      80.0 67584.0 59097.25   94208.00         11450
      85.0 67032.0 58375.50   91136.00         11651
      90.0 66560.0 56128.00   88064.00         12162
      95.0 66560.0 56081.00   87040.00         14562
```
consensus wise:
why so few consensus fingerprints?
there appear to be essentially two behaviours: a very large group that remains at consensus bandwidth 1, and another group receiving substantially higher consensus bandwidth.
ok I give up on consensus bandwidth.


So the typical rejected relay:
starts at zero → rapidly increases observed bandwidth → peaks relatively early (~20% of observed lifetime) → gradually declines/stabilises around 65–75k.


## 2. Create correlation of multi-measurements between features.
This allows to see which couples are predictive, if any.
(`pandas.DataFrame.corrwith`)
or 
(`sklearn.feature_selection.mutual_info_regression`)



## see if the gaps relate to full 2018 - 2026 dataset.
-> clear pref for traffic 443, maybe benigns do not really need that.

## are there features that could have existed before rejection?

## Conclude if there is still some leakage about rejected status 
or if the gap is actually just like that.
stlil some leakage about rejected status or if actually a gap between benign and rejected
od observed feat leak actual status / if other feature derive the status


## feature debugging:
- pref for 443 (who owns the infrastructure is it the asn the node owner?)
### add consensus bandwidth 
-> currently docs a bit lacking: 
https://tpo.pages.torproject.net/core/torspec/dir-spec/consensus-formats.html
refers to section 3.4.2: which is not documented...
section 3.4.2: https://tpo.pages.torproject.net/core/torspec/path-spec/hidden-service-related-circuits.html
All I can say: 
In consensus: w <bw> 
is an estimated bandwidth used for relay selection.
The measurements are measured by the auth servers and 
then combined to provide the bandswidth reflected in the consenus.
The consensus can have bandwidth 0, if it's unmeasured.
So in the raw consensuses I could find:
`w Bandwidth=0 Unmeasured=1`
So it was 0 because unmeasured, but this might not reflect the actual state of the relay.

consensus doc:
```
"w" SP "Bandwidth=" INT [SP "Measured=" INT] [SP "Unmeasured=1"] NL
[At most once.]

An estimate of the bandwidth of this relay, in an arbitrary unit (currently kilobytes per second). Used to weight router selection. See section 3.4.2 for details on how the value of Bandwidth is determined in a consensus.
Additionally, the Measured= keyword is present in votes by participating bandwidth measurement authorities to indicate a measured bandwidth currently produced by measuring stream capacities. It does not occur in consensuses.
'Bandwidth=' and 'Measured=' values must be between 0 and 2^32 - 1 inclusive.
The "Unmeasured=1" value is included in consensuses generated with method 17 or later when the 'Bandwidth=' value is not based on a threshold of 3 or more measurements for this relay.
```
Many have bandwidth 0 in consensuses:
```
SELECT COUNT(*)
FROM consensus_relays
WHERE bandwidth = 0;
COUNT(*)
--------
1685956
```
Only checking rejected fingerprints:
```
SELECT COUNT(*)
FROM consensus_relays cr
JOIN rejected_fingerprints rf
    ON cr.fingerprint = rf.fingerprint
WHERE cr.bandwidth = 0;
COUNT(*)
--------
126803
```

#### observed:
- `2023`
```
SELECT
    bandwidth_observed,
    COUNT(*) AS n
FROM server_descriptors
WHERE fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
    WHERE year = 2023
)
GROUP BY bandwidth_observed
ORDER BY n DESC
LIMIT 20;
bandwidth_observed  n
------------------  ----
0                   3984
59392               2774
58368               2634
60416               1639
62464               1594
61440               1473
57344               1189
63488               914
64512               815
65536               667
56320               631
68608               425
69632               396
66560               338
55296               337
67584               325
70656               317
54272               311
52224               268
53248               258
```

- `all year data`
```
bandwidth_observed  n
------------------  ------
0                   717081
59392               19466
60416               19097
61440               15795
58368               15730
62464               15676
57344               14880
68608               12902
67584               12892
63488               12797
65536               12720
66560               12543
64512               12177
71680               11875
56320               11842
69632               11683
72704               11251
70656               11117
73728               10375
76800               10235
```

#### burst
Additionally some more queries for other bandwidths:
- `for 2023`
```
SELECT
    bandwidth_burst,
    COUNT(*) AS n
FROM server_descriptors
WHERE fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
    WHERE year = 2023
)
GROUP BY bandwidth_burst
ORDER BY n DESC
LIMIT 20;
bandwidth_burst  n
---------------  ------
1073741824       209816
204800           5277
494592           2072
463872           2025
16384000         1860
12582912         947
504832           893
607232           469
389120           395
1228800          74
696320           14
```
- `for all year`
```
bandwidth_burst  n
---------------  -------
1073741824       3631565
12500000         487077
13107200         34863
9216000          13357
204800           11571
26214400         11344
2097152          9436
20971520         9124
209715200        7921
655360           7688
104857600        6808
4194304          4310
20480000         4056
6291456          3581
1433600          3440
10240000         3387
5242880          3378
15728640         3243
10485760         3116
307200           2708
```
`12500000` and `1073741824` (`= 2^30`)are very likely a common configured ceiling, 
didin't found anything about that in the docs tho

#### avg
- `2023`
```
SELECT
    bandwidth_avg,
    COUNT(*) AS n
FROM server_descriptors
WHERE fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
    WHERE year = 2023
)
GROUP BY bandwidth_avg
ORDER BY n DESC
LIMIT 20;
bandwidth_avg  n
-------------  ------
1073741824     209816
102400         5277
302080         2072
199680         2025
8192000        1860
6291456        947
250880         893
353280         469
286720         395
1024000        74
491520         14
```
- `all data`
```
bandwidth_avg  n
-------------  -------
1073741824     3563209
12500000       487077
10485760       44475
104857600      41660
1363148        13808
13107200       13803
9216000        13357
2097152        12778
102400         12070
204800         10947
26214400       8014
3145728        5673
1048576        4845
39321600       4686
10240000       4637
20971520       4142
4194304        4060
52428800       3999
78643200       3712
1126400        3440
```

TL;DR: population median raw bandwidth is not useful for `bandwidth_avg` and `bandwidth_burst`, because the distribution has a huge point mass at `2^30`

In consensus:
```
SELECT
    cr.bandwidth,
    COUNT(*) AS n
FROM consensus_relays cr
WHERE cr.fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
)
GROUP BY cr.bandwidth
ORDER BY n DESC
LIMIT 30;
bandwidth  n
---------  ------
1          160453
0          126186
11000      94219
12000      91084
13000      86269
14000      85752
15000      81599
16000      71992
17000      62600
20         58901
10000      54141
18000      50629
20000      42253
19000      42237
21000      36227
22000      32210
23000      29085
25000      27360
24000      27140
26000      26372
27000      24662
28000      24181
29000      23278
32000      22729
33000      22709
30000      22533
34000      21941
31000      21665
35000      21531
110000     20595
```
quite a lot of `0` and `1` in the consensus. 

```
SELECT
    cr.fingerprint,
    COUNT(*) AS observations,
    MIN(cr.bandwidth) AS min_bw,
    MAX(cr.bandwidth) AS max_bw
FROM consensus_relays cr
WHERE cr.fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
)
GROUP BY cr.fingerprint
HAVING MAX(cr.bandwidth) <= 1
ORDER BY observations DESC
LIMIT 30;
fingerprint                               observations  min_bw  max_bw
----------------------------------------  ------------  ------  ------
B406C3DDC48F7B2C66D9B18B36E8E64CBFB0C337  85            0       1
E1121B6609ECF2DA3F869845DE3C7ADA6428E1DC  83            0       1
663260F1D286B0700C450F4032AB4442DCD875B3  82            0       1
57E463EE0319C1173163E66F570C686D87B822BF  77            0       1
82CC02A166DE2C516E9DC62310F00B60DC2FE15F  77            0       1
0155792072ED3F8FFF1022D36DBE4CF7C08A2891  70            0       1
F4A1A1E0DCA1F69357D990B7D6D647532C460426  70            0       1
27842E5270111D22A9C4543F7C2732DE8D4D4CAA  69            0       1
3A2CDEA402FD8CC342D6041148941BA2B6113A5F  63            0       1
0271EFDEFA34448C23A6E8DD56AF438D185AD52F  62            0       1
A057F8103321D6A85B5ED4B8685C83BF0E98D010  61            0       1
B7D370E53F06AED5C67E1C254B09A98D148C1356  55            0       1
09608E5DDED438B7E86044D5350B3FF0F42EE831  54            0       1
14B45242C0F0847CC0045454AF1CF8FC05C52B87  54            0       1
42F746DE968C4C4EF97D175CF0BB21C130BC0E96  54            0       1
9E341A5D3B6ED1FC05E808F0CD34FFCBCEF48843  54            0       1
A4BB8350D5045F4832D4670765BB4918F12505F8  54            0       1
CD4DA188273680DA5EEDEC734BB56E679FDBF59D  54            0       1
CE53D404994EF528810FF0E5EE8EDF56C0308246  54            0       1
FE1B74086E13E1FD6942AF1AB2D41EE1A6795092  54            0       1
048CAD8CBE1C4132D2CC18075286BB11880918DD  52            0       1
31129E15567728F1EA4804F282EBD09905780C70  52            0       1
71F4C19E54A7D78F5F180B15CCA180C42CAFD24B  52            0       1
F943BD7EC7AA8EDB8D45680CA963AB42D9B3B96A  52            0       1
3E6E0BE7025343D0CE927EE229ABC8B787057ABA  51            0       1
CDA101FFF5E2DA37A3A48E287D70DF921700FDD3  51            0       1
0B8F7D7BC870206D9354531F53A5150739BBD864  48            0       1
1B0D0306EF97EFF7B5D06060E4773E1EF1270CB7  48            0       1
36E12DD46895D7B962BF77DA9A7E76AB2AAEC694  48            0       1
3C1E8762D9D94C0DC1D4DA8DFD5B529D89428573  48            0       1
```

```
SELECT
    COUNT(*) AS fingerprints
FROM (
    SELECT cr.fingerprint
    FROM consensus_relays cr
    WHERE cr.fingerprint IN (
        SELECT DISTINCT fingerprint
        FROM rejected_fingerprints
    )
    GROUP BY cr.fingerprint
    HAVING MAX(cr.bandwidth) <= 1
);
fingerprints
------------
13965
```
A lot never bs <= 1.

Check unmeasured matching:
```
SELECT
    cr.unmeasured,
    cr.bandwidth,
    COUNT(*) AS n
FROM consensus_relays cr
WHERE cr.fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
)
AND cr.bandwidth <= 1
GROUP BY
    cr.unmeasured,
    cr.bandwidth
ORDER BY
    cr.unmeasured,
    cr.bandwidth;
unmeasured  bandwidth  n
----------  ---------  ------
0           1          160445
1           0          126186
1           1          8
```
A lot coincide to `unmeasure`.
`bandwidth=1`, `unmeasured=0` population is still unusual
change loader to filter out unmeasured.

are the ones with `bandwidth=1`, `unmeasured=0` the same as 
all the 13965 rejected FPs that have bw <= 1:
```
SELECT
    COUNT(*) AS fingerprints
FROM (
    SELECT cr.fingerprint
    FROM consensus_relays cr
    WHERE cr.fingerprint IN (
        SELECT DISTINCT fingerprint
        FROM rejected_fingerprints
    )
    AND cr.unmeasured = 0
    GROUP BY cr.fingerprint
    HAVING MAX(cr.bandwidth) = 1
);
fingerprints
------------
6360
```
from the 13965 weird fps, 6360 have `bandwidth=1`, `unmeasured=0` and 
whose measured consensus bandwidth never exceeds 1.

#### Compare against the descriptors
```
SELECT
    sd.fingerprint,
    COUNT(*) AS descriptors,
    MIN(sd.bandwidth_avg) AS min_avg,
    MAX(sd.bandwidth_avg) AS max_avg,
    MIN(sd.bandwidth_burst) AS min_burst,
    MAX(sd.bandwidth_burst) AS max_burst,
    MIN(sd.bandwidth_observed) AS min_observed,
    MAX(sd.bandwidth_observed) AS max_observed

FROM server_descriptors sd
WHERE sd.fingerprint IN (
    SELECT cr.fingerprint
    FROM consensus_relays cr
    WHERE cr.fingerprint IN (
        SELECT DISTINCT fingerprint
        FROM rejected_fingerprints
    )
    AND cr.unmeasured = 0
    GROUP BY cr.fingerprint
    HAVING MAX(cr.bandwidth) = 1
)
GROUP BY sd.fingerprint
ORDER BY descriptors DESC
LIMIT 20;
fingerprint                               descriptors  min_avg     max_avg     min_burst   max_burst   min_observed  max_observed
----------------------------------------  -----------  ----------  ----------  ----------  ----------  ------------  ------------
7849EA8D7F6D301358D2EF85F15571EF7289DF4F  2256         1073741824  1073741824  1073741824  1073741824  0             29711369
66D7AB30D98AA299C558BF967B7C7C437040D9D0  1977         1073741824  1073741824  1073741824  1073741824  0             4882203
422689EC7DA7B49C84B7F9219C5098EB133E7512  1963         1073741824  1073741824  1073741824  1073741824  0             1766261
C8DB6FE1D368C3316AB1B3633EEE42FDE6BA81A0  1962         1073741824  1073741824  1073741824  1073741824  0             4526962
89463EA4B3C56A8F642C9DAB910B833063B102AE  1960         1073741824  1073741824  1073741824  1073741824  0             2624785
337EA204924B96B817203254F16A7A3CA4C5219C  1957         1073741824  1073741824  1073741824  1073741824  0             4019645
57A0B9909DE2FD86E223F64EDDCC8576E1CD107A  1957         1073741824  1073741824  1073741824  1073741824  0             609443
588698CB5D36CE7FD2580305EB6408B78BA8D6EE  1955         1073741824  1073741824  1073741824  1073741824  0             1946623
452270F410E2F056F40E165DF3CCE5A8A06BD32F  1952         1073741824  1073741824  1073741824  1073741824  0             5417842
4218C79A58643B0F41CF114D432D49D9EFFD7134  1951         1073741824  1073741824  1073741824  1073741824  0             2074864
D1D0CB38AA09AB794A7EAF15D49F9351493C209F  1948         1073741824  1073741824  1073741824  1073741824  0             661074
EB9BA3DB135DAD4BBA7B84CE692BFE4AE52501B2  1946         1073741824  1073741824  1073741824  1073741824  0             1670909
27D13665D90844CB9BE3F7FB8F384750AE87353D  1945         1073741824  1073741824  1073741824  1073741824  0             2290576
35803CDE3616A9FD0C84448634ADC9AF749CB1AF  1944         1073741824  1073741824  1073741824  1073741824  0             461517
554BF3E8084025F6A17D5BF90ADEF225EC6A036F  1941         1073741824  1073741824  1073741824  1073741824  0             2848849
C3E4194B6BE99BCFF20C6D7245ADED20BF23844C  1941         1073741824  1073741824  1073741824  1073741824  0             5016611
F16CB815AE0934E8A2AB0FD1B4B508254E259779  1941         1073741824  1073741824  1073741824  1073741824  0             2978945
7E498101D02FD64B9C6C7E5EF928E5A426E813DA  1939         1073741824  1073741824  1073741824  1073741824  0             2011783
4870039F4516147D1BD824F20936F94176019911  1938         1073741824  1073741824  1073741824  1073741824  0             3148603
BC516D546B3909EA6D70655169509EEA0CDEAA7B  1937         1073741824  1073741824  1073741824  1073741824  0             586954
```

descriptor observed field shows `1073741824` (`= 2^30`) bandwidth while the consensus assigns 1.
There might be something going on here, and some correlation.

ON RELAY DESRIPTOR:
no sense to plot avg and burst.
better stick to observed.

CONSENSUS DESCRIPTOR:
exclude all unmeasured=1

2 possible plots
1. Absolute consensus bandwidth over normalised lifetime
2. Relative consensus bandwidth change per-fingerprint Y normalisation over normalised lifetime


Is this bandwidth=1 characteristic of rejected FPs or also for begnigns:
```
SELECT
    CASE
        WHEN rf.fingerprint IS NOT NULL THEN 'rejected'
        ELSE 'non-rejected'
    END AS relay_type,
    COUNT(DISTINCT cr.fingerprint) AS fingerprints,
    COUNT(DISTINCT CASE
        WHEN cr.unmeasured = 0
         AND cr.bandwidth = 1
        THEN cr.fingerprint
    END) AS fingerprints_with_bw1
FROM consensus_relays cr
LEFT JOIN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
) rf
    ON rf.fingerprint = cr.fingerprint
GROUP BY relay_type;

relay_type    fingerprints  fingerprints_with_bw1
------------  ------------  ---------------------
non-rejected  150658        67657
rejected      18111         7841
```
non-rejected: ~44.9 %
rejected: ~43.29
So it is generally common for a relay to have `unmeansured=0` and `bandwidth=1` in its lifetime.
This weird stuff is not limited to rejected fingerprints.
not filter bandwidth=1

new discovery:
18111 rejected and 150658 benign fingerprints in our data, 
hence for control groups 10 control cases per 1 rejected is maybe a bit too much.
Maybe lower it down to `k=5`.
for control grouping: remove avg and burst as they show `2^30`. The consensus bandwidth is also complicated,
regarding unmeasured and and bw=1.
I'd just keep the descriptor's `bandwidth_observed`


#### is there a sepcific time range for these weird occurances?
```
SELECT
    strftime('%Y', cf.valid_after) AS year,
    COUNT(*) AS observations,
    COUNT(DISTINCT cr.fingerprint) AS fingerprints
FROM consensus_relays cr
JOIN consensus_files cf
    ON cf.id = cr.consensus_file_id
WHERE cr.fingerprint IN (
    SELECT DISTINCT fingerprint
    FROM rejected_fingerprints
)
AND cr.unmeasured = 0
AND cr.bandwidth = 1
GROUP BY year
ORDER BY year;
year  observations  fingerprints
----  ------------  ------------
2019  187           12
2020  613           148
2021  28357         1063
2022  41703         2117
2023  11209         391
2024  12715         212
2025  59274         3255
2026  6387          687
```
Can't really include the possibility of a parsing bug in a specific year.
TODO: maybe in a tor version?


#### per FP normalization
timeline normalization brings not much and plots are unreadable
case for per-fingerprint normalisation maybe
-> What is the typical relative bandwidth evolution of rejected fingerprints over their observed lifetime
and not 
What is the median absolute bandwidth of all rejected fingerprints

Care for constant fingerprints as they will stay flat at 0 i guess.

### check consenus bandswidth and see if see bc 0 mean that it's dropped in the next one



# It's all about correlation.
which features are correlated with which, if high correlation either keep one or drop all correlates
how to find correlates, test for colinarity, in pandas correlation test. might miss linearity,
just remove one feaure keep others and on other classify or 
model regresser try apx removed feature: 
if high predic score then removed feature is easy to predict form the rest. 
remove one, try predict from rest the removed one, if high remove it cause redundant.



# Results
- would remove `bw_avg` and `bw_burst` from ctrl gourp features, as well ass consensus bandwidth (not there in the first place)

