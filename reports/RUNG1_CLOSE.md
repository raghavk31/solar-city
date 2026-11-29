# Rung one: close-out and hand-off to rung two

29 Nov 2026. Rung one (rooftop PV detection in Singh Nagar, Vijayawada) is shipped and closed.
This note says what it delivered, what rung two (inferring where rooftop generation sits on
low-voltage feeders) can take from it, and what rung two must not assume.

## What shipped

- Results page: https://solar-city-kappa.vercel.app
- Public repo: https://github.com/raghavk31/solar-city (code MIT, labels and text CC BY 4.0;
  labels at 40 m cell level only)
- `WRITEUP.md`, about 2,000 words, as a short paper
- `DECISIONS.md`, the methods log, from the first imagery search to the five-seed Level 5 run
- Learning track Levels 0 to 5 in `notebooks/learn/` (Level 6 not started; see below)

## The numbers that matter

| | Value | Source |
|---|---|---|
| Site | 1.52 sq km, 1,053 census cells of 40 m, drone mosaic flown Sept 2024 | WRITEUP s.2 |
| Census | 63 PV installations, 30 solar water heaters, 46 unsure objects | WRITEUP s.3 |
| Best zero-shot model, held-out | F1 0.36, finds 19 of 60 installations, 1 of 24 small | reports/level5/results.md |
| Trained on the site, mean of 5 seeds | F1 0.66 to 0.73 by arm; best arm finds 45 of 60, 12 of 24 small, precision 0.73 | reports/level5/seeds_summary.csv |
| Main false positives | dark or wet concrete roofs, sheet roofs; water heaters rare (0 at default for zero-shot, about 4 per run for the fine-tuned model) | WRITEUP s.5, s.7 |
| Official count | APCPDCL Ajit Singh Nagar section, 688 installations, 2,391 kW, as on 27 Nov 2026; not comparable with the census | reports/PHASE1_research.md |

Starting hypothesis (water heaters are the dominant false positive): not supported on this site
for off-the-shelf models. It reappears weakly for models good enough to find small systems.

## What rung two can use

1. **The census itself** (`data/labels/census_objects.csv`, private: one row per click, UTM 44N,
   with installation ids). The only human-verified rooftop PV locations we have for an Indian
   neighbourhood. Points, not outlines: no panel area and no capacity per installation.
2. **An error model for detector-based maps.** If rung two ever builds its PV layer from a
   detector rather than a census, these are the rates to carry as uncertainty: the trained model
   finds about 3 in 4 installations and about half of small ones, and about 1 in 4 of its
   detections is not PV. Off-the-shelf models find about 1 in 3. Both from one site.
3. **A rough bound on a human census.** The census missed at least 14 installations that models
   later found, so at most 63 of the 77 known installations were in it: human recall at
   0.06 m per pixel is at most about 0.82, and lower if both missed some. (Derived here from
   the WRITEUP figures; not reported as a measured recall anywhere else.)
4. **A capacity anchor, at section level only.** 2,391 kW over 688 installations is about
   3.5 kW per installation for the Ajit Singh Nagar section (my arithmetic on APCPDCL's figures).
   It covers the national-portal route only; utility-led (ULA) installations are probably
   missing. It cannot be applied to individual roofs.

## What rung two must not assume

- **That the PV layer is complete or current.** The imagery is from Sept 2024; installations
  have been added since, at an unknown rate here. Small systems are the most likely to be
  missing from any detector-based layer.
- **That capacity is known.** Nothing in rung one measures kW per roof.
- **That the network is known.** Rung one has no LT feeder, distribution transformer or
  section-boundary data. APCPDCL does not publish section boundaries, and its per-section
  record downloads may hold consumer personal data, so they were not opened. Finding a lawful
  source of network topology, or deciding to infer it, is rung two's first problem.
- **That one site generalises.** One neighbourhood, one flood-time drone mosaic, one labeller.

## Left open from rung one

- A second labeller on a sample of cells, to measure census recall properly (next step 1 in
  the WRITEUP).
- A second site on satellite imagery, ideally in north India, to test the water-heater
  hypothesis where heaters are common.
- Level 6 of the learning track (a remote-sensing foundation model as the backbone). Not
  started; it would also need more seeds than Level 5 to say anything, given the noise
  measured there.
- Timebox: rung one ran from 12 to 29 Nov 2026, past the 10 to 14 days set in the brief.
  The overrun went into the census (instead of a 300-roof sample) and the Level 5 checks.
