"""Tests for src/verify.py merge and apply, on synthetic data only."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import verify as vf  # noqa: E402


def test_merge_joins_close_candidates_across_runs():
    c = [{"run": "a", "ref_id": 1, "e": 0.0, "n": 0.0, "area": 5},
         {"run": "b", "ref_id": 7, "e": 2.0, "n": 0.0, "area": 9},    # 2 m away: same item
         {"run": "b", "ref_id": 8, "e": 10.0, "n": 0.0, "area": 3}]   # far: separate item
    items = vf.merge(c)
    assert len(items) == 2
    big = [it for it in items if len(it["members"]) == 2][0]
    assert {m["run"] for m in big["members"]} == {"a", "b"} and big["area"] == 9


def test_apply_expands_items_to_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(vf, "OUT", tmp_path)
    monkeypatch.setattr(vf, "ROOT", tmp_path)
    (tmp_path / "data" / "labels").mkdir(parents=True)
    with open(tmp_path / "items.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tile_id", "members"])
        w.writerow(["v_0001", "nrel:3;roof:11"])
        w.writerow(["v_0002", "nrel:4"])
    lab = tmp_path / "verify_items_t.csv"
    with open(lab, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tile_id", "easting", "northing", "label", "note", "labeller", "timestamp"])
        w.writerow(["v_0001", "", "", "tarpaulin", "", "t", "2026-11-27T10:00:00+05:30"])
        w.writerow(["v_0001", "", "", "pv", "", "t", "2026-11-27T11:00:00+05:30"])   # later wins
    vf.main(["apply", str(lab)])
    nrel = list(csv.DictReader(open(tmp_path / "data/labels/verify_nrel.csv")))
    roof = list(csv.DictReader(open(tmp_path / "data/labels/verify_roof.csv")))
    assert nrel == [{"ref_id": "3", "category": "pv", "item_id": "v_0001"}]
    assert roof[0]["ref_id"] == "11" and roof[0]["category"] == "pv"
