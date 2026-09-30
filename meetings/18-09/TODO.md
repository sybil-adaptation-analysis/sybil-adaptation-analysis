## 2. Create correlation of multi-measurements between features.
This allows to see which couples are predictive, if any.
(`pandas.DataFrame.corrwith`)
or 
(`sklearn.feature_selection.mutual_info_regression`)

done


## see if the gaps relate to full 2018 - 2026 dataset.
-> clear pref for traffic 443, maybe benigns do not really need that.

## are there features that could have existed before rejection?

## Conclude if there is still some leakage about rejected status 
or if the gap is actually just like that.
stlil some leakage about rejected status or if actually a gap between benign and rejected
od observed feat leak actual status / if other feature derive the status

## feature debugging:
- pref for 443 (who owns the infrastructure is it the asn the node owner?)
