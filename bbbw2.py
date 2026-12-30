import time
import socketio
import board
import adafruit_vcnl4040
import Adafruit_BBIO.GPIO as GPIO

SERVER_URL = "http://192.168.72.243:5000"
DEVICE_ID = "BBBW2"

# BBBW 2:
# Socket 1 -> Motion Click, Digital input
# Socket 2 -> Proximity Click, I2C
MOTION_PIN = "P9_15"

sio = socketio.Client()

i2c = board.I2C()
prox_sensor = adafruit_vcnl4040.VCNL4040(i2c)

GPIO.setup(MOTION_PIN, GPIO.IN)

@sio.event
def connect():
    print(DEVICE_ID, "connected to PC server")

@sio.event
def disconnect():
    print(DEVICE_ID, "disconnected from PC server")

while True:
    try:
        sio.connect(SERVER_URL)
        print("Connection successful")
        break
    except Exception as e:
        print("Trying to connect to PC server...")
        print(e)
        time.sleep(2)

while True:
    try:
        light_lux = round(prox_sensor.ambient_lux, 1)
        proximity = prox_sensor.proximity
        motion = GPIO.input(MOTION_PIN)

        print("----------------------")
        print("Device:", DEVICE_ID)
        print("Light Lux:", light_lux)
        print("Proximity:", proximity)
        print("Motion:", motion)

        sio.emit("BBBW2Event", {
            "light_lux": light_lux,
            "proximity": proximity,
            "motion": motion
        })

    except Exception as e:
        print("Error:", e)

    time.sleep(2)