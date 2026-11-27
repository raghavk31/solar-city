# Solar City, rung one: can open models find rooftop solar in an Indian neighbourhood?

Two open rooftop solar detection models (NREL Panel-Segmentation and Roofpedia) were run,
unchanged, over drone imagery of Singh Nagar, Vijayawada (1.52 sq km), and scored against
a full human census of every rooftop PV installation on the site.

**Results page:** https://solar-city-kappa.vercel.app
**Short paper:** [WRITEUP.md](WRITEUP.md) · **Full results:** [reports/PHASE4_results.md](reports/PHASE4_results.md)
· **Every methodological choice, with reasons:** [DECISIONS.md](DECISIONS.md)

## Findings in brief
- The census found 63 PV installations, 30 solar water heaters and 46 unsure objects.
- At default settings no model finds more than 43% of the installations, and the best F1
  is 0.39. Choosing the threshold on half the site and scoring on the other half gives F1
  between 0.21 and 0.45, so tuning does not rescue them.
- Small installations (about four panels or fewer) are 24 of the 63, and the models find
  at most 12% of them.
- The false alarms are dark or stained concrete roofs, shadows, wet surfaces and sheet
  roofs, not solar water heaters. The hypothesis that water heaters would be the main
  false positive is not supported at this site.

## What is in the repo

| Path | What |
|---|---|
| `WRITEUP.md`, `reports/` | the paper, results, Phase 0 and Phase 1 research, agent logs |
| `DECISIONS.md` | dated log of every choice, failure and correction |
| `src/` | site preparation, model wrappers, evaluation (`evaluate.py`), human-check tools, site builder |
| `tests/` | tests for the evaluation code (synthetic data) |
| `tools/label/` | the static labelling pages used for the census and checks |
| `site/` | the published results page |
| `notebooks/learn/` | a learning track (Levels 0 to 4) on public data: tensors, a CNN from scratch, transfer learning, segmentation, object-level evaluation |
| `data/public_labels/` | the human labels, released at 40 m cell level (see below) |
| `data/census/` | the 1,053-cell census grid |

## Labels and privacy
The census records where rooftop solar sits on individual homes. To avoid pinpointing
households, labels are released only at the level of the 40 m census cells, as on the
results page:

- `installations.csv`: one row per census object (PV installation, water heater, unsure):
  its cell, the owner's tag for PV (typical, small, edge or blur, sheet roof) and whether
  each model run found it at its default threshold.
- `census_cells.csv`: counts per cell.
- `rooftop_sample_labels.csv`: the 300-rooftop random sample, with stratum, footprint area,
  cell and label, without building ids.
- `checked_detections.csv`: what each model detection that matched no census click really
  was, by cell.

Exact coordinates, the raw census clicks and building ids are kept out of this public
repo. Because of that, the scoring scripts in `src/` cannot be re-run from this repo
alone; the published numbers in `reports/eval/` are their outputs.

## Data sources and credits
- Imagery: "VJWD_FLOODS" by Bhuvan deep work, via OpenAerialMap, contributors of Open
  Imagery Network, CC BY 4.0; resampled and cropped by this project. Used with the
  uploader's permission. Not included in the repo.
- Building footprints: Overture Maps Foundation, ODbL.
- Models: NREL Panel-Segmentation; Roofpedia (weights CC BY 4.0). Weights not included.
- Official figures: APCPDCL PM Surya Ghar report.
- Learning track data: Jiang et al. 2021, PV01, CC BY 4.0 (doi 10.5281/zenodo.5171712), not
  included.

## Licence
Code: MIT (`LICENSE`). Labels in `data/public_labels/`, text and figures: CC BY 4.0
(`LICENSE-data`). Third-party data keeps its own licence.

Raghav Kohli, 2026.
