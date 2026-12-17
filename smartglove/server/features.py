"""Cat cua so + trich 33 dac trung. DUNG CHUNG cho train va realtime
(tranh lech phan phoi du lieu)."""
import numpy as np
from config import WIN, STEP, GYRO_NORM

AXES = ["ax", "ay", "az", "gx", "gy", "gz"]
_STATS = ("mean", "std", "min", "max", "rms")
FEATURE_NAMES = [f"{a}_{s}" for a in AXES for s in _STATS] + \
                ["accmag_mean", "accmag_std", "accmag_max"]          # 30 + 3 = 33


def window_energy(w):
    w = np.asarray(w, float)
    return float(np.var(w[:, :3], axis=0).sum() +
                 np.var(w[:, 3:], axis=0).sum() / GYRO_NORM ** 2)


def best_window(seg):
    """Luot 1.5 s -> cua so WIN mau co nang luong lon nhat (buoc STEP)."""
    seg = np.asarray(seg, float)
    if len(seg) <= WIN:
        return seg
    wins = [seg[s:s + WIN] for s in range(0, len(seg) - WIN + 1, STEP)]
    return max(wins, key=window_energy)


def extract(w):
    w = np.asarray(w, float)
    f = []
    for i in range(6):
        x = w[:, i]
        f += [x.mean(), x.std(), x.min(), x.max(), np.sqrt(np.mean(x ** 2))]
    m = np.linalg.norm(w[:, :3], axis=1)
    f += [m.mean(), m.std(), m.max()]
    f = np.array(f)
    assert len(f) == 33
    return f
