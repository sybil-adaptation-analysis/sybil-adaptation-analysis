source: https://gitlab.torproject.org/tpo/network-health/team/-/wikis/Criteria-for-rejecting-bad-relays#malicious-relays

## We consider relays to be malicious if we find any of the following (potentially harmful) behaviors:

- Lying about DNS resolution (DNS poisoning)
- SSL stripping or doing other MitM attacks
- Sniffing of user traffic
- Running HSDirs that harvest and probe .onion addresses
- Manipulating the DHT that is used for onion services, e.g., by positioning
- itself in the DHT.
- Excessive logging (over notice) during normal operation,
- publishing traffic/destination/IP information, tampering with statistics
- Evading MyFamily restrictions even though the operator is running more than
- one relay
- Flooding the network with new relays (Sybil attacks)
- Re-routing of exit traffic back into the Tor network (not actually exiting any
- traffic)
- Blocking connections to/from other relays in the Tor network, e.g. due to firewall rules
- Any other behavior that would put users at risk


# FPs retrieved
two different sets:
## 2021 - 2025
total FPs: 9234
### May 2021
At the begin of May we had someone flooding the network [with hundreds of
relays](https://lists.torproject.org/pipermail/tor-relays/2021-May/019644.html)
which all got rejected. Those and additional relays we removed in May as we
found them to be part of [attacks](https://gitlab.torproject.org/tpo/network-health/team/-/wikis/Criteria-for-rejecting-bad-relays#malicious-relays) are:


## 2021 - 2026-Feb
total FPs: 18358

Alomst doubles the total FPs by adding Jan and Feb of 2026.

Also December 2025 has a lot of removals, comparable to months in 2026.
