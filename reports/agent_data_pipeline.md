# Data pipeline log: Vijayawada (Singh Nagar)

Written by the data-pipeline agent on 27 Nov 2026. This file records what was done, every
choice and the reason for it, sources and licences, and counts. It does not edit DECISIONS.md;
the owner can copy what he agrees with into it.

No PV / no-PV label was assigned to anything. The sample and crops are inputs for a human
labeller.

## How to reproduce

Downloads (once, about 410 MB), into `data/raw/vijayawada/` (gitignored):

- `vjwd_floods_main.tif` from
  https://oin-hotosm-temp.s3.us-east-1.amazonaws.com/68087d96cd738b2388b1e478/0/68087d96cd738b2388b1e479.tif
- `vayukah_2024-09-06.tif` from
  https://oin-hotosm-temp.s3.us-east-1.amazonaws.com/66de82e8cd0baa0001b61fe7/0/66de82e8cd0baa0001b61fe8.tif
- `oam_meta_vijayawada.json` from
  https://api.openaerialmap.org/meta?bbox=80.55,16.45,80.75,16.60&limit=100

Then, from the repo root, with the project venv:

```
.venv/Scripts/python.exe src/prepare_site.py          # inspect, downsample, buildings, sample, align, crops
.venv/Scripts/python.exe src/estimate_offset.py       # footprint offset measurement only
```

Each step can be run alone with `--steps inspect` (or `downsample`, `buildings`, `sample`,
`crops`). The Overture query result is cached in `data/raw/vijayawada/overture_buildings_bbox.parquet`,
so later runs do not hit S3 again; delete the cache to refetch. Sampling uses
`numpy.random.default_rng(42)`. Packages added to the venv with uv: rasterio 1.4.4, geopandas,
shapely 2.2.0, pyproj 3.7.2, duckdb 2.0.1, pyarrow 26.0.1, pandas 3.1.1, pillow.

Run times on this laptop: inspect about 15 s, downsample about 13 min, Overture fetch about
12 min (one-off), sample plus crops about 5 min.

## 1. Imagery

### Sources and licences

The OAM metadata query returned 5 images over the box. Two are the files used here; two are
duplicates or near-empty (a second upload of VJWD_FLOODS, and "VJWD_FLOODS1", a 37 KB file a few
metres across); one is a small Vayukah "sample" from 2024-09-03.

| | Main | Secondary |
|---|---|---|
| OAM title | VJWD_FLOODS | vja-floods-2024-singhnagar-06092024-1100 |
| Provider (as entered on OAM) | Bhuvan | Vayukah Drones Systems And Services Pvt Ltd |
| Sensor | APS-C (UAV) | Sony A6100 (UAV) |
| OAM acquisition date | 2025-04-22 | 2024-09-06 |
| Licence (OAM `properties.license`) | CC-BY 4.0 | CC-BY 4.0 |
| File size | 363,215,390 bytes | 44,502,750 bytes |

Two things the owner should know about provenance:

- The main mosaic's provider field says "Bhuvan", but the OAM uploader account is named
  "Bhuvan deep work" and its contact is a personal webmail address, not an NRSC address. So the
  "Bhuvan" label is self-declared by the uploader. The CC-BY 4.0 licence is likewise the uploader's
  declaration on OAM. That is normal for OAM, but before publishing crops it is worth one line to
  the uploader (contact in the OAM metadata JSON) confirming they hold the rights.
- The 2025-04-22 date on the main mosaic is very likely an upload or processing date: the imagery
  shows floodwater, which matches the September 2024 Budameru floods (already noted in DECISIONS.md).
  Treat the acquisition date as "September 2024, exact day unknown".

Attribution string to use: "Imagery: VJWD_FLOODS (provider Bhuvan, via OpenAerialMap), CC-BY 4.0"
and, if the secondary is used, "Vayukah Drones, via OpenAerialMap, CC-BY 4.0".

### What the files are

Measured with rasterio, numbers in `data/site/imagery_summary.json`.

| | Main | Secondary |
|---|---|---|
| CRS | EPSG:4326 (lat/lon degrees) | EPSG:3857 (Web Mercator) |
| Size | 78,964 x 51,511 px | 14,446 x 15,620 px |
| Native pixel | 2.6028e-7 degrees | 0.05233 Mercator m |
| Pixel on the ground (UTM 44N, at the centre) | 0.0278 m east-west, 0.0288 m north-south | 0.0502 m x 0.0499 m |
| Bands | 3, uint8, RGB | 3, uint8, RGB |
| Compression | JPEG, 512 px tiles, overviews 2 to 256 | JPEG, overviews 2 to 32 |
| Nodata | no nodata value; an internal per-dataset mask band | same |

Because the pixels are JPEG-compressed, there is no reserved nodata value; black pixels can be real.
Validity is carried only by the internal mask, so every step reads `read_masks()` and carries the
mask through resampling as an alpha band. Nothing treats 0 as nodata on input.

The main mosaic's pixels are not square on the ground (0.0278 x 0.0288 m), because it is stored in
degrees. All derived products are reprojected to UTM zone 44N (EPSG:32644), which covers 78E to 84E,
so pixels are square metres.

### Valid-data footprint

`data/site/footprint.geojson` (WGS84) is the polygon of the main mosaic's mask, read at 1/16
resolution (about 0.46 m per mask pixel), polygonised, unioned, then simplified by 0.25 m in UTM.
1/16 was chosen because full resolution would be 4 billion mask pixels, and 0.46 m is fine
enough for deciding whether a building is inside.

- Valid area: **1.52 sq km** (1.5216 sq km at 1/16; the 0.3 m product's mask gives 1.5240 sq km).
  The mosaic's bounding box is 2.2 x 1.5 km but only 47 percent of it holds imagery.
- The footprint has two main pieces, 1.29 sq km (south-east, the bulk of Singh Nagar) and 0.24 sq km
  (a separate strip to the north-west), plus 24 specks under 20 sq m each, and 22 small holes.
  The two pieces are separate flight blocks; there is no imagery between them.

The secondary's footprint is saved for reference as `data/site/footprint_secondary.geojson`:
0.44 sq km valid.

### Overlap of the two mosaics

The secondary overlaps the main mosaic over **0.125 sq km**: 28 percent of the secondary,
8 percent of the main. So most of the secondary covers ground the main does not have, to the
north of the main's NW strip and between the two pieces. It is a possible later extension of the
site, at 0.05 m and on a known date (2024-09-06). Everything below uses the main mosaic only,
as instructed.

## 2. Downsampled copy at 0.3 m

`data/raw/vijayawada/vjwd_0p30m.tif`: UTM 44N, exactly 0.30 m pixels on a grid aligned to
multiples of 0.3 m, 7,320 x 4,957 px, 3 bands uint8, internal mask, DEFLATE with predictor,
512 px tiles, overviews 2 to 16, 23 MB.

Built from the full-resolution pixels, not from the file's overviews (whose resampling method is
unknown), in 512 x 512 output tiles. For each tile the matching full-resolution window is read
and reprojected with GDAL's `average` resampling, which averages all valid source pixels falling
in each 0.3 m cell (about 10 x 10 of them). The mask goes through the same warp as an alpha
band; an output pixel is valid if more than half its area was valid. Average was used because it
is the right filter for a 10x reduction: nearest-neighbour or bilinear at this ratio alias fine
texture such as corrugated sheet and panel cell lines.

The models may need a different pixel size (NREL Panel-Segmentation and others were trained at
different GSDs). Re-run `step_downsample(res=...)` with another value when that is settled; only
0.3 m was produced.

## 3. Building footprints

Source: **Overture Maps Foundation, buildings theme, release 2026-11-18.0** (latest on the Overture
STAC catalogue on 27 Nov 2026), read with DuckDB httpfs from
`s3://overturemaps-us-west-2/release/2026-11-18.0/theme=buildings/type=building/*`, filtered on the
`bbox` struct to the main mosaic's bounding box. No Google Maps, Earth or Bing imagery was used.

Licence: Overture's buildings theme is distributed under **ODbL 1.0**; every record here carries
`license = ODbL-1.0` in its `sources` field. Google Open Buildings is dual-licensed CC-BY 4.0 or
ODbL by Google, and Overture redistributes it under ODbL. Using ODbL data means attribution
("contains data from OpenStreetMap contributors and Overture Maps Foundation, ODbL") and, if a
derived building database is published, share-alike under ODbL.

Counts:

| | Count |
|---|---|
| Overture buildings intersecting the mosaic bounding box | 9,171 |
| ... intersecting the valid footprint | 4,552 |
| ... wholly inside the valid footprint (eroded by 0.5 m) | **4,144** |
| ... of which at least 4 sq m (eligible for the sample) | 4,143 |

By original source, among the 4,144 wholly inside: OpenStreetMap 3,369, Google Open Buildings 623,
Microsoft ML Buildings 152. Overture keeps one geometry per building after conflation, so these
do not double count. Only Google records carry a `confidence` (0.65 to 0.94, median 0.79 across the
669 intersecting). Area of the 4,144: median 90.7 sq m, inter-quartile 55.8 to 138.2, max 1,146.

"Wholly inside" means the footprint lies within the valid polygon shrunk by 0.5 m. The shrink allows
for the coarseness of the 1/16 mask (one mask pixel is 0.46 m), so a roof touching the ragged mosaic
edge is not counted as inside.

`data/site/buildings.geojson` (WGS84) holds the 4,552 intersecting buildings, with fields: `id`
(stable local id `b00001`..., assigned after sorting by Overture id), `overture_id`, `area_m2`
(computed in UTM 44N), `source` (OpenStreetMap / Google Open Buildings / Microsoft ML Buildings),
`source_record_id`, `source_license`, `confidence` (Google only, else null), `n_sources`,
`subtype`, `class`, `height`, `num_floors` (mostly empty), `inside_valid` (1 if wholly inside),
`release`.

## 4. Stratified sample

`data/labels/sample.csv`, columns exactly `tile_id,building_id,lon,lat,area_m2,stratum,reserve,crop_path`.

- Population: the 4,143 buildings wholly inside the valid area and at least 4 sq m.
- Strata: area terciles of that population. Cut points 67.44 and 117.48 sq m.
  small 9.3 to 67.4 sq m (1,382 buildings), medium 67.4 to 117.5 (1,380), large above 117.5 (1,381).
- Draw: seed 42, `numpy.random.default_rng`. For each stratum in the order small, medium, large,
  one random permutation; the first 100 go to the main sample and the next 34 / 33 / 33 to the
  reserve. Main and reserve are then each shuffled (same generator) so strata are interleaved
  in labelling order.
- `tile_id`: `vjwd_0001` to `vjwd_0300` are the main sample, `vjwd_0301` to `vjwd_0400` the reserve
  (`reserve` = 1).
- `lon`, `lat`: footprint centroid computed in UTM 44N, converted to WGS84, 6 decimals. Since the alignment in section 8 these are the aligned centroids; the original ones are in `data/site/sample_original_coords.csv`.
- `building_id` refers to `id` in `data/site/buildings.geojson`.
- Footprint source of the 300 main buildings: OpenStreetMap 239, Google Open Buildings 50, Microsoft 11.
  Of the 100 reserve: 78, 18 and 4.

**Area is only a proxy for housing type.** A small footprint can be a shed, a stair-head room or a
slice of a terraced house; a large one can be an apartment block, a school or a warehouse. The
terciles make sure small and large roofs are both represented. They do not stratify by apartment
block / independent house / informal construction, which is what CLAUDE.md Phase 2 asks for.
That would need a human pass or another data source.

Equal allocation (100 per stratum) means the sample is not self-weighting: any site-wide rate
estimated from it must weight each stratum by its population share (here almost exactly one third
each, so the weights are close to equal anyway).

## 5. Labelling crops

For each of the 400 sampled buildings, in `data/crops/vjwd/`:

- `<tile_id>_raw.png`: unannotated.
- `<tile_id>.png`: same pixels with the Overture footprint outline drawn 1 px in magenta (255, 0, 255),
  chosen because it is neither blue (tarpaulins, PV) nor white (water tanks, roofs).
- `crops_index.csv`: crop side in metres, pixels, metres per pixel, and fraction of nodata pixels.

Each crop is a north-up square in UTM 44N, centred on the footprint's bounding box, side = longer
side of the bounding box plus 4 m margin on each side. It is cut from the full-resolution mosaic.
If the square needs more than 512 px at native resolution it is reduced to 512 px with average
resampling; otherwise it stays at native (about 0.0285 m). Nodata pixels are painted black.

Results: crop sides 12.0 to 72.8 m (median 21.5 m), so pixel sizes 0.028 to 0.142 m (median 0.042 m).
377 crops are 512 px; the 23 smallest stay at native resolution (422 to 511 px). 15 crops touch the mosaic edge and contain some
black nodata (up to 11.8 percent, `vjwd_0349`).

### Footprint offset (as first measured; section 8 applies a correction)

The outlines do not sit on the roofs they describe. By eye, in most crops in the south-east piece the
magenta outline sits north of the intended roof, often covering half of the neighbouring roof
(for example `vjwd_0001`, `0003`, `0045`, `0067`, `0102`, `0125`, `0300`). In the north-west strip
it looks closer (`vjwd_0059`, `0094`).

To put a number on it, `src/estimate_offset.py` renders the mosaic to UTM at 0.3 m, computes edge
strength (Sobel gradient of the grey image), rasterises the outlines of the 4,006 buildings of at least
20 sq m that are well inside the imagery, and finds the shift of all outlines that puts the most edge
strength under them, searching plus or minus 15 m in 0.3 m steps (FFT cross-correlation). It does this
for the whole site and for a 3 x 3 grid of blocks. Results in `data/site/offset_estimate.json`.
The answer is "how far the outlines would have to move to fit the image"; nothing was moved.

- Whole site: outlines would move **3.9 m south and 0.9 m east (4.0 m)**. The edge score rises from
  115 at zero shift to 133 at the best shift, against a background median of 110, so the peak is clear.
- It is not one constant shift. The southern and eastern blocks, where most buildings are, need
  3.3 to 4.9 m, mostly south. The northern band (the north-west strip and the north edge of the
  main piece) needs about 2.1 to 2.5 m west and almost nothing north-south. One western block is
  within 0.3 m.
- The same test against the independent Vayukah mosaic (322 buildings in the overlap) finds the
  best fit at **zero shift** overall, and in 3 of its 4 blocks.

So the footprints agree with the Vayukah mosaic and disagree with the main mosaic. The likely cause is
the main mosaic's georeferencing (a drone mosaic without ground control points, with an error that
differs between flight blocks), not the footprints. Typical offset: **about 4 m in the main piece,
about 2 m in the north-west strip**. Relief displacement (tall buildings leaning in a mosaic that is
not a true orthophoto) adds a further metre or so on taller buildings, in varying directions.

Consequences:

- Every crop still contains the intended roof, because the 4 m margin roughly equals the offset. But the
  outline can point the labeller at the wrong roof, especially for small buildings (a small-stratum roof
  is about 7 m across, so a 4 m shift moves the outline more than halfway onto the neighbour).
- The `lon,lat` in `sample.csv` are the footprint centroids, which are correct on the ground (if
  the Vayukah result holds) but about 4 m off in main-mosaic pixel coordinates. Anything that maps model
  output on the main mosaic back to buildings has to correct for this.
- The "wholly inside valid imagery" test used unshifted footprints. With a 0.5 m buffer a few roofs near
  the mosaic edge may in fact be partly outside the imagery.

## 6. Image quality, from looking at crops

I looked at 19 crops: `vjwd_0001, 0003, 0010, 0012, 0020, 0045, 0049, 0059, 0067, 0094, 0102, 0125,
0150, 0188, 0230, 0236, 0275, 0300, 0349`, chosen to cover all three strata, the north-west strip, and the
crops with the most nodata.

- **Sharpness is generally good.** On flat concrete roofs you can make out water tanks, pipes, cables,
  laundry and roof clutter. Light is overcast with soft shadows. No general motion blur.
- **Mosaic warping is the main quality problem.** Near the mosaic edges and around trees and tall
  structures there are smeared, stretched or wavy areas typical of an orthomosaic built with too little
  overlap: `0236` (edge, smeared trees and walls), `0349` (smeared vegetation), `0150` (wavy, doubled
  walls on a tall block), `0230` (warped walls and trees). In those spots a panel could be distorted
  or hidden.
- **Floodwater** covers streets and open ground in the north-west strip and along the canal. In `0049`
  half the outline lies on brown water; in `0059` the street beside the roof is flooded. Roofs themselves
  are dry, so this mostly affects context, not the roof.
- **Cut-off edges**: 15 of 400 crops touch the mosaic edge and contain black nodata, from 0.2 to 11.8
  percent of the crop (`vjwd_0349` worst, then `0371`, `0395`, `0236`). The outlined footprint itself is
  inside the imagery in all of them.
- **Outline on something that is not a roof**: `0010` (outline on the road, the building is just south),
  `0012` (outline on bare ground beside a road, no building under it or obviously next to it; could be
  a demolished building or a bad footprint), `0230` (outline on trees). Some of these are the offset,
  some are footprint errors. The labeller needs a key for "no roof here / wrong target".
- **Likely confusers for the models**, as expected: many blue tarpaulins and blue-painted roof areas,
  black plastic sheets (`0094`), corrugated sheet roofs with regular line patterns (`0020`, `0059`).
  I am not saying whether any crop contains PV or a water heater; that is the labeller's job.

## 7. Decisions the owner needs to make

1. **Footprint offset.** Choose one: (a) keep the crops as they are and tell the labeller the outline is
   about 4 m north of the intended roof in the main piece (simple, but error-prone for small roofs);
   (b) redraw the outlines shifted by the measured per-block offset (the crops themselves do not
   change, only the magenta line; a small change to `step_crops`); or (c) label the roof under the crop
   centre after shifting the centre. I did not shift anything, as instructed. I would pick (b) and
   record it in DECISIONS.md.
2. **Licence check before publishing crops.** The main mosaic's "Bhuvan" provider name and CC-BY 4.0
   licence are declared by an individual OAM uploader. Confirm with the uploader before any crop goes on
   the public site. Overture footprints are ODbL: attribution required, share-alike if a building table
   is published.
3. **Acquisition date** of the main mosaic: record it as September 2024 (flood) rather than the OAM
   date of 22 Apr 2025, unless the uploader says otherwise.
4. **Stratification.** Area terciles are only a proxy. If the Phase 2 strata (apartment block /
   independent house / informal) matter, they need a human tag or another source.
5. **Model input resolution.** Only 0.3 m was produced. Set the final GSD per model before Phase 3.
6. **Secondary mosaic.** It adds about 0.32 sq km the main does not cover, at 0.05 m, with a known
   date and good alignment with the footprints. Worth considering as an extension or as the reference
   for re-registering the main mosaic.
7. **Labelling keys.** Add a key for "outline not on a roof / wrong target" alongside Y / N / U / water
   heater, given the cases above.

## 8. Footprint alignment (applied after review)

After the first version of this log, the coordinator reviewed the crops, confirmed the offset by
eye, and asked for it to be corrected block by block rather than with one global shift. This was the
coordinator's instruction, not an owner decision. The owner may still prefer to label against the
unshifted outlines, which remain available.

Only the outlines moved, along with the crop centres that follow them. The image is not changed.
The Overture geometry in `data/site/buildings.geojson` is untouched.

### Method (`src/align_footprints.py`, run as `prepare_site.py --steps align`)

1. Edge image: Sobel gradient magnitude of the 0.3 m UTM copy, with the mosaic edge masked out.
   This is the same scoring as `estimate_offset.py`, but it runs on the existing 0.3 m file instead
   of a fresh render. The result is the same and the run is much faster.
2. The two large pieces of the valid footprint are handled separately: the main piece (1.29 sq km)
   and the north-west strip (0.24 sq km). Each building belongs to the piece nearest its centroid.
3. Each piece is cut into a regular grid of blocks over its building centroids: 4 x 4 for the main
   piece (finer than the first 3 x 3 estimate, so the field can follow the variation) and 2 x 1 along
   the north-west strip. The fit uses only buildings of at least 20 sq m that lie wholly inside the
   imagery (3,907 buildings).
4. For each block with at least 80 such buildings, the best rigid shift is found by FFT
   cross-correlation (plus or minus 15 m, 0.3 m steps). If the best score is less than 3 percent
   above the zero-shift score, the block gets zero shift (no clear peak). Blocks with fewer than
   80 buildings take the estimate for their whole piece.
5. The shift at any point is bilinear interpolation between block centres, clamped at the edges
   of the grid. Each building is moved rigidly by the shift at its centroid.
6. Check: for every block, the edge score under the shifted outlines is compared with the score at
   zero shift. If a block gets worse, its node is set to zero and the field is recomputed. A block can
   still be worse after its node is zero, because shift from neighbouring nodes leaks in through the
   interpolation. In that case its buildings are forced to zero shift. This repeats until no block is
   worse.

Two blocks failed the first check. In `main_x0y2` (3 buildings) the node was set to zero. In
`northwest_x0y0` there was no clear peak, and its buildings still lost 0.18 percent of edge score
through interpolation leakage, so they are forced to zero shift. In total 443 of the 4,552 buildings
end up unshifted, mostly in that north-west block.

### Before and after, per block

The edge score is the mean edge strength under the outlines. Higher means the outlines sit on more
image edges. All values are from `data/site/alignment_blocks.csv`. Shifts are in metres, east and north.

| Block | Buildings fitted | Shift E | Shift N | Score before | Score after | Change |
|---|---|---|---|---|---|---|
| main_x0y0 | 346 | 0.6 | -2.1 | 117.96 | 141.97 | +20.4% |
| main_x1y0 | 302 | 0.3 | -3.3 | 119.84 | 140.21 | +17.0% |
| main_x2y0 | 133 | 0.0 | -3.3 | 102.85 | 125.67 | +22.2% |
| main_x3y0 | 17 | 0.9 | -3.9 (piece) | 67.78 | 80.98 | +19.5% |
| main_x0y1 | 156 | 0.9 | -2.7 | 116.41 | 141.75 | +21.8% |
| main_x1y1 | 461 | 0.9 | -3.6 | 119.19 | 149.96 | +25.8% |
| main_x2y1 | 393 | 0.3 | -3.9 | 111.19 | 143.12 | +28.7% |
| main_x3y1 | 299 | 1.5 | -4.5 | 104.08 | 148.77 | +42.9% |
| main_x0y2 | 3 | 0.0 | 0.0 (zeroed) | 105.88 | 108.98 | +2.9% |
| main_x1y2 | 173 | 1.2 | -3.9 | 126.76 | 151.16 | +19.3% |
| main_x2y2 | 428 | 1.2 | -3.9 | 118.03 | 145.92 | +23.6% |
| main_x3y2 | 302 | 1.2 | -4.2 | 110.53 | 147.73 | +33.7% |
| main_x2y3 | 78 | 0.9 | -3.9 (piece) | 108.74 | 122.37 | +12.5% |
| main_x3y3 | 258 | 2.7 | -4.8 | 109.67 | 131.46 | +19.9% |
| northwest_x0y0 | 339 | 0.0 | 0.0 (forced) | 136.87 | 136.87 | 0.0% |
| northwest_x1y0 | 318 | -2.1 | 0.3 | 105.50 | 136.32 | +29.2% |

Blocks main_x0y3 and main_x1y3 contain no buildings, because the grid's bounding box covers empty
ground. Their nodes take the main piece's estimate (0.9 E, -3.9 N) and affect only their neighbours,
through the interpolation. Over all 3,907 fitted buildings the score goes from 115.05 to 141.63.
After the check, no block is worse than before. The shift columns show node values; each building's
own shift is interpolated between nodes.

Applied shifts, all 4,552 buildings: east -2.1 to +2.7 m (median +0.74), north -4.8 to +0.3 m
(median -3.62). For the 400 sampled buildings: median +0.77 m east, -3.75 m north.

### Outputs

- `data/site/buildings_aligned.geojson`: the same 4,552 rows and ids as `buildings.geojson`, with
  shifted geometry plus `piece`, `shift_e_m` and `shift_n_m`.
- `data/site/alignment_blocks.csv`: the table above, with each block's own best shift and the reason
  for each node value.
- `data/labels/sample.csv`: the same 400 rows, `tile_id`s, `building_id`s and columns. Only `lon` and
  `lat` changed, to the aligned centroids.
- `data/site/sample_original_coords.csv`: `tile_id, building_id, lon, lat` with the original
  Overture centroids.
- `data/crops/vjwd/`: all 400 annotated and 400 `_raw` crops regenerated, centred on the aligned
  footprints, with the same size rule. 14 crops now touch the mosaic edge (was 15). The worst is
  still `vjwd_0349`, now 18 percent black, then `vjwd_0306` at 8.5 percent.

The pipeline order is now inspect, downsample, buildings, sample, align, crops. The sample is still
drawn from the original geometry with the same "wholly inside" test, so the same 400 buildings come
out. `align` always recomputes from `buildings.geojson`, so running it again gives the same result.
`crops` uses `buildings_aligned.geojson` whenever that file exists.

### Check by eye, 20 regenerated crops

Viewed: `vjwd_0001, 0002, 0003, 0010, 0012, 0020, 0045, 0049, 0050, 0059, 0067, 0094, 0102, 0120,
0125, 0150, 0188, 0230, 0250, 0300`.

- **On their roof: 12 of 20** (`0001, 0002, 0003, 0020, 0045, 0050, 0059, 0067, 0102, 0125, 0250,
  0300`). Seven of these (`0001, 0003, 0045, 0067, 0102, 0125, 0300`) were clearly off their roof
  before alignment. A few still overhang an edge by about a metre (`0125`, `0067`), but the target roof
  is unambiguous. `0020` sits on a run of sheet roofs where the boundary between units is not obvious.
- **Straddling two roofs or partly off: 4** (`0010, 0094, 0150, 0188`). In `0150` and `0188` the
  outline's shape does not match a single roof: it covers parts of two differently coloured roofs. This
  looks like a footprint that merges two buildings, made worse in `0150` by mosaic warping. `0094` is in
  the north-west strip, where the shift is small, and its outline still reaches north over trees.
- **No roof under the outline: 4.**
  - `0120` is a demolished plot with rubble and trees, which the coordinator expected.
  - `0012` is bare ground beside a road, with no building at either the original or the shifted
    position. This is a footprint error or a demolished building, not an offset.
  - `0230` is on dense trees. A sheet-roof shed just west may be the building, but I cannot tell.
  - `0049` is in the zero-shift north-west block and still lies half on floodwater between two roofs.

The alignment fixes the systematic offset. The remaining misses have other causes: footprint errors
(merged or missing buildings), local mosaic warping, and the north-west block, where the edge test
found no reliable shift. A "no roof / wrong target" key in the labelling tool is still needed. In these
20 crops, roughly 6 in 10 outlines sit on a single clear roof. That is an eyeball rate on a small set
that was not drawn at random, not a measurement.

## 9. Census grid (coordinator request)

The random sample found too few PV roofs, so the owner plans a full visual census of the site.
This step produces the grid and the tiles for it. Code: `src/census_grid.py`, also run as
`prepare_site.py --steps census`. Nothing in it is random.

- **Grid.** UTM 44N, 40 x 40 m core cells with edges on multiples of 40 m. The grid origin is the
  valid footprint's bounding box rounded outwards to 40 m: top-left corner E 460360, N 1828280,
  38 rows x 56 columns. Row 0 is the northernmost row and column 0 the westernmost.
  `cell_id` = `c_r{row:03d}_c{col:03d}`.
- **Candidates.** These are all cells whose core touches the valid footprint polygon (both pieces),
  buffered by 1 m because that polygon was traced from a coarse mask: 1,103 cells.
- **Tiles.** Each tile covers the core plus 4 m on every side (48 x 48 m) at 0.06 m per pixel
  (800 x 800 px), north up in UTM. It is rendered from the full-resolution mosaic with average
  resampling, carrying the internal mask as an alpha band. Pixels outside valid imagery are grey 128.
  The core boundary is a 1 px yellow (#eab308) square drawn on pixels 67 and 732, which are the
  outermost pixels whose centres fall inside the core (the exact edge is at 66.67 and 733.33 px).
  Nothing else is drawn or dimmed. The census tiles use the mosaic's own coordinates and need no
  footprint alignment, since they show no footprints.
- **valid_frac** is the share of core pixels (centres inside the core) that are valid at 0.06 m.
  Cells under 0.05 are skipped, with no tile and no row: 50 cells.
- **Result: 1,053 cells**, 1,053 PNGs (859 MB). 814 have a fully valid core and 239 are partial.
  The valid core area summed over the written cells is 1.5212 sq km, against 1.52 sq km for the
  whole valid footprint. The small gap is the slivers in skipped cells.
- **Files.** `data/census/tiles/<cell_id>.png`, `data/census/grid.csv` (columns exactly
  `cell_id,row,col,core_minx,core_miny,core_maxx,core_maxy,img_minx,img_maxy,px_m,img_px,valid_frac,crop_path`,
  UTM metres, sorted north to south, then west to east), and `data/census/grid.geojson` (core polygons
  in WGS84 with `cell_id`, `row`, `col`, `valid_frac`). `data/census/tiles/` was already in
  `.gitignore`. `grid.csv` and `grid.geojson` are small, but they are not ignored, so leave them out of
  any commit if the whole of `data/census/` is meant to stay out of git.
- **Run time** on this shared laptop is about 17 minutes.

Tiles checked by eye:
- `c_r000_c019` is at the mosaic edge. The grey fill and the core square render correctly. The tile
  also shows strong smearing of a tall building near the edge.
- `c_r009_c014` shows the railway with floodwater on both sides.
- `c_r015_c052` shows a road and the flooded canal bank.
- `c_r017_c048` shows sheds and a road with a round tank.
- `c_r028_c032` is a dense residential cell. Yellow tarpaulins are close in colour to the core line, but the line stays readable.

All are sharp at 0.06 m, with roof details clearly visible. Many cells along the canal and the
railway hold mostly water, road or vegetation. The labeller will move through these fast, but they
still count towards the total.
