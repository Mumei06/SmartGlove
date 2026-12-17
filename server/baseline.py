"""Baseline KHONG dung ML: danh sach luat if-else theo nguong tren dac trung tho.
Nguong duoc tim bang vet can (grid) tren du lieu CUA MOT NGUOI (nguoi baseline),
khong dung nguoi do lam tap kiem thu cuoi."""
import numpy as np
from features import FEATURE_NAMES


def fit(X, y, classes):
    order = ["none"] + [c for c in classes if c != "none"]
    rules, rem = [], np.ones(len(y), bool)
    for c in order[:-1]:
        pos, neg = (y == c) & rem, (y != c) & rem
        if pos.sum() == 0:
            continue
        best = None
        for j in range(X.shape[1]):
            for t in np.unique(np.percentile(X[rem, j], np.linspace(5, 95, 19))):
                for sign in (1, -1):
                    pred = sign * (X[:, j] - t) > 0
                    bal = ((pred & pos).sum() / pos.sum() +
                           (~pred & neg).sum() / max(neg.sum(), 1)) / 2
                    if best is None or bal > best[0]:
                        best = (bal, j, float(t), sign)
        _, j, t, sign = best
        rules.append((c, j, t, sign))
        rem &= ~(sign * (X[:, j] - t) > 0)
    return {"rules": rules, "default": order[-1]}


def predict_one(model, x):
    for c, j, t, sign in model["rules"]:
        if sign * (x[j] - t) > 0:
            return c
    return model["default"]


def predict(model, X):
    return np.array([predict_one(model, x) for x in X])


def describe(model):
    lines = []
    for i, (c, j, t, sign) in enumerate(model["rules"]):
        op = ">" if sign > 0 else "<"
        lines.append(f"{'if' if i == 0 else 'elif'} {FEATURE_NAMES[j]} {op} {t:.3f}: {c}")
    lines.append(f"else: {model['default']}")
    return "\n".join(lines)
