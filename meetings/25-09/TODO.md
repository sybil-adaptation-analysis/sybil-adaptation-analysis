# DBs
## all time: 1 fp per month
generate-valid-and-running.../
need:
- unzipped consensuses
- unzipped descriptors
- rejected fps

then join

joined.sql

   |
   |
   V

# control groups
## Features:
remove high correlates:
    from 2023 plots:
    ```
    - proto_FlowCtrl - proto_Relay
    - exit_policy_rule_has_accept - flag_exit
    - flag_bad_exit - flag_middle_only
    - flag_v2_dir - tunnelled_dir_server
    ```

First run with constant, to verify is still constant accross 2018-2026
remove constants:
    ```
    - proto_Link
    - proto_LinkAuth
    - proto_DirCache
    - proto_HSDir
    - proto_HSIntro
    - proto_HSRend
    - proto_Desc
    - proto_Microdesc
    - proto_Cons
    - proto_padding
    - proto_has_ipv6_policy_rule
    - minor
    - os_Windows
    - flag_no_ed_consensus
    - flag_running
    - flag_valid
    - allow_single_hop_exit
    - hidden_service_dir
    - hibernating
    ```
