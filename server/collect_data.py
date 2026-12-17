"""Thu du lieu chuan hoa: dem nguoc 'Chuan bi - Bat dau - Dung', tu gan nhan, ghi CSV.
Chay: py collect_data.py --person P1 [--trials 40] [--ext] [--prep 3] [--rest 2] [--manual]
  --prep N   so giay chuan bi (dem nguoc) truoc moi luot (mac dinh 3)
  --rest N   so giay nghi sau moi luot (mac dinh 2)
  --manual   cho nhan Enter moi bat dau tung luot (tu chu dong nhip do)
Co the chay lai de tiep tuc (bo qua so luot da thu)."""
import argparse, csv, json, os, queue, random, time
import numpy as np
import pandas as pd
from config import *
from mqtt_util import make_client

ap = argparse.ArgumentParser()
ap.add_argument("--person", required=True)
ap.add_argument("--trials", type=int, default=40)
ap.add_argument("--ext", action="store_true", help="thu them 2 lop mo rong")
ap.add_argument("--prep", type=float, default=3.0, help="giay chuan bi truoc moi luot")
ap.add_argument("--rest", type=float, default=2.0, help="giay nghi sau moi luot")
ap.add_argument("--min-wave-peak", type=float, default=80.0, help="dinh toc do goc toi thieu (do/giay) cua luot wave; 0 = tat kiem tra")
ap.add_argument("--manual", action="store_true", help="nhan Enter de bat dau tung luot")
args = ap.parse_args()

HUONG_DAN = {
    "wave_right": "Dua tay sang PHAI mot lan roi dung",
    "wave_left": "Dua tay sang TRAI mot lan roi dung",
    "raise": "Nang tay tu thap len cao ngang vai",
    "lower": "Ha tay tu cao xuong thap",
    "rotate": "Xoay co tay mot vong",
    "none": "Lam hoat dong binh thuong",
}

rx = queue.Queue()


def on_connect(c, u, f, rc, *a):
    c.subscribe([(T_DATA, 0), (T_STATUS, 1)])


def on_message(c, u, msg):
    try:
        p = json.loads(msg.payload)
    except Exception:
        return
    if msg.topic == T_STATUS:
        g0 = p.get("g0")
        if g0 is not None and not (0.85 <= g0 <= 1.15):
            print(f"\n!! CANH BAO: |a| luc yen cua gang = {g0} g (phai ~1.0). Thang do gia toc sai, DUNG thu va bao lai. cfg={p.get('cfg')}\n")
        return
    rx.put((time.time(), p))


client = make_client("sg-collector")
client.on_connect, client.on_message = on_connect, on_message
client.connect(BROKER_HOST, BROKER_PORT, 60)
client.loop_start()


def beep():
    print("\a", end="", flush=True)


def flush():
    while not rx.empty():
        rx.get()


def record():
    flush()
    n = max(1, int(round(args.prep)))
    print("   Chuan bi - ve tu the xuat phat...")
    for k in range(n, 0, -1):
        print(f"   {k}...", flush=True)
        time.sleep(args.prep / n)
    beep(); flush(); print("   >>> BAT DAU (lam cu chi ngay bay gio)")
    samples, last_seq, lost, c_first, reset = [], None, False, None, False
    deadline = time.time() + RECORD_S + 0.6
    while time.time() < deadline and len(samples) < N_RECORD:
        try:
            _, p = rx.get(timeout=0.2)
        except queue.Empty:
            continue
        if last_seq is not None and p["seq"] != last_seq + 1:
            lost = True
        last_seq = p["seq"]
        c = p.get("c")                   # so lan cam bien bi reset thang do (firmware moi); doi giua luot = du lieu hong
        if c is not None:
            if c_first is None:
                c_first = c
            elif c != c_first:
                reset = True
        samples.extend(p["d"])
    beep(); print("   DUNG - ha tay xuong")
    if reset:
        print("   !! Cam bien vua bi reset thang do giua luot -> bo luot nay")
    return samples[:N_RECORD], (lost or reset)


classes = CLASSES_CORE + (CLASSES_EXT if args.ext else [])
done = {}
if os.path.exists(RAW_CSV) and os.path.getsize(RAW_CSV) > 0:   # file rong (0 byte) coi nhu chua co
    df = pd.read_csv(RAW_CSV)
    d = df[df.person == args.person].groupby("label").trial.nunique()
    done = d.to_dict()
todo = []
for c in classes:
    todo += [c] * max(0, args.trials - done.get(c, 0))
random.shuffle(todo)   # tron thu tu de tranh thien lech do met
print(f"Con {len(todo)} luot can thu cho {args.person}. Ctrl+C de dung.")
print(f"Nhip do: chuan bi {args.prep:g} s, nghi {args.rest:g} s" + (", cho nhan Enter moi luot." if args.manual else "."))

new_file = (not os.path.exists(RAW_CSV)) or os.path.getsize(RAW_CSV) == 0
f = open(RAW_CSV, "a", newline="")
w = csv.writer(f)
if new_file:
    w.writerow(["person", "label", "trial", "idx", "ax", "ay", "az", "gx", "gy", "gz"])
    f.flush()

counter = dict(done)
try:
    for k, label in enumerate(todo, 1):
        guide = HUONG_DAN.get(label, "")
        if label == "none":
            guide += ": " + random.choice(NONE_ACTIVITIES)
        while True:
            print(f"\n[{k}/{len(todo)}] {label.upper()}  ->  {guide}")
            if args.manual:
                input("   San sang thi nhan Enter... ")
            s, lost = record()
            if lost or len(s) < N_RECORD:
                print("   !! Mat goi / thieu mau -> thu lai luot nay"); time.sleep(1)
                continue
            mag = float(np.median(np.linalg.norm(np.array(s)[:, :3], axis=1)))
            if mag > 2.0 or mag < 0.5:   # lop bao ve thu hai: gia toc trung vi cua luot phai ~1 g
                print(f"   !! |a| trung vi cua luot nay = {mag:.2f} g (phai ~1 g): cam bien dang sai thang do -> bo luot, kiem tra gang")
                time.sleep(1)
                continue
            if label.startswith("wave") and args.min_wave_peak > 0:
                pk = float(np.linalg.norm(np.array(s)[:, 3:6], axis=1).max())
                if pk < args.min_wave_peak:   # lop bao ve thu ba: vay qua nhe se lan voi lop none
                    print(f"   !! Vay qua nhe (dinh con quay {pk:.0f} do/giay, can >= {args.min_wave_peak:.0f}) -> vay manh va dut khoat hon, thu lai")
                    time.sleep(1)
                    continue
            break
        t = counter.get(label, 0) + 1
        counter[label] = t
        for i, row in enumerate(s):
            w.writerow([args.person, label, t, i] + list(row))
        f.flush()
        if not args.manual:
            time.sleep(args.rest)
except KeyboardInterrupt:
    pass
f.close(); client.loop_stop()
print("\nXong. Du lieu:", RAW_CSV)
