disk space might be short
I could try to find a workaround by adding bit by bit to the db and removing the original dataset
- might be bad if: 
--> something goes wrong as then I'd need to delete the db to redownload the dataset.
--> db ends up needing a change, I don't have the original dataset anymore

user aggressive compression on the batches instead of deleting them.(tar xz)
chunk it an dcompress original dataset

maybe keep sqlite compressed? keep compressed stuff inside sqlite

-------------------------------------------------------------

can't git add the whole dataset -> tried it and ran out of inodes
-> version controling for datasets:
-- what tools exist? what can I use to share it with you.

dropbox / google drive 
it also has file history

HuggingFace?


if no way to share dataset:
- should I create a user on the vm for you to see my work?
- or only git add my latex docs, as this might be for you the most interesting aspect?

have multiple specialised datasets
derive per task what columns feature I need and restrict the work on this

------------------------------------------------------------------------

SQLite issues:
show progress by showing tables

out of mem error when joining


python lookups and prewirtten scrips for queries


TODO:
import dataset chunk wise to sql.
compromise with space

control groups: derive a dataset that can learn ctrl groups
for each suspicious node find 10 candidates.

from sql -> csv
