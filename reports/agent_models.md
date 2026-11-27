# Phase 3 preparation: off-the-shelf model setup log

Date: 27 Nov 2026. Machine: Windows 11, RTX 2060 (6 GB, driver 532.09, CUDA 12.1), uv 0.11.19.
Scope: install each model, load its published weights, run it on public test tiles, write a
wrapper. Nothing was trained or fine-tuned, and no study imagery (Vijayawada) was touched.
The only images used were Jiang 2021 PV01 tiles (CC-BY 4.0) and the model authors' own
sample images.

Wall-clock time was about 11:40 to 17:30 IST, including one pause for an API rate limit and
a lot of waiting on large downloads and a shared GPU. Rough split: NREL 2.5 h, Roofpedia
2 h, DeepSolar 20 min, wrappers and this log the rest.

## Where things are

- Environments (repo root, both uv-created, Python 3.11.15): `.venv-nrel`, `.venv-roofpedia`.
  The existing `.venv` and the system Python were not touched. `.gitignore` already has
  `.venv-*/`, which covers both.
- Exact pins: `src/models/requirements-nrel.txt`, `src/models/requirements-roofpedia.txt`
  (each has the recreate command at the top).
- Weights and third-party code live outside the repo, in `D:\work\solar-city\external\`
  (about 2 GB), so they cannot be committed by accident. The wrappers read that path, or
  the `SOLAR_EXTERNAL` environment variable if set. Each folder has a `SOURCE.txt`.
- Wrappers: `src/models/nrel_infer.py`, `src/models/roofpedia_infer.py`, shared helpers in
  `src/models/common.py`, test-tile maker `src/models/prep_test_tiles.py`.
- Test tiles: `data/public/jiang2021/test_tiles_0.3m/` and `test_tiles_0.5m/` (8 tiles each,
  gitignored). Smoke-test outputs: `data/public/jiang2021/model_smoke/`.
- Figures: `reports/figures/models/` (one subfolder per run).

## Test tiles

Eight PV01 tiles (3 flat concrete, 3 brick, 2 steel tile), picked by panel-area fraction so
most have some roof around the panels. PV01 is 256 x 256 px at 0.1 m. They were area-averaged
(OpenCV INTER_AREA) to 0.3 m (85 x 85 px) and 0.5 m (51 x 51 px), with the masks resampled the
same way for overlays. These tiles are small: 85 px at 0.3 m covers only 25 m. That makes them
a fair check of "does it fire on panels" but a poor imitation of real study tiles, because
both models expect more context than that. PV01 has no tiles without panels, so false
positives were only checked on the NY sample (Roofpedia) and by eye.

## 1. NREL Panel-Segmentation

**What it is now.** The repo (github.com/NREL/Panel-Segmentation, now also under
NatLabRockies) was rewritten in v1.0.0 (24 March 2026). The old TensorFlow/Keras VGG16 U-Net
and the detecto mounting classifier were deprecated, and every model is now an MMDetection
RTMDet-Ins instance segmentation model in PyTorch. So there is no TensorFlow requirement any
more. Requirements from `pyproject.toml` at commit 4a029ce (28 Apr 2026): Python >= 3.10,
torch >= 1.9, mmdet 3.3.0, mmengine 0.10.7, and mmcv 2.1.0, which the README says to build
from source. The package also pulls in a lot that inference does not need (open3d, laspy,
cfgrib, rasterio, geopandas, folium and so on).

**Install.**
- `pip install panel-segmentation`: not possible, PyPI returns 404 for both
  `panel-segmentation` and `panel_segmentation`. It is source-only.
- `git clone` (with git-lfs 3.7.1) downloaded about 4 GB of LFS weights. Git then printed a
  checkout warning ending "retry with 'git restore --source=HEAD :/'" and `git status` showed
  the index out of step, probably a Windows path problem in the examples folder. The weights
  were fine: the sha256 of `panel_detection_model.pth` (b99123151b...) and
  `sol_searcher_model.pth` (2c71b0ecd5...) match their LFS object ids.
- I did not install the package itself, only what inference needs: torch 2.1.2+cu121,
  torchvision 0.16.2+cu121 (PyTorch index), mmcv 2.1.0 as a prebuilt Windows wheel from
  OpenMMLab (cu121/torch2.1.0, cp311; no source build needed), mmengine 0.10.7, mmdet 3.3.0,
  numpy 1.26.4, opencv-python-headless 4.11.0.86. Python 3.11 was chosen because it is the
  newest version with a prebuilt mmcv 2.1.0 wheel.
- Copied to `external/nrel_panel_segmentation/`: the configs and weights for
  `panel_detection` (870 MB) and `sol_searcher` (791 MB), the example image, and the MIT
  LICENSE.

**Weights load.** `init_detector(cfg)` and then `load_state_dict(ckpt["state_dict"])` load
with 0 missing and 0 unexpected keys. The checkpoint is from epoch 291 and also contains an
EMA copy (`ema_state_dict`). I use `state_dict`, as NREL's example notebook does.

**Smoke test on NREL's own image** (`sat_img.png`, 640 x 640, NREL campus): 4 instances
above 0.35, all `carport-fixed-tilt`, scores 0.84 to 0.88, which is right for that site. The
first inference took 947 s and the next one 6.9 s. The first call pays a one-off CUDA
warm-up, and another process was using the GPU at 99 % at the time. Expect the first tile
of every run to be slow.

**Channel order.** The config has the usual MMDetection setup (BGR mean/std,
`bgr_to_rgb=False`, and training images loaded as BGR by mmcv). NREL's notebook, however,
reads the image as RGB. Both gave the same 4 detections (0.88 vs 0.87 top score). The
wrapper defaults to BGR, which matches training, and `--channel-order rgb` copies the
notebook.

**What imagery it expects.**
- Training imagery: NREL does not document the dataset for the v1.0.0 model. The config's
  data root is an internal NREL path. The code's `generateSatelliteImage` defaults to Google
  Static Maps at zoom 18 and says "that's what's used for the original panel-segmentation
  models". Zoom 18 is 0.597 x cos(latitude) m/px: about 0.46 m at 40 N (most US sites) and
  0.57 m at Vijayawada (16.5 N). Training was on US imagery.
- Tile size: 640 x 640 RGB, the Google Static Maps maximum. The test pipeline resizes the
  long side to 640 keeping aspect ratio, then pads to 640 x 640 with grey (114).
- Normalisation: mean (103.53, 116.28, 123.675), std (57.375, 57.12, 58.395) on 0 to 255
  BGR. This is done inside the model, so feed plain uint8.
- Output: instances, each with a class, a score, a box and a full-image binary mask.
  `panel_detection` has 5 classes (carport-fixed-tilt, ground-dual-axis-tracker,
  ground-fixed-tilt, ground-single-axis-tracker, rooftop-fixed-tilt). `sol_searcher` has a
  single class, "panel".
- Thresholds: the model keeps instances with score >= 0.05 and binarises masks at 0.5.
  NREL's notebook uses 0.35 to decide what to show. The wrapper uses 0.35 as its default.

**The resize trap.** The shipped pipeline upsamples any tile smaller than 640 px. An 85 px
tile at 0.3 m becomes 0.04 m per pixel, which is far from training scale. By default the
wrapper therefore resamples to `--model-gsd` (default 0.5 m) and pads to 640 without
rescaling, so ground scale is preserved. `--stock-resize` keeps NREL's behaviour.

**Results on the 8 PV01 tiles at 0.3 m** (smoke test only, not an evaluation):

| mode | tiles flagged at 0.35 | notes |
|---|---|---|
| resample to 0.5 m, pad (default) | 8 / 8 | masks on the arrays, edges loose by 1 to 3 px |
| no resample (0.3 m), pad | 8 / 8 | tighter masks, separate rows split cleanly |
| stock resize (upsampled to 640) | 6 / 8 | misses a light grey steel-tile array and a brick-roof array |

Checked by eye in `reports/figures/models/nrel_m0.5/`, `nrel_m0.3/` and `nrel_stock/`:
masks sit on the panels, not on random roof. The class labels are not trustworthy here.
Rooftop arrays were called `ground-fixed-tilt` 8 times and `rooftop-fixed-tilt` 6 times at
0.5 m. For the study, treat any class as "PV" and keep the class only as a column.

**Wrapper:** `src/models/nrel_infer.py`, run with `.venv-nrel/Scripts/python.exe`. Speed
after warm-up was about 1.5 s per tile on the shared GPU.

## 2. Roofpedia

**Licence.**
- Code: the README says "Distributed under the MIT License. See LICENSE", but the repo has
  no LICENSE file and GitHub detects no licence (commit 757ae01, 22 Nov 2022). The intent is
  MIT, but strictly there is no licence text. Worth an email to the authors (Urban Analytics
  Lab, NUS) before redistributing their code. Running it is not the issue.
- Weights: figshare 10.6084/m9.figshare.19314422 v1, "Roofpedia Weights", CC BY 4.0. One zip,
  `Roofpedia weights NY.zip`, 1.2 GB, md5 1abd8458fbb21ba098dfd6c6f3252eb8 (verified). It
  contains `solar_demo.pth`, `green_demo.pth`, a NY building-footprint geojson and 3,102 NY
  sample tiles.
- `solar_demo.pth` sha256: 2fe90e45669f8e9c84e2af8743a19f363a52c31b74317f79e1c15ca3525c12c3,
  saved at epoch 57.

**Requirements.** `environment.yml` asks for conda, Python 3.8, unpinned pytorch,
cudatoolkit 10.2, mercantile 1.0.4, geopandas, webp and toml. I used uv with Python 3.11,
torch 2.1.2+cu121 and torchvision 0.16.2+cu121 (same wheels as the NREL env), numpy 1.26.4,
opencv-python-headless, pillow, tqdm, toml and mercantile. geopandas was left out: it is only
used for the building-footprint join, which needs OSM footprints and old geopandas syntax
(`sjoin(op=...)`, `{'init': 'epsg:3395'}`). That step is out of scope here.

**Failures, in order.**
1. Importing their `src.tiles` with mercantile 1.0.4 failed with `ImportError: cannot import
   name 'Sequence' from 'collections'` (removed in Python 3.10). Fixed by upgrading to
   mercantile 1.2.1, a dependency only.
2. Their `UNet` builds `resnet50(pretrained=True)`, which downloads ImageNet weights only for
   the checkpoint to overwrite them. The download failed with `URLError: [WinError 10054] An
   existing connection was forcibly closed by the remote host`. The repro script and the
   wrapper build the backbone with `pretrained=False`. The checkpoint then loads with strict
   key matching (after stripping the `module.` prefix from DataParallel), so every weight
   comes from Roofpedia.
3. A border artefact, described below.

**Reproduction on the authors' own sample.** Their unmodified `predict()` on a 4 x 4 block
of NY tiles ran on GPU in 119 s (mostly warm-up) and flagged 97 pixels on one tile.

**What imagery it expects.**
- Training imagery: slippy-map satellite tiles at zoom 19. The README suggests Mapbox through
  QGIS. Training covered 8 cities (US, Europe, Singapore). Zoom 19 is 0.2986 x cos(latitude)
  m/px: 0.226 m in New York, 0.286 m at Vijayawada. So 0.3 m study imagery is close to
  native.
- Tile size: 256 x 256, each padded with a 32 px border taken from the neighbouring tiles,
  so the network sees 320 x 320 and the centre 256 x 256 is kept. Sizes must be multiples
  of 32.
- Channels and normalisation: RGB (alpha dropped), scaled to 0 to 1, ImageNet mean
  (0.485, 0.456, 0.406) and std (0.229, 0.224, 0.225).
- Output: 2-class softmax per pixel. Roofpedia takes the argmax, which is the same as a
  0.5 threshold on the PV probability. Post-processing is a morphological open with a 15 px
  ellipse, then a close with a 10 px ellipse, then polygons joined to building footprints.
  At 0.3 m the 15 px opening removes anything narrower than about 4.5 m, so it will erase
  small single-row arrays. Keep both raw and post-processed numbers (the wrapper writes
  both).

**Border artefact.** My first wrapper copied Roofpedia's behaviour for a missing neighbour,
which is to fill the 32 px border with black. Tile 19/154413/197093 then gave 1,069 positive
pixels, against 0 from the original pipeline. The centre inputs were identical (max
difference 0.0). Feeding the original tensor with its border blacked out reproduced the
1,069, and a mirrored border gave 0. So black borders cause false positives at the edges.
Across all 3,102 NY tiles, 473 tiles were flagged with black borders and 174 with mirrored
borders. Mirroring is now the wrapper default, and with it the 16-tile block matches the
original within a few pixels (14 raw pixels against 97, both 0 after post-processing).

The catch, seen on PV01: a tile that is wall-to-wall panels, mirrored outwards, has no roof
context, and Roofpedia then predicts nothing. On the 85 px PV01 tiles, mirrored borders
flagged 5 of 8 and missed the three tiles where panels fill most of the frame. Black
borders flagged 7 of 8. Where there is roof around the array (brick, flat concrete with
margins, NY), the masks are clean and on the panels. See `reports/figures/models/roofpedia_reflect/`,
`roofpedia_black/` and `roofpedia_ny_sample/`. For the study tiles, which will be 256 px or
larger at 0.3 m and cut from a continuous mosaic, the best input is tiles cut with 32 px of
real overlap, or simply larger tiles. In both cases the border holds real roof and this
problem mostly goes away. This choice belongs in DECISIONS.md when the study run is set up.

**Wrapper:** `src/models/roofpedia_infer.py`, run with `.venv-roofpedia/Scripts/python.exe`.
Speed was about 0.05 s per 256 px tile after warm-up (3,102 NY tiles in 167 s).

## 3. DeepSolar (check only, about 20 minutes)

- Repo github.com/wangzhecheng/DeepSolar, MIT licence (LICENSE file present), last push
  March 2023. Inception-v3 classifier plus a CAM-based segmentation branch.
- The README says it was developed with Python 2.7. `requirements.txt` pins
  tensorflow==1.12.0, numpy 1.15.4, scikit-image 0.14.1, matplotlib 2.2.3, pandas 0.23.4.
- Weights are still downloadable (HTTP 200 on 27 Nov 2026):
  `s3-us-west-1.amazonaws.com/roofsolar/inception_classification.tar.gz` (362 MB) and
  `inception_segmentation.tar.gz` (13.8 MB), both dated June 2017. The ImageNet starting
  checkpoint is also still up, but is only needed for training.
- Blocker: TensorFlow 1.12 has Windows wheels for cp35 and cp36 only, and the last 1.x
  release (1.15.5) has cp36 and cp37. The oldest CPython that uv can provide on Windows is
  3.8. So no uv environment can install TF 1.x here.
- The code would also need porting even on TF 1.x: `test_segmentation.py` uses
  `tf.batch_matmul` (removed in TF 1.0) and Python 2 idioms (`map(...)[0]`). Running it
  would mean either a separate Python 3.6/3.7 (conda, or a WSL/Docker image) plus code fixes,
  or porting the inference scripts to `tf.compat.v1` with `tf_slim` on TF 2.x (Python 3.8 to
  3.10, CPU only on native Windows after TF 2.10). Either is a day or more.
- Expected input from the code: images resized to 299 x 299 RGB (skimage resize, so 0 to 1
  floats). Classification threshold 0.5, segmentation threshold 0.37 on a rescaled CAM. The
  imagery was Google Static Maps over the US. I did not verify the zoom level or pixel size
  within the timebox, so it is left open rather than guessed.
- Status: abandoned, as the brief allows. Nothing was downloaded or installed.

## Things to decide before the study run

- NREL `--model-gsd`: 0.5 m (closest to the zoom 18 training scale) or native 0.3 m. On
  PV01 both fired on every tile, and 0.3 m gave tighter masks. Picking one, or running both
  and reporting both, is a methods choice for DECISIONS.md.
- NREL model choice: `panel_detection` (5 mounting classes) or `sol_searcher` (1 class,
  built for area search). The wrapper supports both. Only `panel_detection` was run here.
  `sol_searcher` uses the same pipeline, so it should work, but it is untested.
- Roofpedia border handling: cut tiles with real overlap (see above).
- Roofpedia post-processing: report raw and post-processed results, since the 15 px opening
  erases small arrays.
- Neither wrapper has been run on anything at 0.3 m larger than 85 px. The windowing code
  for large tiles (NREL: 640 px windows with 64 px overlap; Roofpedia: 256 px blocks) runs
  but has not been checked on a real mosaic.

## Summary table

| model | status | env | expected pixel size | input tile size | licence |
|---|---|---|---|---|---|
| NREL Panel-Segmentation v1.0.0 (`panel_detection`, RTMDet-Ins) | works | `.venv-nrel` | about 0.46 to 0.57 m (Google zoom 18); also fires at 0.3 m | 640 x 640 (pad, do not upsample) | MIT (code and bundled weights) |
| Roofpedia (`solar_demo.pth`, U-Net ResNet-50) | works (border handling matters) | `.venv-roofpedia` | 0.23 to 0.29 m (zoom 19) | 256 x 256 plus 32 px context (320 x 320) | code: README says MIT, no LICENSE file; weights: CC BY 4.0 |
| DeepSolar (Inception-v3, TF 1.12) | abandoned | none | not verified (Google Static Maps, US) | 299 x 299 after resize | MIT |

## Phase 3 study run: Vijayawada (Singh Nagar), zero-shot

Run on 27 Nov 2026, 17:20 to 18:30 IST, after the coordinator cleared it. Both models were
used exactly as published: same weights, no training, no tuning, and no threshold chosen
from this imagery. The owner's human census is still to come, so this section gives only
counts and technical notes. No image or figure of the site was made, and every output is
under `data/model_outputs/`, which `.gitignore` already covers.

### Inputs

Both rasters are built from the full-resolution main mosaic (`vjwd_floods_main.tif`) with
GDAL average resampling, warped to UTM 44N (EPSG:32644), with the mosaic's internal mask
carried as alpha (a pixel is valid if more than half its area was valid). Both use the same
code, `prepare_site.step_downsample`, with only the output path and resolution changed.

| raster | pixel size | size (px) | valid area | used for |
|---|---|---|---|---|
| `data/raw/vijayawada/vjwd_0p30m.tif` (existing) | 0.30 m | 7,320 x 4,957 | 1.524 sq km | Roofpedia primary, NREL secondary |
| `data/model_outputs/inputs/vjwd_0p5725m.tif` (new, 265 s to build) | 0.5725 m | 3,836 x 2,598 | 1.526 sq km | NREL primary, Roofpedia secondary |

Pixel sizes:
- NREL: Google Static Maps zoom 18 at the mosaic's centre latitude (16.5294 N) is
  156543.034 / 2^18 x cos(16.5294 deg) = 0.5725 m/px. That value is used exactly.
- Roofpedia: zoom 19 here is 0.2862 m/px. I used the existing 0.30 m copy, which is in the
  coordinator's 0.29 to 0.30 m range and is about 5 percent coarser than true zoom 19.
- Secondary runs swap the two rasters: NREL at 0.30 m, Roofpedia at 0.5725 m.

### Tiling and merging (`src/models/study_tiles.py`)

- The raster is covered by a grid of "core" squares starting at its top-left pixel. Each
  tile is its core plus a margin of real neighbouring imagery on every side.

  | model | tile size | core | margin | stride |
  |---|---|---|---|---|
  | NREL | 640 px | 512 px | 64 px | 512 |
  | Roofpedia | 320 px | 256 px | 32 px | 256 |

  - NREL's 640 px is its native input, so nothing is resized or padded inside the model.
  - Roofpedia's 320 px is exactly its buffered input. The wrapper ran with
    `--border none`, so tiles went in whole.
- Nothing is padded inside the site. Past the raster edge, tiles are read with zeros, the
  same value the raster stores under its own nodata mask. Each tile's valid fraction is
  recorded in `tiles_index.csv`. Tiles whose core holds no valid pixel are skipped; all
  others are kept.
- Merging: every pixel takes the prediction of the one tile whose core contains it, so it
  was predicted with at least the margin of real context on all sides. Pixels outside the
  valid mask are set to nodata (-1) and never join a detection.
- Check: one full tile's core equals the merged raster exactly (max difference 0.0). All 127
  polygons of the NREL 0.30 m set have their centroid inside `data/site/footprint.geojson`.
- What "probability" means in the rasters:
  - NREL: at each pixel, the highest score of any instance whose mask covers it. All
    instances down to the model's own 0.05 floor are kept.
  - Roofpedia: the softmax PV probability.
- Detections are the 8-connected components of the thresholded mask. Each polygon carries:
  - `det_id`, `area_m2` (in UTM), `n_px`;
  - `score_max` and `score_mean` (from the probability raster);
  - `source_tiles`: the core tiles that supplied its pixels. Ids are `r<row>_c<col>` of the
    core's top-left pixel in that raster;
  - `min_tile_valid_frac`, and `touches_nodata` (the polygon is next to a nodata pixel).
- NREL's per-instance class, score and box, in tile pixels, stay in
  `<run>/tiles_out/detections.csv`. They can be placed on the site through
  `tiles_index.csv`, which gives each tile's origin.

### Default thresholds (not tuned)

- NREL: 0.35 instance score, the value in NREL's example notebook. Masks are binarised at
  0.5 inside the model, as its config sets.
- Roofpedia: 0.5 PV probability, which is Roofpedia's argmax of two classes.
- Roofpedia post-processing is its own `Roof_features` step: open with a 15 px ellipse, then
  close with a 10 px ellipse. Here it is applied once to the merged site mask rather than
  tile by tile, which avoids tile-edge effects; the operation is otherwise the same. Because
  the kernels are in pixels, the opening removes anything narrower than about 4.5 m at
  0.30 m and about 8.6 m at 0.5725 m.
- Threshold sweeps should start from the probability rasters by re-running the merge step
  with another `--thr`. Filtering polygons on `score_max` is not the same thing, because at
  a lower threshold neighbouring objects can merge.

### Versions and one failure

- NREL: `.venv-nrel`, unchanged (torch 2.1.2+cu121, mmcv 2.1.0, mmdet 3.3.0, mmengine
  0.10.7, numpy 1.26.4). Weights `panel_detection_model.pth`, sha256 b99123151b...
- Roofpedia: `.venv-roofpedia` (torch 2.1.2+cu121), weights `solar_demo.pth`, sha256
  2fe90e4566...
- For tiling and merging I added rasterio 1.4.4, geopandas 1.2.0, shapely 2.2.0 and pyproj
  3.7.2 to `.venv-roofpedia`, because the project `.venv` has no OpenCV and was not to be
  touched. `src/models/requirements-roofpedia.txt` is refreshed.
- The failure: that install pulled in numpy 2.4.6, and the first Roofpedia site run died
  with `RuntimeError: Numpy is not available` (torch 2.1 is built against numpy 1). Pinning
  numpy back to 1.26.4 fixed it, and the run was repeated from scratch.
- GPU: RTX 2060, shared with another process.

### Runtime

| run | tiles | edge tiles (valid fraction < 1) | inference | merge |
|---|---|---|---|---|
| NREL 0.5725 m (primary) | 34 | 29 | 60 s | 7 s |
| Roofpedia 0.30 m (primary) | 327 | 155 | 72 s | 19 s raw, 14 s post |
| NREL 0.30 m (secondary) | 98 | 70 | 105 s | 34 s |
| Roofpedia 0.5725 m (secondary) | 103 | 68 | 35 s | 5 s raw, 4 s post |

### Counts at the default thresholds

These are raw model outputs. None of them has been checked against labels or by eye, so
they say nothing about precision or recall. The valid area is 1.52 sq km.

Primary result sets:

| result set | pixel size | thr | detections | detected area | median / max object area | objects < 5 sq m | touching nodata |
|---|---|---|---|---|---|---|---|
| NREL | 0.5725 m | 0.35 | 49 | 5,220 sq m | 78.7 / 565.1 sq m | 0 | 1 |
| Roofpedia, before post-processing | 0.30 m | 0.5 | 55 | 1,027 sq m | 7.3 / 118.1 sq m | 26 | 0 |
| Roofpedia, after post-processing | 0.30 m | 0.5 | 11 | 560 sq m | 44.9 / 159.9 sq m | 0 | 0 |

Secondary result sets (each model at the other model's pixel size):

| result set | pixel size | thr | detections | detected area | median / max object area | objects < 5 sq m | touching nodata |
|---|---|---|---|---|---|---|---|
| NREL | 0.30 m | 0.35 | 127 | 6,376 sq m | 34.4 / 402.8 sq m | 2 | 0 |
| Roofpedia, before post-processing | 0.5725 m | 0.5 | 4 | 370 sq m | 43.6 / 267.8 sq m | 0 | 0 |
| Roofpedia, after post-processing | 0.5725 m | 0.5 | 1 | 99 sq m | 99.3 sq m | 0 | 0 |

Technical notes, with no claim about correctness:
- **Roofpedia** is almost never confident here. Over valid pixels at 0.30 m the median
  probability is 0.07, the 99th percentile 0.10 and the 99.9th percentile 0.12. Every
  detection comes from a tiny tail. Post-processing removes 44 of its 55 objects, including
  all 26 under 5 sq m.
- **NREL** fires much more. The 99.9th percentile of the score raster is 0.61 at 0.30 m and
  0.50 at 0.5725 m. At 0.30 m it finds 2.6 times as many objects as at its native 0.5725 m,
  and they are smaller.
- **Footprint offset:** the main mosaic sits about 4 m off the Overture footprints in the
  main piece (`reports/agent_data_pipeline.md`, section 8). Detections are in the mosaic's
  own coordinates, so matching them to buildings or label points needs
  `buildings_aligned.geojson` or the inverse shift.

### Output layout (`data/model_outputs/`, 391 MB)

```
inputs/vjwd_0p5725m.tif                  model input raster at the NREL scale
tiles/<model>_<res>/images/*.png         tiles exactly as fed to the model
tiles/<model>_<res>/tiles_index.csv      tile_id, core and tile origin (px), valid fractions
nrel_0p5725/       primary    tiles_out/, merged_thr0.35/
roofpedia_0p30/    primary    tiles_out/, merged_thr0.5_raw/, merged_thr0.5_post/
nrel_0p30/         secondary  tiles_out/, merged_thr0.35/
roofpedia_0p5725/  secondary  tiles_out/, merged_thr0.5_raw/, merged_thr0.5_post/
tiles_out/:  probs/*.npy per tile, detections.csv, tiles.csv, run_meta.json
merged_*/:   prob.tif (float32, nodata -1), mask.tif (uint8 0/1, nodata 255),
             detections_utm.geojson (EPSG:32644), detections_wgs84.geojson, summary.json
```

The per-tile `masks/*.png` in `tiles_out/` were written by the wrappers before merging
(Roofpedia's with `--no-post`). Use the merged layers instead.

### How to rerun

```
P=.venv-roofpedia/Scripts/python.exe
# raster: prepare_site.step_downsample(res=0.5725) with DOWNSAMPLED_TIF redirected
$P src/models/study_tiles.py tile --raster <raster> --tile 640 --core 512 --out <tiles dir>   # NREL
$P src/models/study_tiles.py tile --raster <raster> --tile 320 --core 256 --out <tiles dir>   # Roofpedia
.venv-nrel/Scripts/python.exe src/models/nrel_infer.py --tiles <tiles dir>/images --gsd <res> --model-gsd <res> --out <run>/tiles_out
$P src/models/roofpedia_infer.py --tiles <tiles dir>/images --gsd <res> --model-gsd <res> --border none --no-post --out <run>/tiles_out
$P src/models/study_tiles.py merge --raster <raster> --tiles <tiles dir> --pred <run>/tiles_out --thr <thr> --name <id> [--roofpedia-post] --out <run>/<merged dir>
```
