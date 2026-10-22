# TODO from after meeting last week


## set dataset:
2020 - 2026: seems stable on 5k. (2020-2026-5k)
2018 - 2026: looks good with on reuse as well.


## check for reuse: on and off
- check reuse: off
- reuse: max 5


## make stats (threat hunting) on control and their rejected.
ex: for key criteria:
	- see asn blockings, biscially stuff that variates between rejects and their benings.
	- asn prefix
	- plateform OS
	- any imbalance (in percentage) between rej and their benigns

- start: globally
- then: per rej node.

## feature importance between rej and benign, if any


## clarify control groups
compare: whats the size when reuse and when not.
for sane stats to compare

## then pick group keys


## start the writing!!!!!
Intro 
-> related work 
-> background(all funny works) 
-> setup (with vm) / dataset 
-> processing steps 
 > conversion to ctrl groups 
-> results of TH
-> stats (compr rej / benign) 
-> discussion (fiuture works. limitation) 
-> conclusion (take aways from analysing dataset / ctrl groups)
-> appendix

# statements
keep all dataset: 2018 - 2026
- adjust covariates if needed.
- covariates should not be a group key for TH.
- keep minor as control covariate
