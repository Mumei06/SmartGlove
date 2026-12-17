"""Ve 6 truc MPU6050 theo thoi gian thuc (dung de quay video moc tuan 1).
Chay: python live_plot.py   (can broker dang chay va gang dang gui du lieu)"""
import collections, json, threading
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from config import *
from mqtt_util import make_client

N = FS * 5   # hien thi 5 giay gan nhat
buf = [collections.deque([0.0] * N, maxlen=N) for _ in range(6)]
lock = threading.Lock()


def on_connect(c, u, f, rc, *a):
    c.subscribe([(T_DATA, 0)])


def on_message(c, u, msg):
    try:
        p = json.loads(msg.payload)
    except Exception:
        return
    with lock:
        for s in p["d"]:
            for i in range(6):
                buf[i].append(s[i])


client = make_client("sg-liveplot")
client.on_connect, client.on_message = on_connect, on_message
client.connect(BROKER_HOST, BROKER_PORT, 60)
client.loop_start()

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
names = ["ax", "ay", "az", "gx", "gy", "gz"]
colors = ["#E24B4A", "#639922", "#378ADD", "#E24B4A", "#639922", "#378ADD"]
lines = []
for i in range(6):
    ax = ax1 if i < 3 else ax2
    (ln,) = ax.plot(range(N), list(buf[i]), label=names[i], color=colors[i])
    lines.append(ln)
ax1.set_ylim(-4, 4); ax1.set_ylabel("Gia toc (g)"); ax1.legend(loc="upper right"); ax1.grid(alpha=0.3)
ax2.set_ylim(-500, 500); ax2.set_ylabel("Con quay (do/giay)"); ax2.legend(loc="upper right"); ax2.grid(alpha=0.3)
ax2.set_xlabel("Mau (50 mau = 1 giay, hien thi 5 giay)")
fig.suptitle("SmartGlove - 6 truc thoi gian thuc")


def update(_):
    with lock:
        for i in range(6):
            lines[i].set_ydata(list(buf[i]))
    return lines


ani = FuncAnimation(fig, update, interval=100, blit=False, cache_frame_data=False)
plt.show()
client.loop_stop()
