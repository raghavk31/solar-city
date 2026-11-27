# Phase 4 and 5 results (Singh Nagar, Vijayawada)

Status: 27 Nov 2026, counted per installation. Numbers come from `reports/eval/*.csv`
(made by `src/evaluate.py`, `src/heldout.py`, `src/arrays.py`) and the owner's labels.
An earlier version counted census clicks instead of installations; see DECISIONS.md.

## Ground truth
- Census of the whole site (1.52 sq km, 1,053 cells of 40 m, all finished). Some
  installations got one click per panel group, so clicks were grouped: clicks of one type
  within 3.5 m of each other were shown to the owner, who decided for each group whether
  it was one installation; a second round showed installations up to 8 m apart, which
  merged one more pair (`data/labels/census_objects.csv`). Result: **63 PV
  installations** (from 105 clicks), 30 solar water heaters (33 clicks), 46 unsure objects
  (50 clicks).
- Human check of 216 model detections that matched no census click: 125 dark roof, shadow
  or wet surface; 56 metal or sheet roof; 15 unsure; **8 PV the census had missed**;
  6 tarpaulin; 5 vegetation or ground; **1 water heater**.
- So the census missed at least 8 installations. Recall is measured on the 63 census
  installations; the 8 count as correct detections for precision.

## Models at their default thresholds (buffer 1.5 m)

An installation counts as found if any detection lies within 1.5 m of any of its clicks.

| Run | Pixel size | Threshold | Detections | Precision | Recall (of 63) | F1 |
|---|---|---|---|---|---|---|
| NREL (primary) | 0.57 m | 0.35 | 49 | 0.31 | 0.32 (20) | 0.31 |
| NREL (secondary) | 0.30 m | 0.35 | 127 | 0.23 | 0.43 (27) | 0.30 |
| Roofpedia, raw (primary) | 0.30 m | 0.5 | 55 | 0.45 | 0.35 (22) | 0.39 |
| Roofpedia, after clean-up (primary) | 0.30 m | 0.5 | 11 | 0.82 | 0.22 (14) | 0.35 |
| Roofpedia, raw (secondary) | 0.57 m | 0.5 | 4 | 0.25 | 0.00 | 0.00 |
| Roofpedia, after clean-up (secondary) | 0.57 m | 0.5 | 1 | 0.00 | 0.00 | 0.00 |

Threshold sweeps barely help: the best F1 for any run at any threshold is 0.40
(Roofpedia raw, 0.30 m, threshold 0.45), chosen in-sample. Lowering NREL 0.57 m to 0.2
gives recall 0.41 at precision 0.19. Roofpedia's clean-up raises precision to about 0.8
and cuts recall to about 0.2, consistent with it deleting arrays narrower than about
4.5 m. At 0.57 m Roofpedia finds nothing.

## Held-out threshold check
Cells split into two halves by a checkerboard of 160 m blocks (511 and 542 cells); each
run's threshold chosen for best F1 on one half and scored on the other, both ways round
(`src/heldout.py`, `reports/eval/heldout.csv`). Installations tagged edge or blur are
excluded (60 installations: 34 and 26 per half).

| Run | Test F1 (half 1, tuned on 0) | Test F1 (half 0, tuned on 1) | Thresholds chosen |
|---|---|---|---|
| NREL 0.57 m | 0.30 | 0.30 | 0.30, 0.35 |
| NREL 0.30 m | 0.29 | 0.24 | 0.55, 0.40 |
| Roofpedia raw 0.30 m | 0.40 | 0.30 | 0.85, 0.45 |
| Roofpedia clean-up 0.30 m | 0.45 | 0.21 | 0.30, 0.65 |
| Roofpedia at 0.57 m (both) | 0 | 0 | 0.30 |

Choosing a threshold on local data does not rescue the models: held-out F1 stays between
0.21 and 0.45, close to the default-threshold figures, and the chosen threshold swings
between halves, so there is no stable better operating point to find.

## Why installations are missed (Phase 5, false negatives)

The owner tagged every census click by its most noticeable feature, without seeing model
output (`data/labels/arrays_raghav_2026-11-27.csv`). Each installation takes the most
common tag among its clicks: typical 35, **small (about 4 panels or fewer) 24**, at the
image edge or blurred 3, on a sheet roof 1. No installation was tagged shaded, dusty,
raised frame or light colour. Recall per tag at default thresholds
(`reports/eval/recall_by_tag.csv`):

| Tag (installations) | NREL 0.57 m | NREL 0.30 m | Roofpedia raw 0.30 m | Roofpedia clean-up 0.30 m |
|---|---|---|---|---|
| typical (35) | 17 (49%) | 26 (74%) | 21 (60%) | 14 (40%) |
| small (24) | 3 (12%) | 1 (4%) | 1 (4%) | 0 |
| edge or blur (3) | 0 | 0 | 0 | 0 |
| sheet roof (1) | 0 | 0 | 0 | 0 |

Roofpedia at 0.57 m finds none in any group.

Reading: small installations are more than a third of all installations on this site
(24 of 63) and the models almost never find them; this is the largest single cause of
missed installations. Typical installations are found at best three times in four. The 3
edge or blur installations are an imagery artefact (mosaic smearing), not a model
failure; without them, NREL 0.30 m finds 27 of 60 (45%).

## The false positives are not water heaters

At default thresholds, the checked false positives by category:

| Run | Dark roof / shadow / wet | Metal or sheet roof | Tarpaulin | Vegetation / ground | Water heater |
|---|---|---|---|---|---|
| NREL 0.57 m | 23 | 10 | 0 | 0 | 0 |
| NREL 0.30 m | 59 | 31 | 3 | 1 | 1 |
| Roofpedia raw 0.30 m | 7 | 11 | 3 | 3 | 0 |
| Roofpedia clean-up 0.30 m | 1 | 0 | 0 | 1 | 0 |

Of the 30 water heaters in the census, no run fires on more than one at any threshold
checked, and none at the default thresholds; the one water-heater false positive (NREL
0.30 m) is a water heater the census had not marked. **The hypothesis that solar water
heaters are the dominant false positive is not supported at this site.** The dominant
confusers are dark or stained flat concrete roofs, shadows and wet surfaces (the imagery
was flown during floods), then corrugated metal or sheet roofs.

Caveats: water heaters are uncommon here (30 against 63 PV installations), and 0.03 m
drone imagery downsampled to 0.3 to 0.57 m is not the same as native satellite imagery.
The hypothesis may still hold in north India or on satellite imagery; this site cannot
say.

## Random rooftop sample (per roof, default thresholds)
283 valid labelled roofs, 2 with PV. Every run misses at least one of the two. False
positives: NREL 0.57 m 5, NREL 0.30 m 13, Roofpedia raw 2, Roofpedia clean-up 0. The one
labelled water-heater roof is not flagged by any run.

## Official count, indicative only
APCPDCL reports 688 installations for the Ajit Singh Nagar section (as on 27 Nov 2026).
The census found 63 PV installations (at least 71 with the check) in 1.52 sq km of
September 2024 imagery. The section boundary is unpublished, the overlap with the imagery
is only partial, and the official figure is cumulative to today, after the imagery date.
These numbers cannot be compared directly and the write-up must not imply they can.

## Notes
- The 8 census misses found by the check are counted as 8 installations; they were not
  grouped, so "at least 71" may slightly overstate.
- Site page and write-up are built from these numbers.
