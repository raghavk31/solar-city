# Level 5 results: training on the study site

Status: 29 Nov 2026. **Read the five-seed section at the end first: it replaces the seed 0
readings below where they differ.** Seed 0 numbers come from `notebooks/learn/level5_domain_adaptation.ipynb` (one run,
seed 0, 20.6 minutes on an RTX 2060) and the CSV files in this folder. The zero-shot numbers are
the frozen ones from `reports/eval/heldout.csv`, re-scored on the same halves only to get their
counts; the notebook checks that every frozen F1 is reproduced exactly.

## Set-up
- Patch classifier: ImageNet ResNet18, 32 x 32 px patches at 0.3 m (9.6 m), slid over the test
  half with a 2.4 m step to make a probability map, scored with `src/evaluate.py` (buffer 1.5 m,
  recall per installation, edge or blur installations left out, as in the held-out check).
- Split: the checkerboard halves of `src/heldout.py`. Fold A trains on half 0 and tests on half 1;
  fold B the reverse. Validation blocks (160 m) are drawn from the training half until they hold
  a fifth of its installations; they choose the kept model copy and the threshold. Training
  installations: 20 (fold A) and 27 (fold B); validation 6 and 7; test 34 and 26.
- An assert-based check confirms that no training patch overlaps a test or validation cell and no
  validation patch overlaps a test cell (geometry against the grid file).
- Hard negatives: checked detections in the training blocks labelled dark surface, sheet roof,
  tarpaulin, vegetation or ground, water heater, plus census water-heater clicks.
- Class imbalance: about 1 window in 1,902 in the fold A training blocks is on a PV click. Each
  batch is a quarter PV (half for PV01), drawn with replacement; the threshold chosen on the
  validation blocks absorbs the resulting upward shift in probabilities.

## Test halves

| Model | F1 A | F1 B | Precision (combined) | Recall (combined) | F1 (combined) |
|---|---|---|---|---|---|
| Zero-shot Roofpedia raw 0.30 m | 0.399 | 0.302 | 0.425 | 0.317 (19 of 60) | 0.363 |
| Zero-shot Roofpedia clean-up 0.30 m | 0.452 | 0.207 | 0.818 | 0.233 (14 of 60) | 0.363 |
| Zero-shot NREL 0.57 m | 0.302 | 0.296 | 0.266 | 0.350 (21 of 60) | 0.302 |
| Zero-shot NREL 0.30 m | 0.290 | 0.242 | 0.256 | 0.267 (16 of 60) | 0.261 |
| PV01 only | 0.617 | 0.590 | 0.530 | 0.700 (42 of 60) | 0.603 |
| Vijayawada only | 0.631 | 0.533 | 0.531 | 0.683 (41 of 60) | 0.598 |
| PV01 then Vijayawada | 0.725 | 0.609 | 0.680 | 0.683 (41 of 60) | 0.682 |

Per-fold precision and recall, thresholds and counts: `results.csv`.

Precision of the trained models is a lower bound: detections that match no census click and
overlap no previously checked item count as false positives, and nobody has checked them
(26, 28 and 11 such "new" detections for the three trained models; 0 to 3 for the zero-shot runs).

## Recall by installation tag (both folds)

| Model | Typical (35) | Small (24) | Sheet roof (1) |
|---|---|---|---|
| Zero-shot NREL 0.57 m | 18 | 3 | 0 |
| Zero-shot NREL 0.30 m | 16 | 0 | 0 |
| Zero-shot Roofpedia raw 0.30 m | 18 | 1 | 0 |
| Zero-shot Roofpedia clean-up 0.30 m | 14 | 0 | 0 |
| PV01 only | 33 | 9 | 0 |
| Vijayawada only | 33 | 8 | 0 |
| PV01 then Vijayawada | 33 | 8 | 0 |

## False positives by checked category (both folds)

| Model | Dark surface | Sheet roof | Tarpaulin | Vegetation / ground | Water heater | New (unchecked) |
|---|---|---|---|---|---|---|
| Zero-shot NREL 0.57 m | 33 | 11 | 0 | 0 | 0 | 3 |
| Zero-shot NREL 0.30 m | 38 | 15 | 3 | 0 | 0 | 2 |
| Zero-shot Roofpedia raw 0.30 m | 9 | 11 | 0 | 2 | 0 | 1 |
| Zero-shot Roofpedia clean-up 0.30 m | 1 | 0 | 0 | 1 | 0 | 0 |
| PV01 only | 0 | 1 | 0 | 1 | 3 | 26 |
| Vijayawada only | 0 | 1 | 0 | 0 | 1 | 28 |
| PV01 then Vijayawada | 0 | 1 | 1 | 0 | 3 | 11 |

Water heater includes census water-heater clicks. Of the 11 new detections of the fine-tuned
model, 2 are next to an edge or blur installation (excluded from scoring), 4 are within 10 m of a
census PV click and 5 are not near any click.

## Reading
- Every trained model beats every zero-shot run on F1 in both folds. Most of the gain is recall,
  for typical installations (33 of 35 against at most 18) and, less so, small ones (8 or 9 of 24
  against at most 3). Two thirds of small installations are still missed.
- The PV01 only model, which saw no Singh Nagar label in training, is about as good as the model
  trained on Singh Nagar alone. Much of the gain comes from a model built for 0.3 m and small
  windows with a locally chosen threshold, not from local labels. Fine-tuning PV01 on local
  labels mainly raised precision (0.680 against 0.530).
- Among detections already checked in Phase 4, the dark and sheet roofs that fooled the
  zero-shot models are almost never flagged. The owner's check of the new detections (below)
  shows this held only for the fine-tuned model: the other two arms flag new dark surfaces,
  sheet roofs and vegetation instead.
- Noise is large. A second seed (`seeds.csv`) moved test F1 by up to 0.121 and gave a higher F1
  than seed 0 in all four cases; fine-tuning from PV01 beat Vijayawada only in both seeds and
  both folds. Validation rests on 6 or 7 installations per fold, and five of six chosen
  thresholds sit at 0.90 or 0.95, the top of the swept range.

## Caveats
- Thresholds for the trained models were chosen on validation blocks (a part of the training
  half), the zero-shot ones on the whole other half.
- The trained models' probability map has 2.4 m pixels; objects made of 2.4 m blocks can reach a
  click within the 1.5 m buffer more easily than tight outlines.
- Picking the best zero-shot run after seeing test scores favours the zero-shot side.
- One labeller made the census, the training labels and the checks.

## Robustness checks (28 Nov 2026)
`src/level5_checks.py`, outputs `check_thresholds.csv` and `check_pixel_size.csv`.

**Threshold range.** The validation sweep was extended from 0.95 to 0.999 and each threshold
chosen again on the validation blocks (models not retrained). The fine-tuned model keeps its
thresholds (0.90, 0.95) and its numbers. PV01 only moves to 0.985 and 0.999 and rises to F1
0.667 (precision 0.705, 38 of 60 found, 10 new detections). Vijayawada only falls slightly to
0.581. The ranking holds: fine-tuned 0.682, PV01 only 0.667, Vijayawada only 0.581, against
0.363 for the best zero-shot run. The headline table above keeps the original range.

**Pixel size.** Each 0.3 m zero-shot map was coarsened to the trained models' 2.4 m blocks (block
value = highest probability in the block) and scored with the trained models' scoring path,
thresholds chosen on the other half as in `src/heldout.py`. The 0.3 m rows reproduce the frozen
F1 values (0.261, 0.363).

| Zero-shot run | F1 at 0.3 m | F1 at 2.4 m |
|---|---|---|
| NREL 0.30 m | 0.261 | 0.247 |
| Roofpedia raw 0.30 m | 0.363 | 0.423 |

Coarse pixels do help Roofpedia (0.06 F1, 3 more installations found), but the trained models
stay well ahead (0.60 to 0.68). Coarsening explains a small part of the gap, not the gap.

The object-level score has a blind spot: it does not penalise very large objects. Below the
reference threshold, the coarsened Roofpedia map merges into 3 to 5 site-sized blobs that touch
every click (recall 60 of 60, F1 0.545). Thresholds are therefore swept from each run's reference
threshold upward, as in `src/heldout.py`. The trained models' objects are 46 to 52 m2 (median)
and at most 328 m2, against 6 to 9 m2 for Roofpedia at 0.3 m.

## After the owner's check of the new detections (28 Nov 2026)
The owner checked all 49 places where the trained models' unmatched detections fell
(`src/level5_verify.py`, `data/labels/verify_items_level5_raghav_2026-11-28.csv`): 6 PV with no
census click within 1.5 m, 3 unsure, 16 sheet roof, 12 vegetation or ground, 8 dark surface,
2 tarpaulin, 1 tank, 1 other. Re-scored on the same test halves at the same thresholds
(`results_checked.csv`). The zero-shot runs' detections were already checked in Phase 4, so both
sides are now scored on checked detections (at most 1 unchecked detection per row).

| Model | Precision | Recall | F1 | F1 before the check |
|---|---|---|---|---|
| Best zero-shot (Roofpedia raw 0.30 m) | 0.425 | 19 of 60 | 0.363 | 0.363 |
| PV01 only | 0.625 | 42 of 60 | 0.660 | 0.603 |
| Vijayawada only | 0.629 | 41 of 60 | 0.655 | 0.598 |
| PV01 then Vijayawada | 0.816 | 41 of 60 | 0.744 | 0.682 |

With the extended threshold sweep: PV01 only 0.721, Vijayawada only 0.641, fine-tuned unchanged.

The fine-tuned model's 11 new detections were 6 PV, 2 unsure and 3 not PV. The other two arms'
new detections were mostly sheet roofs, vegetation and dark surfaces: the false positives the
local labels removed. Recall does not change; the PV found here is not added to the census.

False positives by checked category after the check (both folds, old-range thresholds):

| Model | Dark surface | Sheet roof | Vegetation / ground | Tarpaulin | Water heater | Other | Unchecked |
|---|---|---|---|---|---|---|---|
| PV01 only | 3 | 8 | 9 | 1 | 3 | 0 | 0 |
| Vijayawada only | 5 | 9 | 5 | 1 | 1 | 1 (tank) | 1 |
| PV01 then Vijayawada | 0 | 3 | 1 | 1 | 3 | 1 | 0 |

So the earlier reading that dark and sheet roofs are "almost never flagged" holds only for the
fine-tuned model. Training on Vijayawada alone, with the checked false positives as hard
negatives, did not remove them; starting from PV01 and fine-tuning did. This is one seed and a
few dozen items. Water heaters are flagged 1 to 3 times per trained model, against none for the
zero-shot runs at default thresholds; still rare.

## Five training seeds (29 Nov 2026)

`src/level5_seeds.py` trained every arm with seeds 0 to 4 (PV01 varies with the seed too; the
fine-tuned arm of seed s starts from PV01 seed s). Split, patches, steps and threshold rule as
above. Seed 0 reproduced the committed numbers exactly before the new checks; with them, seed 0's
fine-tuned F1 is 0.737, not 0.744, because one fold A detection that the first check excluded
as unsure lies mostly inside a place the second check labelled vegetation (a detection takes
the label of the checked place covering most of its pixels). The trained models' 118 new unchecked
detections (87 places after merging within 3 m) were checked by the owner before scoring: 29
vegetation or ground, 28 dark surfaces, 15 sheet roofs, 8 unsure, 6 tarpaulins, 1 water heater,
no PV. Files: `seeds_all.csv` (every seed, fold and range), `seeds_summary.csv`,
`seeds_bootstrap.csv`. About 83 minutes of GPU time.

Combined test F1 over both halves, original threshold range (one unchecked detection left in
each of the first two arms):

| Arm | F1 mean | SD | Range | Precision | Installations found (of 60) | Small found (of 24) | Fine-tuned better in |
|---|---|---|---|---|---|---|---|
| PV01 only | 0.664 | 0.041 | 0.611 to 0.722 | 0.680 | 39.2 | 6.4 | 5 of 5 seeds |
| Vijayawada only | 0.705 | 0.037 | 0.655 to 0.746 | 0.723 | 41.4 | 8.4 | 3 of 5 seeds |
| PV01 then Vijayawada | 0.734 | 0.047 | 0.690 to 0.806 | 0.730 | 45.0 | 12.0 | |

With the extended threshold range: 0.711, 0.712, 0.731. Best zero-shot for comparison: 0.363.

Block bootstrap (2,000 resamples of the 160 m test blocks, 44 and 46 per half, same blocks for
every arm, F1 averaged over the five seeds):

| | 2.5% | Median | 97.5% | Share above 0 |
|---|---|---|---|---|
| Fine-tuned minus PV01 only | -0.001 | 0.068 | 0.142 | 97% |
| Fine-tuned minus Vijayawada only | -0.021 | 0.027 | 0.081 | 87% |

False positives per run (mean over seeds, both halves, checked categories):

| Arm | Dark surface | Sheet roof | Vegetation / ground | Tarpaulin | Water heater | Tank / other |
|---|---|---|---|---|---|---|
| PV01 only | 5.0 | 6.0 | 4.6 | 1.0 | 1.4 | 0 |
| Vijayawada only | 2.8 | 5.2 | 3.6 | 1.0 | 2.4 | 0.4 |
| PV01 then Vijayawada | 3.2 | 3.8 | 4.8 | 1.4 | 4.2 | 0.4 |

What changes from the seed 0 reading:
- Seed 0 was not typical. It gave the Vijayawada-only arm its lowest F1 of the five and the
  fine-tuned arm its lowest recall (41 found, against 43 to 49 in the other seeds) and one of
  its highest precisions.
- Fine-tuned against Vijayawada only is not clearly different: +0.03 F1 on average, better in 3
  of 5 seeds, and the bootstrap interval includes zero. All three trained arms are far above the
  best zero-shot run (0.36), which is the robust result.
- The seed 0 claim that local labels "mainly bought precision" and that the fine-tuned model
  flags no dark roofs does not hold. Precision is about the same for the two arms that saw local
  labels (0.72, 0.73), and the fine-tuned model flags about 3 dark surfaces per run.
- What fine-tuning from PV01 does seem to add is recall, mostly on small installations: 12 of 24
  on average against 8.4 (Vijayawada only) and 6.4 (PV01 only). Per seed, the fine-tuned arm
  finds 8, 13, 15, 13 and 11 small installations; Vijayawada only 8, 10, 10, 7 and 7.
- Water heaters become a false positive as the models get better at small PV: none for the
  zero-shot runs at default thresholds, 1.4 per run for PV01 only, 4.2 for the fine-tuned arm
  (of 30 water heaters in the census). Still a minor share of false positives here, but it
  points the same way as the original hypothesis: the better a model gets at small panels, the
  more it confuses flat-plate collectors with them.

