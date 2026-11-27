"""Synthetic tests for src/evaluate.py. No study data is read.

Scene (pixel 1 m, 100 x 100 m, top-left at E 1000, N 2100), two 40 m census cells:
  cell A (done):     E 1000-1040, N 2060-2100
  cell B (not done): E 1040-1080, N 2060-2100
Blobs of probability 0.9 unless noted:
  b1  in A, PV click on it                         -> TP, mark hit
  b2  in A, water-heater click on it              -> FP (water heater)
  b3  in A, no click                              -> unverified FP / or checked by human
  b4  in A, prob 0.4, PV click one pixel (1 m, centre to centre) beside it   -> hit only below 0.4 and within buffer
  b5  in B (cell not done), PV click              -> ignored entirely
  PV click in A on empty ground                   -> missed mark (FN)
"""
import csv
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import evaluate as ev  # noqa: E402

X0, Y0 = 1000.0, 2100.0


def px_center(row, col):
    return X0 + col + 0.5, Y0 - row - 0.5


@pytest.fixture()
def scene(tmp_path):
    import rasterio
    from affine import Affine
    a = np.zeros((100, 100), np.float32)
    a[5:9, 5:9] = 0.9      # b1
    a[5:7, 20:22] = 0.9    # b2
    a[25:28, 25:28] = 0.9  # b3
    a[15:18, 30:33] = 0.4  # b4
    a[10:14, 50:54] = 0.9  # b5 (cell B)
    a[90:100, 90:100] = -1  # nodata corner
    prob = tmp_path / "prob.tif"
    with rasterio.open(prob, "w", driver="GTiff", height=100, width=100, count=1, dtype="float32",
                       crs="EPSG:32644", transform=Affine(1, 0, X0, 0, -1, Y0), nodata=-1) as d:
        d.write(a, 1)
    grid = tmp_path / "grid.csv"
    with open(grid, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cell_id", "row", "col", "core_minx", "core_miny", "core_maxx", "core_maxy",
                    "img_minx", "img_maxy", "px_m", "img_px", "valid_frac", "crop_path"])
        w.writerow(["A", 0, 0, 1000, 2060, 1040, 2100, 996, 2104, 0.06, 800, 1, "x"])
        w.writerow(["B", 0, 1, 1040, 2060, 1080, 2100, 1036, 2104, 0.06, 800, 1, "x"])
    census = tmp_path / "census_t.csv"
    marks = [("A", "pv", *px_center(6, 6)),         # on b1
             ("A", "water_heater", *px_center(5, 20)),  # on b2
             ("A", "pv", *px_center(16, 33)),       # 1 m right of b4's last column (32)
             ("A", "pv", *px_center(35, 5)),        # empty ground
             ("B", "pv", *px_center(11, 51))]       # on b5, cell not done
    with open(census, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["record", "cell_id", "object", "px_x", "px_y", "easting", "northing",
                    "status", "note", "labeller", "timestamp"])
        for cid, obj, e, n in marks:
            w.writerow(["mark", cid, obj, 0, 0, e, n, "", "", "t", "2026-11-27T10:00:00+05:30"])
        w.writerow(["cell", "A", "", "", "", "", "", "done", "", "t", "2026-11-27T10:00:00+05:30"])
        w.writerow(["cell", "B", "", "", "", "", "", "open", "", "t", "2026-11-27T10:00:00+05:30"])
    return prob, grid, census


def run(scene, thr, buffer=1.5, verify=None):
    prob, grid, census = scene
    ras = ev.load_raster(prob)
    cen = ev.load_census([census])
    g = ev.load_grid(grid)
    dom = ev.domain_mask(ras, g, cen.done_cells)
    marks = [m for m in cen.marks if ev.mark_in_domain(ras, g, cen.done_cells, m)]
    lab, keep = ev.objects(ras, thr, dom)
    ver = {}
    if verify:
        ref_lab, _ = ev.objects(ras, 0.1, dom)
        ver = ev.inherit_verify(lab, keep, ref_lab, verify)
    return ev.score(ras, lab, keep, marks, buffer, ver), dom, marks


def test_domain_and_marks(scene):
    s, dom, marks = run(scene, 0.5)
    assert dom.sum() == 40 * 40               # only cell A's core
    assert len(marks) == 4                    # cell B's mark dropped
    assert s["n_gt_pv"] == 3


def test_high_threshold(scene):
    s, _, _ = run(scene, 0.5)
    # objects touching A: b1, b2, b3 (b4 is below 0.5, b5 is in B)
    assert s["n_obj"] == 3
    assert s["tp_obj"] == 1 and s["fp_water_heater"] == 1 and s["unverified"] == 1
    assert s["tp_marks"] == 1
    assert s["recall"] == pytest.approx(1 / 3)
    assert s["precision"] == pytest.approx(1 / 3)
    assert s["precision_checked_only"] == pytest.approx(1 / 2)


def test_low_threshold_and_buffer(scene):
    s, _, _ = run(scene, 0.3)
    assert s["n_obj"] == 4 and s["tp_obj"] == 2 and s["tp_marks"] == 2
    s0, _, _ = run(scene, 0.3, buffer=0.0)    # the off-edge click no longer counts
    assert s0["tp_marks"] == 1


def test_verify_inherits_and_census_miss(scene):
    prob, grid, census = scene
    ras = ev.load_raster(prob)
    dom = ev.domain_mask(ras, ev.load_grid(grid), {"A"})
    ref_lab, _ = ev.objects(ras, 0.1, dom)
    b3_ref = int(ref_lab[26, 26])
    s, _, _ = run(scene, 0.5, verify={b3_ref: "pv"})
    assert s["tp_obj"] == 2 and s["census_miss"] == 1 and s["unverified"] == 0
    assert s["recall"] == pytest.approx(1 / 3)     # recall is on census marks only
    s2, _, _ = run(scene, 0.5, verify={b3_ref: "tarpaulin"})
    assert s2["fp_other_checked"] == 1 and '"tarpaulin": 1' in s2["fp_by_category"]


def test_nodata_not_detected(scene):
    prob, _, _ = scene
    ras = ev.load_raster(prob)
    assert not ras.valid[95, 95] and ras.prob[95, 95] == 0


def test_cli_sweep_and_candidates(scene, tmp_path):
    prob, grid, census = scene
    out = tmp_path / "sweep.csv"
    ev.main(["sweep", "--prob", str(prob), "--census", str(census), "--grid", str(grid),
             "--out", str(out), "--thresholds", "0.3", "0.5"])
    rows = list(csv.DictReader(open(out)))
    assert [r["threshold"] for r in rows] == ["0.3", "0.5"]
    cand = tmp_path / "cand.csv"
    ev.main(["candidates", "--prob", str(prob), "--census", str(census), "--grid", str(grid),
             "--out", str(cand), "--thr", "0.1"])
    c = list(csv.DictReader(open(cand)))
    assert len(c) == 1                                  # only b3 is unmatched
    assert float(c[0]["easting"]) == pytest.approx(X0 + 26.5)
    assert float(c[0]["northing"]) == pytest.approx(Y0 - 26.5)


def test_subpixel_buffer():
    """Pixel 0.5725 m, one-pixel object, click 0.1 m beside its edge: a 0.5 m buffer must hit."""
    px = 0.5725
    a = np.zeros((10, 10), np.float32)
    a[5, 5] = 0.9
    ras = ev.Raster(a, np.ones_like(a, bool), 0.0, 10 * px, px)
    lab, keep = ev.objects(ras, 0.5, np.ones_like(a, bool))
    e = 6 * px + 0.1                     # 0.1 m east of the object's east edge
    n = 10 * px - 5.5 * px               # row 5, centre
    m = [{"object": "pv", "easting": e, "northing": n, "cell_id": "x"}]
    assert ev.match_marks(ras, lab, keep, m, 0.5) == [keep[0]]
    assert ev.match_marks(ras, lab, keep, m, 0.05) == [0]


def test_no_detections_gives_f1_zero():
    a = np.zeros((10, 10), np.float32)
    ras = ev.Raster(a, np.ones_like(a, bool), 0.0, 10.0, 1.0)
    lab, keep = ev.objects(ras, 0.5, np.ones_like(a, bool))
    s = ev.score(ras, lab, keep, [{"object": "pv", "easting": 2.5, "northing": 7.5, "cell_id": "x"}], 1.5)
    assert s["n_obj"] == 0 and s["recall"] == 0 and s["f1"] == 0
    assert s["precision"] != s["precision"]          # nan: undefined


def test_recall_per_installation(scene):
    """Two clicks on b1 with one oid count as one installation, found once."""
    prob, grid, census = scene
    ras = ev.load_raster(prob)
    cen = ev.load_census([census])
    g = ev.load_grid(grid)
    dom = ev.domain_mask(ras, g, cen.done_cells)
    marks = [m for m in cen.marks if ev.mark_in_domain(ras, g, cen.done_cells, m)]
    e, n = px_center(7, 7)
    marks.append({"cell_id": "A", "object": "pv", "easting": e, "northing": n})   # second click on b1
    for m in marks:
        if m["object"] == "pv":
            m["oid"] = "b1" if abs(m["easting"] - e) < 2 and abs(m["northing"] - n) < 2 else str(m["easting"])
    lab, keep = ev.objects(ras, 0.5, dom)
    s = ev.score(ras, lab, keep, marks, 1.5)
    assert s["n_gt_pv"] == 3 and s["tp_marks"] == 1
