The goal is essentially:

> For each **rejected relay**, find one or more **non-rejected relays that looked similar before rejection**.

## 1. Propensity score

The **propensity score (PS)** is a number between **0 and 1** 
estimating how likely an observation is to belong to the rejected group, 
based on its measured characteristics.

Use features such as:  
* bandwidth
* OR port
* Tor flags
* protocol versions
* OS
* exit-policy characteristics
* ASN/country-related features
* etc.

A logistic regression essentially learns:

```
P(rejected=1∣X)
```

where X represents all those characteristics.

Example:  
| Relay | Actually rejected? | Propensity |
| ----- | -----------------: | ---------: |
| A     |                Yes |       0.72 |
| B     |                 No |       0.70 |
| C     |                 No |       0.15 |
| D     |                Yes |       0.18 |
| E     |                 No |       0.19 |

Relay A and B look quite similar **according to the model**, 
despite one eventually being rejected and the other not.
So they could make a good pair.

**Important:** a propensity score of `0.72` does **not** mean "this relay is 72% malicious" in the normal classification sense.

Propoensity is used to summarise the relay's characteristics into a score that helps to construct comparable groups.

---

## 2. Matching

**Matching** is the actual process of finding controls.

There exist:  
**Cases / treated group**  
→ rejected fingerprints

and:

**Controls**  
→ non-rejected fingerprints.

For a rejected relay with:

`PS = 0.351`

Controls might look like:  
`0.350, 0.354, 0.347`

Those are attractive controls because their measured characteristics produced very similar propensity scores.

Question being answered:  
> "Which benign relay looked most like this rejected relay?"

---

## 3. Propensity-score distance

The **PS distance** is simply the difference between the propensity scores.

For example:

`PS_rejected=0.351`

and:
`PS_control=0.354`

Then:
`distance = |0.351-0.354|=0.003`

Smaller = closer match.

---

## 4. Caliper

The **caliper** specifies the **maximum distance you're willing to accept for a match**.

Suppose:

`caliper=0.02`

and rejected relay has:

`PS=0.35`

Then a control is acceptable only if its score is approximately:

`0.33 <= PS <= leq 0.37`

So for `PS_rejected = 0.35`:  
| Control PS | Distance | Accepted? |
| ---------: | -------: | --------- |
|      0.351 |    0.001 | ✅         |
|      0.364 |    0.014 | ✅         |
|      0.369 |    0.019 | ✅         |
|      0.375 |    0.025 | ❌         |
|       0.50 |     0.15 | ❌         |

Caliper is:  
> **"How different am I willing to let a control be?"**

A **small caliper** gives stricter/better matches but may leave some rejected relays without controls.

A **large caliper** gives more matches, but potentially worse ones.

---

## 5. Covariates

**Covariates** are simply the characteristics you are trying to balance.

Basically, the input features.

For example:

`X = {bandwidth, uptime, flag_fast, OR port, OS, protocols,…}`

"Covariate balance" therefore means:  
> Are these characteristics distributed similarly between rejected relays and their matched controls?

---

## 6. Balance

After matching, it shouldn't be assumed that the groups are comparable because their propensity scores are close.

Need to **check balance**.

Suppose before matching:  
| Feature        | Rejected | Controls |
| -------------- | -------: | -------: |
| Mean bandwidth |  15 MB/s |  70 MB/s |
| Fast flag      |      42% |      91% |
| Port 443       |      38% |       7% |

→ **poor balance**.

Rejected and benign populations are fundamentally different.

After matching:  
| Feature        | Rejected | Controls |
| -------------- | -------: | -------: |
| Mean bandwidth |  15 MB/s |  16 MB/s |
| Fast flag      |      42% |      44% |
| Port 443       |      38% |      36% |

Much better.

> **"The matching improved balance."**

---

## 7. Standardised Mean Difference — SMD

The **SMD** is the statistic used in **love plot**.

It measures how different a feature is between the two groups while accounting for the scale/variability of that feature.

Conceptually:  

```
SMD = (mean_rejected - mean_control) / pooled_standard_deviation
```

The closer it is to: 0  
the better balanced that feature is.

As a common rule of thumb:  
* `SMD = 0.01` → excellent
* `SMD = 0.05` → small difference
* `SMD = 0.10` → often-used warning threshold
* `SMD = 0.30` → substantial imbalance
* `SMD = 1.0` → very large imbalance

Thus, the love plot is basically answering:  
> **"For each feature, how different are rejected relays and controls before and after matching?"**

---

## 8. Love plot

It is a **diagnostic visualisation**.

We want the **after-matching points to move towards zero**.

So:  
**Propensity score** → helps you find comparable controls.

**Love plot** → checks whether doing that actually made the groups comparable.

---

## 9. Common support / overlap

Suppose benign relays have propensity scores:

`0.01 - 0.65`

but some rejected relays have:

`0.90, 0.94, 0.98`

This is a problem.

There simply aren't benign relays that resemble those rejected relays sufficiently.

This is a **lack of common support** or **lack of overlap**.

That's why the propensity-score histogram is useful.

Need to look for:  
```text
Benign:    ███████████████
Rejected:      ███████████
               <--------->
                overlap
```

If a rejected relay falls outside the control distribution, matching it may require a terrible control.

It can be better to exclude that observation than pretend that a suitable comparison exists.

---

## 10. Matching with replacement / control reuse

In the matching procedure, a good benign relay can potentially be used as the control for **multiple rejected relays**.

For example:

```text
Rejected A ──→ Control X
Rejected B ──→ Control X
Rejected C ──→ Control Y
Rejected D ──→ Control X
```

Control X was used three times.

That's **matching with replacement**.

The advantage is that you don't have to give B a bad match simply because A already used the best control.

The disadvantage is that the matched dataset may contain many rows but relatively few **distinct controls**.

That's why **control-reuse plot** comes in handy.

---

## 11. Effective sample size

This relates directly to reuse.

Imagine you create:

**1,000 matched control observations**

but 500 of those matches come from the same few benign relays.

You don't really have the statistical information of 1,000 independent controls.

The **effective sample size (ESS)** tries to quantify that.

Your formula:

```
N_eff = sum(w_i)^2 / sum(w_i^2)
```

penalises excessive reuse.

So if you have:

> 10,000 matched pairs but ESS = 700

that tells you that your control group is effectively much smaller than the raw pair count suggests.

---

## 12. The whole thing in plain English

Pipeline:   
```text
          ORIGINAL DATA

     Rejected       Benign
        │              │
        └──────┬───────┘
               ↓
       Select covariates
               ↓
      Logistic regression
               ↓
       Propensity scores
               ↓
      Check common support
               ↓
            MATCH
               ↓
     Apply caliper limit
               ↓
     Matched control group
               ↓
        Check balance
               ↓
       SMD / Love plot
               ↓
   Check matching quality
               ↓
 PS distances + control reuse
               ↓
     Final analysis groups
```

The key distinction to remember is:

**Propensity** = *How similar do the relays look overall?*

**Distance** = *How far apart are the propensity scores of this particular pair?*

**Caliper** = *What's the largest distance I'll tolerate?*

**Matching** = *Which benign relay(s) do I actually assign to each rejected relay?*

**Balance** = *After doing all this, did I actually create groups with similar characteristics?*

**SMD** = *How do I quantify that similarity feature-by-feature?*

**Love plot** = *How do I visually inspect those SMDs?*

**Common support** = *Do suitable controls even exist for the rejected relays I'm trying to match?*

**Control reuse / ESS** = *Am I repeatedly relying on the same few benign relays?*

**balance is ultimately more important than merely obtaining tiny propensity-score distances**. 
The propensity score and caliper are tools for constructing the control group; 
balance diagnostics tell you whether that construction actually succeeded.

---
# Footnote
propensity of a server is basically the aggregation of all its covariates/features.
All of a relay's selected characteristics → encoded/scaled → weighted and aggregated → one propensity score.
