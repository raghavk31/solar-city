"""Make small smoke-test tile sets from the public Jiang 2021 PV01 tiles.

Usage (any env with numpy, pillow, opencv):
    .venv-roofpedia/Scripts/python.exe src/models/prep_test_tiles.py --gsd 0.3
    .venv-roofpedia/Scripts/python.exe src/models/prep_test_tiles.py --gsd 0.5

PV01 tiles are 256 x 256 px at 0.1 m (drone, CC-BY 4.0, Zenodo 10.5281/zenodo.5171712).
This script area-averages them (cv2.INTER_AREA) to a coarser pixel size, which is a
reasonable stand-in for a coarser sensor, and writes RGB PNGs plus the matching
ground-truth masks (0/255) so the overlays can be checked by eye.

Output: data/public/jiang2021/test_tiles_<gsd>m/{images,masks}/<tile_id>.png
This is smoke-test data only. It is not study imagery and not an evaluation set.
"""
import argparse
import os

import cv2
import numpy as np
from PIL import Image

ROOT = os.path.join("data", "public", "jiang2021", "PV01")
SRC_GSD = 0.1

# Chosen by panel-area fraction so that each tile has some roof context around the panels.
TILES = [
    ("PV01_Rooftop_FlatConcrete", "PV01_325321_1205478"),
    ("PV01_Rooftop_FlatConcrete", "PV01_325365_1205367"),
    ("PV01_Rooftop_FlatConcrete", "PV01_325414_1205353"),
    ("PV01_Rooftop_Brick", "PV01_325563_1204534"),
    ("PV01_Rooftop_Brick", "PV01_325500_1203825"),
    ("PV01_Rooftop_Brick", "PV01_325346_1203794"),
    ("PV01_Rooftop_SteelTile", "PV01_325141_1204229"),
    ("PV01_Rooftop_SteelTile", "PV01_325148_1204235"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gsd", type=float, required=True, help="target pixel size in metres")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = a.out or os.path.join("data", "public", "jiang2021", f"test_tiles_{a.gsd:g}m")
    os.makedirs(os.path.join(out, "images"), exist_ok=True)
    os.makedirs(os.path.join(out, "masks"), exist_ok=True)
    f = SRC_GSD / a.gsd
    for sub, tid in TILES:
        img = np.array(Image.open(os.path.join(ROOT, sub, tid + ".bmp")).convert("RGB"))
        lab = np.array(Image.open(os.path.join(ROOT, sub, tid + "_label.bmp")).convert("L")) > 0
        size = max(1, round(img.shape[1] * f)), max(1, round(img.shape[0] * f))
        img_s = cv2.resize(img, size, interpolation=cv2.INTER_AREA)
        lab_s = cv2.resize(lab.astype(np.float32), size, interpolation=cv2.INTER_AREA) >= 0.5
        Image.fromarray(img_s).save(os.path.join(out, "images", tid + ".png"))
        Image.fromarray((lab_s * 255).astype(np.uint8)).save(os.path.join(out, "masks", tid + ".png"))
    print(f"wrote {len(TILES)} tiles of {size[0]}x{size[1]} px at {a.gsd} m to {out}")


if __name__ == "__main__":
    main()
