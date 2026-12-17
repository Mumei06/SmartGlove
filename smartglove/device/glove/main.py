# SmartGlove - Khoi 1 (ESP32, MicroPython)
# MPU6050 6 truc @50 Hz (I2C 400 kHz) -> gom 10 mau/goi (200 ms) -> MQTT QoS0
# LWT + trang thai nut khoa -> QoS1 retained. Watchdog + tu ket noi lai cho bai chay 48 gio.
import time, json, struct, network
from machine import Pin, I2C, WDT
from umqtt.simple import MQTTClient
import config as C

T_DATA = b"smartglove/glove/data"
T_STATUS = b"smartglove/glove/status"
PERIOD_US = 20000          # 50 Hz
BATCH = 10                 # 10 mau = 200 ms
ADDR = 0x68
ACC_LSB = 4096.0           # +-8 g
GYR_LSB = 65.5             # +-500 deg/s

i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=400000)
btn = Pin(C.BTN_PIN, Pin.IN)
# Cap 3,3 V cho nut bang mot chan GPIO (nut chi an vai mA) -> khong phai noi re chan 3V3
_vcc = getattr(C, "BTN_VCC_PIN", None)
btn_vcc = Pin(_vcc, Pin.OUT, value=1) if _vcc is not None else None
raw = bytearray(14)
client = None


def mpu_init():
    if ADDR not in i2c.scan():
        raise RuntimeError("Khong thay MPU6050 0x68 - kiem tra day SDA/SCL/VCC")
    i2c.writeto_mem(ADDR, 0x6B, b"\x00")   # danh thuc
    time.sleep_ms(100)
    i2c.writeto_mem(ADDR, 0x1A, b"\x03")   # loc thong thap ~44 Hz (chong alias khi lay 50 Hz)
    i2c.writeto_mem(ADDR, 0x1B, b"\x08")   # gyro +-500 deg/s
    i2c.writeto_mem(ADDR, 0x1C, b"\x10")   # acc +-8 g


def read_raw():
    i2c.readfrom_mem_into(ADDR, 0x3B, raw)
    ax, ay, az, _, gx, gy, gz = struct.unpack(">hhhhhhh", raw)
    return ax, ay, az, gx, gy, gz


def calibrate(wdt, n=100):
    # Giu tay yen 2-3 s: chi tru lech tinh cua GYRO (gia toc giu nguyen de con thong tin huong/trong luc)
    sx = sy = sz = 0
    for _ in range(n):
        r = read_raw(); sx += r[3]; sy += r[4]; sz += r[5]
        time.sleep_ms(20); wdt.feed()
    return sx / n, sy / n, sz / n


def wifi_connect(wdt):
    sta = network.WLAN(network.STA_IF)
    sta.active(True)
    t = time.ticks_ms()
    if not sta.isconnected():
        sta.connect(C.WIFI_SSID, C.WIFI_PASS)
    while not sta.isconnected():
        wdt.feed()
        if time.ticks_diff(time.ticks_ms(), t) > 20000:
            sta.disconnect(); sta.connect(C.WIFI_SSID, C.WIFI_PASS); t = time.ticks_ms()
        time.sleep_ms(200)


def mqtt_connect(locked):
    c = MQTTClient(C.CLIENT_ID, C.BROKER_HOST, port=C.BROKER_PORT,
                   user=C.MQTT_USER or None, password=C.MQTT_PASS or None, keepalive=30)
    c.set_last_will(T_STATUS, json.dumps({"state": "offline"}), retain=True, qos=1)
    c.connect()
    pub_status(c, locked)
    return c


def pub_status(c, locked):
    c.publish(T_STATUS, json.dumps({"state": "online", "locked": locked}), retain=True, qos=1)


def recover(wdt, locked):
    global client
    try:
        client.disconnect()
    except Exception:
        pass
    while True:
        try:
            wifi_connect(wdt)
            client = mqtt_connect(locked)
            return
        except OSError:
            wdt.feed(); time.sleep(2)


def main():
    global client
    wdt = WDT(timeout=60000)
    mpu_init()
    print("Giu tay yen de hieu chinh...")
    goff = calibrate(wdt)
    wifi_connect(wdt)
    locked = True                       # mac dinh KHOA khi bat nguon (an toan)
    client = mqtt_connect(locked)
    seq, batch = 0, []
    last_btn, last_btn_t = btn.value(), 0
    t_next = time.ticks_add(time.ticks_us(), PERIOD_US)
    while True:
        wdt.feed()
        wait = time.ticks_diff(t_next, time.ticks_us())
        if wait > 0:
            time.sleep_us(wait)
        elif wait < -100000:             # tre qua 100 ms -> dong bo lai nhip
            t_next = time.ticks_us()
        t_next = time.ticks_add(t_next, PERIOD_US)

        r = read_raw()
        batch.append([round(r[0] / ACC_LSB, 3), round(r[1] / ACC_LSB, 3), round(r[2] / ACC_LSB, 3),
                      round((r[3] - goff[0]) / GYR_LSB, 1), round((r[4] - goff[1]) / GYR_LSB, 1),
                      round((r[5] - goff[2]) / GYR_LSB, 1)])

        # nut "Khoa gang": nhan 1 lan = doi trang thai (chong doi 200 ms)
        v, now = btn.value(), time.ticks_ms()
        if v != last_btn and time.ticks_diff(now, last_btn_t) > 200:
            last_btn, last_btn_t = v, now
            if v == C.BTN_PRESSED:
                locked = not locked
                try:
                    pub_status(client, locked)
                except OSError:
                    recover(wdt, locked)

        if len(batch) >= BATCH:
            seq += 1                       # tang truoc khi gui: goi mat se thanh "lo hong" seq
            msg = json.dumps({"seq": seq, "t": now, "d": batch})
            batch = []
            try:
                client.publish(T_DATA, msg, qos=0)
            except OSError:
                recover(wdt, locked)


main()
