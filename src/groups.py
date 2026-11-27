"""Turn census clicks into objects (installations).

Some census clicks mark separate panel groups of one installation. Clicks of the same type
within LINK_M of each other (chained) are proposed as one candidate group; the owner
decides for each multi-click group whether it is one installation or several.

  .venv/Scripts/python.exe src/groups.py prep     # -> data/groups/items.csv + crops
  # owner answers in tools/label/groups.html, exports data/labels/groups_<name>_<date>.csv
  .venv/Scripts/python.exe src/groups.py apply data/labels/groups_*.csv
      # -> data/labels/census_objects.csv: one row per click with its object id

census_objects.csv is what evaluate.py uses to count recall per installation.
"""
from __future__ import annotations

import argparse
import csv
import glob
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402

OUT = ROOT / "data" / "groups"
LINK_M = 3.5
CROP_PX = 400


def candidate_groups():
    cen = ev.load_census(sorted(glob.glob(str(ROOT / "data/labels/census_*.csv"))))
    marks = cen.marks
    groups = []
    for obj in ("pv", "water_heater", "unsure"):
        idx = [i for i, m in enumerate(marks) if m["object"] == obj]
        par = {i: i for i in idx}

        def f(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                i, j = idx[a], idx[b]
                if math.dist((marks[i]["easting"], marks[i]["northing"]),
                             (marks[j]["easting"], marks[j]["northing"])) < LINK_M:
                    par[f(i)] = f(j)
        by = {}
        for i in idx:
            by.setdefault(f(i), []).append(i)
        for members in by.values():
            members.sort(key=lambda i: (-marks[i]["northing"], marks[i]["easting"]))
            groups.append((obj, members))
    groups.sort(key=lambda g: (-marks[g[1][0]]["northing"], marks[g[1][0]]["easting"]))
    return marks, groups


def key(m):
    return f'{m["cell_id"]}|{m["object"]}|{m["easting"]:.2f}|{m["northing"]:.2f}'


def cmd_prep(_):
    import rasterio
    from PIL import Image, ImageDraw
    import census_grid as cg
    marks, groups = candidate_groups()
    (OUT / "crops").mkdir(parents=True, exist_ok=True)
    rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        k = 0
        for obj, mem in groups:
            if len(mem) < 2:
                continue
            k += 1
            gid = f"g_{k:03d}"
            e = sum(marks[i]["easting"] for i in mem) / len(mem)
            n = sum(marks[i]["northing"] for i in mem) / len(mem)
            rgb, _ = cg.render(src, e - 24.0, n + 24.0)
            off = (cg.IMG_PX - CROP_PX) // 2
            sub = rgb[off:off + CROP_PX, off:off + CROP_PX]
            Image.fromarray(sub).save(OUT / "crops" / f"{gid}_raw.png")
            im = Image.fromarray(sub)
            d = ImageDraw.Draw(im)
            x0, y0 = e - 12.0, n + 12.0
            for t, i in enumerate(mem, 1):
                px, py = (marks[i]["easting"] - x0) / cg.PX_M, (y0 - marks[i]["northing"]) / cg.PX_M
                d.ellipse([px - 7, py - 7, px + 7, py + 7], outline=(255, 0, 255), width=3)
                d.text((px + 9, py - 9), str(t), fill=(255, 255, 0))
            path = OUT / "crops" / f"{gid}.png"
            im.save(path)
            rows.append({"tile_id": gid, "easting": round(e, 2), "northing": round(n, 2), "object": obj,
                         "n_clicks": len(mem), "members": ";".join(key(marks[i]) for i in mem),
                         "crop_path": path.relative_to(ROOT).as_posix()})
    with open(OUT / "items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} multi-click groups -> data/groups/items.csv "
          f"({sum(1 for o, m in groups if len(m) == 1)} single clicks need no check)")


def cmd_apply(args):
    marks, groups = candidate_groups()
    answers = {}
    for p in sorted({p for pat in args.files for p in glob.glob(pat)}):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                old = answers.get(r["tile_id"])
                if old is None or r["timestamp"] >= old["timestamp"]:
                    answers[r["tile_id"]] = r
    # splits for "mixed" groups: data/labels/groups_splits.csv, columns tile_id,parts
    # where parts is like "1-7;8-15" (click numbers as drawn on the crop)
    splits = {}
    sp = ROOT / "data" / "labels" / "groups_splits.csv"
    if sp.exists():
        with open(sp, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                parts = []
                for chunk in r["parts"].split(";"):
                    a, _, b = chunk.strip().partition("-")
                    parts.append(list(range(int(a), int(b or a) + 1)))
                splits[r["tile_id"]] = parts
    rows, k, missing, mixed = [], 0, 0, []
    gk = 0
    for obj, mem in groups:
        if len(mem) == 1:
            k += 1
            rows.append({**marks[mem[0]], "object_id": f"o_{k:03d}", "group": ""})
            continue
        gk += 1
        gid = f"g_{gk:03d}"
        ans = answers.get(gid, {}).get("label")
        if ans is None:
            missing += 1
        if ans == "one":
            k += 1
            for i in mem:
                rows.append({**marks[i], "object_id": f"o_{k:03d}", "group": gid})
        elif ans == "mixed" and gid in splits:
            covered = sorted(n for part in splits[gid] for n in part)
            if covered != list(range(1, len(mem) + 1)):
                raise SystemExit(f"{gid}: split {splits[gid]} does not cover clicks 1..{len(mem)} exactly")
            for part in splits[gid]:
                k += 1
                for n in part:
                    rows.append({**marks[mem[n - 1]], "object_id": f"o_{k:03d}", "group": gid})
        else:                          # separate, mixed or unanswered: one object per click
            if ans == "mixed":
                mixed.append(gid)
            for i in mem:
                k += 1
                rows.append({**marks[i], "object_id": f"o_{k:03d}", "group": gid})
    out = ROOT / "data" / "labels" / "census_objects.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["object_id", "object", "cell_id", "easting", "northing", "group"])
        w.writeheader()
        for r in rows:
            w.writerow({c: r[c] for c in w.fieldnames})
    per = {}
    for r in rows:
        per.setdefault(r["object"], set()).add(r["object_id"])
    print(f"wrote {out}: " + ", ".join(f"{o} {len(s)} objects" for o, s in per.items()))
    if missing:
        print(f"WARNING: {missing} groups unanswered, treated as separate")
    if mixed:
        print("mixed groups treated as separate, check by hand:", mixed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("prep")
    a = sub.add_parser("apply")
    a.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    {"prep": cmd_prep, "apply": cmd_apply}[args.cmd](args)


if __name__ == "__main__" and not (len(sys.argv) > 1 and sys.argv[1] in ("prep2", "apply2")):
    main()


# ---------------------------------------------------------------- round 2
# Round 1 linked clicks within 3.5 m. Large arrays clicked at both ends can be further
# apart, so round 2 shows PV installations whose clicks come within ROUND2_M of each
# other, and the owner decides again. Ids are h_###, numbers on the crop are per
# installation (all clicks of installation 1 are labelled 1).
ROUND2_M = 8.0


def round2_groups():
    path = ROOT / "data" / "labels" / "census_objects.csv"
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    objs = {}
    for r in rows:
        if r["object"] == "pv":
            objs.setdefault(r["object_id"], []).append((float(r["easting"]), float(r["northing"])))
    ids = sorted(objs)
    par = {i: i for i in ids}

    def f(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            if min(math.dist(p, q) for p in objs[ids[a]] for q in objs[ids[b]]) < ROUND2_M:
                par[f(ids[a])] = f(ids[b])
    by = {}
    for i in ids:
        by.setdefault(f(i), []).append(i)
    groups = [sorted(g) for g in by.values() if len(g) > 1]
    groups.sort(key=lambda g: g[0])
    return rows, objs, groups


def cmd_prep2(_):
    import rasterio
    from PIL import Image, ImageDraw
    import census_grid as cg
    rows, objs, groups = round2_groups()
    out_rows = []
    with rasterio.open(cg.MAIN_TIF) as src:
        for k, g in enumerate(groups, 1):
            gid = f"h_{k:03d}"
            pts = [p for o in g for p in objs[o]]
            e = sum(p[0] for p in pts) / len(pts)
            n = sum(p[1] for p in pts) / len(pts)
            rgb, _ = cg.render(src, e - 24.0, n + 24.0)
            off = (cg.IMG_PX - CROP_PX) // 2
            sub = rgb[off:off + CROP_PX, off:off + CROP_PX]
            Image.fromarray(sub).save(OUT / "crops" / f"{gid}_raw.png")
            im = Image.fromarray(sub)
            d = ImageDraw.Draw(im)
            x0, y0 = e - 12.0, n + 12.0
            for t, o in enumerate(g, 1):
                for (pe, pn) in objs[o]:
                    px, py = (pe - x0) / cg.PX_M, (y0 - pn) / cg.PX_M
                    d.ellipse([px - 7, py - 7, px + 7, py + 7], outline=(255, 0, 255), width=3)
                    d.text((px + 9, py - 9), str(t), fill=(255, 255, 0))
            path = OUT / "crops" / f"{gid}.png"
            im.save(path)
            out_rows.append({"tile_id": gid, "easting": round(e, 2), "northing": round(n, 2), "object": "pv",
                             "n_clicks": len(g), "members": ";".join(g),
                             "crop_path": path.relative_to(ROOT).as_posix()})
    with open(OUT / "items2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0]))
        w.writeheader()
        w.writerows(out_rows)
    print(f"{len(out_rows)} round-2 groups ({sum(len(g) for g in groups)} installations) -> data/groups/items2.csv")


def cmd_apply2(args):
    rows, objs, groups = round2_groups()
    answers = {}
    for p in sorted({p for pat in args.files for p in glob.glob(pat)}):
        with open(p, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["tile_id"].startswith("h_"):
                    old = answers.get(r["tile_id"])
                    if old is None or r["timestamp"] >= old["timestamp"]:
                        answers[r["tile_id"]] = r
    splits = {}
    sp = ROOT / "data" / "labels" / "groups_splits.csv"
    if sp.exists():
        with open(sp, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["tile_id"].startswith("h_"):
                    splits[r["tile_id"]] = [[int(x) for x in rng_expand(c)] for c in r["parts"].split(";")]
    remap, missing = {}, 0
    for k, g in enumerate(groups, 1):
        gid = f"h_{k:03d}"
        ans = answers.get(gid, {}).get("label")
        if ans is None:
            missing += 1
        if ans == "one":
            for o in g:
                remap[o] = g[0]
        elif ans == "mixed" and gid in splits:
            for part in splits[gid]:
                for n in part:
                    remap[g[n - 1]] = g[part[0] - 1]
    for r in rows:
        r["object_id"] = remap.get(r["object_id"], r["object_id"])
    path = ROOT / "data" / "labels" / "census_objects.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n_pv = len({r["object_id"] for r in rows if r["object"] == "pv"})
    print(f"rewrote {path}: {n_pv} PV installations after round 2"
          + (f"; WARNING {missing} groups unanswered, left separate" if missing else ""))


def rng_expand(chunk):
    a, _, b = chunk.strip().partition("-")
    return range(int(a), int(b or a) + 1)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] in ("prep2", "apply2"):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("files", nargs="*")
    a = ap.parse_args()
    {"prep2": cmd_prep2, "apply2": cmd_apply2}[a.cmd](a)
