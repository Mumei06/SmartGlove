"""Dashboard Streamlit (lam tuoi ~1 s/lan, lay thua du lieu do thi 50 Hz -> 10 Hz).
Chay: streamlit run dashboard.py"""
import collections, json, time
import numpy as np, pandas as pd, streamlit as st
from config import *
from mqtt_util import make_client

st.set_page_config(page_title="SmartGlove", layout="wide")
REFRESH_S = 1.0


class Shared:
    def __init__(self):
        self.mag = collections.deque(maxlen=300)     # 30 s @ 10 Hz
        self.n = 0
        self.last_data = 0.0
        self.glove = {"state": "?", "locked": True}
        self.home = "?"
        self.pred = {}
        self.acks = collections.deque(maxlen=8)
        self.client = None


@st.cache_resource
def start():
    s = Shared()
    c = make_client("sg-dashboard")

    def on_connect(c, u, f, rc, *a):
        c.subscribe([(T_DATA, 0), (T_STATUS, 1), (T_ACK, 1), (T_PRED, 0), (T_HOME_STATUS, 1)])

    def on_message(c, u, msg):
        try:
            p = json.loads(msg.payload)
        except Exception:
            return
        if msg.topic == T_DATA:
            s.last_data = time.time()
            for smp in p["d"]:
                s.n += 1
                if s.n % 5 == 0:
                    s.mag.append(float(np.linalg.norm(smp[:3])))
        elif msg.topic == T_STATUS:
            s.glove = p
        elif msg.topic == T_HOME_STATUS:
            s.home = p.get("state", "?")
        elif msg.topic == T_PRED:
            s.pred = p
        elif msg.topic == T_ACK:
            s.acks.appendleft({"gio": time.strftime("%H:%M:%S"), "thiet bi": p.get("device"),
                               "trang thai": p.get("state"), "ok": p.get("ok")})

    c.on_connect, c.on_message = on_connect, on_message
    c.connect(BROKER_HOST, BROKER_PORT, 60)
    c.loop_start()
    s.client = c
    return s


S = start()


def send(device, state):
    S.client.publish(T_CMD, json.dumps({"device": device, "state": state, "id": int(time.time())}), qos=1)


st.title("SmartGlove - Giam sat & dieu khien")
c1, c2, c3, c4 = st.columns(4)
online = S.glove.get("state") == "online"
c1.metric("Gang tay", "ONLINE" if online else "OFFLINE")
c2.metric("Khoa gang", "KHOA" if S.glove.get("locked", True) else "MO")
c3.metric("Nut nha", S.home.upper())
pr = S.pred
c4.metric("Du doan gan nhat", f"{pr.get('cls', '-')} ({pr.get('p', 0):.2f})" if pr else "-")

age = time.time() - S.last_data if S.last_data else None
if age is None or age > 2:
    st.warning("Chua nhan duoc du lieu tu gang (hoac bi mat ket noi).")

st.subheader("Gia toc |a| (g) - 30 s gan nhat")
if S.mag:
    st.line_chart(pd.DataFrame({"|a| (g)": list(S.mag)}), height=250)

st.subheader("Dieu khien thu cong")
b = st.columns(6)
if b[0].button("LED ON"): send("led", "ON")
if b[1].button("LED OFF"): send("led", "OFF")
if b[2].button("Quat ON"): send("fan", "ON")
if b[3].button("Quat OFF"): send("fan", "OFF")
if b[4].button("Servo MO"): send("servo", "OPEN")
if b[5].button("Servo DONG"): send("servo", "CLOSE")

st.subheader("Xac nhan tu thiet bi (ack)")
if S.acks:
    st.table(pd.DataFrame(list(S.acks)))

time.sleep(REFRESH_S)
st.rerun()
