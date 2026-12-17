"""Cau hinh dung chung cho phia laptop. Mat khau/broker doc tu .env."""
import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
load_dotenv(os.path.join(BASE_DIR, ".env"))

BROKER_HOST = os.getenv("BROKER_HOST", "localhost")
BROKER_PORT = int(os.getenv("BROKER_PORT", "1883"))
MQTT_USER = os.getenv("MQTT_USER") or None
MQTT_PASS = os.getenv("MQTT_PASS") or None

# ---- Topic ----
T_DATA = "smartglove/glove/data"          # Khoi1 -> may chu, QoS0
T_STATUS = "smartglove/glove/status"      # Khoi1 -> may chu, QoS1 (LWT + nut khoa)
T_CMD = "smartglove/home/cmd"             # may chu -> Khoi3, QoS1
T_ACK = "smartglove/home/ack"             # Khoi3 -> may chu, QoS1
T_HOME_STATUS = "smartglove/home/status"  # Khoi3 LWT, QoS1
T_PRED = "smartglove/server/pred"         # may chu -> dashboard (them moi), QoS0

# ---- Cua so / dac trung (CHOT MOT LAN, dung chung cho train + realtime) ----
FS = 50                 # Hz
RECORD_S = 1.5          # do dai moi luot thu
WINDOW_S = 1.0          # cua so truot (de rut xuong 0.75 neu muon nhanh hon)
STEP_S = 0.25
WIN = int(WINDOW_S * FS)
STEP = int(STEP_S * FS)     # 12 mau (~0.24 s)
N_RECORD = int(RECORD_S * FS)
GYRO_NORM = 200.0       # deg/s, chuan hoa gyro khi tinh nang luong cua so

# ---- Lop cu chi ----
CLASSES_CORE = ["none", "wave_right", "wave_left", "raise"]   # bat buoc
CLASSES_EXT = ["lower", "rotate"]                              # mo rong
NONE_ACTIVITIES = ["go phim", "cam coc uong nuoc", "di lai", "gai dau",
                   "de yen tay", "xoay nguoi lay do tren ban"]

# ---- Chong kich hoat nham ----
CONF_THRESHOLD = 0.8
CONSEC = 2              # so cua so lien tiep cung nhan moi phat lenh
COOLDOWN_S = 1.5        # khoang nghi sau moi lenh

GESTURE_TO_CMD = {
    "wave_right": {"device": "led", "state": "TOGGLE"},
    "wave_left": {"device": "fan", "state": "TOGGLE"},
    "raise": {"device": "servo", "state": "TOGGLE"},
    "lower": {"device": "servo", "state": "CLOSE"},
    # "rotate": tuy chon
}

# ---- Duong dan ----
DATA_DIR = os.path.join(BASE_DIR, "data")
MODEL_DIR = os.path.join(BASE_DIR, "models")
LOG_DIR = os.path.join(BASE_DIR, "logs")
RESULT_DIR = os.path.join(BASE_DIR, "results")
for _d in (DATA_DIR, MODEL_DIR, LOG_DIR, RESULT_DIR):
    os.makedirs(_d, exist_ok=True)
RAW_CSV = os.path.join(DATA_DIR, "raw.csv")
META_JSON = os.path.join(MODEL_DIR, "meta.json")
