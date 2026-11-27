# Rooftop labelling tool

A single static page (`index.html`) for labelling rooftops one tile at a time. No build step, no framework, no network calls beyond the local server.

## The rule

Only the human labeller decides labels. The tool records what the labeller presses and nothing else. No script, model or agent writes labels into this tool or into the CSV it produces.

## How to run

From the repo root:

```
python -m http.server
```

Then open http://localhost:8000/tools/label/

The page loads `data/labels/sample.csv` (columns `tile_id,building_id,lon,lat,area_m2,stratum,reserve,crop_path`). `crop_path` is relative to the repo root. Rows with `reserve=1` are hidden until you tick "include reserve".

To try the tool before the real sample exists, use the mock:

http://localhost:8000/tools/label/?csv=/tools/label/mock/sample.csv

The first visit asks for your name. It is stored in this browser and written into every row. Click the name in the side panel to change it.

## Keys

| Key | Action |
| --- | --- |
| Y | solar PV present |
| N | no PV |
| W | solar water heater, no PV |
| B | both PV and a water heater |
| X | wrong target: no roof under the outline (demolished, road, trees) or the outline clearly covers a different structure. Excluded from scoring. |
| U | unsure |
| Left arrow or Backspace | previous tile |
| Right arrow | next unlabelled tile |
| T | type a note (Enter saves, Shift+Enter adds a line, Esc cancels) |
| R | switch between annotated and raw image, if `<tile_id>_raw.png` exists next to the crop |
| Z | zoom 2x (scroll to pan) |
| + / - | brightness |
| P | crisp pixel scaling on or off |
| Delete | clear the label on this tile |

Y, N, W, B and U save the label and move to the next unlabelled tile. Keys typed in the note box never trigger labels. A note typed on an unlabelled tile is kept and written when you label that tile.

What counts:
- PV: dark blue or black panels with a visible cell grid.
- Water heater: a smaller flat-plate collector, or two, usually with a cylindrical tank attached.

## Output

Every label is autosaved in the browser (localStorage). That is a convenience, not a backup: export regularly.

"Export CSV" downloads `labels_<labeller>_<date>.csv` with columns:

```
tile_id,lon,lat,label,note,labeller,timestamp
```

`label` is one of `pv`, `no_pv`, `unsure`, `water_heater`, `both`, `wrong_target`. `timestamp` is ISO 8601 with the local UTC offset. Notes with commas, quotes or newlines are quoted per RFC 4180.

Save the exported file into `data/labels/`.

"Import CSV" loads a previous export, for example to resume on another browser. It merges with what is already stored; for each tile the row with the latest timestamp wins.

## Census mode (census.html)

Random sampling found too few PV roofs to measure recall, so the whole site is checked
cell by cell instead.

1. From the repo root: `.venv\Scripts\python.exe -m http.server`
2. Open http://localhost:8000/tools/label/census.html
3. Each image is a 40 x 40 m cell (yellow square) plus a 4 m strip of the neighbours for
   context. Click once on the middle of every PV array whose middle is inside the yellow
   square. Keys 1 / 2 / 3 switch the tool to PV / water heater / unsure; each new cell
   starts on PV. Right-click removes a mark, Ctrl+Z undoes the last one.
4. Press Space when a cell is finished, including empty cells. That moves to the next
   unfinished cell.
5. Export CSV regularly and save it into `data/labels/`. One file holds both the marks
   (`record=mark`, with UTM 44N easting/northing) and the finished cells (`record=cell`).
   Import CSV resumes from an export.

Do the census before looking at any model output, so the models cannot steer what you find.
Test with the mock: `/tools/label/census.html?csv=/tools/label/mock/census_grid.csv`.

## Check mode (verify.html), only after the census is finished

Model detections that match none of your census clicks need a human look: some will be
PV you missed, most will be lookalikes. Each answer also feeds the failure taxonomy.

1. `.venv\Scripts\python.exe src\verify.py prep` (collects unmatched detections from every
   model run, merges duplicates, cuts crops into `data/verify/`).
2. Open http://localhost:8000/tools/label/verify.html. The yellow circle shows where a
   model fired. Keys: 1 PV (census missed it), 2 water heater, 3 tarpaulin or plastic sheet,
   4 water tank, 5 metal or sheet roof, 6 dark roof, shadow or wet surface, 7 vegetation or
   ground, 8 other (add a note), U unsure.
3. Export CSV into `data/labels/`, then
   `.venv\Scripts\python.exe src\verify.py apply data\labels\verify_items_*.csv`.

## Array tags (arrays.html), after the check

Tags every census PV array by its most noticeable feature, so recall can be reported per
feature. You are not shown whether models found each array.
`.venv\Scripts\python.exe src\arrays.py prep`, then open /tools/label/arrays.html. Keys 1 to 9
(typical, small, shaded, raised frame, dusty, light colour, sheet roof, edge or blur, not PV).
Export into `data/labels/`, then `.venv\Scripts\python.exe src\arrays.py recall data\labels\arrays_*.csv`.
