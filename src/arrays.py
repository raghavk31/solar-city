"""Phase 5 false negatives: tag every census PV array, then recall per tag for each model.

The owner tags all census arrays (not only the missed ones) without seeing model output,
so the tags are not biased by knowing which arrays the models missed.

  .venv/Scripts/python.exe src/arrays.py prep                 # crops -> data/arrays/
  # owner tags them in tools/label/arrays.html, exports data/labels/arrays_<name>_<date>.csv
  .venv/Scripts/python.exe src/arrays.py recall data/labels/arrays_*.csv   # -> reports/eval/recall_by_tag.csv
"""
from __future__ import annotations

import argparse
import csv
import glob
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402

OUT = ROOT / "data" / "arrays"
CROP_PX = 400
CIRCLE_M = 4.0


def census_pv(census_glob):
    paths = sorted(glob.glob(census_glob))
    cen = ev.load_census(paths)
    grid = ev.load_grid()
    pv = []
    for m in cen.marks:
        if m["object"] != "pv" or m["cell_id"] not in cen.done_cells:
            continue
        g = grid[m["cell_id"]]
        if float(g["core_minx"]) <= m["easting"] < float(g["core_maxx"]) and \
           float(g["core_miny"]) <= m["northing"] < float(g["core_maxy"]):
            pv.append(m)
    pv.sort(key=lambda m: (-m["northing"], m["easting"]))
    return pv


def cmd_prep(args):
    import rasterio
    from PIL import Image, ImageDraw
    import census_grid as cg
    pv = census_pv(args.census)
    (OUT / "crops").mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, m in enumerate(pv, 1):
            aid = f"a_{k:03d}"
            rgb, _ = cg.render(src, m["easting"] - 24.0, m["northing"] + 24.0)
            off = (cg.IMG_PX - CROP_PX) // 2
            sub = rgb[off:off + CROP_PX, off:off + CROP_PX]
            Image.fromarray(sub).save(OUT / "crops" / f"{aid}_raw.png")
            im = Image.fromarray(sub)
            d = ImageDraw.Draw(im)
            r = CIRCLE_M / cg.PX_M
            c = CROP_PX / 2
            d.ellipse([c - r, c - r, c + r, c + r], outline=(234, 179, 8), width=2)
            path = OUT / "crops" / f"{aid}.png"
            im.save(path)
            rows.append({"tile_id": aid, "easting": round(m["easting"], 2), "northing": round(m["northing"], 2),
                         "cell_id": m["cell_id"], "crop_path": path.relative_to(ROOT).as_posix()})
    with open(OUT / "items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} census PV arrays -> data/arrays/items.csv")


def cmd_recall(args):
    """Recall per owner tag for every run at its default threshold, counted per installation."""
    import verify as vf
    with open(OUT / "items.csv", encoding="utf-8", newline="") as f:
        items = {r["tile_id"]: r for r in csv.DictReader(f)}
    tags = {}
    for p in sorted({p for pat in args.files for p in glob.glob(pat)}):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                old = tags.get(r["tile_id"])
                if old is None or r["timestamp"] >= old["timestamp"]:
                    tags[r["tile_id"]] = r
    ids = [i for i in items if i in tags]
    marks = [{"object": "pv", "easting": float(items[i]["easting"]), "northing": float(items[i]["northing"]),
              "cell_id": items[i]["cell_id"]} for i in ids]
    ev.attach_objects(marks)               # installation ids, if census_objects.csv exists
    grid = ev.load_grid()
    out_rows = []
    for name, (prob, post, _) in vf.RUNS.items():
        thr = 0.35 if name.startswith("nrel") else 0.5
        ras = ev.load_raster(prob)
        done = {m["cell_id"] for m in marks} | set(grid)        # all cells were finished
        dom = ev.domain_mask(ras, grid, done)
        lab, keep = ev.objects(ras, thr, dom, vf_post(post))
        hits = ev.match_marks(ras, lab, keep, marks, ev.DEFAULT_BUFFER_M)
        # aggregate clicks to installations: found if any click is hit; tag = most common
        # tag among its clicks (ties: the first click's tag)
        inst = {}
        for i, m, h in zip(ids, marks, hits):
            o = m.get("oid", i)
            t, f = inst.get(o, ([], False))
            inst[o] = (t + [tags[i]["label"]], f or h > 0)
        per = {}
        for t_list, found in inst.values():
            t = max(t_list, key=lambda x: (t_list.count(x), -t_list.index(x)))
            n, k = per.get(t, (0, 0))
            per[t] = (n + 1, k + found)
        for t, (n, k) in sorted(per.items()):
            out_rows.append({"run": name, "threshold": thr, "tag": t, "arrays": n, "found": k,
                             "recall": round(k / n, 3) if n else ""})
        print(name, {t: f"{k}/{n}" for t, (n, k) in sorted(per.items())})
    out = ROOT / "reports" / "eval" / "recall_by_tag.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    print(f"wrote {out}; {len(ids)} of {len(items)} arrays tagged")


def vf_post(post):
    return ev.get_post(post)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep")
    p.add_argument("--census", default=str(ROOT / "data/labels/census_*.csv"))
    r = sub.add_parser("recall")
    r.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    {"prep": cmd_prep, "recall": cmd_recall}[a.cmd](a)


if __name__ == "__main__":
    main()
