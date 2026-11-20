see 15 candidates for restart matching
- get their lifetime and attributed group (group attack window)

INFOS FOR REJECTED GROUPS
```
groups:
- rejected 32
- rejected_31
- rejected_29
- rejected_34
- rejected_7


rejected_7
- First relay appeared: 2021-04-08 22:06:33
- Last relay disappeared: 2021-04-12 22:18:47
- Main common restart: 2021-04-10 04:09:04–04:09:15
- 23/23 group members restarted in that window

rejected_29
- First relay appeared: 2022-02-04 06:30:04
- Last relay disappeared: 2022-03-05 09:48:17
- Common restart: 2022-02-04 06:35:07–06:35:09
- 15/15 members

rejected_31
- First relay appeared: 2022-03-16 23:33:56
- Last relay disappeared: 2022-03-28 12:26:36
- Common restarts:
  - 2022-03-17 11:54:36–11:54:47
  - 2022-03-17 20:08:28–20:08:46
- both involve all 183 members

rejected_32
- First relay appeared: 2022-03-16 23:33:56
- Last relay disappeared: 2022-03-28 12:26:36
- Major common restarts:
  - 2022-03-17 11:54:36–11:54:47
  - 2022-03-17 20:08:28–20:08:46
- very large synchronized subsets; the latter involves 233 unique members

rejected_34
- First relay appeared: 2022-10-05 20:12:00
- Last relay disappeared: 2022-11-24 13:00:11
- Common restarts:
  - 2022-10-06 20:42:33–20:43:15 → 12/12
  - 2022-10-07 17:22:14–17:22:53 → 12/12
  - 2022-10-11 16:49:52–16:50:47 → 11/12
```



3 candidates for restart + IP matching:
- get the prefix and extract operator

important
14/15 candidates first appeared within minutes of relays in their assigned rejected restart group.
```
084C875...   ~50 s
13E280C...   ~5 s
15EFF36...   ~3 s
28DD5BE...   ~7 min 30 s
33A3857...   ~1 s
476549B...   ~3 s
781B182...   ~1 s
9B26578...   ~3 s
A02098B...   0 s
A7EC631...   ~1 s
C443C25...   ~2 s
E9D9423...   ~2 s
FDC96D7...   ~2 s
FF4F510...   ~1 s
```
exception is: 5AB4DAF9DB02376B42CE6F636F4DA746FE952067
It first appeared on 15 January 2021, whereas its assigned rejected group appears around 8 April 2021.


3 candidates also share a /24 prefix with rejected members of their group:
- 084C875... → 91.219.238.241 → 91.219.238.0/24
- 28DD5BE... → 31.42.185.158 → 31.42.185.0/24
- FDC96D7... → 31.42.185.158 → 31.42.185.0/24

These 3 candidates also have very similar lifetimes to the rejected relays in their groups:
- 084C...: ~29.14 days, matching its group almost exactly.
- 28DD...: 11.45 days vs group ~11.37 days.
- FDC96...: 11.42 days vs group ~11.3–11.5 days.



For the 12 candidates whose `/24` does not match their rejected group:

- `13E280CA...`
  - Candidate: `64.227.33.0/24`
  - Group `rejected_34`:
        `139.162.120.0/24`, `139.162.211.0/24`, `139.162.38.0/24`, `139.162.98.0/24`, `139.177.196.0/24`, 
        `172.104.36.0/24`, `172.105.161.0/24`, `172.105.173.0/24`, `172.105.7.0/24`, 
        `178.79.186.0/24`, 
        `192.46.214.0/24`, 
        `45.79.127.0/24`

- `15EFF362...`
  - Candidate: `159.223.13.0/24`
  - Group: same `rejected_34` prefixes above.

- `33A3857C...`
  - Candidate: `159.223.5.0/24`
  - Group: same `rejected_34` prefixes.

- `476549BE...`
  - Candidate: `139.162.190.0/24`
  - Group: same `rejected_34` prefixes.

- `781B182A...`
  - Candidate: `64.227.46.0/24`
  - Group: same `rejected_34` prefixes.

- `9B265785...`
  - Candidate: `178.62.86.0/24`
  - Group: same `rejected_34` prefixes.

- `A02098B5...`
  - Candidate: `134.209.178.0/24`
  - Group: same `rejected_34` prefixes.

- `A7EC631A...`
  - Candidate: `178.62.237.0/24`
  - Group: same `rejected_34` prefixes.

- `C443C25E...`
  - Candidate: `64.227.33.0/24`
  - Group: same `rejected_34` prefixes.

- `E9D9423D...`
  - Candidate: `159.223.7.0/24`
  - Group: same `rejected_34` prefixes.

- `FF4F510F...`
  - Candidate: `164.92.210.0/24`
  - Group: same `rejected_34` prefixes.

- `5AB4DAF9...`
  - Candidate prefixes: `110.32.66.0/24`, `110.32.136.0/24`, `110.32.189.0/24`
  - Group `rejected_7`: `135.125.236.0/24`, `163.172.172.0/24`, `163.172.190.0/24`, `212.47.230.0/24`, plus multiple `51.15.x.0/24`, `51.158.x.0/24`, and `51.159.x.0/24` prefixes.

two non-matching candidates (`13E280CA...` and `C443C25E...`) are themselves on the same `64.227.33.0/24` prefix, 
even though that prefix does not occur in `rejected_34`.

big table: `candidate_asn_prefix_analysis.csv`
IMPORTANT for paper in results regarding ASNs!!


The ASN lookups sharpen the picture quite a bit:
- Most of the candidates have similar appearence times as their rejected groups!
- 3 candidates are especially strong
  - 084C875E... → same /24 and same ASN as `rejected_29`
  - 28DD5BEE... → same /24 and same ASN as `rejected_31/32`
  - FDC96D7F... → same /24 and same ASN as `rejected_32`
  - These are the strongest network-level matches.
- 1 additional candidate becomes interesting through ASN
  - 476549BE... does not share a /24 with `rejected_34`
  - but it is also on AS63949 Akamai/Linode, the same ASN used by the rejected group.
  - So ASN comparison finds a relationship that the strict /24 check misses.
- Most other `rejected_34` candidates do not share the group ASN
  - rejected group: AS63949 Akamai/Linode
  - most candidates: AS14061 DigitalOcean
  - therefore their synchronized restart/first-seen behaviour cannot simply be explained by being hosted inside the same ASN.
  - but some candidates within themselves do share prefix/provider!
- 5AB4DAF9... is the weakest network match
  - candidate: AS4804 Optus, Australia
  - `rejected_7`: mainly AS12876 Scaleway, with one OVH prefix
  - no /24 match and no ASN match.
- The date checks are generally consistent
  - the relevant address allocations/ASN records mostly existed before the relays appeared (exceptions with some parent-child relocations)
  - So the current ASN mappings are historically plausible.
