"""Chan doan duong truyen gang -> laptop: mat goi, mat du lieu, ESP32 khoi dong lai, loi I2C.
Chay: python link_check.py   (de chay trong luc deo gang, vay tay, di lai)"""
import json, time
from config import *
from mqtt_util import make_client

S = dict(last_seq=None, last_rx=None, lost=0, silent=False, win_pk=0, win_t=time.time(), e=0, r=0, resets=0)


def ts():
    return time.strftime("%H:%M:%S")


def on_connect(c, u, f, rc, *a):
    c.subscribe([(T_DATA, 0), (T_STATUS, 1)])
    print(f"[{ts()}] Da noi broker, dang cho du lieu...")


def on_message(c, u, msg):
    now = time.time()
    try:
        p = json.loads(msg.payload)
    except Exception:
        return
    if msg.topic == T_STATUS:
        print(f"[{ts()}] STATUS: {p}")
        return
    seq = p["seq"]
    if S["silent"]:
        print(f"[{ts()}] CO DU LIEU TRO LAI sau {now - S['last_rx']:.1f} s")
        S["silent"] = False
    if S["last_seq"] is not None:
        if seq < S["last_seq"]:
            S["resets"] += 1
            print(f"[{ts()}] seq quay ve {seq}: ESP32 vua KHOI DONG LAI (nguon yeu / reset / watchdog)")
        elif seq > S["last_seq"] + 1:
            gap = seq - S["last_seq"] - 1
            S["lost"] += gap
            print(f"[{ts()}] mat {gap} goi lien tiep (Wi-Fi yeu hoac nghen)")
    S["last_seq"], S["last_rx"] = seq, now
    S["win_pk"] += 1
    S["e"], S["r"] = p.get("e", 0), p.get("r", 0)


client = make_client("sg-linkcheck")
client.on_connect, client.on_message = on_connect, on_message
client.connect(BROKER_HOST, BROKER_PORT, 60)
client.loop_start()
print("Chan doan duong truyen. Ctrl+C de dung. Chuan: 5.0 goi/giay.")
try:
    while True:
        time.sleep(1)
        now = time.time()
        if S["last_rx"] and now - S["last_rx"] > 2 and not S["silent"]:
            S["silent"] = True
            print(f"[{ts()}] MAT DU LIEU (> 2 s)")
        if now - S["win_t"] >= 10:
            rate = S["win_pk"] / (now - S["win_t"])
            print(f"[{ts()}] {rate:.1f} goi/s | tong goi mat: {S['lost']} | lan khoi dong lai: {S['resets']} "
                  f"| loi I2C: {S['e']} | lan noi lai Wi-Fi/MQTT: {S['r']}")
            S["win_pk"], S["win_t"] = 0, now
except KeyboardInterrupt:
    pass
client.loop_stop()
