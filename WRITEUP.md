# Can open rooftop solar detectors see Indian rooftops?

A full-census test in Singh Nagar, Vijayawada

Raghav Kohli, November 2026. Draft.

## 1. Problem

India is adding rooftop solar quickly, mostly in residential systems of 1 to 3 kW.
Distribution companies record them through net-metering applications but know little about
where they sit on the low-voltage network, and nothing about systems installed outside the
subsidy process. Open models exist for mapping rooftop solar from aerial imagery. They were
trained almost entirely on American, European and Chinese imagery.

This study asks a narrow question: if you take those models off the shelf and run them,
unchanged, over one Indian neighbourhood, how much of the rooftop solar do they find, and
what do they get wrong? The starting hypothesis was that solar water heaters, flat-plate
collectors common on Indian roofs that look somewhat like panels from above, would be the
main false positive.

## 2. Data

**Imagery.** The plan was Delhi, but no free imagery of Delhi at 0.5 m per pixel or better
exists under a licence that allows machine learning and publication (OpenAerialMap has none,
Mapbox and Esri terms rule it out, Cartosat-3 is sold through NSIL). The study used instead
a drone mosaic of Singh Nagar, Vijayawada, on OpenAerialMap under CC BY 4.0: flown during the
September 2024 floods, about 0.03 m per pixel, covering 1.52 sq km of dense mixed housing.

**Buildings.** 4,144 Overture Maps footprints (ODbL), shifted block by block onto the mosaic,
which they missed by up to 5 m.

**Official count.** APCPDCL reports 688 PM Surya Ghar installations for its Ajit Singh Nagar
section as on 27 November 2026, but the section boundary is unpublished, only partly overlaps
the imagery, and counts to today while the imagery is from 2024. The numbers cannot be
compared, and this study does not try to.

## 3. Method

**Ground truth.** A random sample of 300 rooftops found PV on only 2 of 283 usable roofs, too
few to measure recall. The study switched to a full census:
the site was cut into 1,053 cells of 40 by 40 m, each viewed at 0.06 m per pixel, and the
author clicked on every PV array and water heater in every cell, before seeing any model
output. Some installations got one click per panel group, so clusters of clicks up to 8 m
apart were shown to the author afterwards, who decided whether each was one installation or
several. The census found **63 PV installations, 30 solar water
heaters and 46 objects marked unsure**.

**Models.** Two open models with published weights were run unchanged:

- NREL Panel-Segmentation (v1.0.0), run at 0.57 m per pixel, the scale its code implies,
  and also at 0.30 m.
- Roofpedia's solar model, run at 0.30 m, its intended scale, and also at 0.57 m, each
  both before and after its own clean-up step, which deletes small shapes.

DeepSolar was dropped: it needs TensorFlow 1.x and could not be set up within a day. Images
were made from the full-resolution mosaic by
averaging, cut into overlapping tiles, and the predictions merged into one probability map
per run. Nothing was trained or tuned on the study area (section 7 came after these numbers
were fixed).

**Scoring.** Each probability map is thresholded and touching pixels are joined into
detected objects. A census installation counts as found if a detection lies within 1.5 m
of any of its clicks. Recall is measured against the census. A detection that matches a PV click is
correct; one that matches only a water heater click is a water-heater false positive. The
216 detections that matched no click at all were shown to the author, who said what each
really was. Eight were real installations the census had missed; these count as correct
detections. Thresholds were swept from each run's reference level to 0.95, and a fair
threshold check chose the threshold on one half of the site (a checkerboard of 160 m
blocks) and reported on the other.

## 4. Results

At their default thresholds:

| Model and scale | Detections | Precision | Recall | F1 |
|---|---|---|---|---|
| NREL, 0.57 m | 49 | 0.31 | 0.32 | 0.31 |
| NREL, 0.30 m | 127 | 0.23 | 0.43 | 0.30 |
| Roofpedia, 0.30 m, raw | 55 | 0.45 | 0.35 | 0.39 |
| Roofpedia, 0.30 m, after clean-up | 11 | 0.82 | 0.22 | 0.35 |
| Roofpedia, 0.57 m, raw / after clean-up | 4 / 1 | 0.25 / 0.00 | 0.00 | 0.00 |

Recall is out of the 63 census installations. No model finds more than 43% of them at
its default setting, and none combines that with useful precision. Roofpedia's clean-up
step makes it precise and nearly blind; at 0.57 m Roofpedia finds nothing.

Tuning the threshold does not help: chosen on one half of the site and scored on the other,
F1 stays between 0.21 and 0.45, and the chosen threshold swings widely between halves.

## 5. Failure analysis

**What the models mistake for panels.** Of the 216 unmatched detections the author
checked, 125 were dark or stained concrete roofs, shadows or wet surfaces, and 56 were
metal or sheet roofs. Tarpaulins (6) and vegetation or bare ground (5) were minor. Only
**one** was a water heater, and it was one the census had not marked. Of the 30 water
heaters in the census, no run detected any at its default threshold, and none more than
one at any threshold tested.

So the starting hypothesis is not supported for these models. They confuse dark, weathered
flat concrete, the standard Indian roof, and corrugated sheet. The flood made some surfaces
darker, but dark concrete roofs are common in every Indian city.

**What the models miss.** The author tagged every census click by its most noticeable
feature, again without seeing model output, and each installation took the most common
tag among its clicks: 35 typical, 24 small (about four panels or fewer), 3 blurred, and 1
on a sheet roof. Nothing was tagged as shaded, dusty, tilted or unusually coloured.

| Installation type | NREL 0.57 m | NREL 0.30 m | Roofpedia raw | Roofpedia clean-up |
|---|---|---|---|---|
| Typical (35) | 49% | 74% | 60% | 40% |
| Small (24) | 12% | 4% | 4% | 0% |
| Blurred (3) | 0% | 0% | 0% | 0% |

Small installations are more than a third of the total, and the models almost never find
them. That is the largest cause of misses, and the most India-specific one: residential
systems here are smaller than the arrays the models learned from. Even clear, typical
installations are found at most three times in four.

## 6. Limitations

- One neighbourhood of 1.52 sq km with 63 PV installations: the numbers are indicative.
- Downsampled drone imagery is not satellite imagery, which has different blur, viewing
  angles and colour.
- The census was done by one person, who missed at least 14 installations that the models
  then found (8 found by the zero-shot models, 6 more by the trained ones). Installations that
  both the person and the models missed are not counted anywhere, so true recall is probably a
  little lower than reported.
- Water heaters are uncommon here (30, against 63 PV installations). The hypothesis may
  still hold in north Indian cities, where they are more common.
- Where one installation ends and the next begins took judgement on a few crowded roofs,
  and matching uses a 1.5 m buffer; either choice could move the scores slightly.

## 7. Training on the site

Once the zero-shot numbers were fixed, a small model was trained on part of the census and
tested on the rest, to see what local labels buy.

**Set-up.** A patch classifier (an ImageNet-pretrained ResNet18) says whether a 9.6 m square at
0.30 m per pixel holds PV. Slid over the test area in 2.4 m steps, it gives a probability map
scored exactly as above. The site was split by the held-out checkerboard: train on one half,
test on the other, then swap, with the threshold chosen on part of the training half. Three
versions were trained: one on a public Chinese PV dataset only (Jiang et al. 2021, PV01), which
never saw a Singh Nagar label; one on Singh Nagar only, with the checked false alarms as
negative examples; and one that starts from the first and is fine-tuned on Singh Nagar. Each
was trained five times with different random seeds, because a single run proved misleading.
Every detection that matched no census click was checked by the author, 136 places in all.

Combined over both test halves (60 installations, blurred ones left out), mean of five runs:

| Model | Precision | Found (of 60) | Small found (of 24) | F1 (range) |
|---|---|---|---|---|
| Best zero-shot (Roofpedia raw, held-out threshold) | 0.43 | 19 | 1 | 0.36 |
| PV01 only | 0.68 | 39 | 6.4 | 0.66 (0.61 to 0.72) |
| Singh Nagar only | 0.72 | 41 | 8.4 | 0.71 (0.66 to 0.75) |
| PV01, then fine-tuned on Singh Nagar | 0.73 | 45 | 12.0 | 0.73 (0.69 to 0.81) |

Every trained version roughly doubles F1; that is the firm result. The version that never saw
a local label already gets most of the way, so much of the gain comes from working at the right
pixel size with a locally chosen threshold. Between the two versions that did see
local labels the difference is small (0.03 F1, better in three of five runs, and a bootstrap
over test blocks puts its 95% interval at -0.02 to 0.08). Where fine-tuning from PV01 does seem
to help is small installations, 12 of 24 found on average against 8 for Singh Nagar alone.
Half of small systems are still missed.

The first, single run suggested something else: that local labels mainly removed the dark-roof
false alarms. Over five runs that did not hold, which is why the seeds were added. One more
pattern did hold: water heaters start to appear as false positives as the models get better at
small panels (none for the zero-shot models, about 4 per run for the fine-tuned one, of 30 on
the site). The original hypothesis may yet matter for models good enough to find small systems.

Caveats: the thresholds rest on 6 or 7 installations per fold; the trained models' 2.4 m map
reaches clicks more easily than tight outlines (coarsening Roofpedia the same way raises it
only from 0.36 to 0.42); and one person made the census, the training labels and every check.

## 8. What follows

Off-the-shelf rooftop solar detectors are not usable for counting rooftop PV in Indian
neighbourhoods like this one. They miss most small systems, and their false alarms are the
ordinary Indian roof. A small model built for the right pixel size, with a threshold set on
local data, roughly doubles F1; a few dozen local installations add a little more, mostly on
small systems. None of this solves small systems, which are the bulk of what India is now
installing.

The census is itself a contribution: the author found no other open, human-verified rooftop PV
dataset for an Indian city.

Next steps, in order:

1. **A second labeller** for part of the site, to measure how much one person misses.
2. **A second site with satellite imagery**, ideally in north India, where water heaters
   are common, to test the original hypothesis properly and to see whether the trained
   models carry over.
3. **Feed the detections into the next stage of the programme:** estimating where rooftop
   generation sits on low-voltage feeders, where knowing which roofs carry panels matters
   more than the city-wide total.

## Data and credits

Imagery: "VJWD_FLOODS" (uploaded to OpenAerialMap by "Bhuvan deep work"), via
OpenAerialMap, contributors of Open Imagery Network, CC BY 4.0; resampled and cropped by
this project. Buildings: Overture Maps Foundation, ODbL. Models: NREL Panel-Segmentation;
Roofpedia (weights CC BY 4.0). Official figures: APCPDCL PM Surya Ghar report. Code,
labels and decision log: this repository; every methodological choice is recorded with
its reason in `DECISIONS.md`.
