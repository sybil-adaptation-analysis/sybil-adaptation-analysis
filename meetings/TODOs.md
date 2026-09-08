# General 

## Big db stuff
- check for all the empty or malformed values in big db 
`~/repo/code/scripts/port-dataset-to-sql/tor_network.sqlite`
- 2020-08: change in protocol representation

- Note: as of newer versions invalid or not 
    running hosts wont even appear in consensus.
- This is the case for versions post `0.2.9.4-alpha` (2016), 
    so even for versions 2018-onwards, it should be fix. 
    In our raw data we shouldn't see any invalid / not running servers. 
    to be verified on big db
