"""Can chinh huong deo cam bien: xoay du lieu cua moi nguoi sao cho vector trong luc luc yen
trung voi huong chuan (mac dinh: trung binh cua cac nguoi duoc chon lam chuan, vd P1 va P2).
Xoay ca gia toc lan con quay bang cung 1 ma tran (Rodrigues). Khong sua file goc.
Chay: py align_orientation.py [--ref P1,P2] [vao.csv] [ra.csv]
      (mac dinh: data/raw.csv -> data/raw_aligned.csv)
Luu y: chi khu duoc do nghieng so voi phuong thang dung (2 bac tu do), khong khu duoc xoay quanh truc trong luc."""
import argparse, json, os
import numpy as np, pandas as pd
from config import RAW_CSV, MODEL_DIR

ap = argparse.ArgumentParser()
ap.add_argument("--ref", default="P1,P2")
ap.add_argument("src", nargs="?", default=RAW_CSV)
ap.add_argument("dst", nargs="?")
a = ap.parse_args()
dst = a.dst or os.path.join(os.path.dirname(a.src), "raw_aligned.csv")
d = pd.read_csv(a.src)
AC, GY = ["ax", "ay", "az"], ["gx", "gy", "gz"]

def rest_gravity(x):
    """Trung vi gia toc cua cac mau yen nhat (do lech gia toc nho nhat 25%) cua luot 'none'."""
    n = x[x.label == "none"] if (x.label == "none").any() else x
    mag = np.sqrt((n[GY] ** 2).sum(axis=1))
    n = n[mag <= mag.quantile(0.25)]
    g = n[AC].median().to_numpy()
    return g / np.linalg.norm(g)

def rot(u, v):
    """Ma tran xoay dua vector don vi u thanh v."""
    c = float(np.dot(u, v)); w = np.cross(u, v); s = np.linalg.norm(w)
    if s < 1e-9: return np.eye(3)
    K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / s ** 2)

g = {p: rest_gravity(x) for p, x in d.groupby("person")}
refs = [p for p in a.ref.split(",") if p in g]
gref = np.mean([g[p] for p in refs], axis=0); gref /= np.linalg.norm(gref)
print("Huong chuan (trung binh", refs, "):", gref.round(2))
out = []
for p, x in d.groupby("person", sort=False):
    R = rot(g[p], gref)
    ang = np.degrees(np.arccos(np.clip(np.dot(g[p], gref), -1, 1)))
    x = x.copy()
    x[AC] = x[AC].to_numpy() @ R.T
    x[GY] = x[GY].to_numpy() @ R.T
    print(f"  {p}: huong yen {g[p].round(2)} lech {ang:4.1f} do -> sau xoay {rest_gravity(x).round(2)}")
    out.append(x)
o = pd.concat(out)
o[AC] = o[AC].round(3); o[GY] = o[GY].round(1)
o.to_csv(dst, index=False)
print("Da ghi", dst)
os.makedirs(MODEL_DIR, exist_ok=True)
json.dump({"ref": [float(v) for v in gref]}, open(os.path.join(MODEL_DIR, "ref_gravity.json"), "w"))
print("Da ghi huong chuan cho realtime:", os.path.join(MODEL_DIR, "ref_gravity.json"))
