import time
import shutil
import subprocess
import socketio
import Adafruit_BBIO.GPIO as GPIO


SERVER_URL = "http://192.168.72.243:5000"
DEVICE_ID = "BBBW2"

# BBBW2 hardware
# Socket 1 -> Motion Click
# Socket 2 -> Proximity 9 Click
MOTION_PIN = "P9_15"

# Proximity 9 Click / VCNL4040 settings
I2C_BUS = 2
VCNL4040_ADDRESS = 0x60

# VCNL4040 registers
REG_ALS_CONF = 0x00
REG_PS_CONF = 0x03
REG_PS_DATA = 0x08
REG_ALS_DATA = 0x09
REG_DEVICE_ID = 0x0C


def find_i2ctransfer():
    """Find the i2ctransfer program."""
    program = shutil.which("i2ctransfer")

    if program:
        return program

    possible_locations = [
        "/usr/sbin/i2ctransfer",
        "/usr/bin/i2ctransfer"
    ]

    for location in possible_locations:
        if shutil.which(location):
            return location

    raise RuntimeError(
        "i2ctransfer was not found. "
        "Run: sudo apt-get install -y i2c-tools"
    )


I2C_TRANSFER = find_i2ctransfer()


class VCNL4040Sensor:
    def __init__(self, bus_number, address):
        self.bus_number = bus_number
        self.address = address

        # Check sensor device ID
        device_id = self.read_word(REG_DEVICE_ID)

        print("VCNL4040 Device ID:", hex(device_id))

        if device_id != 0x0186:
            raise RuntimeError(
                "Incorrect sensor ID. Expected 0x0186, received {}".format(
                    hex(device_id)
                )
            )

        # Enable ambient-light sensing
        self.write_word(REG_ALS_CONF, 0x0000)

        # Enable proximity sensing
        self.write_word(REG_PS_CONF, 0x0000)

        time.sleep(0.5)

        print("Proximity 9 Click initialised successfully")

    def run_transfer(self, arguments):
        """Run one i2ctransfer command with retries."""
        command = [
            I2C_TRANSFER,
            "-y",
            str(self.bus_number)
        ] + arguments

        last_error = None

        for attempt in range(3):
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True
            )

            if result.returncode == 0:
                return result.stdout.strip()

            last_error = result.stderr.strip()

            print(
                "I2C attempt {} failed: {}".format(
                    attempt + 1,
                    last_error
                )
            )

            time.sleep(0.2)

        raise OSError(
            "I2C transfer failed after 3 attempts: {}".format(
                last_error
            )
        )

    def read_word(self, register):
        """Read a two-byte VCNL4040 register."""
        output = self.run_transfer([
            "w1@0x{:02x}".format(self.address),
            "0x{:02x}".format(register),
            "r2"
        ])

        values = output.split()

        if len(values) < 2:
            raise RuntimeError(
                "Unexpected I2C response: {}".format(output)
            )

        # VCNL4040 returns low byte first
        low_byte = int(values[0], 16)
        high_byte = int(values[1], 16)

        return low_byte | (high_byte << 8)

    def write_word(self, register, value):
        """Write a two-byte value to a VCNL4040 register."""
        low_byte = value & 0xFF
        high_byte = (value >> 8) & 0xFF

        self.run_transfer([
            "w3@0x{:02x}".format(self.address),
            "0x{:02x}".format(register),
            "0x{:02x}".format(low_byte),
            "0x{:02x}".format(high_byte)
        ])

    def read_proximity(self):
        return self.read_word(REG_PS_DATA)

    def read_lux(self):
        raw_light = self.read_word(REG_ALS_DATA)

        # With 80 ms integration time:
        # one count is approximately 0.1 lux
        return raw_light * 0.1


sio = socketio.Client()

GPIO.setup(MOTION_PIN, GPIO.IN)


@sio.event
def connect():
    print(DEVICE_ID, "connected to PC server")


@sio.event
def disconnect():
    print(DEVICE_ID, "disconnected from PC server")


def connect_to_server():
    while not sio.connected:
        try:
            print("Connecting to:", SERVER_URL)
            sio.connect(SERVER_URL)
            print("Connection successful")

        except Exception as error:
            print("Trying to connect to PC server...")
            print("Connection error:", error)
            time.sleep(2)


prox_sensor = None

try:
    # Initialise Proximity 9 Click
    prox_sensor = VCNL4040Sensor(
        I2C_BUS,
        VCNL4040_ADDRESS
    )

    # Connect to Flask-SocketIO server
    connect_to_server()

    while True:
        try:
            if not sio.connected:
                connect_to_server()

            light_lux = round(
                prox_sensor.read_lux(),
                1
            )

            proximity = prox_sensor.read_proximity()
            motion = int(GPIO.input(MOTION_PIN))

            print("----------------------")
            print("Device:", DEVICE_ID)
            print("Light Lux:", light_lux)
            print("Proximity:", proximity)
            print("Motion:", motion)

            sio.emit(
                "BBBW2Event",
                {
                    "light_lux": light_lux,
                    "proximity": proximity,
                    "motion": motion
                }
            )

        except OSError as error:
            print("I2C sensor error:", error)

        except Exception as error:
            print("Sensor or server error:", error)

        time.sleep(2)


except KeyboardInterrupt:
    print("\nStopping BBBW2 program...")


except Exception as error:
    print("Startup error:", error)


finally:
    if sio.connected:
        sio.disconnect()

    GPIO.cleanup()

    print("BBBW2 program stopped")