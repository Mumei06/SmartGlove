"""Huan luyen + danh gia nghiem ngat.
 - Tach THEO NGUOI: 1 nguoi kiem thu cuoi (--test-person), con lai: leave-one-person-out de chon mo hinh.
 - StandardScaler chi fit tren tap huan luyen (xuat scaler.pkl).
 - Baseline if-else chinh tren 1 nguoi khac (--baseline-person), danh gia tren nguoi kiem thu.
 - Bao cao macro-F1, ma tran nham lan, ti le kich hoat nham (lop none bi doan thanh cu chi voi p>=0.8).
Chay: python train.py [--test-person P5] [--baseline-person P1]"""
import argparse, json, os
import numpy as np, pandas as pd, joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import f1_score, accuracy_score, confusion_matrix, classification_report
from config import *
from features import AXES, best_window, extract, window_energy, FEATURE_NAMES
import baseline

ap = argparse.ArgumentParser()
ap.add_argument("--test-person")
ap.add_argument("--baseline-person")
args = ap.parse_args()

df = pd.read_csv(RAW_CSV)
present = set(df.label.unique())
classes = [c for c in CLASSES_CORE + CLASSES_EXT if c in present]
X, y, g, E = [], [], [], []
for (p, l, t), d in df.groupby(["person", "label", "trial"]):
    w = best_window(d.sort_values("idx")[AXES].values)
    X.append(extract(w)); y.append(l); g.append(p); E.append(window_energy(w))
X, y, g, E = map(np.array, (X, y, g, E))
persons = sorted(np.unique(g))
assert len(persons) >= 3, "Can it nhat 3 nguoi (1 kiem thu, 1 baseline, >=1 huan luyen)"
test_p = args.test_person or persons[-1]
base_p = args.baseline_person or next(p for p in persons if p != test_p)
assert test_p != base_p, "Nguoi baseline phai khac nguoi kiem thu"
pool, test = g != test_p, g == test_p
print(f"Lop: {classes} | nguoi: {persons} | kiem thu: {test_p} | baseline: {base_p}")


def candidates():
    for n in (100, 300):
        yield f"RF(n={n})", lambda n=n: RandomForestClassifier(n_estimators=n, random_state=0)
    for C in (1, 10, 100):
        for gm in ("scale", 0.01):
            yield f"SVM-RBF(C={C},g={gm})", lambda C=C, gm=gm: SVC(C=C, gamma=gm, kernel="rbf", probability=True, random_state=0)


def lopo(make):
    f1s = []
    for p in np.unique(g[pool]):
        tr = pool & (g != p); te = g == p
        sc = StandardScaler().fit(X[tr])
        m = make().fit(sc.transform(X[tr]), y[tr])
        f1s.append(f1_score(y[te], m.predict(sc.transform(X[te])), average="macro"))
    return float(np.mean(f1s)), float(np.std(f1s))


rows = []
for name, make in candidates():
    mu, sd = lopo(make)
    rows.append({"model": name, "macroF1_mean": mu, "macroF1_std": sd, "make": make})
    print(f"  LOPO {name:28s} macro-F1 = {mu:.3f} +- {sd:.3f}")
pd.DataFrame(rows).drop(columns="make").to_csv(os.path.join(RESULT_DIR, "cv_results.csv"), index=False)
best = max(rows, key=lambda r: r["macroF1_mean"])
print("Chon:", best["model"])

# ---- Mo hinh cuoi: fit tren toan bo pool, danh gia tren nguoi kiem thu ----
scaler = StandardScaler().fit(X[pool])
model = best["make"]().fit(scaler.transform(X[pool]), y[pool])
proba = model.predict_proba(scaler.transform(X[test]))
pred = model.classes_[proba.argmax(1)]
conf = proba.max(1)

# ---- Baseline ----
bmask = g == base_p
bmodel = baseline.fit(X[bmask], y[bmask], classes)
bpred = baseline.predict(bmodel, X[test])


def false_trigger(pred_, conf_=None):
    m = y[test] == "none"
    if m.sum() == 0:
        return float("nan")
    trig = pred_[m] != "none"
    if conf_ is not None:
        trig &= conf_[m] >= CONF_THRESHOLD
    return float(trig.mean())


def cm_plot(yt, yp, title, path):
    cm = confusion_matrix(yt, yp, labels=classes)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(classes))); ax.set_xticklabels(classes, rotation=40, ha="right")
    ax.set_yticks(range(len(classes))); ax.set_yticklabels(classes)
    for i in range(len(classes)):
        for j in range(len(classes)):
            ax.text(j, i, cm[i, j], ha="center", va="center")
    ax.set_xlabel("Du doan"); ax.set_ylabel("Thuc te"); ax.set_title(title)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)


res = {
    "model": {"acc": accuracy_score(y[test], pred), "macroF1": f1_score(y[test], pred, average="macro"),
              "false_trigger_none": false_trigger(pred, conf)},
    "baseline": {"acc": accuracy_score(y[test], bpred), "macroF1": f1_score(y[test], bpred, average="macro"),
                 "false_trigger_none": false_trigger(bpred)},
}
cm_plot(y[test], pred, f"{best['model']} - nguoi {test_p}", os.path.join(RESULT_DIR, "confusion_model.png"))
cm_plot(y[test], bpred, f"Baseline if-else - nguoi {test_p}", os.path.join(RESULT_DIR, "confusion_baseline.png"))
with open(os.path.join(RESULT_DIR, "report.txt"), "w", encoding="utf-8") as f:
    f.write(f"Nguoi kiem thu: {test_p} | nguoi chinh baseline: {base_p}\nMo hinh: {best['model']}\n\n")
    f.write("== MO HINH ==\n" + classification_report(y[test], pred, labels=classes, zero_division=0) + "\n")
    f.write("== BASELINE ==\n" + classification_report(y[test], bpred, labels=classes, zero_division=0) + "\n")
    f.write(json.dumps(res, indent=2, ensure_ascii=False) + "\n\n== LUAT BASELINE ==\n" + baseline.describe(bmodel) + "\n")
print(json.dumps(res, indent=2, ensure_ascii=False))
print("\nLuat baseline:\n" + baseline.describe(bmodel))

# ---- Luu cho realtime: refit tren TOAN BO du lieu (kem nguoi kiem thu) ----
scaler_all = StandardScaler().fit(X)
model_all = best["make"]().fit(scaler_all.transform(X), y)
gate = 0.5 * float(np.percentile(E[y != "none"], 5))
joblib.dump(scaler_all, os.path.join(MODEL_DIR, "scaler.pkl"))
joblib.dump(model_all, os.path.join(MODEL_DIR, "model.pkl"))
json.dump({"classes": list(model_all.classes_), "feature_names": FEATURE_NAMES, "window_s": WINDOW_S,
           "step_s": STEP_S, "energy_gate": gate, "model": best["model"], "test_person": test_p,
           "baseline_person": base_p, "test_macroF1": res["model"]["macroF1"]},
          open(META_JSON, "w"), indent=2)
print("Da luu models/scaler.pkl, model.pkl, meta.json; ket qua trong results/")
