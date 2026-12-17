"""So sanh bien do cu chi giua cac nguoi: trung vi (theo luot) cua dinh con quay va do lech chuan gia toc.
Chay: py compare_amplitude.py [file.csv]   (mac dinh: data/raw.csv)"""
import sys
import numpy as np, pandas as pd
from config import RAW_CSV
d = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else RAW_CSV)
d["gmag"] = np.sqrt(d.gx**2 + d.gy**2 + d.gz**2)
d["amag"] = np.sqrt(d.ax**2 + d.ay**2 + d.az**2)
t = d.groupby(["person", "label", "trial"]).agg(g_peak=("gmag", "max"), g_mean=("gmag", "mean"), a_std=("amag", "std")).reset_index()
for c, name in [("g_peak", "Dinh toc do goc |gyro| (do/giay), trung vi theo luot"),
                ("g_mean", "Toc do goc trung binh (do/giay)"),
                ("a_std", "Do lech chuan |a| (g)")]:
    print("\n==", name)
    print(t.pivot_table(index="label", columns="person", values=c, aggfunc="median").round(2).to_string())
