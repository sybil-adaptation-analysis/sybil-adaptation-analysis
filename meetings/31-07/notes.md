# To select the occurence of OSs in the db:

my plateforms are like this: Tor 0.4.4.7 on Linux so select only the last word

## Query:
```
SELECT
    SUBSTR(platform, INSTR(platform, ' on ') + 4) AS os,
    COUNT(*) AS count
FROM server_descriptors
WHERE platform IS NOT NULL
GROUP BY os
ORDER BY count DESC
LIMIT 20;
```
## Result (top 20)
```
os                              count
------------------------------  -------
Linux                           1105544
FreeBSD                         52202
OpenBSD                         8898
Windows Vista                   4848
Windows 8 [or later]            4351
Windows 7                       3989
Windows 8                       3857
Windows XP                      1509
Darwin                          1253
Windows Server 2012 [or later]  1040
SunOS                           732
NetBSD                          589
ElectroBSD                      454
Windows 8 [server]              309
DragonFly                       107
GNU/kFreeBSD                    105
Windows Server 2008 R2          92
Windows 7 [server]              82
GNU/Linux-libre                 68
Windows Server 2003 [server]    55
```
grouped the windows versions as  `Windows`

# `OR_PORT`

## Query
```
SELECT
    or_port,
    COUNT(*) AS count
FROM joined_dataset
GROUP BY or_port
ORDER BY count DESC
LIMIT 10;
```

## Result
```
or_port  count                                                                                            
-------  ------                                                                                           
9001     427778                                                                                           
443      387446                                                                                           
9000     20843                                                                                            
9002     17526                                                                                            
9100     16175                                                                                            
8443     15272                                                                                            
80       9732                                                                                             
8080     9299                                                                                             
9003     9002                                                                                             
9004     6025
```

# STEP 5. Leakage check
*No leaks detected* according to my script. Seems suspect.

# Control groups
I have a csv with control groups.
They are not good, but I have smth.


# for stats with ctrl groups
see what could I change for a benign to be considered rejected


classify specificities on all the feature.
Whats the perf to detect reject vs benign (classifiers to create bening / rejected)

How many and for how long has it been undetected since publish until rejected
-> serves as motivation
plot that and serves 


Histogram:
How much time it took.


next steps
---------
play with rejected plot their history

10 rej derive ctrl group from them
extract stats on them (avg bandwith avg platform)

figure out what stats to derive

bring up other features for k neighbour
like noutry IP asn

prob with control groups


do we want overlapping ctrl groups?
is this a common pattern
keeping join nodes brings more data more value.
if we remove, ctrl groups might then be far of
set limit of how often ctrlnode can be reused likein max 10 groups
stats would be stringer when reusing ctrl nodecs
check how much is reused

visualisation: pcs1, lot high dimension to 2d

DEBUG WITH SAMLLER SET OF CTRL GROUPS


for next session:
- histogram
- small scale ctrl group over 10-15 rej nodes
- debug ctrl groups, hav them be similar but also have differences that stand out.


