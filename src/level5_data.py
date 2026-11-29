"""Level 5 data: imagery, labels, the strict spatial split, and training patches.

Everything here works at 0.3 m per pixel on the UTM 44N copy of the mosaic
(data/raw/vijayawada/vjwd_0p30m.tif), the same scale the zero-shot runs used.

The split
---------
The census cells are split into two halves by the checkerboard of 160 m blocks from
src/heldout.py (half_of). One half is the TEST half and is never used for training or
for any choice (no pixels, no clicks, no checks). The other half is the training half;
a few of its blocks are held out as VALIDATION blocks for early stopping and for picking
the threshold. The rest are TRAIN blocks.

A training patch must lie wholly inside TRAIN cells (or outside every cell, which is the
mosaic's empty border), with one extra pixel of margin
because the 40 m cell edges fall in the middle of 0.3 m pixels. assert_patches_clear()
checks this again with plain geometry (patch rectangles against the test cells' squares).

Patches
-------
PATCH = 32 px (9.6 m). A patch is "PV" if a PV click lies within JITTER px of its centre,
and "not PV" if no PV, unsure or edge/blur click lies within NEG_MARGIN_M of its centre.
Hard negatives are patches centred (with jitter) on things the owner checked and said were
not PV: dark surfaces, sheet roofs, tarpaulins, vegetation or ground, water heaters, plus
the census's own water-heater clicks.

No coordinates are ever printed by this module.
"""
from __future__ import annotations

import csv
import glob
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import evaluate as ev  # noqa: E402
from heldout import BLOCK, half_of  # noqa: E402

TIF = ROOT / "data/raw/vijayawada/vjwd_0p30m.tif"
PV01 = ROOT / "data/public/jiang2021/PV01"
CELL_M = 40.0
PATCH = 32                 # pixels, 9.6 m at 0.3 m
JITTER = 6                 # a positive's click lies within +-6 px (1.8 m) of the patch centre
NEG_MARGIN_M = 8.0         # random and hard negatives: no PV / unsure click this close to the centre
HARD_CATS = ("dark_surface", "sheet_roof", "tarpaulin", "vegetation_ground", "water_heater")
ROLE_CODE = {"none": 0, "train": 1, "val": 2, "test": 3}


# ---------------------------------------------------------------- loading
@dataclass
class Site:
    rgb: np.ndarray            # H x W x 3 uint8, invalid pixels set to 0
    valid: np.ndarray          # H x W bool
    x0: float
    y0: float
    px: float
    grid: dict                 # cell_id -> grid row (dict of strings)
    done: set                  # finished cells (all of them, here)

    def to_px(self, e, n):
        return (self.y0 - np.asarray(n)) / self.px, (np.asarray(e) - self.x0) / self.px


def load_site() -> Site:
    import rasterio
    with rasterio.open(TIF) as r:
        assert r.crs.to_epsg() == 32644
        t = r.transform
        rgb = np.moveaxis(r.read(), 0, -1)
        valid = r.read_masks(1) > 0          # validity is carried by the internal mask
    rgb = rgb.copy()
    rgb[~valid] = 0
    grid = ev.load_grid()
    cen = ev.load_census(sorted(glob.glob(str(ROOT / "data/labels/census_*.csv"))))
    return Site(rgb, valid, t.c, t.f, t.a, grid, cen.done_cells)


@dataclass
class Labels:
    marks: list                # census clicks: object, easting, northing, cell_id, oid, tag, blur
    checks: list               # checked detections: easting, northing, area_m2, label, cell_id
    score_marks: list = field(default_factory=list)   # marks used for scoring (edge/blur PV removed)


def load_labels(site: Site, include_level5=False) -> Labels:
    """include_level5: also read the owner's checks of the Level 5 models' new detections
    (data/verify/level5_items.csv, src/level5_verify.py). Off by default, so the committed
    Level 5 notebook reproduces its numbers; on for re-scoring only, never for training."""
    cen = ev.load_census(sorted(glob.glob(str(ROOT / "data/labels/census_*.csv"))))
    ev.attach_objects(cen.marks)                      # installation id per PV click
    # installation tags (typical, small, edge_or_blur, ...), one per click, as src/arrays.py
    with open(ROOT / "data/arrays/items.csv", encoding="utf-8") as f:
        items = list(csv.DictReader(f))
    with open(sorted(glob.glob(str(ROOT / "data/labels/arrays_*.csv")))[-1], encoding="utf-8-sig") as f:
        tag_by_tile = {r["tile_id"]: r["label"] for r in csv.DictReader(f)}
    tag_at = {(round(float(i["easting"]), 2), round(float(i["northing"]), 2)): tag_by_tile.get(i["tile_id"])
              for i in items}
    for m in cen.marks:
        m["tag"] = tag_at.get((round(m["easting"], 2), round(m["northing"], 2))) if m["object"] == "pv" else None
    # an installation takes the most common tag among its clicks (ties: the first click's tag)
    by_oid = {}
    for m in cen.marks:
        if m["object"] == "pv":
            by_oid.setdefault(m.get("oid", id(m)), []).append(m)
    for ms in by_oid.values():
        t = [m["tag"] for m in ms]
        best = max(t, key=lambda x: (t.count(x), -t.index(x)))
        for m in ms:
            m["inst_tag"] = best
    # edge/blur (and not_pv) clicks are left out of scoring, exactly as src/heldout.py does
    for m in cen.marks:
        m["blur"] = m["object"] == "pv" and m["tag"] in ("edge_or_blur", "not_pv")
    score_marks = [m for m in cen.marks if not m["blur"]]

    with open(ROOT / "data/verify/items.csv", encoding="utf-8") as f:
        vitems = {r["tile_id"]: r for r in csv.DictReader(f)}
    # Level 5 check rounds: seed 0 (level5_verify.py), then the other seeds (level5_seeds.py)
    for l5 in (ROOT / "data/verify/level5_items.csv", ROOT / "data/verify/level5seeds_items.csv"):
        if include_level5 and l5.exists():
            with open(l5, encoding="utf-8") as f:
                vitems.update({r["tile_id"]: r for r in csv.DictReader(f)})
    labels = {}
    for p in sorted(glob.glob(str(ROOT / "data/labels/verify_items_*.csv"))):
        with open(p, encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                old = labels.get(r["tile_id"])
                if old is None or r["timestamp"] >= old["timestamp"]:
                    labels[r["tile_id"]] = r
    checks = []
    for tid, r in labels.items():
        it = vitems.get(tid)
        if it is None:
            continue
        e, n = float(it["easting"]), float(it["northing"])
        checks.append({"item": tid, "easting": e, "northing": n, "area_m2": float(it["area_m2"]),
                       "label": r["label"], "cell_id": cell_at(site.grid, e, n)})
    return Labels(cen.marks, checks, score_marks)


def grid_origin(grid):
    g = next(iter(grid.values()))
    return float(g["core_minx"]) - int(g["col"]) * CELL_M, float(g["core_maxy"]) + int(g["row"]) * CELL_M


def cell_at(grid, e, n):
    """The cell whose 40 m core contains the point, or None."""
    gx, gy = grid_origin(grid)
    cid = f"c_r{int(math.floor((gy - n) / CELL_M)):03d}_c{int(math.floor((e - gx) / CELL_M)):03d}"
    return cid if cid in grid else None


def block_of(g):
    return int(g["row"]) // BLOCK, int(g["col"]) // BLOCK


# ---------------------------------------------------------------- the split
def make_split(site: Site, labels: Labels, train_half: int, val_share=0.2, seed=0):
    """cell_id -> 'train' | 'val' | 'test'. Validation blocks are drawn at random (fixed seed)
    from the training half until they hold at least val_share of its PV installations."""
    roles = {}
    blocks = {}
    for cid in site.done:
        g = site.grid[cid]
        if half_of(g) == train_half:
            blocks.setdefault(block_of(g), []).append(cid)
        else:
            roles[cid] = "test"
    inst_in_block = {}
    for m in labels.score_marks:
        if m["object"] == "pv" and m["cell_id"] in site.grid and m["cell_id"] not in roles:
            inst_in_block.setdefault(block_of(site.grid[m["cell_id"]]), set()).add(m.get("oid"))
    total = len(set().union(*inst_in_block.values())) if inst_in_block else 0
    order = sorted(blocks)
    np.random.default_rng(seed).shuffle(order)
    val_blocks, got = set(), set()
    for b in order:
        if len(got) >= val_share * total:
            break
        val_blocks.add(b)
        got |= inst_in_block.get(b, set())
    for b, cells in blocks.items():
        for cid in cells:
            roles[cid] = "val" if b in val_blocks else "train"
    return roles


def role_raster(site: Site, roles: dict) -> np.ndarray:
    """int8 raster: which role each 0.3 m pixel's centre falls in (0 none, 1 train, 2 val, 3 test)."""
    H, W = site.valid.shape
    out = np.zeros((H, W), np.int8)
    for cid, role in roles.items():
        g = site.grid[cid]
        r0, c0 = site.to_px(float(g["core_minx"]), float(g["core_maxy"]))
        r1, c1 = site.to_px(float(g["core_maxx"]), float(g["core_miny"]))
        i0, i1 = max(0, int(np.ceil(r0 - 0.5))), min(H, int(np.ceil(r1 - 0.5)))
        j0, j1 = max(0, int(np.ceil(c0 - 0.5))), min(W, int(np.ceil(c1 - 0.5)))
        out[i0:i1, j0:j1] = ROLE_CODE[role]
    return out


def _integral(a):
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), np.int64)
    s[1:, 1:] = a.astype(np.int64).cumsum(0).cumsum(1)
    return s


def _box_sum(s, r0, c0, h, w):
    return s[r0 + h, c0 + w] - s[r0, c0 + w] - s[r0 + h, c0] + s[r0, c0]


class Region:
    """Answers 'may a patch with top-left (r, c) be used for this role?' in constant time."""

    def __init__(self, site: Site, roles_px: np.ndarray, role: str, min_valid=0.3):
        self.H, self.W = roles_px.shape
        # pixels outside every census cell (mostly the mosaic's empty border) belong to no half
        # and may be used; pixels of any other role may not
        self.inside = _integral((roles_px == ROLE_CODE[role]) | (roles_px == 0))
        self.valid = _integral(site.valid)
        self.min_valid = min_valid

    def ok(self, r, c):
        # one pixel of margin all round: cell edges cut through pixels
        if r < 1 or c < 1 or r + PATCH + 1 > self.H or c + PATCH + 1 > self.W:
            return False
        if _box_sum(self.inside, r - 1, c - 1, PATCH + 2, PATCH + 2) != (PATCH + 2) ** 2:
            return False
        return _box_sum(self.valid, r, c, PATCH, PATCH) >= self.min_valid * PATCH * PATCH


# ---------------------------------------------------------------- patches
def _near(points_rc, r, c, dist_px):
    if len(points_rc) == 0:
        return False
    d = np.hypot(points_rc[:, 0] - r, points_rc[:, 1] - c)
    return bool((d < dist_px).any())


def build_patches(site: Site, labels: Labels, roles: dict, role: str, n_jitter=8, n_random=6000, seed=0):
    """Patches for one role ('train' or 'val'). Returns a dict of uint8 arrays N x 32 x 32 x 3,
    their top-left pixel positions, and how many sources had to be dropped.

    pos:  centred near PV clicks (and checked items the owner said were PV)
    hard: centred near checked non-PV items and census water-heater clicks
    rand: random places with no PV / unsure click nearby
    """
    rng = np.random.default_rng(seed)
    rpx = role_raster(site, roles)
    region = Region(site, rpx, role)
    cells = {c for c, r in roles.items() if r == role}

    def rc(e, n):
        r, c = site.to_px(e, n)
        return float(r), float(c)

    pv_src = [rc(m["easting"], m["northing"]) for m in labels.marks
              if m["object"] == "pv" and not m["blur"] and m["cell_id"] in cells]
    pv_src += [rc(k["easting"], k["northing"]) for k in labels.checks
               if k["label"] == "pv" and k["cell_id"] in cells]
    hard_src = [(rc(k["easting"], k["northing"]), k["label"]) for k in labels.checks
                if k["label"] in HARD_CATS and k["cell_id"] in cells]
    hard_src += [(rc(m["easting"], m["northing"]), "water_heater") for m in labels.marks
                 if m["object"] == "water_heater" and m["cell_id"] in cells]
    # anything that might be PV, anywhere on the site, keeps negatives away
    avoid = [rc(m["easting"], m["northing"]) for m in labels.marks if m["object"] in ("pv", "unsure")]
    avoid += [rc(k["easting"], k["northing"]) for k in labels.checks if k["label"] in ("pv", "unsure")]
    avoid = np.array(avoid)
    margin_px = NEG_MARGIN_M / site.px
    half = PATCH / 2

    def jittered(r, c, n, check_neg):
        out, tries = [], 0
        while len(out) < n and tries < 60 * n:
            tries += 1
            dr, dc = rng.integers(-JITTER, JITTER + 1, 2)
            r0, c0 = int(round(r - half + dr)), int(round(c - half + dc))
            if not region.ok(r0, c0):
                continue
            if check_neg and _near(avoid, r0 + half, c0 + half, margin_px):
                continue
            out.append((r0, c0))
        return out

    pos_rc, drop_pos = [], 0
    for r, c in pv_src:
        got = jittered(r, c, n_jitter, False)
        drop_pos += not got
        pos_rc += got
    hard_rc, hard_cat, drop_hard = [], [], 0
    for (r, c), cat in hard_src:
        got = jittered(r, c, n_jitter, True)
        drop_hard += not got
        hard_rc += got
        hard_cat += [cat] * len(got)
    rand_rc, tries = [], 0
    rr, cc = np.nonzero(rpx == ROLE_CODE[role])
    while len(rand_rc) < n_random and tries < 50 * n_random:
        tries += 1
        k = rng.integers(len(rr))
        r0, c0 = int(rr[k] - half), int(cc[k] - half)
        if region.ok(r0, c0) and not _near(avoid, r0 + half, c0 + half, margin_px):
            rand_rc.append((r0, c0))

    def cut(lst):
        if not lst:
            return np.zeros((0, PATCH, PATCH, 3), np.uint8)
        return np.stack([site.rgb[r:r + PATCH, c:c + PATCH] for r, c in lst])

    return {"pos": cut(pos_rc), "hard": cut(hard_rc), "rand": cut(rand_rc),
            "pos_rc": np.array(pos_rc).reshape(-1, 2), "hard_rc": np.array(hard_rc).reshape(-1, 2),
            "rand_rc": np.array(rand_rc).reshape(-1, 2), "hard_cat": np.array(hard_cat),
            "n_pos_src": len(pv_src), "n_hard_src": len(hard_src),
            "dropped_pos": drop_pos, "dropped_hard": drop_hard}


# ---------------------------------------------------------------- the leakage check
def patch_boxes(site: Site, rc):
    """UTM rectangles (minx, miny, maxx, maxy) of patches with top-left pixels rc."""
    rc = np.asarray(rc, float).reshape(-1, 2)
    minx = site.x0 + rc[:, 1] * site.px
    maxy = site.y0 - rc[:, 0] * site.px
    return np.stack([minx, maxy - PATCH * site.px, minx + PATCH * site.px, maxy], 1)


def assert_patches_clear(site: Site, rc, roles: dict, forbidden=("test",)):
    """Plain geometry, independent of the pixel raster used to pick the patches: no patch
    rectangle may overlap the 40 m square of any cell whose role is forbidden."""
    boxes = patch_boxes(site, rc)
    bad = 0
    for cid, role in roles.items():
        if role not in forbidden:
            continue
        g = site.grid[cid]
        ox = np.minimum(boxes[:, 2], float(g["core_maxx"])) - np.maximum(boxes[:, 0], float(g["core_minx"]))
        oy = np.minimum(boxes[:, 3], float(g["core_maxy"])) - np.maximum(boxes[:, 1], float(g["core_miny"]))
        bad += int(((ox > 0) & (oy > 0)).sum())
    assert bad == 0, f"{bad} patch/cell overlaps with {forbidden} cells"
    return len(boxes)


# ---------------------------------------------------------------- PV01 at 0.3 m
def pv01_patches(stride=8, min_pv_m2=1.0, val_share=0.2, seed=0):
    """Jiang 2021 PV01 tiles (0.1 m) area-averaged to 85 x 85 px (about 0.3 m), cut into
    32 px patches. 'PV' if at least min_pv_m2 of panel lies in the central 12 x 12 px (the
    area a jittered Vijayawada click can fall in); 'not PV' if the patch holds no panel at
    all; anything in between is dropped. Tiles are split 80/20 into train and validation."""
    from PIL import Image
    images = sorted(p for p in PV01.rglob("*.bmp") if not p.stem.endswith("_label"))
    size = 85
    px = 25.6 / size
    order = np.random.default_rng(seed).permutation(len(images))
    is_val = np.zeros(len(images), bool)
    is_val[order[: int(len(images) * val_share)]] = True
    X, y, v = [], [], []
    c0, c1 = PATCH // 2 - JITTER, PATCH // 2 + JITTER
    for t, p in enumerate(images):
        img = np.array(Image.open(p).convert("RGB").resize((size, size), Image.BOX))
        m = np.array(Image.open(p.with_name(p.stem + "_label.bmp")).convert("L")) > 0
        frac = np.array(Image.fromarray((m * 255).astype(np.uint8)).resize((size, size), Image.BOX)) / 255.0
        for r in range(0, size - PATCH + 1, stride):
            for c in range(0, size - PATCH + 1, stride):
                centre = frac[r + c0:r + c1, c + c0:c + c1].sum() * px * px
                whole = frac[r:r + PATCH, c:c + PATCH].sum()
                if centre >= min_pv_m2:
                    lab = 1
                elif whole == 0:
                    lab = 0
                else:
                    continue
                X.append(img[r:r + PATCH, c:c + PATCH])
                y.append(lab)
                v.append(is_val[t])
    return np.stack(X), np.array(y, np.int64), np.array(v), len(images)
