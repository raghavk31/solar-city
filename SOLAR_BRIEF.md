# Brief: rooftop solar detection over one Bengaluru ward

Working name: `solar-city`. Rename it.

## What this is

Run the open rooftop-solar detection stack over one ward of Bengaluru, compare what it finds against the official installation count, and characterise exactly where models trained on American and European roofs fail on Indian ones.

This is rung one of a longer research programme on making the low-tension distribution grid legible. It is not a product. It is a result, shipped as a page you can send someone.

## The result we are after

Two numbers and a gallery.

1. **Detected versus official.** How many rooftop PV systems the models find in the study area, against how many the official record says exist there.
2. **Precision and recall** of the detections against human-verified labels.
3. **A failure taxonomy** with images: what the models call solar that is not, and what they miss.

If detection works well, the output is an installation map at a resolution the utility does not have. If it works badly, the output is a documented account of why Global North models fail here. Both are publishable. The second is more interesting.

## Hard constraints

- **Timebox: 10 to 14 days, part-time.** If a phase runs long, cut scope rather than extend.
- **No training a new model.** Inference and evaluation only. Fine-tuning is out of scope for this round.
- **No fabricated results.** If a number cannot be obtained, the writeup says so. An estimated figure presented as measured destroys the whole point of the exercise.
- **Ground truth must be human-verified.** Labels produced by another model are not ground truth, and an evaluation built on them is meaningless. A model may propose candidate labels; a human confirms every one that counts.
- **Respect imagery licensing.** Do not scrape Google Maps, Google Earth or Bing tiles. Their terms prohibit bulk download and machine learning use. This is non-negotiable and there are legitimate alternatives below.
- Keep a `DECISIONS.md` recording every choice made and why, particularly around data sources. It becomes the methods section.

## Phase 0: imagery. Resolve this before writing any other code.

Everything depends on getting sub-metre imagery over Bengaluru under a licence that permits this use. A typical Indian residential array is 2 to 3 kW, roughly 15 to 20 square metres. At 0.5 m per pixel that is about 8 by 8 pixels, which is marginal. At 0.3 m per pixel it is workable. At 1 m per pixel it is hopeless, so Sentinel-2 at 10 m is not a candidate.

**Requirement: 0.5 m per pixel or better, ideally 0.3 m.**

Investigate in this order and report back before proceeding:

1. **Bhuvan / NRSC (ISRO).** India's national geoportal. Cartosat series imagery, public, and an Indian source for an Indian problem, which is also a better story. Check available resolution over Bengaluru and the terms for research use.
2. **Planet Labs Education and Research Program.** SkySat is around 0.5 m. They grant free access to researchers. Check eligibility for an independent researcher and the application turnaround, which may be too slow for this timebox.
3. **Mapbox Satellite.** Commercial API, good urban resolution, has explicit caching and usage terms. Read them properly.
4. **OpenAerialMap.** Open licence, patchy coverage. Check whether Bengaluru has anything usable.
5. **Esri World Imagery.** Check terms for programmatic access.

Deliverable for this phase: a short written comparison of what is actually available, at what resolution, under what licence, and a recommendation. **Stop and report before downloading anything at scale.**

If nothing clears both the resolution bar and the licence bar, say so. The fallback project is in the last section.

## Phase 1: study area and official counts

Pick one ward, or one contiguous group of wards, in Bengaluru. Criteria: dense enough to contain a meaningful number of installations, and covered by whatever imagery Phase 0 selected.

Then find the official count. Sources to check:
- The PM Surya Ghar national dashboard, and what geographic granularity it publishes
- BESCOM's own disclosures, tenders and annual reports
- Karnataka Electricity Regulatory Commission filings, which sometimes carry DISCOM-level rooftop figures
- Any state or city open data portal

**Expect this to be harder than it sounds and expect the granularity to be wrong.** Official numbers are likely published at district or DISCOM level, not ward level. If so, say what is available and either scale the study area up to match it or state clearly that the comparison is indicative rather than exact. Do not quietly interpolate a ward-level figure from a district one.

## Phase 2: ground truth

Build a minimal labelling workflow. A static page showing one image tile at a time with keyboard shortcuts for yes, no and unsure, writing to a JSON or CSV file, is enough. Do not build a labelling platform.

Target 200 to 300 rooftops, sampled so the set is not all from one neighbourhood type. Include a deliberate mix of apartment blocks, independent houses and informal or semi-formal construction.

Record for each: tile reference, coordinates, label, and a free-text note on anything unusual. The notes feed Phase 5.

## Phase 3: run the models

Try in this order, and timebox each to one day:

1. **NREL Panel-Segmentation.** `github.com/NREL/Panel-Segmentation`. Maintained, pip-installable, does detection plus metadata extraction. Most likely to just work.
2. **Roofpedia.** PyTorch, has pretrained weights for solar roof mapping.
3. **DeepSolar.** `github.com/wangzhecheng/DeepSolar`. Stanford's original. It is from 2018 and probably TensorFlow 1.x, so expect a dependency fight. **If it is not running within a day, abandon it** and note that in `DECISIONS.md`. Its presence in the comparison is nice, not necessary.

Run each over the full study area. Store raw outputs with enough metadata to trace any detection back to its tile.

## Phase 4: evaluation

Standard, and keep it simple. Precision, recall and F1 per model against the human labels. Report the detected count against the official count with an honest statement of what the comparison does and does not establish.

Include a confidence-threshold sweep, because the default threshold is tuned for American imagery and the right operating point here is probably different. That curve is itself a result.

## Phase 5: failure taxonomy

This is the most valuable part of the project, so give it real time.

Categorise every false positive and false negative, with cropped images. Hypothesised categories, to confirm or refute:

**False positives.** Solar thermal water heaters, which matter most: India has one of the world's largest installed bases of flat-plate collectors, they sit on exactly the same rooftops, and from above at this resolution they look very like PV. A model trained in California has effectively never seen one. Also: water tanks, blue tarpaulin, corrugated metal catching the sun, skylights, rooftop AC units.

**False negatives.** Small arrays below the effective resolution, panels under shade, heavy dust accumulation, unusual mounting angles, arrays on informal structures.

For each category, report how many instances and what fraction of total error it accounts for. If solar water heaters dominate the false positives, that is the headline finding of the project.

## Phase 6: ship

A single static page, deployed to Vercel, matching the restraint of permutationcity.vercel.app.

- The two headline numbers at the top
- A map with detections plotted, clickable to the underlying tile
- Precision and recall per model, and the threshold curve
- The failure gallery, grouped by category, with the water heaters prominent
- A short methods note and an honest limitations section
- Link to the repo

Also produce `WRITEUP.md`, roughly 1,500 to 2,000 words, structured as a short paper: problem, data, method, results, failure analysis, limitations, what follows. This doubles as the example of technical work that MIT CEE asks for in its application.

## What not to do

- Do not scrape prohibited imagery sources, whatever the workaround.
- Do not train or fine-tune anything this round.
- Do not build a labelling platform, a database layer or an API. Files on disk are fine.
- Do not generate synthetic ground truth.
- Do not extend past 14 days. Ship the partial result instead.
- Do not present an indicative comparison as an exact one.

## Definition of done

A public repo, a live URL, `WRITEUP.md`, `DECISIONS.md`, and the labelled dataset published alongside, licence permitting. If the labels can be released, release them: there is no open Indian rooftop PV ground-truth set, and that alone is a contribution.

## Fallback, if Phase 0 fails on licensing or resolution

Drop the map and the official-count comparison. Hand-collect 300 to 500 rooftop images from any source that permits it, run the same models, and publish the failure taxonomy alone. It is a shorter result and still makes the argument, because the solar-water-heater finding does not need geographic coverage to be true.
