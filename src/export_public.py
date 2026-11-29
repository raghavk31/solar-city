"""Build the public copy of this repo (for GitHub) in a separate folder.

Privacy rules (owner's decision, 28 Nov 2026):
- No exact locations of PV installations, water heaters or labelled buildings. Labels are
  released at the level of the 40 m census cells, like the public page.
- No building ids (Overture ids resolve to exact footprints).
- No CLAUDE.md and no email drafts.

The public folder gets its own git history, so nothing withheld here ever reaches GitHub.

  .venv/Scripts/python.exe src/export_public.py [--out ../solar-city-public]
"""
from __future__ import annotations

import argparse
import csv
import glob
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

EXCLUDE_FILES = {
    "CLAUDE.md",
    "data/labels/census_raghav_2026-11-27.csv",
    "data/labels/census_objects.csv",
    "data/labels/labels_raghav_2026-11-27.csv",
    "data/labels/sample.csv",
    "data/labels/arrays_raghav_2026-11-27.csv",
    "data/labels/groups_raghav_2026-11-27.csv",
    "data/labels/groups_round2_raghav_2026-11-27.csv",
    "data/labels/verify_items_raghav_2026-11-27.csv",
    "data/arrays/items.csv",
    "data/groups/items.csv",
    "data/groups/items2.csv",
    "data/verify/items.csv",
}
EXCLUDE_GLOBS = ["reports/*email_draft*.md", "data/verify/runs/*_candidates.csv",
                 "data/verify/level5_items.csv", "data/labels/verify_items_level5_*.csv",
                 "data/verify/level5seeds_items.csv", "data/labels/verify_items_level5seeds_*.csv"]
COORD_HEADERS = ("easting", "northing", "lon", "lat", "members")


def tracked():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p]


def excluded(p):
    return p in EXCLUDE_FILES or any(Path(p).match(g) for g in EXCLUDE_GLOBS)


def cell_of(e, n, grid):
    for cid, g in grid.items():
        if float(g["core_minx"]) <= e < float(g["core_maxx"]) and float(g["core_miny"]) <= n < float(g["core_maxy"]):
            return cid
    return ""


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def public_labels(out):
    import evaluate as ev
    import verify as vf
    L = out / "data" / "public_labels"
    grid = ev.load_grid()

    # installations: one row per census object, cell of its first click
    with open(ROOT / "data/labels/census_objects.csv", encoding="utf-8") as f:
        clicks = list(csv.DictReader(f))
    for c in clicks:
        c["easting"], c["northing"] = float(c["easting"]), float(c["northing"])
    with open(ROOT / "data/arrays/items.csv", encoding="utf-8") as f:
        aitems = list(csv.DictReader(f))
    with open(ROOT / "data/labels/arrays_raghav_2026-11-27.csv", encoding="utf-8-sig") as f:
        atag = {r["tile_id"]: r["label"] for r in csv.DictReader(f)}
    tag_at = {(round(float(i["easting"]), 2), round(float(i["northing"]), 2)): atag.get(i["tile_id"], "")
              for i in aitems}
    objs = {}
    for c in clicks:
        objs.setdefault(c["object_id"], []).append(c)
    found = {}
    for name, (prob, post, _) in vf.RUNS.items():
        thr = 0.35 if name.startswith("nrel") else 0.5
        ras = ev.load_raster(prob)
        dom = ev.domain_mask(ras, grid, set(grid))
        lab, keep = ev.objects(ras, thr, dom, ev.get_post(post))
        hits = ev.match_marks(ras, lab, keep, clicks, ev.DEFAULT_BUFFER_M)
        for c, h in zip(clicks, hits):
            found.setdefault(name, {}).setdefault(c["object_id"], False)
            found[name][c["object_id"]] |= h > 0
    rows = []
    for oid, cs in sorted(objs.items()):
        first = cs[0]
        tags = [tag_at.get((round(c["easting"], 2), round(c["northing"], 2)), "") for c in cs]
        tags = [t for t in tags if t]
        tag = max(tags, key=lambda x: (tags.count(x), -tags.index(x))) if tags else ""
        r = {"object_id": oid, "object": first["object"], "cell_id": first["cell_id"],
             "n_clicks": len(cs), "tag": tag if first["object"] == "pv" else ""}
        for name in vf.RUNS:
            r[f"found_{name}"] = int(found[name][oid]) if first["object"] == "pv" else ""
        rows.append(r)
    write_csv(L / "installations.csv", rows, list(rows[0]))

    # per-cell counts for every finished census cell
    cnt = Counter((r["cell_id"], r["object"]) for r in rows)
    crow = [{"cell_id": cid, "row": g["row"], "col": g["col"], "pv_installations": cnt[(cid, "pv")],
             "water_heaters": cnt[(cid, "water_heater")], "unsure": cnt[(cid, "unsure")]}
            for cid, g in grid.items()]
    write_csv(L / "census_cells.csv", crow, list(crow[0]))

    # random rooftop sample: label, stratum, area and cell; no building id, no coordinates
    with open(ROOT / "data/labels/sample.csv", encoding="utf-8-sig") as f:
        sample = {r["tile_id"]: r for r in csv.DictReader(f)}
    with open(ROOT / "data/labels/labels_raghav_2026-11-27.csv", encoding="utf-8-sig") as f:
        lab = list(csv.DictReader(f))
    from pyproj import Transformer
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)
    srows = []
    for r in lab:
        s = sample[r["tile_id"]]
        e, n = to_utm.transform(float(s["lon"]), float(s["lat"]))
        srows.append({"tile_id": r["tile_id"], "stratum": s["stratum"], "area_m2": s["area_m2"],
                      "cell_id": cell_of(e, n, grid), "label": r["label"]})
    write_csv(L / "rooftop_sample_labels.csv", srows, list(srows[0]))

    # checked detections: what each unmatched detection really was, by cell
    with open(ROOT / "data/verify/items.csv", encoding="utf-8") as f:
        vitems = {r["tile_id"]: r for r in csv.DictReader(f)}
    with open(ROOT / "data/labels/verify_items_raghav_2026-11-27.csv", encoding="utf-8-sig") as f:
        vlab = {r["tile_id"]: r["label"] for r in csv.DictReader(f)}
    vrows = [{"item_id": i, "cell_id": cell_of(float(v["easting"]), float(v["northing"]), grid),
              "area_m2": v["area_m2"], "runs": ";".join(sorted({m.rsplit(":", 1)[0] for m in v["members"].split(";")})),
              "category": vlab.get(i, "")} for i, v in vitems.items()]
    write_csv(L / "checked_detections.csv", vrows, list(vrows[0]))
    return {"installations": len(rows), "cells": len(crow), "sample": len(srows), "checked": len(vrows)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT.parent / "solar-city-public"))
    out = Path(ap.parse_args().out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    # clear previous export, keeping its .git
    for p in out.iterdir():
        if p.name != ".git":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    n = 0
    for p in tracked():
        if excluded(p):
            continue
        dst = out / p
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / p, dst)
        n += 1
    stats = public_labels(out)
    # safety net: no remaining tracked CSV may carry coordinate columns
    bad = []
    for f in out.rglob("*.csv"):
        if "tools/label/mock" in f.relative_to(out).as_posix():   # placeholder coordinates only
            continue
        with open(f, encoding="utf-8-sig") as fh:
            head = fh.readline().lower()
        if any(h in head.split(",") or h + "\n" in head for h in COORD_HEADERS) or any(
                f",{h}," in "," + head.strip() + "," for h in COORD_HEADERS):
            bad.append(str(f.relative_to(out)))
    if bad:
        raise SystemExit("coordinate columns found in public copy: " + ", ".join(bad))
    for p in ("CLAUDE.md",):
        assert not (out / p).exists()
    print(f"copied {n} files to {out}; public labels: {stats}")


if __name__ == "__main__":
    main()
