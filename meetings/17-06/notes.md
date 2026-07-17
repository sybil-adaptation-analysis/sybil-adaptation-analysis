# Encodings

explain IP and exit policy encodings.

make calsses and clusters based on country and ASN rather then pure 1:1 IP -> INT

other encodings:
see notes TODO in convert scripts

## for `tor_versions`:
closer version should encode to closer INTEGER!

tor version examples:
- 0.2.3.5
- 0.3.2.6-alpha
- 0.3.2.8-rc


my idea:
|  major  |  minor  |  patch  |  build  |
| 8 bits  | 8 bits  | 8 bits  | 8 bits  |

missing the `-<version>` part.

maybe add 8bits to end and hard-encode versions like:
alpha: 0
dev: 1
rc: 2
for each version type there is?
if a lot of elements wiht rc / alpha ... then keep it as class
if not just keep it to minor version

see balance by just keeping majr and minor version

find how many samples are per each:
use fancy SQL queries for that


will the same principle work for IPaddresses with how I plan on encoding IP addresses?

## for `plateform`
same
see balance, view count by distinct plateform.
for very niche pplatforms create a `other` class with all the rare plateform (1 or 2 occurences)

## for IPs
169.172.1.1 might encode far from 169.172.3. needs to be verified
check for other fields where encodings might bring big gaps eventhough they should be close to one another.

## for nicknames
How to encode nicknames?
Compare nicknames (in raw TEXT format) using levenshtein distance.
but how to apply this on TEXT to INT nickname?
might not make sense to look at nicknames for ctrl-groups

omit nicknames encoding


# Conrol Groups

group relays by date

so for rejfp gorup by published
> from this subgroup: keep only a small portion else too much entries


by fingerprints!!
organise table per month.
keep first and last descr for the fp per month and add table with the amount of updates in this time frame (a month in this case)


add this in limitations in the paper
do I expect big differences if I worked with the full data
do the transitions (updates from the relay) do make a lot of diff




# DB structure

## option 1
change the whole db, to already included encoded values in the main tables.
-> maybe faster for future lookups, as they are performed on INTEGER?

## option 2
should I keep my db as is and make external encoding tables?
go through each entry of a main tables 


# Other
and I slowly start to suffer from code cluttering (but I'll order my code this afternoon)


NOTE: `main tables` are:
- `consensus_relays`
- `server_descriptors`
- `rejected_fingerprints`


