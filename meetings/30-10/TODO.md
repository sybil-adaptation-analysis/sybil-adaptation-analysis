Analysing the reject vs control datasets in progress.
Interesting directions:

-- Dig deeper into the 3-hour nodes, and if they are constantly restarted or short lived. 
If there are scripted restarts at the similar timestamps, that should be a script instrumenting those nodes
-> chrun rates for all rejected with 3 hours descriptor pub
current_uptime < previous_uptime 
--> suggests restart
restart detection uses the complete descriptor history of each selected fingerprint, 
while lifetime uses the complete consensus history.

result:
```
total 4088 rejected with 3h publishing

3,136 relays (76.71%) had at least one restart
avg number of restarts: 6.86 per relay
median number of restarts: 2
average lifetime: 63.77 days
median lifetime: 1.54 days

most of these relays are short-lived, while a smaller number survive for much longer

comparision with controls:
                      R:ejected (3h)  Matched controls
restart_percentage             76.71             82.07
mean_restarts                   6.86             61.17
median_restarts                 2.00             11.00
mean_lifetime_days             63.77            511.84
median_lifetime_days            1.54            252.21
```

-> avg lifespan of rejected vs controls (global vs only those iwth 3h pub)
-> replot: first 24h of the rejected vs first 24h of their controls.
is running


-- Avg/Burst Bandwidth = 2^30 analysis, rejected vs controls. .
1. what are the top bandwidth values? (avg / burst)
value (count)
```
Bandwidth Average
=================
               Rejected                 Controls
1.07374e+09 (1,476,413) 1.07374e+09 (12,359,269)
   1.04858e+07 (43,857)    1.04858e+08 (707,712)
   1.04858e+08 (41,087)    1.04858e+06 (585,696)
      1.25e+07 (14,378)         102400 (547,532)
   1.36315e+06 (13,808)    1.04858e+07 (519,415)
   1.31072e+07 (13,803)    5.24288e+06 (466,406)
     9.216e+06 (13,357)      1.024e+06 (448,892)
   2.09715e+06 (12,778)    2.09715e+06 (423,696)
        102400 (12,070)     4.1943e+06 (383,084)
        204800 (10,947)         512000 (332,170)

Bandwidth Burst
===============
               Rejected                 Controls
1.07374e+09 (1,544,769) 1.07374e+09 (13,044,531)
   1.31072e+07 (34,863)      2.048e+06 (495,526)
      1.25e+07 (14,378)         204800 (485,195)
     9.216e+06 (13,357)    1.04858e+08 (451,584)
        204800 (11,571)    2.09715e+08 (440,565)
   2.62144e+07 (11,344)    1.04858e+07 (432,147)
    2.09715e+06 (9,436)    2.09715e+06 (410,212)
    2.09715e+07 (8,506)    5.24288e+06 (321,380)
         655360 (7,688)    2.09715e+07 (295,328)
    2.09715e+08 (7,348)    1.04858e+06 (294,093)

Bandwidth Observed
==================
     Rejected            Controls
  0 (348,736)         0 (647,530)
59392 (5,125)      60416 (10,773)
60416 (4,398)       59392 (8,886)
58368 (4,316)       61440 (8,120)
61440 (3,067)        6316 (7,608)
62464 (2,750)       62464 (7,434)
56320 (2,472)  8.8617e+06 (7,128)
57344 (2,248)      111616 (7,009)
63488 (2,239)       67584 (6,952)
64512 (2,008) 6.86592e+06 (6,902)

Consensus Bandwidth
===================
      Rejected          Controls
    1 (92,512) 11000 (5,981,481)
11000 (66,194) 12000 (5,757,855)
12000 (62,675) 13000 (5,577,901)
13000 (58,894) 14000 (5,309,133)
14000 (56,244) 15000 (4,971,665)
15000 (49,704) 16000 (4,562,838)
   20 (46,223) 17000 (4,149,687)
16000 (43,358) 18000 (3,816,320)
    0 (42,995) 19000 (3,550,984)
17000 (40,523) 10000 (3,457,972)
```


do nodes that have 1.07374e+09 in avg also have it in burst?
when a descriptor advertises 1073741824 as average bandwidth, what percentage of those same descriptors also advertise it as burst bandwidth

```
bandwidth_avg = 1073741824
                 Avg=1073741824     Burst also=1073741824     Percentage
Rejected            1,476,413        1,474,590           99.88%
Controls           12,359,269       12,175,931           98.52%
```

basically all that have 1073741824 in burst also have it in avg in rejected and in ctrl
seems like regular configuration.

// match with lifetime: those with 1.07374e+09 bw, how long do they live on avg matched vs control


- take only 2^30 configs and do ctrl vs rejected, how many change that value
```
Rejected fingerprints using 2^30: 3,452
Controls using 2^30:              21,233

Rejected that changed it: 43 (1.25%)
Controls that changed it: 3,211 (15.12%)
```
for consensus:
```
The bandwidth in a "w" line should be taken as the best estimate of the router's actual capacity that the authority has. For now, this should be the lesser of the observed bandwidth and bandwidth rate limit from the server descriptor. It is given in kilobytes per second, and capped at some arbitrary value (currently 10 MB/s).
```


plot has population concentration in 1-5 values (changed 1-5 times)
significant lower change % in rejected than controls


from the 3h publish rejected

show their consensus bandwith evolution during their first 24 hours
show their avg bandwith evolution during their first 24 hours
show their burst bandwith evolution during their first 24 hours
show their observed bandwith evolution during their first 24 hours

script still running

-- 

Look for rare ports: ports used by several rejected relays and almost no benign ones. 
Do those relays also share an ASN or /24? Are those ports specific on guard, middle or exit nodes only?
- find ports common in rejected but not in benign (only in uncommon ports 5000+; 10000)
second part of script is still running.
But I have the results for 3h population (`ports-analysis/3h_uncommon_exit_ports.txt`)


-- Consensus bandwidth analysis: fix the control line, and find some explanations, if the rejected vs control lines still stay far away.
same script as above: script still running


-- ASN, /24, platform string: the size of the largest group, rejected vs controls.
-- Rejection waves: months where many relays were rejected together. Do they share an ASN, /24 or first-seen time?
- check by year/month
full list in txt file
