import paho.mqtt.client as mqtt
from config import MQTT_USER, MQTT_PASS


def make_client(client_id):
    """Tao client tuong thich paho-mqtt 1.x va 2.x."""
    try:
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    except AttributeError:
        c = mqtt.Client(client_id=client_id)
    if MQTT_USER:
        c.username_pw_set(MQTT_USER, MQTT_PASS)
    return c
