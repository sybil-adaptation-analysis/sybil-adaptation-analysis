# Control groups
# Parsing
My parser is wrong: they changed the protocol representation after 2020-08, and I've only been parsing new protocol formats.
old protocol:

    protocols Link 1 2 Circuit 1

new protocol:

    proto Cons=1-2 Desc=1-2 DirCache=1-2 HSDir=1-2


ipv6 policy:
```
[{"id": 280, "fingerprint": "05D7969532D4A166325E172578A1B50 57510FBD8", "action": 1, "port_start": 53, "port_end": 53}, {"id": 281, "fingerprint": "05D7969532D4A166325E172578A1B505 7510FBD8", "action": 1, "port_start": 80, "port_end": 80}, { "id": 282, "fingerprint": "05D7969532D4A166325E172578A1B5057 510FBD8", "action": 1, "port_start": 443, "port_end": 443}]
```
ipv4 exit policy:
```
[{"id": 176, "fingerprint": "001524DD403D729F08F7E5D77813EF1 2756CFA8D", "rule_order": 1, "action": 0, "address_spec": "* ", "port_spec_start": 1, "port_spec_end": 65535}]
```
So that I can generate features for control groups like `has_action_1`, i.e. accepts traffic


Look up results to get most common indicators to generate features:
Result (top 20)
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



IPv4 featuring remains a difficult topic.
For "ipv4" feature engineering
    close ASN ID + geolite country ID
    how to match/score based on exact value of feature (in this case country ID / ASN ID)
eg: 192.229.19.20 is close to 192.229.19.190 but might be own by completely different ASN
ASN with ID 1111 is close to 1112 bu might be in a complettely different county.





# Parsings
FP were not identical across descriptor - consensus - rejected FP.
Uniformed to AAAABBBBCCCCDDDD...
