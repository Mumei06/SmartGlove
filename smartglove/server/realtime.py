"""Suy luan thoi gian thuc + phat lenh. Cat cua so DUNG CO CHE nhu luc huan luyen.
Chay that:  py realtime.py
Do ti le kich hoat nham khi sinh hoat binh thuong (khong phat lenh):  py realtime.py --dry-run"""
import argparse, collections, csv, json, os, time
import numpy as np, joblib
from config import *
from features import extract, window_energy
from mqtt_util import make_client

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--no-align", action="store_true", help="khong xoay huong (chi dung khi mo hinh huan luyen tren du lieu chua xoay)")
args = ap.parse_args()

meta = json.load(open(META_JSON))
scaler = joblib.load(os.path.join(MODEL_DIR, "scaler.pkl"))
model = joblib.load(os.path.join(MODEL_DIR, "model.pkl"))
classes = list(model.classes_)
GATE = meta["energy_gate"]

# ---- Can chinh huong deo: xoay du lieu cho trong luc luc yen trung voi huong chuan luc huan luyen ----
REF_JSON = os.path.join(MODEL_DIR, "ref_gravity.json")
REF = None
if not args.no_align and os.path.exists(REF_JSON):
    REF = np.array(json.load(open(REF_JSON))["ref"]); REF /= np.linalg.norm(REF)
    print("Co can chinh huong: dung yen ~1.5 s dau tien (hoac sau khi deo lai gang) de hieu chinh.")
else:
    print("KHONG can chinh huong (thieu models/ref_gravity.json hoac dung --no-align).")
# ---- Chong "net quay ve": sau khi vay 1 ben, bo qua ben nguoc lai trong OPP_LOCK_S giay ----
OPP_LOCK_S = getattr(__import__("config"), "OPP_LOCK_S", 2.5)
OPPOSITE = {"wave_left": "wave_right", "wave_right": "wave_left"}
calib = collections.deque(maxlen=75)     # ~1.5 s ( 50 Hz )
R = None


def rot(u, v):
    c = float(np.dot(u, v)); wv = np.cross(u, v); sn = np.linalg.norm(wv)
    if sn < 1e-9:
        return np.eye(3)
    K = np.array([[0, -wv[2], wv[1]], [wv[2], 0, -wv[0]], [-wv[1], wv[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - c) / sn ** 2)


def try_calibrate(sample):
    """Gom mau; khi du 1.5 s ma gang dung yen (con quay nho) thi tinh ma tran xoay R."""
    global R
    calib.append(sample)
    if len(calib) < calib.maxlen:
        return
    a = np.array(calib)
    gm = np.linalg.norm(a[:, 3:6], axis=1)
    sd = float(np.std(a[:, 3:6], axis=0).max())          # do "yen" = con quay it dao dong (khong phu thuoc do lech 0)
    if sd > 6:                                           # con dong tay -> chua hieu chinh
        if time.time() - getattr(try_calibrate, "_t", 0) > 1:
            try_calibrate._t = time.time()
            print(f"[hieu chinh] chua yen: dao dong gyro={sd:.1f} (can <6) | |gyro| tb={gm.mean():.0f}")
        return
    if gm.mean() > 15 and not getattr(try_calibrate, "_w", False):
        try_calibrate._w = True
        print(f"[canh bao] gyro luc yen lech 0 khoang {gm.mean():.0f} (do lech con quay) - kiem tra lai khi khoi dong gang")
    g = np.median(a[:, :3], axis=0)
    if not 0.8 < np.linalg.norm(g) < 1.2:
        print("[canh bao] |a| luc yen khong ~1 g, bo qua hieu chinh"); return
    R = rot(g / np.linalg.norm(g), REF)
    ang = np.degrees(np.arccos(np.clip(np.dot(g / np.linalg.norm(g), REF), -1, 1)))
    print(f"[hieu chinh] huong yen {np.round(g, 2)} lech chuan {ang:.1f} do -> da xoay")


buf = collections.deque(maxlen=WIN)
st = dict(locked=True, online=False, last_seq=None, since=0, streak_cls=None, streak_n=0,
          last_cmd=0.0, last_cls=None, cmd_id=0, lost=0, triggers=0)
pending = {}
t_start = time.time()


def log_csv(name, header, row):
    path = os.path.join(LOG_DIR, name)
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow(row)


def evaluate(client, t_rx):
    w = np.array(buf)
    e = window_energy(w)
    if e < GATE:
        cls, p = "none", 1.0
    else:
        pr = model.predict_proba(scaler.transform([extract(w)]))[0]
        k = int(pr.argmax()); cls, p = classes[k], float(pr[k])
    client.publish(T_PRED, json.dumps({"cls": cls, "p": round(p, 3), "e": round(e, 4),
                                       "locked": st["locked"], "t": time.time()}), qos=0)
    if cls != "none" and p >= CONF_THRESHOLD and cls in GESTURE_TO_CMD:
        st["streak_n"] = st["streak_n"] + 1 if st["streak_cls"] == cls else 1
        st["streak_cls"] = cls
    else:
        st["streak_cls"], st["streak_n"] = None, 0
    now = time.time()
    # dang trong thoi gian nghi, hoac la net quay ve cua cu vay vua roi -> bo, khong cho don streak
    if now - st["last_cmd"] <= COOLDOWN_S or (
            st["last_cls"] is not None and OPPOSITE.get(st["last_cls"]) == st["streak_cls"]
            and now - st["last_cmd"] <= OPP_LOCK_S):
        st["streak_cls"], st["streak_n"] = None, 0
    if st["streak_n"] >= CONSEC:
        st["streak_cls"], st["streak_n"], st["last_cmd"], st["last_cls"] = None, 0, now, cls
        blocked = st["locked"] or not st["online"]
        if args.dry_run:
            st["triggers"] += 1
            log_csv("triggers.csv", ["time", "cls", "p", "locked"], [time.strftime("%H:%M:%S"), cls, round(p, 3), st["locked"]])
            print(f"[dry-run] kich hoat: {cls} p={p:.2f}")
        elif blocked:
            print(f"[chan] {cls} p={p:.2f} (gang dang khoa/offline)")
        else:
            st["cmd_id"] += 1
            cmd = dict(GESTURE_TO_CMD[cls]); cmd["id"] = st["cmd_id"]
            pending[st["cmd_id"]] = (cls, p, t_rx, time.time())
            client.publish(T_CMD, json.dumps(cmd), qos=1)
            print(f"-> lenh {cmd} ({cls} p={p:.2f})")


def on_connect(c, u, f, rc, *a):
    c.subscribe([(T_DATA, 0), (T_STATUS, 1), (T_ACK, 1)])
    print("Da ket noi broker.")


def on_message(c, u, msg):
    global R
    t_rx = time.time()
    try:
        p = json.loads(msg.payload)
    except Exception:
        return
    if msg.topic == T_DATA:
        if st["last_seq"] is not None and p["seq"] != st["last_seq"] + 1:
            st["lost"] += 1; buf.clear(); st["since"] = 0
            st["streak_cls"], st["streak_n"] = None, 0
            print(f"[canh bao] mat goi (tong {st['lost']}) -> reset cua so")
        st["last_seq"] = p["seq"]
        for s in p["d"]:
            if REF is not None:
                if R is None:
                    try_calibrate(np.array(s, dtype=float)); continue
                v = np.array(s, dtype=float)
                s = list(np.concatenate([R @ v[:3], R @ v[3:6]]))
            buf.append(s); st["since"] += 1
            if len(buf) == WIN and st["since"] >= STEP:
                st["since"] = 0
                evaluate(c, t_rx)
    elif msg.topic == T_STATUS:
        was_online = st["online"]
        st["online"] = p.get("state") == "online"
        st["locked"] = True if not st["online"] else bool(p.get("locked", True))
        st["last_seq"] = None
        if REF is not None and st["online"] and not was_online:   # gang vua online lai -> hieu chinh lai (doi khoa thi khong)
            R = None; calib.clear(); buf.clear(); st["since"] = 0
        print(f"[gang] online={st['online']} locked={st['locked']}")
    elif msg.topic == T_ACK:
        item = pending.pop(p.get("id"), None)
        if item:
            cls, pp, t_pkt, t_cmd = item
            t_ack = time.time()
            a, b = (t_cmd - t_pkt) * 1000, (t_ack - t_cmd) * 1000
            log_csv("latency.csv", ["id", "cls", "p", "pkt_to_cmd_ms", "cmd_to_ack_ms", "total_ms_from_last_packet"],
                    [p.get("id"), cls, round(pp, 3), round(a), round(b), round(a + b)])
            print(f"   ack {p.get('device')}={p.get('state')} | tu goi cuoi: {a + b:.0f} ms")


client = make_client("sg-realtime")
client.on_connect, client.on_message = on_connect, on_message
client.connect(BROKER_HOST, BROKER_PORT, 60)
print("Che do:", "DRY-RUN (khong phat lenh)" if args.dry_run else "THAT", "| Ctrl+C de dung")
try:
    client.loop_forever()
except KeyboardInterrupt:
    pass
hours = (time.time() - t_start) / 3600
if args.dry_run:
    s = f"Dry-run {hours:.2f} h: {st['triggers']} lan kich hoat nham -> {st['triggers'] / max(hours, 1e-9):.2f} lan/gio"
    print(s)
    open(os.path.join(LOG_DIR, "idle_test.txt"), "a").write(time.strftime("%Y-%m-%d %H:%M ") + s + "\n")
