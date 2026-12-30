# How to interpret P6

The collector recorded the ratings in a single day with method labels hidden. In addition to guided practice, Codex supplied suggestions during formal scoring for all 36 entries. This departed from the intended independent assessment. The original ratings, flags and apparent errors are retained. These comparisons describe the outputs under the instructions and scoring procedure used here. They cannot demonstrate independent human preference, improved decisions, time savings or safer payments.

## Agreement with suggestions

The internal review matched each suggestion to its saved item by masked identifier and cross-checked its position. It compared the five recorded values, the serious-error selection and the opening English line of the rationale for that item. The table reports matching counts.

|Method|Dimension cells|Complete vectors|Flags|Opening lines|
|---|---:|---:|---:|---:|
|A rules|58/60|10/12|12/12|10/12|
|B templates|60/60|12/12|12/12|12/12|
|C AI notes|60/60|12/12|12/12|12/12|
|All|178/180|34/36|36/36|34/36|

No serious errors were marked, so the agreement cannot establish detection ability. Two A entries appear crossed. The cause is unknown. A also received values on inapplicable dimensions. A serves as a rules reference, with no overall explanation comparison. The 24 B/C vectors and opening English lines all matched their respective suggestions. This agreement is not an inter-rater reliability estimate.

## What a reader can check

[Recorded ratings](Research/P6/Data/Ratings.csv), [paired calculations](Research/P6/Data/Pairs.csv) and the [recalculation script](Research/P6/recalculate.py) support the published output comparison. The alignment counts above summarise a comparison with privately retained material. The ZIP excludes the private scoring conversation, mapping and individual rationales. It cannot independently regenerate those counts or establish the order of the collector’s judgement and each suggestion. The author retains responsibility for the final account of personal decisions.

The template designer had seen the cases. The C prompt explicitly requested a responsible role and a resumption condition. The word ranges did not overlap. Both methods had the same upper bound. These facts limit attribution to the model. Twelve matched cases yield twelve B/C comparisons, not 24 independent cases. No score or case was replaced after collection. See [design and deviations](Research/P6/Method/Design.md).
