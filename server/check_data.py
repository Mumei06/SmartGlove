"""Kiem tra chat luong du lieu data/raw.csv sau moi nguoi thu xong.
Chay: py check_data.py [duong_dan_csv]
Kiem tra: so luot moi lop, so dong moi luot, thang do gia toc luc yen (~1 g), ti le mau bi cat dinh,
huong trong luc giua cac nguoi (cho biet lech cach deo)."""
import sys
import numpy as np, pandas as pd
from config import RAW_CSV, N_RECORD

path = sys.argv[1] if len(sys.argv) > 1 else RAW_CSV
import os
if not os.path.exists(path) or os.path.getsize(path) == 0:
    sys.exit(f"File {path} chua co du lieu (khong ton tai hoac rong). Hay thu du lieu truoc bang collect_data.py")
d = pd.read_csv(path)
warn = []
d["mag"] = np.sqrt(d.ax ** 2 + d.ay ** 2 + d.az ** 2)
print(f"File: {path} | {len(d)} dong | nguoi: {sorted(d.person.unique())}\n")

cnt = d.groupby(["person", "label"]).trial.nunique().unstack()
print("== So luot moi lop (muc tieu 40):"); print(cnt.to_string(), "\n")
for p, row in cnt.iterrows():
    for l, v in row.items():
        if v < 40:
            warn.append(f"{p}/{l}: moi co {v}/40 luot")

rt = d.groupby(["person", "label", "trial"]).size()
bad = rt[rt != N_RECORD]
print(f"== Luot co so dong khac {N_RECORD}: {len(bad)}\n")
if len(bad):
    warn.append(f"{len(bad)} luot khong du {N_RECORD} dong")

print("== |a| trung vi theo nguoi (tay yen phai ~1.0 g):")
m = d.groupby("person").mag.median().round(2); print(m.to_string(), "\n")
for p, v in m.items():
    if not 0.8 <= v <= 1.6:
        warn.append(f"{p}: |a| trung vi = {v} g (qua xa 1 g: sai thang do gia toc?)")

tm = d.groupby(["person", "label", "trial"]).mag.median().reset_index(name="m")
tm["sai"] = tm.m > 2.0
print("== So luot sai thang do (|a| trung vi cua luot > 2 g) theo nguoi:")
sai = tm.groupby("person").sai.agg(["sum", "count"]); sai.columns = ["sai", "tong"]; print(sai.to_string(), "\n")
for p_, r in sai.iterrows():
    if r.sai > 0:
        warn.append(f"{p_}: {int(r.sai)}/{int(r.tong)} luot bi sai thang do (|a|~4 g) -> chay py fix_scale.py de chia lai")

d["sat_a"] = (d[["ax", "ay", "az"]].abs() >= 7.99).any(axis=1)
d["sat_g"] = (d[["gx", "gy", "gz"]].abs() >= 499).any(axis=1)
print("== Ti le mau bi cat dinh (%), gia toc | con quay:")
sat = (d.groupby(["person", "label"])[["sat_a", "sat_g"]].mean() * 100).round(1)
print(sat.to_string(), "\n")
for (p, l), r in sat.iterrows():
    if r.sat_a > 1:
        warn.append(f"{p}/{l}: {r.sat_a}% mau gia toc bi cat dinh (xem xet tang thang do)")
    if r.sat_g > 3:
        warn.append(f"{p}/{l}: {r.sat_g}% mau con quay bi cat dinh (xem xet doi thang +-1000 do/giay)")

# huong trong luc luc yen
t = d.groupby(["person", "label", "trial"]).mag.std().reset_index(name="s")
vec = {}
for p in sorted(d.person.unique()):
    st = t[(t.person == p) & (t.label == "none")].sort_values("s").head(5)
    v = []
    for _, r in st.iterrows():
        x = d[(d.person == p) & (d.label == "none") & (d.trial == r.trial)]
        v.append(x[["ax", "ay", "az"]].mean().values)
    if v:
        vv = np.mean(v, axis=0); vec[p] = vv / np.linalg.norm(vv)
print("== Huong trong luc luc yen (don vi) - cho biet cach deo cam bien:")
for p, v in vec.items():
    print(f"  {p}: {np.round(v, 2)}")
ps = list(vec)
for i, a in enumerate(ps):
    for b in ps[i + 1:]:
        ang = np.degrees(np.arccos(np.clip(np.dot(vec[a], vec[b]), -1, 1)))
        print(f"  goc lech {a}-{b}: {ang:.0f} do")
        if ang > 25:
            warn.append(f"{a} va {b} deo lech nhau {ang:.0f} do (gan cam bien khong dong nhat)")

print("\n== KET LUAN")
if warn:
    for w in warn:
        print(" - CANH BAO:", w)
else:
    print(" Du lieu on: du luot, dung thang do, khong bi cat dinh, huong deo khop nhau.")
