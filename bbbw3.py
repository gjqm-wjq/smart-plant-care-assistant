import time
import socketio
import Adafruit_BBIO.PWM as PWM
import Adafruit_BBIO.ADC as ADC

SERVER_URL = "http://192.168.72.243:5000"
DEVICE_ID = "BBBW3"

# BBBW 3:
# Socket 2 -> Analog Key Click, Analog input
# Socket 3 -> Buzz 2 Click, PWM output
ANALOG_KEY_PIN = "P9_37"
BUZZER_PIN = "P8_19"

sio = socketio.Client()

ADC.setup()

# Start buzzer at 0% duty cycle
PWM.start(BUZZER_PIN, 0, 2000)

muted = False
current_alert = False


def buzzer_on():
    PWM.set_duty_cycle(BUZZER_PIN, 50)


def buzzer_off():
    PWM.set_duty_cycle(BUZZER_PIN, 0)


def send_status(alert_status, key_value, ack_status):
    sio.emit("BBBW3Event", {
        "alert_status": alert_status,
        "key_value": key_value,
        "ack_status": ack_status
    })


@sio.event
def connect():
    print(DEVICE_ID, "connected to PC server")

    send_status(
        "Connected",
        0,
        "Waiting"
    )


@sio.event
def disconnect():
    print(DEVICE_ID, "disconnected from PC server")


@sio.on("BBBW3Command")
def handle_command(data):
    global muted
    global current_alert

    print("Command received:", data)

    current_alert = data["alert"]

    if current_alert == True:
        if muted == True:
            buzzer_off()

            send_status(
                "Alert Muted",
                0,
                "Acknowledged"
            )

            print("Alert is muted")

        else:
            buzzer_on()

            send_status(
                "Buzz Alert ON",
                0,
                "Not Acknowledged"
            )

            print("Buzz Alert ON")

    else:
        # Plant is healthy, reset mute status
        muted = False
        buzzer_off()

        send_status(
            "Buzz Alert OFF",
            0,
            "No Alert"
        )

        print("Buzz Alert OFF")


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
    key_was_pressed = False

    while True:
        key_value = ADC.read(ANALOG_KEY_PIN)
        rounded_key_value = round(key_value, 3)

        print("Analog Key Value:", rounded_key_value)

        # Press Analog Key to toggle mute/unmute
        if key_value > 0.15 and key_was_pressed == False and current_alert == True:
            muted = not muted

            if muted == True:
                buzzer_off()

                send_status(
                    "Alert Muted",
                    rounded_key_value,
                    "Acknowledged"
                )

                print("User muted alert")

            else:
                buzzer_on()

                send_status(
                    "Buzz Alert ON",
                    rounded_key_value,
                    "Unmuted"
                )

                print("User unmuted alert")

            key_was_pressed = True
            time.sleep(0.3)

        # Detect button release
        if key_value <= 0.15:
            key_was_pressed = False

        time.sleep(0.2)

except KeyboardInterrupt:
    buzzer_off()
    PWM.stop(BUZZER_PIN)
    PWM.cleanup()