ipv4 feature implementation: postpone for later

dataset needs some rework:
- love plot highliths biggest problem in the data:
    - valid flag is a problem (looks like reject node have false value)
        - there should be no variance in valid
        - see if rejected nodes have valid
        - we take rejected nodes when it's invalid (which is a problem): so look in the past when still valid
        - take control lgroup from that same month where the rejected is still valido
        - check previous months
Document this: plotting helps us visualise the problem


histogram: put actual number
- take log of y-axis: normalize the height a bit to see the others as well
- split analysis on nodes detected for months and the one who escaped
- plot with time unit "month"
- other histograms for debugging or sanity of experiments:
    - propensity: histogram X axis = propensity score from 0-1: see how many are rejected in each bucket : see if any anomlies
    - closer to 1 more rejected than benign
    - closer to zero more benigns
    - plot how many nodes are reused cross control groups
    - see if we want to do it with or without replacement


PCA + tsne:
- go subsample : just 10 rejected nodes
- low for  debugging then increase pop size
- use histogram to plot distance from rej to it's ctrl node
    - how many was the disatnce in propensity score
    - sort distance descending, 
    - pick rejected node and manually investigate what is going on


Primary goal:
- get rid of high variance
- directly debug if I have flag valid, what that means and so on. immediate debugging in database

per monthh per fp:
- fp with only 1 month uptime : check per week
- how many nodes have lifetime of <2days or smth very short lived

with the plots, try to see if they tell me something
