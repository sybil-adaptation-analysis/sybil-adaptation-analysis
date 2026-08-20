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
or_port  count                                                                                            -------  ------                                                                                           9001     427778                                                                                           443      387446                                                                                           9000     20843                                                                                            9002     17526                                                                                            9100     16175                                                                                            8443     15272                                                                                            80       9732                                                                                             8080     9299                                                                                             9003     9002                                                                                             9004     6025
```

## Proto
proto | numericID
-----------------
Link	0
LinkAuth	1
Relay	2
DirCache	3
HSDir	4
HSIntro	5
HSRend	6
Desc	7
Microdesc	8
Cons	9
Padding	10
FlowCtrl	11
Conflux	12


### outdated protocol format:
All outdated proto formats match exactly string:
protocols Link 1 2 Circuit 1


## Regarding BadExit
"BadExit" if the router is believed to be useless as an exit node
             (because its ISP censors it, because it is behind a restrictive
             proxy, or for some similar reason).
