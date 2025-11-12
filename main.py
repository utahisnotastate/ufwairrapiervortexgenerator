# main.py
# "Vortex" Remote Generator (Air Rapier Attacker)

import machine
import time
import network
from umqtt.simple import MQTTClient

# --- CONFIG ---
WIFI_SSID = "Specter-Hotspot"  # Your Pi's hotspot SSID
WIFI_PASS = "your-pi-password"  # Your Pi's hotspot password
MQTT_BROKER = "192.168.4.1"  # Default IP for Pi's hotspot
MQTT_TOPIC = b"air_rapier/control"  # Topic to listen on

FAN_PIN = 5  # D1 on D1 Mini

# --- GLOBALS ---
fan = None
client = None


def mqtt_callback(topic, msg):
    """Callback for when an MQTT message is received."""
    global fan
    print(f"Received Topic: {topic}, Message: {msg}")

    try:
        # We expect a JSON payload like: {"power": 80}
        import json
        data = json.loads(msg)
        power_percent = data.get("power", 0)

        if power_percent > 100: power_percent = 100
        if power_percent < 0: power_percent = 0

        # Convert 0-100% to 0-1023 duty cycle
        duty_cycle = int((power_percent / 100) * 1023)

        print(f"Setting fan power to {power_percent}% (Duty: {duty_cycle})")
        fan.duty(duty_cycle)

    except Exception as e:
        print(f"Error parsing JSON: {e}")
        fan.duty(0)  # Turn off on error


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print(f"Connecting to Wi-Fi: {WIFI_SSID}...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        while not wlan.isconnected():
            time.sleep(1)
    print(f"Wi-Fi Connected. IP: {wlan.ifconfig()[0]}")


def connect_mqtt():
    global client
    try:
        client = MQTTClient(client_id="Air-Rapier-Gen-1",
                            server=MQTT_BROKER)
        client.set_callback(mqtt_callback)
        client.connect()
        client.subscribe(MQTT_TOPIC)
        print(f"Connected to MQTT broker at {MQTT_BROKER}")
        print(f"Subscribed to topic: {MQTT_TOPIC.decode()}")
        return True
    except OSError as e:
        print(f"Failed to connect to MQTT: {e}")
        return False


def run_generator():
    global fan

    # Init PWM Fan pin
    fan = machine.PWM(machine.Pin(FAN_PIN), freq=1000, duty=0)

    try:
        connect_wifi()
        if not connect_mqtt():
            # Wait and retry
            time.sleep(5)
            run_generator()  # Restart

        # Main loop: wait for messages
        print("Vortex Generator is ARMED. Waiting for commands...")
        while True:
            client.wait_msg()  # This blocks until a message arrives

    except Exception as e:
        print(f"Main loop error: {e}")
        fan.duty(0)  # Failsafe
        time.sleep(10)
        run_generator()  # Attempt to restart


# --- RUN ---
run_generator()
