import time
import socketio
import board
import adafruit_bme680
import Adafruit_BBIO.ADC as ADC

# Use your PC web server IP
SERVER_URL = "http://192.168.72.243:5000"

DEVICE_ID = "BBBW1"

# BBBW 1:
# Socket 1 -> Environment Click, I2C
# Socket 2 -> Pot Click, Analog input
POT_PIN = "P9_37"

sio = socketio.Client()

i2c = board.I2C()

try:
    env_sensor = adafruit_bme680.Adafruit_BME680_I2C(i2c, address=0x77)
    print("Environment Click found at 0x77")
except Exception:
    env_sensor = adafruit_bme680.Adafruit_BME680_I2C(i2c, address=0x76)
    print("Environment Click found at 0x76")

env_sensor.sea_level_pressure = 1013.25

ADC.setup()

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
        temperature = round(env_sensor.temperature, 1)
        humidity = round(env_sensor.humidity, 1)
        gas = round(env_sensor.gas, 1)

        pot_value = ADC.read(POT_PIN)
        soil_percent = int(pot_value * 100)

        print("----------------------")
        print("Device:", DEVICE_ID)
        print("Temperature:", temperature)
        print("Humidity:", humidity)
        print("Gas:", gas)
        print("Soil Moisture:", soil_percent)

        # IMPORTANT: Must match WebServer.py event name
        sio.emit("BBBW1Event", {
            "temperature": temperature,
            "humidity": humidity,
            "gas": gas,
            "soil_percent": soil_percent
        })

    except Exception as e:
        print("Error:", e)

    time.sleep(2)