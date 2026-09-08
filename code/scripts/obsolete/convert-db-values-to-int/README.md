# Conversions

## Timestamps
`published` timestamps convert to unix timestamp.

## exit policies
representations in db (as TEXT):
 - reject 1-65535
 - accept 20-23, 43, 53, ... , 64738
 - reject ...

bitwise representation:  
expample: accept 1-3  
[0, 5, 1, 0]  
5 in bin: 101 => accept (index 0) port 1 and (index 2) port 3  
reject (index 2) none (0 at index 3)  
similar to how FW implement rules  

## IP addresses
### IPv4
IP addresses as INT, easily convertable in python:
```
import ipaddress
ip = ipaddress.ip_address("192.168.1.10")
print(int(ip))
# 3232235786
```
IPv4 are 32bit so it fits in 64bit INTEGER of sqlite

### IPv6
IPv6 are 128bits so it doesn't fit in sqlite INTEGER.

### Fix for ip version handling
split IPfiel into 3 parts:
- `ip_version`
- `ip_hi`
- `ip_lo`

**For IPV4:**
- `ip_version`: 4
- `ip_hi`: 0
- `ip_lo`: 3232235786


**For IPV6:**
- `ip_version`: 6
- `ip_hi`: 1239891909 (upper 64bits)
- `ip_lo`: 3232235786 (lower 64bits)


# Tables
Lists tables and their colums that require conversion.

## ``

## `consensus_relays`

`exit_policy_summary`:

## `exit_policy`

