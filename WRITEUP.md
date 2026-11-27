# Can open rooftop solar detectors see Indian rooftops?

A full-census test in Singh Nagar, Vijayawada

Raghav Kohli, November 2026. Draft.

## 1. Problem

India is adding rooftop solar quickly, mostly in small residential systems of 1 to 3 kW.
Distribution companies record these systems through net-metering applications, but they
know little about where the panels sit on the low-voltage network, and nothing at all
about systems installed outside the subsidy and metering process. Mapping rooftop solar
from aerial imagery is the obvious way to fill that gap, and there are open models built
for exactly this. They were trained almost entirely on American, European and Chinese
imagery.

This study asks a narrow question: if you take those models off the shelf and run them,
unchanged, over one Indian neighbourhood, how much of the rooftop solar do they find, and
what do they get wrong? The study set out with one hypothesis. India has a large installed
base of solar water heaters, flat-plate collectors that sit on the same roofs and look
somewhat like panels from above, so they were expected to be the main false positive.

## 2. Data

**Imagery.** The original plan was a Delhi neighbourhood. No free imagery of Delhi at 0.5 m
per pixel or better turned out to exist under a licence that allows machine learning and
publication (OpenAerialMap has no Delhi coverage, Mapbox and Esri terms rule it out, and
Cartosat-3 at 0.45 m is sold through NSIL). The study therefore moved to the best free
alternative: a drone mosaic of the Singh Nagar area of Vijayawada, Andhra Pradesh, uploaded
to OpenAerialMap under CC BY 4.0. It was flown during the September 2024 floods, has a
pixel size of about 0.03 m, and covers 1.52 sq km of dense mixed housing: a former slum
settlement, a colony beside the drain and a resettlement colony.

**Buildings.** Overture Maps building footprints (ODbL), 4,144 of them wholly inside the
imagery. They sat up to about 5 m off the drone mosaic, so they were shifted block by block
using an edge-matching method, without changing their shape.

**Official count.** APCPDCL, the local distribution company, publishes PM Surya Ghar
installations by electrical section. The Ajit Singh Nagar section shows 688 installations
and 2,391 kW as on 27 November 2026. That section's boundary is not published and only
partly overlaps the imagery, and the figure is cumulative to today while the imagery is
from 2024. The two numbers cannot be compared, and this study does not try to.

## 3. Method

**Ground truth.** A first attempt labelled a random sample of 300 rooftops. It found PV on
only 2 of 283 usable roofs, which is too few to measure recall. Rooftop solar is rare on
Indian roofs, so random sampling will always be thin. The study switched to a full census:
the site was cut into 1,053 cells of 40 by 40 m, each viewed at 0.06 m per pixel, and the
author clicked on every PV array and every water heater, marking each cell as finished,
including empty ones. It was done before any model output had been seen. Some
installations got one click per panel group rather than one per installation, so nearby
clicks were grouped afterwards: every cluster of clicks within 3.5 m was shown to the
author, who decided whether it was one installation or several, with a second round for
installations up to 8 m apart. The census found **63 PV installations, 30 solar water
heaters and 46 objects marked unsure**.

**Models.** Two open models with published weights were run unchanged:

- NREL Panel-Segmentation (v1.0.0), run at 0.57 m per pixel, the scale its code implies,
  and also at 0.30 m.
- Roofpedia's solar model, run at 0.30 m, its intended scale, and also at 0.57 m, each
  both before and after its own clean-up step, which deletes small shapes.

A third model, DeepSolar, was dropped because it needs Python 3.7 and TensorFlow 1.x and
could not be set up within a day. Images were made from the full-resolution mosaic by
averaging, cut into overlapping tiles, and the predictions merged into one probability map
per run. Nothing was trained or tuned on the study area.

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
its default setting, and none combines that with useful precision. Lowering NREL's
threshold (0.57 m run) to 0.2 gives recall 0.41 at precision 0.19. Roofpedia's
clean-up step makes it precise and nearly blind. At 0.57 m Roofpedia finds nothing.

Tuning does not help. With the threshold chosen on one half of the site and scored on the
other, F1 stays between 0.21 and 0.45, and the chosen threshold swings widely between
halves (for Roofpedia raw, 0.85 on one and 0.45 on the other). There is no better
operating point waiting to be found.

## 5. Failure analysis

**What the models mistake for panels.** Of the 216 unmatched detections the author
checked, 125 were dark or stained concrete roofs, shadows or wet surfaces, and 56 were
metal or sheet roofs. Tarpaulins (6) and vegetation or bare ground (5) were minor. Only
**one** was a water heater, and it was one the census had not marked. Of the 30 water
heaters in the census, no run detected any at its default threshold, and none more than
one at any threshold tested.

So the starting hypothesis is not supported here. The models do not confuse solar water
heaters with PV on these roofs. They confuse dark, weathered flat concrete, which is the
standard Indian roof, and corrugated sheet. Part of that is the imagery: it was flown
during a flood, and wet surfaces are dark. But dark concrete roofs are common in every
Indian city, flood or not.

**What the models miss.** The author tagged every census click by its most noticeable
feature, again without seeing model output, and each installation took the most common
tag among its clicks: 35 typical, 24 small (about four panels or fewer), 3 at a blurred or
smeared part of the mosaic, and 1 on a sheet roof. Nothing was tagged as shaded, dusty,
tilted or unusually coloured.

| Installation type | NREL 0.57 m | NREL 0.30 m | Roofpedia raw | Roofpedia clean-up |
|---|---|---|---|---|
| Typical (35) | 49% | 74% | 60% | 40% |
| Small (24) | 12% | 4% | 4% | 0% |
| Blurred (3) | 0% | 0% | 0% | 0% |

Small installations are more than a third of all installations on this site, and the
models almost never find them. That is the largest single cause of missed installations,
and the most India-specific one: residential systems here are smaller than the arrays the
models learned from. The blurred ones are an imagery fault, not a model fault; leaving
them out, the best run for recall (NREL at 0.30 m) finds 27 of 60. Even clear, typical
installations are found at most three times in four.

## 6. Limitations

- One neighbourhood of 1.52 sq km, with 63 PV installations. The numbers are indicative, and a
  second site would change them.
- The imagery is drone imagery flown during a flood and downsampled to 0.30 and 0.57 m.
  Real satellite imagery at those scales has different blur, viewing angles and colour,
  and may behave differently.
- The census was done by one person, who missed at least 8 installations that the models
  then found. Installations that both the person and the models missed are not counted anywhere, so
  true recall is probably a little lower than reported.
- Water heaters are uncommon in this neighbourhood (30, against 63 PV installations). The
  water-heater hypothesis may still hold in north Indian cities, where they are more
  common, or on satellite imagery. This site cannot answer that.
- The official count cannot be compared with the census, for the reasons in section 2.
- Deciding where one installation ends and the next begins took judgement. Clicks were
  grouped by the author after the census; a different reading of a few crowded roofs
  would move the installation count by a few.
- Matching uses a 1.5 m buffer around each click; a tighter buffer would lower all scores
  slightly.

## 7. What follows

The practical conclusion is that off-the-shelf rooftop solar detectors are not usable for
counting rooftop PV in Indian neighbourhoods like this one without local data. They miss
most small systems, and their false alarms are the ordinary Indian roof.

The census made here is itself a small contribution: as far as the author could find,
there is no open, human-verified rooftop PV dataset for an Indian city. With the imagery
licence confirmed, it can be released with the crops.

Next steps, in order:

1. **Adapt a model with local labels.** Fine-tune on part of the census and test on the
   rest, split by area, to see whether a few dozen local examples fix the small-array
   problem and the dark-roof false alarms. Training only begins now that these zero-shot
   numbers are fixed.
2. **A second site with satellite imagery**, ideally in north India, where water heaters
   are common, to test the original hypothesis properly.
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
