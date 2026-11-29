# DECISIONS

Every choice, with the reason. This becomes the methods section.

## 2026-11-12: study city is Delhi, not Bengaluru
Brief drafted for Bengaluru. Changed to Delhi at the start by the project owner.
Imagery licensing findings (Phase 0) are city-independent. Official-count sources
change: Delhi has several DISCOMs (BSES Rajdhani, BSES Yamuna, TPDDL, NDMC) and a
state solar policy, so Phase 1 sources are re-checked for Delhi.

## 2026-11-12: Phase 0 started, no imagery downloaded
Rule: no bulk download before the go/no-go on the Phase 0 report.

## 2026-11-12: Phase 0 findings
No verified free source meets resolution and licence bars. See reports/PHASE0.md.
OpenAerialMap API unreachable from the sandbox (egress allowlist), so Delhi coverage
is unchecked. Not retried.

## 2026-11-12: learning track proposed, pending confirmation
Training stays banned on Delhi data until zero-shot numbers are frozen. A separate
learning track on public non-Delhi datasets is proposed in CLAUDE.md section 5.

## 2026-11-12: programme named Solar City
The larger research programme is named Solar City for now. Repo renamed from
solar-census to solar-city. This repo is rung one of it. Name may change later.

## 2026-11-12: OpenAerialMap ruled out
API query returns 0 images over Delhi and the wider NCR. A South Asia control query
returns 1,019, so the result is real, not a query error. Details in reports/PHASE0.md.

## 2026-11-12: Mapbox Satellite ruled out
Product Terms (20 Oct 2026) s.1.5(ii) bars operating ML on the service, and s.2.8.1
bars distributing imagery as static images, so no gallery crops. Clauses quoted in
reports/PHASE0.md.

## 2026-11-12: Google Earth Engine ruled out; Open Buildings kept for later
Earth Engine terms allow non-commercial research, but the public catalog has no free
imagery at 0.5 m or finer over Delhi (SkySat public set is 0.8 m and 2014 to 2016).
Google Open Buildings v3 (CC BY 4.0 or ODbL, covers India) is noted as a candidate
for Phase 1 rooftop counts and Phase 2 sampling. Not adopted yet. Details in
reports/PHASE0.md.

## 2026-11-12: no paid imagery for now
Commercial 0.3 m archive imagery (Maxar/WorldView via resellers, Airbus Pleiades Neo)
would clear both bars at an estimated few hundred to about 1,000 USD for 5 to 10 sq km
(unquoted estimate). Project owner decided not to spend money on imagery at this stage.
USGS EarthExplorer also noted as no help: free sub-metre data is US only, global
sub-metre data is declassified 1960s to 1980s film. Checked from known catalogue,
not re-verified on the live site.
Remaining route: NRSC/NSIL email for research terms. If that fails or is priced,
run the fallback in CLAUDE.md section 8.

## 2026-11-12: free routes being pursued
1. NRSC/NSIL email (reports/nrsc_email_draft.md).
2. Academic partner at IIT Delhi for Cartosat-3 access (reports/iitd_email_draft.md).
3. Non-Delhi OpenAerialMap imagery as a fallback study site. India-wide OAM scan found
   urban candidates: Kochi/Ernakulam DigitalGlobe 0.5 m (2018, CC-BY per OAM metadata,
   to verify at source), Vijayawada Singh Nagar drone 3 to 5 cm (2024 to 2025, CC-BY),
   Raichur drone (2024 to 2025, CC-BY). Not adopted yet. Switching city would weaken the
   water-heater hypothesis, which is strongest in north India and Bengaluru.

## 2026-11-12: emails sent
NRSC/NSIL and IIT Delhi (Prof. Saharia) emails sent by the project owner. Awaiting replies.

## 2026-11-13: NSIL reply, Cartosat-3 priced for independent use
NSIL shared a price catalogue. Research discount is for government entities only;
licence terms reported acceptable; minimum order and delivery time not stated.
Under the 2026-11-12 "no paid imagery" decision, the direct NSIL route fails for now.
The IIT Delhi route is now the main path, since a government institution qualifies
for the discount. Prices and licence wording to be recorded in reports/PHASE0.md.

## 2026-11-13: not buying Cartosat-3 for now
NSIL catalogue prices (reports/PHASE0.md) are low: Cartosat-3 0.45 m pan-sharpened is
Rs 2,400 per 10 x 10 km scene. 1 m imagery was considered and rejected: a 2 to 3 kW
array is about 4 x 4 pixels at 1 m, below what the off-the-shelf models were trained on
and too small to separate PV from solar water heaters or to label by eye.
Project owner chose not to buy at this stage. The 2026-11-12 "no paid imagery"
decision stands. Main route is IIT Delhi (government entity, free access). Buying the
0.45 m scene remains the fallback if that route fails.

## 2026-11-13: NSIL follow-up sent
Project owner emailed NSIL asking for one Cartosat-3 0.45 m pan-sharpened 10 x 10 km
scene over north/northwest Delhi free of charge or at a research concession, plus
archive availability, minimum order, delivery time and licence terms in writing.
Draft in reports/nsil_followup_email_draft.md. Awaiting reply. Also awaiting IIT Delhi.

## 2026-11-26: free Cartosat-3 route closed
Project owner reports the Cartosat-3 data will not come through (IIT Delhi / NSIL free
route). Paid NSIL scene (Rs 2,400) not chosen as of this date. Re-checked OpenAerialMap
over Vijayawada as a possible substitute site: 5 drone images, Singh Nagar, about
2 x 1.5 km, GSD 3 to 5 cm, Sept 2024 and Apr 2025, licence CC-BY 4.0 per OAM metadata
(to verify at source). Next step pending the owner's choice of route.

## 2026-11-27: free route only; Vijayawada is the candidate study site
Project owner chose to stay on free imagery. Eyeball check of random high-zoom patches
(scratch, not kept in the repo):
- Vijayawada, Singh Nagar (OAM, drone, 3 to 5 cm, CC-BY 4.0, flown during the Sept 2024
  floods; the "2025-04-22" OAM date on one mosaic looks like an upload date, since it also
  shows floodwater): PV visible in 3 of 16 patches, about 5 arrays in about 0.085 sq km.
  Many blue tarpaulins, water tanks and dish antennas. No clear solar water heater seen yet.
- Imphal, Lamphelpat (OAM, drone, 0.15 m, Aug 2025, CC-BY 4.0): about half the patches are
  wetland or fields; roofs mostly sloped corrugated tin; 2 arrays in 18 patches.
- Kochi (OAM, DigitalGlobe 0.5 m, 2018, CC-BY 4.0): no panel identifiable at all.
Vijayawada is the best free site. Not yet formally adopted: Delhi is replaced as the study
site only once the owner confirms. Imphal is a possible second site.
Consequence if adopted: the water-heater hypothesis becomes a question rather than the
expected headline, and the official-count comparison moves to APCPDCL figures.

## 2026-11-27: learning track confirmed and started
Owner confirmed the split. The learning track (notebooks/learn/) never sees study-site
imagery or labels (Vijayawada, or Delhi if that returns) until zero-shot numbers are frozen
in reports/. Level 5 is the first level allowed to touch them.

## 2026-11-27: learning-track dataset is Jiang et al. 2021, PV01
"Multi-resolution dataset for photovoltaic panel segmentation from satellite and aerial
imagery", Zenodo, DOI 10.5281/zenodo.5171712, licence CC-BY 4.0 (checked on the Zenodo
record 2026-11-27). PV01 subset only: 0.1 m drone imagery, 645 tiles of 256 x 256 px with
masks (Brick 138, FlatConcrete 413, SteelTile 94). One 108 MB zip. Chosen over Bradbury
2016 and BDAPPV because it is small, single-file, has masks for Level 3, and includes flat
concrete roofs, the closest match to Indian roofs among the three.
Stored in data/public/ (gitignored; re-download from the DOI).

## 2026-11-27: Python environment
Project venv at .venv (uv, Python 3.11), separate from the system Python. PyTorch with
CUDA 12.4 wheels, since the machine has an RTX 2060. Levels 0 and 1 still run on CPU.
DeepSolar will need its own environment later.

## 2026-11-27: study site is Vijayawada (Singh Nagar), replacing Delhi
Owner confirmed. Imagery: OpenAerialMap drone mosaics over Singh Nagar, CC-BY 4.0, flown
during the Sept 2024 floods (VJWD_FLOODS by Bhuvan; vja-floods-2024-singhnagar by Vayukah
Drones). Licence to be verified at source before publishing crops. Delhi returns only if
Cartosat-3 data arrives. Consequences: the water-heater hypothesis is tested, not assumed;
the official-count comparison uses Andhra Pradesh (APCPDCL) figures at whatever
granularity they exist; imagery is downsampled to about 0.3 m before running models.

## 2026-11-27: Phase 1 research findings (reports/PHASE1_research.md)
- Licence: OAM terms place uploads under CC BY 4.0, attribution "contributors of Open
  Imagery Network"; copyright stays with the uploader and OAM gives no warranty of title.
  "Bhuvan" on VJWD_FLOODS is an individual OAM account (personal contact), not NRSC.
  Attribution string fixed in the report, section 1.3. Crops are not published until the
  owner decides whether to confirm rights with the uploader.
- Capture date: VJWD_FLOODS carries a placeholder date (upload day). Recorded as "during
  the Sept 2024 Vijayawada floods, inferred from visible floodwater; exact date unknown".
- Official count: APCPDCL publishes PM Surya Ghar installations by electrical section.
  Finest relevant unit: SEC-AJITSINGHNAGAR, 688 installations, 2,391 kW, data as on
  27-Nov-2026 (verified by the coordinator on the live page). Section boundaries are not
  published and do not match the imagery footprint, so the comparison is indicative only;
  the section-to-footprint match is name-based. The report appears to exclude the SC/ST
  free-solar (ULA) scheme. The imagery predates most of these installations (PM Surya Ghar
  began Feb 2024; imagery Sept 2024), which also limits the comparison.
- Water heaters: no Vijayawada or AP figure found; national household use is low. The
  water-heater hypothesis is weak at this site and is reported as a question.

## 2026-11-27: site data, building footprints and labelling sample
Full log: reports/agent_data_pipeline.md. Code: src/prepare_site.py, src/align_footprints.py,
src/estimate_offset.py.
- Mosaic VJWD_FLOODS: EPSG:4326, RGB uint8, pixel about 0.028 m, validity from the
  internal mask, 1.52 sq km valid in two pieces. 0.3 m copy (UTM 44N, average resampling)
  made for the models. The Vayukah mosaic overlaps by only 0.125 sq km; main mosaic used.
- Footprints: Overture Maps buildings, release 2026-11-18.0, ODbL-1.0; 4,144 wholly inside
  valid imagery (OSM 3,369, Google Open Buildings 623, Microsoft 152).
- Sample: 300 + 100 reserve, seed 42, terciles of footprint area (cuts 67.4 and 117.5 m2).
  Area is a proxy for housing type, not a measure of it.
- Footprints were offset from the mosaic by up to about 5 m, varying by block. Measured by
  edge-strength cross-correlation; applied as a block-wise, bilinearly interpolated shift
  (median 0.74 m east, 3.62 m south). Edge score 115.05 to 141.63; no block got worse;
  443 buildings left unshifted where no reliable shift was found. Original geometry kept.
  Likely cause: the mosaic's georeferencing (the Vayukah mosaic needs no shift).
- Residual problem: about 1 in 5 checked crops still has no roof under the outline
  (demolished, bare ground, trees) or straddles two roofs. These get the X (wrong_target)
  key and are excluded from scoring; the 100 reserve rooftops replace them.

## 2026-11-27: detection models set up (Phase 3 prep); log in reports/agent_models.md
- NREL Panel-Segmentation v1.0.0 (March 2026 rewrite, PyTorch/MMDetection, not on PyPI;
  code and weights from git). Env .venv-nrel. Works on PV01 test tiles. Code implies Google
  zoom 18 imagery (about 0.5 m) at 640 px; v1 training data undocumented. Mounting-class
  output unreliable, so every detection is treated as "PV". Wrapper pads small inputs
  instead of upscaling them (upscaling missed 2 of 8 test tiles).
- Roofpedia, solar weights (CC BY 4.0; code README says MIT but no LICENSE file). Env
  .venv-roofpedia. Works. Expects zoom 19 (about 0.29 m here), 256 px tiles with 32 px
  context. Black edge padding inflates false positives; study tiles will be cut with real
  overlap instead.
- DeepSolar abandoned after about 20 minutes: TF 1.x needs Python 3.7 or older, which uv
  cannot provide on Windows; code is Python 2 era. Allowed by the brief.
- Weights (about 2 GB) stored outside the repo in D:\work\solar-city\external\.
- Roofpedia's New York sample-tile figures are kept out of git: imagery licence unknown.
Proposed defaults for the study run (owner may override): feed each model the pixel size
it was built for (NREL about 0.5 m, Roofpedia about 0.3 m), from the same mosaic; report
Roofpedia before and after its post-processing step, because that step deletes arrays
narrower than about 4.5 m, which is most Indian rooftop arrays.

## 2026-11-27: ground truth redesigned as a full census
The owner's first labelling pass of the random rooftop sample found only 3 PV roofs,
consistent with roughly 1 to 2 percent prevalence (APCPDCL section figure 688 / 35,938).
Recall cannot be measured on 3 positives. Design now:
1. Full visual census of the site by the owner (tools/label/census.html): every 40 m cell
   viewed at 0.06 m/px, one click per PV array and per water heater, every cell marked
   finished. Gives the complete set of arrays for recall.
2. Model detections not in the census are checked yes/no by the owner afterwards, for
   precision.
3. The random rooftop sample is kept for prevalence and for the per-roof false-positive
   rate and lookalike counts.
The census is done before the owner sees any model output (blind). Model runs write only
to data/model_outputs/ (gitignored) and no study-site figures are made until then.
Delhi was reconsidered and rejected again: still no free imagery (OAM rechecked, 0), and
its per-customer PV rate looks lower, not higher (TPDDL about 10,466 systems for roughly
2 million customers; customer total from memory, unverified).

## 2026-11-27: random rooftop sample labelled (owner)
data/labels/labels_raghav_2026-11-27.csv: 300 main-sample rooftops, labelled by the owner.
no_pv 280, wrong_target 17, pv 2, water_heater 1, both 0; no reserve rooftops used.
PV on 2 of 283 valid roofs (0.7 percent; with so few positives the uncertainty is wide,
roughly 0.1 to 2.5 percent). All three positives are in the large-footprint tercile.
wrong_target rate 5.7 percent, lower than the crop check suggested.

## 2026-11-27: Phase 3 study run done (zero-shot, weights unchanged)
Details and counts: reports/agent_models.md, final section. Outputs only in
data/model_outputs/ (gitignored); no study-site figures made, to keep the census blind.
- NREL primary at 0.5725 m (Google zoom 18 at 16.53 N); Roofpedia primary at 0.30 m
  (true zoom 19 here is 0.286 m; existing 0.30 m copy reused). Secondary runs swap the
  two pixel sizes. Both from the full-resolution mosaic, average resampling.
- Overlapping tiles (NREL 640 px keeping the central 512; Roofpedia 320 keeping 256),
  merged into one probability raster per run, plus mask and polygons.
- Roofpedia kept before and after its post-processing step.
- Default thresholds: NREL 0.35, Roofpedia 0.5. Raw probability rasters kept for sweeps;
  sweeps re-run the merge, since objects merge differently at other thresholds.
- Detections are in mosaic coordinates; match to footprints via buildings_aligned.geojson.
- Fix logged: numpy 2.x broke Roofpedia's torch build; pinned numpy 1.26.4.

## 2026-11-27: census finished; check set prepared
Owner's census (data/labels/census_raghav_2026-11-27.csv): all 1,053 cells done; 105 PV
arrays, 33 water heaters, 50 unsure.
Detections matching no census click need a human check. At threshold 0.1 that was 3,052
items, too many. Reference thresholds (start of each sweep) set per run: NREL 0.5725 m at
0.2, NREL 0.30 m at 0.35 (its default), all Roofpedia variants at 0.3. Result: 241
unmatched detections, merged across runs into 216 items (data/verify/items.csv).
Below these thresholds, precision is reported only as a lower bound.
Level 3 and Level 4 notebooks done; Level 4 found two evaluate.py bugs (sub-pixel buffer,
F1 with no detections), fixed with regression tests.

## 2026-11-27: first Phase 4 results (reports/PHASE4_results.md)
Owner's check of 216 unmatched detections done; mapped to each run with src/verify.py.
Sweeps in reports/eval/. At default thresholds no run exceeds F1 0.39; recall at most 0.41
(NREL 0.30 m), 0.49 at NREL's lowest checked threshold. Water heaters are not the dominant
false positive here: at most one per run, against dark or stained roofs, shadows and wet
surfaces (largest group) and metal or sheet roofs. The headline hypothesis is reported as
not supported at this site, with the caveats in the results file.
Best-F1 thresholds were picked in-sample; a held-out split by cells is still to do.

## 2026-11-27: false-negative taxonomy
Owner tagged all 105 census arrays blind to model output: typical 65, small 28, edge or
blur 11, sheet roof 1. Small arrays are almost never detected (0 to 11 percent by run);
typical arrays at best 65 percent (NREL 0.30 m). Edge or blur arrays (mosaic smearing,
0 detected) will be excluded from headline recall and reported separately, because they
reflect the imagery, not the models.

## 2026-11-27: held-out check, write-up draft, uploader email draft
- Held-out thresholds (checkerboard of 160 m blocks, tuned on one half, scored on the
  other): F1 0.24 to 0.40; chosen thresholds unstable between halves. Defaults kept as the
  headline operating points.
- WRITEUP.md drafted (about 1,600 words of prose plus tables), numbers only from
  reports/PHASE4_results.md and reports/eval/.
- reports/uploader_email_draft.md: asks the "Bhuvan deep work" uploader to confirm rights
  (including crops), preferred credit and the capture date. Image crops stay unpublished
  until a reply.
- Phase 6 page being built locally in site/; no deployment without the owner's go.

## 2026-11-27: uploader permission received
The owner asked the "Bhuvan deep work" uploader of VJWD_FLOODS. Reply (as reported by the
owner): they are fine with the imagery being used, credit not required. The project will
still credit them and OpenAerialMap per CC BY 4.0. Image crops may now be published in the
gallery and with the released labels. Capture date not yet confirmed by the uploader;
still recorded as "Sept 2024 floods, inferred". The owner should keep the reply email on
file.

## 2026-11-27: census clicks are panel groups, not installations
Checking the site gallery showed near-identical crops. The owner confirms some arrays got
one click per panel group. 105 PV clicks form 65 groups at 2.5 m (20 multi-click groups);
water heaters 33 clicks / 31 groups; unsure 50 / 45. Recall was being counted per click,
which over-weights large arrays. Fix: clicks of a type chained within 3.5 m are proposed as
candidate groups (28 multi-click groups), the owner decides for each whether it is one
installation or several (tools/label/groups.html, src/groups.py), and recall is recounted
per installation. Results, write-up and site marked provisional until then; nothing
published. Lesson: validate a new label file for duplicates before scoring on it.

## 2026-11-27: results recounted per installation
Owner's grouping answers (data/labels/groups_raghav_2026-11-27.csv): 26 one installation,
1 separate, 1 mixed. The mixed group g_005 (15 clicks, one roof, two panel blocks) was
split 1-7 / 8-15 by the coordinator from the crop (data/labels/groups_splits.csv); the
owner may correct it. Two "unsure" groups noted "no solar" stay excluded as unsure.
Result: 64 PV installations, 30 water heaters, 46 unsure. Sweeps, held-out check and
recall by tag recomputed per installation (reports/PHASE4_results.md rewritten).
Conclusions unchanged; recall per installation is similar (best default 0.44), and small
installations are now 24 of 64.

## 2026-11-28: grouping round 2; final installation count 63
Round 1 linked clicks within 3.5 m, which missed large arrays clicked at both ends (seen
in the site gallery). Round 2 showed the owner 9 groups of installations within 8 m of
each other: 8 separate, 1 one installation. Final: 63 PV installations. All sweeps, the
held-out check (F1 0.21 to 0.45) and recall by tag re-run; PHASE4_results.md and
WRITEUP.md updated. Conclusions unchanged. Pipeline: groups.py apply (both answer
files), then groups.py apply2.

## 2026-11-28: results page published on Vercel (owner's go)
Project solar-city (team raghav-6207s-projects), static deploy of site/ only, production.
Live at https://solar-city-kappa.vercel.app (solar-city.vercel.app belongs to someone
else). Deployed from commit 80d04e2. `vercel link` wrote site/.env.local with an OIDC token;
it was deleted before deploying and site/.vercelignore now excludes .env*, .gitignore and
.vercel, so none of them are served (checked: 404). Repo link on the page is still a
placeholder until the repo is public.

## 2026-11-28: public GitHub repo
Owner's choices: public repo; labels at 40 m cell level only; CLAUDE.md and email drafts
excluded. src/export_public.py builds the public copy in ../solar-city-public with its own
git history (so withheld files never reach GitHub), writes data/public_labels/
(installations, census_cells, rooftop_sample_labels, checked_detections: no coordinates,
no building ids) and fails if any public CSV carries coordinate columns. Public commits use
the GitHub noreply address. Code MIT, labels and text CC BY 4.0.
https://github.com/raghavk31/solar-city. Results page now links to it.
To update the public repo: run export_public.py, then commit and push in ../solar-city-public.

## 2026-11-28: Level 5 (domain adaptation on the study site) started
Allowed now: zero-shot numbers are frozen in reports/PHASE4_results.md and reports/eval/
(not to be modified by Level 5). Design:
- Labels are clicks, not masks, so Level 5 trains a patch classifier (PV in patch or not)
  at 0.3 m per pixel, the zero-shot scale, and slides it over the test area to make a
  probability raster scored by src/evaluate.py against the same census.
- Strict spatial split: the checkerboard halves from src/heldout.py; train on one half,
  test on the other, then swap. No test-half pixel, click or check label is used in
  training or model selection (validation is carved from the training half).
- Hard negatives: checked false-positive detections (dark roofs, sheet roofs, tarpaulins)
  from the training half only.
- Arms: PV01-only (zero-shot), Vijayawada-only, PV01 then Vijayawada; ImageNet ResNet18.
- New detections that match no census click and were never checked count as false
  positives (precision is a lower bound), reported separately.
Outputs in notebooks/learn/level5_* and reports/level5/; nothing in reports/eval changes.

## 2026-11-28: Level 5 results and two robustness checks
Level 5 ran (notebooks/learn/level5_domain_adaptation.ipynb, reports/level5/results.md).
Combined test F1: fine-tuned (PV01 then Vijayawada) 0.682, PV01 only 0.603, Vijayawada only
0.598, best zero-shot 0.363. Two checks (src/level5_checks.py):
- Five of six validation thresholds sat at the top of the 0.05 to 0.95 sweep. Extending it to
  0.999 leaves the fine-tuned model unchanged, raises PV01 only to 0.667 and lowers Vijayawada
  only to 0.581. The headline table keeps the original range; the check is reported beside it.
- The trained models' map has 2.4 m pixels. Coarsening the zero-shot maps to 2.4 m changes F1
  from 0.261 to 0.247 (NREL) and 0.363 to 0.423 (Roofpedia). Coarsening explains a small part
  of the gap. The check also showed that object-level scoring does not penalise huge objects
  (a coarsened map at threshold 0.05 merges into site-sized blobs with recall 1.0), so
  threshold sweeps keep starting at each run's reference threshold.
Unchecked new detections (11 to 28 per trained model) still need the owner's check;
trained-model precision is a lower bound until then.

## 2026-11-28: owner check of the Level 5 models' new detections
The trained models' detections that match no census click and no checked item (65 across
three arms and two folds, at the lower of each model's two thresholds) were merged within
3 m into 49 items (data/verify/level5_items.csv, crops in data/verify/crops_level5/) for the
owner to check in tools/label/verify.html?set=level5, which keeps its own browser storage and
exports verify_items_level5_<name>_<date>.csv. src/level5_verify.py rescore then scores the
test halves with those checks (reports/level5/results_checked.csv). The checks are read only
when re-scoring (level5_data.load_labels(include_level5=True)); training and the committed
notebook never see them. The items file has coordinates and is excluded from the public export.
Owner's check done (verify_items_level5_raghav_2026-11-28.csv, 49 items: 6 PV, 3 unsure, 40 not
PV). Re-scored combined F1: fine-tuned 0.744 (precision 0.816), PV01 only 0.660, Vijayawada only
0.655, best zero-shot 0.363. reports/level5/results.md updated; the original table is kept above
the checked one.

## 2026-11-29: Level 5 repeated over five seeds (src/level5_seeds.py)
Why: the Level 5 comparison rested on one training run per arm, and a second seed moved test F1
by up to 0.12, more than the gap between two of the arms. Design, fixed before any result:
- Seeds 0 to 4. Only the training randomness changes (head initialisation, batch order,
  rotations and flips); split, patch sets (seed 0), steps, learning rates and threshold rule are
  as in the notebook. The fine-tuned arm of seed s starts from the PV01 model of seed s (in the
  notebook, the seed 1 rerun reused the seed 0 PV01 model; here PV01 varies too).
- Seed 0 is retrained and must reproduce the committed numbers (a determinism check).
- Headline: mean, standard deviation and range of combined test F1 per arm over the five seeds,
  thresholds from the original range; the extended range reported beside it. Also: in how many
  seeds the fine-tuned arm beats each other arm.
- New detections from seeds 1 to 4 that match no census click and no checked item go to the
  owner (tools/label/verify.html?set=level5seeds) before scoring. The checks are read only when
  scoring, never in training or threshold choice. Items file has coordinates: excluded from git
  crops and from the public export.
Result (owner checked all 87 new places: no PV; 29 vegetation, 28 dark, 15 sheet, 8 unsure,
6 tarpaulin, 1 water heater). Seed 0 reproduced exactly. Mean combined F1 over 5 seeds: PV01 only
0.664 (SD 0.041), Vijayawada only 0.705 (0.037), fine-tuned 0.734 (0.047). Fine-tuned beats PV01
only in 5 of 5 seeds, Vijayawada only in 3 of 5; block bootstrap 95% interval of the difference
-0.001 to 0.142 and -0.021 to 0.081. Small installations found: 6.4, 8.4, 12.0 of 24.
The seed 0 readings that local labels mainly bought precision and that the fine-tuned model
flags no dark roofs do not hold over five seeds; WRITEUP section 7, the site and
reports/level5/results.md now report the five-seed means. New: water-heater false positives rise
with the trained models (1.4, 2.4, 4.2 per run; zero-shot 0 at default thresholds).

## 2026-11-29: five-seed Level 5 published (owner's go)
Results page redeployed to https://solar-city-kappa.vercel.app (production, site/ only; .env*,
.gitignore and .vercel checked 404). Public repo updated through export_public.py (commit 80d71a3):
first public release of the Level 5 notebook, scripts and reports. Checked before pushing: no
coordinate columns or values in the Level 5 files; both Level 5 check-item files and label files
excluded.

## 2026-11-29: overlapping checks from the two Level 5 rounds
One seed 0 detection (fine-tuned, fold A) was excluded as unsure after the first check; a larger
overlapping place from the second round, labelled vegetation, now covers most of its pixels, so
inherit_verify gives it that label and seed 0's fine-tuned F1 goes from 0.744 to 0.737. Kept as
is: the rule (majority of pixels) is the one used everywhere, both labels are the owner's, and
it moves one object. Noted in the notebook and reports/level5/results.md.

## 2026-11-29: rung one closed
reports/RUNG1_CLOSE.md records what shipped, the final numbers, what rung two can use (the census,
an error model for detector-based PV layers, a derived upper bound of about 0.82 on the human
census's recall, a section-level 3.5 kW per installation anchor) and what it must not assume
(complete or current PV layer, known capacity, known network, one site generalising). Open items:
second labeller, second site, Level 6. Rung one ran 12 to 29 Nov, past the 10 to 14 day timebox;
the overrun went into the full census and the Level 5 checks.
