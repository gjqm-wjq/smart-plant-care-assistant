import time
import socketio
from Adafruit_BBIO.SPI import SPI
import Adafruit_BBIO.GPIO as GPIO

SERVER_URL = "http://192.168.72.243:5000"
DEVICE_ID = "BBBW4"   

# ============================================================
# BBBW4 CLICK BOARD PLACEMENT
# ============================================================
# Board used: BeagleBone Black Wireless + mikroBUS Cape
#
# BBBW4 uses 2 Click Boards:
#
# 1) Reed Click
#    Placement: Bottom-left mikroBUS socket
#    Socket label on cape: 4
#    Function: Digital input
#    Purpose: Detects whether the cover is open or closed using a magnet
#    Pin used in code: P8_10
#
# 2) 7Seg Click
#    Placement: Bottom-right mikroBUS socket
#    Socket label on cape: 3
#    Function: SPI output display
#    Purpose: Displays plant condition as a number
#             0 = Healthy
#             1 = Watering needed
#             2 = Alert / needs attention
#    SPI used in code: SPI(0, 0)
#    Control pins used in code: P8_19 and P8_14
#
# Socket placement summary:
# Top-left socket 1      -> Empty
# Top-right socket 2     -> Empty
# Bottom-left socket 4   -> Reed Click
# Bottom-right socket 3  -> 7Seg Click
# ============================================================

REED_PIN = "P8_10"

sio = socketio.Client()

current_alert = False
watering_needed = False


def SevenSegInit():
    GPIO.setup("P8_19", GPIO.OUT)
    GPIO.setup("P8_14", GPIO.OUT)

    GPIO.output("P8_19", GPIO.HIGH)
    GPIO.output("P8_14", GPIO.HIGH)

    spi0 = SPI(0, 0)
    spi0.mode = 0

    return spi0


def SevenSegDisplay(spi0, number):
    digit_list = [
        0x7E,  # 0
        0x0A,  # 1
        0xB6,  # 2
        0x9E,  # 3
        0xCA,  # 4
        0xDC,  # 5
        0xFC,  # 6
        0x0E,  # 7
        0xFE,  # 8
        0xDE   # 9
    ]

    number = int(number)

    if number < 0:
        number = 0

    if number > 99:
        number = 99

    ones_digit = number % 10
    tens_digit = number // 10

    spi0.writebytes([
        digit_list[ones_digit],
        digit_list[tens_digit]
    ])


def send_status(watering_status, reed_value, reed_status, display_number):
    sio.emit("BBBW4Event", {
        "watering_status": watering_status,
        "reed_value": reed_value,
        "reed_status": reed_status,
        "display_number": display_number
    })


@sio.event
def connect():
    print(DEVICE_ID, "connected to PC server")

    send_status(
        "Connected",
        0,
        "Waiting",
        0
    )


@sio.event
def disconnect():
    print(DEVICE_ID, "disconnected from PC server")


@sio.on("BBBW4Command")
def handle_command(data):
    global current_alert
    global watering_needed

    print("Command received:", data)

    current_alert = data["alert"]
    watering_needed = data["watering_needed"]


GPIO.setup(REED_PIN, GPIO.IN)
spi0 = SevenSegInit()

while True:
    try:
        sio.connect(SERVER_URL)
        print("Connection successful")
        break
    except Exception as e:
        print("Trying to connect to PC server...")
        print(e)
        time.sleep(2)


try:
    while True:
        reed_value = GPIO.input(REED_PIN)

        if reed_value == 1:
            reed_status = "Cover Closed"
        else:
            reed_status = "Cover Open"

        if watering_needed == True:
            display_number = 1
            watering_status = "Watering Needed"

        elif current_alert == True:
            display_number = 2
            watering_status = "Alert / Needs Attention"

        else:
            display_number = 0
            watering_status = "Healthy"

        SevenSegDisplay(spi0, display_number)

        print("----------------------")
        print("Device:", DEVICE_ID)
        print("Reed Value:", reed_value)
        print("Reed Status:", reed_status)
        print("7Seg Display Number:", display_number)
        print("Plant Status:", watering_status)

        send_status(
            watering_status,
            reed_value,
            reed_status,
            display_number
        )

        time.sleep(1)

except KeyboardInterrupt:
    SevenSegDisplay(spi0, 0)
    GPIO.cleanup()