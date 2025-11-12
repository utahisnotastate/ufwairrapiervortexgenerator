# /firmware/main.py
# "Vortex" Remote Generator V2.0 (Pneumatic Spectrometer)
# Controls 4 EDFs, 1 Fogger, 1 Laser via MQTT

import machine
import time
import network
import json
from machine import Pin, PWM
from umqtt.simple import MQTTClient

# --- CONFIG ---
WIFI_SSID = "Specter-Hotspot"  # Your Pi's hotspot SSID
WIFI_PASS = "your-pi-password"  # Your Pi's hotspot password
MQTT_BROKER = "192.168.4.1"  # Default IP for Pi's hotspot
MQTT_TOPIC = b"air_rapier/control"  # Topic to listen on
CLIENT_ID = "air-rapier-gen-v2"

# --- PIN CONFIG ---
# We MUST use PWM-capable pins for the ESCs
EDF1_PIN = Pin(12)
EDF2_PIN = Pin(13)
EDF3_PIN = Pin(14)
EDF4_PIN = Pin(15)

# Simple on/off pins for relays/MOSFETs
FOGGER_PIN = Pin(26, Pin.OUT)
LASER_PIN = Pin(27, Pin.OUT)

# --- GLOBALS ---
edf_pwms = []
client = None


# --- FUNCTIONS ---
def mqtt_callback(topic, msg):
    """Callback for when an MQTT message is received."""
    print(f"Received Topic: {topic}, Message: {msg}")

    try:
        data = json.loads(msg)

        # 1. Control Vortex Power
        if "power" in data:
            power_percent = int(data.get("power", 0))
            if power_percent > 100: power_percent = 100
            if power_percent < 0: power_percent = 0

            # Convert 0-100% to a 50Hz servo pulse (1ms-2ms)
            # 0% = 1ms pulse = 5% duty at 50Hz
            # 100% = 2ms pulse = 10% duty at 50Hz
            # Duty for 10-bit resolution (0-1023)
            # 0% -> 1ms / 20ms = 0.05 -> 0.05 * 1023 = ~51
            # 100% -> 2ms / 20ms = 0.10 -> 0.10 * 1023 = ~102

            duty_cycle = int(51 + (power_percent / 100) * 51)

            print(f"Setting EDF power to {power_percent}% (Duty: {duty_cycle})")
            for pwm in edf_pwms:
                pwm.duty(duty_cycle)

        # 2. Control Fogger
        if "fog" in data:
            if data["fog"] == "on":
                print("Fogger ON")
                FOGGER_PIN.value(1)
            else:
                print("Fogger OFF")
                FOGGER_PIN.value(0)

        # 3. Control Laser
        if "laser" in data:
            if data["laser"] == "on":
                print("Laser ON")
                LASER_PIN.value(1)
            else:
                print("Laser OFF")
                LASER_PIN.value(0)

    except Exception as e:
        print(f"Error parsing JSON: {e}")
        # Failsafe: turn off EDFs
        for pwm in edf_pwms:
            pwm.duty(51)


def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        print(f"Connecting to Wi-Fi: {WIFI_SSID}...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        while not wlan.isconnected():
            print(".")
            time.sleep(1)
    print(f"Wi-Fi Connected. IP: {wlan.ifconfig()[0]}")


def connect_mqtt():
    global client
    try:
        client = MQTTClient(client_id=CLIENT_ID, server=MQTT_BROKER)
        client.set_callback(mqtt_callback)
        client.connect()
        client.subscribe(MQTT_TOPIC)
        print(f"Connected to MQTT broker at {MQTT_BROKER}")
        return True
    except OSError as e:
        print(f"Failed to connect to MQTT: {e}")
        return False


def init_hardware():
    """Initialize all hardware components."""
    global edf_pwms

    # 1. Init ESCs/EDFs
    # ESCs need a 50Hz PWM signal (like a servo)
    print("Initializing 4 EDFs at 50Hz...")
    pins = [EDF1_PIN, EDF2_PIN, EDF3_PIN, EDF4_PIN]
    edf_pwms = [PWM(pin, freq=50, duty=51) for pin in pins]  # Start at 0%

    # --- IMPORTANT: ESC ARMING SEQUENCE ---
    # Most ESCs require a "throttle high, then throttle low" to arm.
    # We will send a "0% throttle" (1ms pulse / duty 51) and assume they arm.
    # If they don't, a more complex arming sequence is needed.
    print("Arming ESCs (setting to 0% throttle)...")
    for pwm in edf_pwms:
        pwm.duty(51)
    time.sleep(2)  # Give ESCs time to boot and arm
    print("ESCs Armed.")

    # 2. Init Failsafes
    FOGGER_PIN.value(0)
    LASER_PIN.value(0)


def run_generator():
    """Main loop."""
    try:
        init_hardware()
        connect_wifi()
        if not connect_mqtt():
            print("Retrying connection in 10s...")
            time.sleep(10)
            machine.reset()

        print("Vortex Generator is ARMED. Waiting for commands...")
        while True:
            client.wait_msg()  # Block until a command is received

    except Exception as e:
        print(f"FATAL ERROR: {e}")
        # Failsafe: Turn everything OFF
        for pwm in edf_pwms:
            pwm.duty(51)
        FOGGER_PIN.value(0)
        LASER_PIN.value(0)
        print("Failsafe engaged. Restarting in 10s.")
        time.sleep(10)
        machine.reset()


# --- RUN ---
run_generator()
