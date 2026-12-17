# SmartGlove - Khoi 3 "Nut nha" (ESP32 thu hai, MicroPython)
# Nhan lenh QoS1 tren smartglove/home/cmd -> dieu khien LED / quat (relay) / servo -> gui ack QoS1.
import time, json, network
from machine import Pin, PWM, WDT
from umqtt.simple import MQTTClient
import config as C

T_CMD = b"smartglove/home/cmd"
T_ACK = b"smartglove/home/ack"
T_STATUS = b"smartglove/home/status"

led = Pin(C.PIN_LED, Pin.OUT)
relay = Pin(C.PIN_RELAY, Pin.OUT)
servo = PWM(Pin(C.PIN_SERVO), freq=50)
state = {"led": False, "fan": False, "servo": "CLOSE"}
client = None
wdt = None


def set_led(on):
    state["led"] = on; led.value(1 if on else 0)


def set_fan(on):
    state["fan"] = on
    relay.value((0 if on else 1) if C.RELAY_ACTIVE_LOW else (1 if on else 0))


def move_servo(deg):
    servo.duty_ns(int(500000 + deg / 180 * 2000000))   # 0.5-2.5 ms
    time.sleep_ms(600)
    servo.duty_ns(0)                                    # nha xung: do rung va giam dong


def apply(dev, st):
    if dev == "led":
        set_led((not state["led"]) if st == "TOGGLE" else st == "ON")
        return "ON" if state["led"] else "OFF"
    if dev == "fan":
        set_fan((not state["fan"]) if st == "TOGGLE" else st == "ON")
        return "ON" if state["fan"] else "OFF"
    if dev == "servo":
        if st == "TOGGLE":
            st = "CLOSE" if state["servo"] == "OPEN" else "OPEN"
        if st in ("OPEN", "ON"):
            move_servo(C.SERVO_OPEN_DEG); state["servo"] = "OPEN"
        elif st in ("CLOSE", "OFF"):
            move_servo(C.SERVO_CLOSE_DEG); state["servo"] = "CLOSE"
        else:
            return None
        return state["servo"]
    return None


def on_msg(topic, msg):
    try:
        cmd = json.loads(msg)
        dev, st = cmd.get("device"), str(cmd.get("state", "")).upper()
        res = apply(dev, st)
    except Exception:
        return
    client.publish(T_ACK, json.dumps({"id": cmd.get("id"), "device": dev, "state": res,
                                      "ok": res is not None}), qos=1)


def wifi_connect():
    sta = network.WLAN(network.STA_IF); sta.active(True)
    t = time.ticks_ms()
    if not sta.isconnected():
        sta.connect(C.WIFI_SSID, C.WIFI_PASS)
    while not sta.isconnected():
        wdt.feed()
        if time.ticks_diff(time.ticks_ms(), t) > 20000:
            sta.disconnect(); sta.connect(C.WIFI_SSID, C.WIFI_PASS); t = time.ticks_ms()
        time.sleep_ms(200)


def mqtt_connect():
    c = MQTTClient(C.CLIENT_ID, C.BROKER_HOST, port=C.BROKER_PORT,
                   user=C.MQTT_USER or None, password=C.MQTT_PASS or None, keepalive=30)
    c.set_callback(on_msg)
    c.set_last_will(T_STATUS, json.dumps({"state": "offline"}), retain=True, qos=1)
    c.connect()
    c.subscribe(T_CMD, qos=1)
    c.publish(T_STATUS, json.dumps({"state": "online"}), retain=True, qos=1)
    return c


def recover():
    global client
    try:
        client.disconnect()
    except Exception:
        pass
    while True:
        try:
            wifi_connect(); client = mqtt_connect(); return
        except OSError:
            wdt.feed(); time.sleep(2)


def main():
    global client, wdt
    wdt = WDT(timeout=60000)
    set_led(False); set_fan(False); servo.duty_ns(0)
    wifi_connect()
    client = mqtt_connect()
    last_ping = time.ticks_ms()
    while True:
        wdt.feed()
        try:
            client.check_msg()
            if time.ticks_diff(time.ticks_ms(), last_ping) > 15000:
                client.ping(); last_ping = time.ticks_ms()
        except OSError:
            recover()
        time.sleep_ms(20)


main()
