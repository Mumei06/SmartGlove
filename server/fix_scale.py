"""Cuu du lieu thu luc cam bien MPU6050 bi reset ve thang do mac dinh (+-2 g, +-250 do/giay).
Khi do gia toc bi nhan 4 (|a| ~ 3.9 g luc yen) va con quay bi nhan 2. Script nay:
  1. tim cac luot sai thang (|a| trung vi cua luot > 2 g)
  2. chia lai: gia toc / 4, con quay / 2
  3. BO cac luot sai thang ma cam bien da cham tran that (gia toc >= 2 g that, con quay >= 250 do/giay that),
     vi dinh tin hieu bi cat khong the khoi phuc
  4. danh lai so luot 1..n cho tung (nguoi, nhan) de collect_data.py tiep tuc dem dung
Khong sua file goc: ghi ra file moi.
Chay: py fix_scale.py [vao.csv] [ra.csv]     (mac dinh: data/raw.csv -> data/raw_fixed.csv)"""
import os, sys
import numpy as np, pandas as pd
from config import RAW_CSV

src = sys.argv[1] if len(sys.argv) > 1 else RAW_CSV
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(src), "raw_fixed.csv")
if not os.path.exists(src) or os.path.getsize(src) == 0:
    sys.exit(f"Khong co file {src}")

d = pd.read_csv(src)
d["_mag"] = np.sqrt(d.ax ** 2 + d.ay ** 2 + d.az ** 2)
keys = ["person", "label", "trial"]
d["_order"] = d.groupby(keys, sort=False).ngroup()          # giu thu tu thu that
acc_cols, gyr_cols = ["ax", "ay", "az"], ["gx", "gy", "gz"]
d["_acc_abs"] = d[acc_cols].abs().max(axis=1)
d["_gyr_abs"] = d[gyr_cols].abs().max(axis=1)
info = d.groupby(keys, sort=False).agg(
    order=("_order", "first"), mag=("_mag", "median"),
    acc_peak=("_acc_abs", "max"), gyr_peak=("_gyr_abs", "max")).reset_index()
info["sai"] = info.mag > 2.0
info["cat"] = info.sai & ((info.acc_peak >= 7.9) | (info.gyr_peak >= 498))   # sai thang VA cham tran that -> bo

print(f"Doc {src}: {len(info)} luot, {int(info.sai.sum())} luot sai thang, {int(info.cat.sum())} luot sai thang bi cat dinh (se bo)\n")
tom = info.assign(giu_nguyen=~info.sai, chia_lai=info.sai & ~info.cat, bo=info.cat)
print(tom.groupby(["person", "label"])[["giu_nguyen", "chia_lai", "bo"]].sum().astype(int).to_string(), "\n")

d = d.merge(info[keys + ["sai", "cat"]], on=keys, how="left")
d.loc[d.sai, acc_cols] = d.loc[d.sai, acc_cols] / 4.0
d.loc[d.sai, gyr_cols] = d.loc[d.sai, gyr_cols] / 2.0
d = d[~d.cat].copy()

# danh lai so luot theo thu tu thu that
d = d.sort_values(["_order", "idx"])
d["trial"] = d.groupby(["person", "label"], sort=False)["_order"].transform(lambda s: pd.factorize(s)[0] + 1)
out = d[["person", "label", "trial", "idx", "ax", "ay", "az", "gx", "gy", "gz"]].copy()
out[acc_cols] = out[acc_cols].round(3)
out[gyr_cols] = out[gyr_cols].round(1)
out.to_csv(dst, index=False)

cnt = out.groupby(["person", "label"]).trial.nunique().unstack()
print("So luot con lai moi lop (muc tieu 40):"); print(cnt.to_string())
mm = np.sqrt(out.ax ** 2 + out.ay ** 2 + out.az ** 2).groupby(out.person).median().round(2)
print("\n|a| trung vi sau khi chia lai:", mm.to_dict())
print(f"\nDa ghi {dst}")
print("Buoc tiep: doi ten raw.csv thanh raw_goc_chua_sua.csv, roi doi raw_fixed.csv thanh raw.csv, chay py check_data.py.")
print("Luot con thieu so voi 40 co the thu bu: py collect_data.py --person P1 --trials 40 --manual (chi thu phan con thieu).")
