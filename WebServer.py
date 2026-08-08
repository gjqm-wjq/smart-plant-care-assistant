from flask import Flask
from flask import render_template
from flask import jsonify

import eventlet
from eventlet import wsgi

from flask_socketio import SocketIO
from datetime import datetime

import sqlite3
import time


app = Flask(__name__)
socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins="*")

PROXIMITY_OBSTRUCTION_THRESHOLD = 5000

DB_PATH = "plant_history.db"
last_db_save = 0


system_data = {
    "BBBW1": {
        "temperature": 0,
        "humidity": 0,
        "gas": 0,
        "soil_percent": 0,
        "soil_status": "Waiting",
        "last_seen": "-"
    },
    "BBBW2": {
        "light_lux": 0,
        "proximity": 0,
        "motion": 0,
        "light_status": "Waiting",
        "last_seen": "-"
    },
    "BBBW3": {
        "alert_status": "Waiting",
        "key_value": 0,
        "ack_status": "Waiting",
        "last_seen": "-"
    },
    "BBBW4": {
        "watering_status": "Waiting",
        "reed_value": 0,
        "reed_status": "Waiting",
        "display_number": 0,
        "last_seen": "-"
    },
    "summary": {
        "plant_status": "Waiting",
        "recommendation": "Waiting for sensor data...",
        "alert": False,
        "watering_needed": False,
        "last_updated": "-"
    }
}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS plant_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,

            temperature REAL,
            humidity REAL,
            gas REAL,
            soil_percent INTEGER,
            soil_status TEXT,

            light_lux REAL,
            proximity REAL,
            motion INTEGER,
            light_status TEXT,

            alert_status TEXT,
            key_value REAL,
            ack_status TEXT,

            watering_status TEXT,
            reed_value INTEGER,
            reed_status TEXT,
            display_number INTEGER,

            plant_status TEXT,
            recommendation TEXT,
            alert INTEGER,
            watering_needed INTEGER
        )
    """)

    conn.commit()
    conn.close()


def save_reading():
    global last_db_save

    now = time.time()

    # Save at most once every 2 seconds
    if now - last_db_save < 2:
        return

    last_db_save = now

    b1 = system_data["BBBW1"]
    b2 = system_data["BBBW2"]
    b3 = system_data["BBBW3"]
    b4 = system_data["BBBW4"]
    s = system_data["summary"]

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO plant_readings (
            created_at,

            temperature,
            humidity,
            gas,
            soil_percent,
            soil_status,

            light_lux,
            proximity,
            motion,
            light_status,

            alert_status,
            key_value,
            ack_status,

            watering_status,
            reed_value,
            reed_status,
            display_number,

            plant_status,
            recommendation,
            alert,
            watering_needed
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),

        b1.get("temperature", 0),
        b1.get("humidity", 0),
        b1.get("gas", 0),
        b1.get("soil_percent", 0),
        b1.get("soil_status", "Waiting"),

        b2.get("light_lux", 0),
        b2.get("proximity", 0),
        b2.get("motion", 0),
        b2.get("light_status", "Waiting"),

        b3.get("alert_status", "Waiting"),
        b3.get("key_value", 0),
        b3.get("ack_status", "Waiting"),

        b4.get("watering_status", "Waiting"),
        b4.get("reed_value", 0),
        b4.get("reed_status", "Waiting"),
        b4.get("display_number", 0),

        s.get("plant_status", "Waiting"),
        s.get("recommendation", "Waiting for sensor data..."),
        1 if s.get("alert", False) else 0,
        1 if s.get("watering_needed", False) else 0
    ))

    # Keep only latest 500 rows
    cursor.execute("""
        DELETE FROM plant_readings
        WHERE id NOT IN (
            SELECT id FROM plant_readings
            ORDER BY id DESC
            LIMIT 500
        )
    """)

    conn.commit()
    conn.close()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/snapshot')
def snapshot():
    return jsonify(system_data)


@app.route('/history')
def history():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    rows = cursor.execute("""
        SELECT *
        FROM plant_readings
        ORDER BY id DESC
        LIMIT 30
    """).fetchall()

    conn.close()

    data = [dict(row) for row in rows]
    data.reverse()

    return jsonify(data)


@app.route('/history_all')
def history_all():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    rows = cursor.execute("""
        SELECT *
        FROM plant_readings
        ORDER BY id DESC
        LIMIT 500
    """).fetchall()

    conn.close()

    data = [dict(row) for row in rows]
    data.reverse()

    return jsonify(data)


def analyse_plant():
    temperature = float(system_data["BBBW1"]["temperature"])
    humidity = float(system_data["BBBW1"]["humidity"])
    gas = float(system_data["BBBW1"]["gas"])
    soil = int(system_data["BBBW1"]["soil_percent"])

    light = float(system_data["BBBW2"]["light_lux"])
    motion = int(system_data["BBBW2"]["motion"])
    proximity = float(system_data["BBBW2"]["proximity"])

    reed_status = system_data["BBBW4"]["reed_status"]

    alert = False
    watering_needed = False
    recommendations = []

    if soil < 35:
        system_data["BBBW1"]["soil_status"] = "Dry"
        alert = True
        watering_needed = True
        recommendations.append("Soil is dry. Water the plant soon.")
    elif soil > 75:
        system_data["BBBW1"]["soil_status"] = "Too Wet"
        alert = True
        watering_needed = False
        recommendations.append("Soil is too wet. Avoid watering for now.")
    else:
        system_data["BBBW1"]["soil_status"] = "Normal"

    if temperature > 32:
        alert = True
        recommendations.append("Temperature is high. Move the plant to a cooler area.")
    elif temperature < 18 and temperature != 0:
        alert = True
        recommendations.append("Temperature is low. Move the plant to a warmer area.")

    if humidity < 40 and humidity != 0:
        alert = True
        recommendations.append("Humidity is low. Place the plant in a less dry area.")
    elif humidity > 85:
        alert = True
        recommendations.append("Humidity is too high. Improve ventilation.")

    # Lower gas resistance on BME680 can mean poorer air quality
    GAS_POOR_THRESHOLD = 500000

    if gas != 0 and gas < GAS_POOR_THRESHOLD:
        alert = True
        recommendations.append("Air quality may be poor. Improve ventilation.")

    if light < 100 and light != 0:
        system_data["BBBW2"]["light_status"] = "Too Dark"
        alert = True
        recommendations.append("Light level is low. Move the plant closer to sunlight.")
    elif light > 5000:
        system_data["BBBW2"]["light_status"] = "Too Bright"
        alert = True
        recommendations.append("Light level is too high. Move the plant away from harsh sunlight.")
    else:
        system_data["BBBW2"]["light_status"] = "Suitable"

    if reed_status == "Cover Open":
        alert = True
        recommendations.append("Cover is open. Close it after watering to help retain soil moisture and save water.")
    elif reed_status == "Cover Closed" and watering_needed:
        recommendations.append("Open the cover to water the plant, then close it again afterwards to retain moisture.")

    if light < 100 and light != 0 and proximity > PROXIMITY_OBSTRUCTION_THRESHOLD:
        alert = True
        recommendations.append("An object may be blocking light near the plant. Check for obstructions.")

    if alert and motion == 1:
        recommendations.append("Someone is nearby now - a good time to check on the plant.")

    if alert:
        system_data["summary"]["plant_status"] = "Needs Attention"
        system_data["summary"]["recommendation"] = " ".join(recommendations)
    else:
        system_data["summary"]["plant_status"] = "Healthy"
        system_data["summary"]["recommendation"] = "Plant condition is suitable. No action needed."

    system_data["summary"]["alert"] = alert
    system_data["summary"]["watering_needed"] = watering_needed
    system_data["summary"]["last_updated"] = datetime.now().strftime("%H:%M:%S")


@socketio.event
def BBBW1Event(RxData):
    print("Receive Data from BBBW1:", RxData)

    system_data["BBBW1"]["temperature"] = RxData.get("temperature", 0)
    system_data["BBBW1"]["humidity"] = RxData.get("humidity", 0)
    system_data["BBBW1"]["gas"] = RxData.get("gas", 0)
    system_data["BBBW1"]["soil_percent"] = RxData.get("soil_percent", 0)
    system_data["BBBW1"]["last_seen"] = datetime.now().strftime("%H:%M:%S")

    analyse_plant()
    save_reading()

    socketio.emit("Web_DashboardEvent", system_data)
    socketio.emit("BBBW3Command", system_data["summary"])
    socketio.emit("BBBW4Command", system_data["summary"])


@socketio.event
def BBBW2Event(RxData):
    print("Receive Data from BBBW2:", RxData)

    system_data["BBBW2"]["light_lux"] = RxData.get("light_lux", 0)
    system_data["BBBW2"]["proximity"] = RxData.get("proximity", 0)
    system_data["BBBW2"]["motion"] = RxData.get("motion", 0)
    system_data["BBBW2"]["last_seen"] = datetime.now().strftime("%H:%M:%S")

    analyse_plant()
    save_reading()

    socketio.emit("Web_DashboardEvent", system_data)
    socketio.emit("BBBW3Command", system_data["summary"])
    socketio.emit("BBBW4Command", system_data["summary"])


@socketio.event
def BBBW3Event(RxData):
    print("Receive Data from BBBW3:", RxData)

    system_data["BBBW3"]["alert_status"] = RxData.get(
        "alert_status",
        system_data["BBBW3"]["alert_status"]
    )

    system_data["BBBW3"]["key_value"] = RxData.get(
        "key_value",
        system_data["BBBW3"]["key_value"]
    )

    system_data["BBBW3"]["ack_status"] = RxData.get(
        "ack_status",
        system_data["BBBW3"]["ack_status"]
    )

    system_data["BBBW3"]["last_seen"] = datetime.now().strftime("%H:%M:%S")

    save_reading()

    socketio.emit("Web_DashboardEvent", system_data)


@socketio.event
def BBBW4Event(RxData):
    print("Receive Data from BBBW4:", RxData)

    system_data["BBBW4"]["watering_status"] = RxData.get(
        "watering_status",
        system_data["BBBW4"]["watering_status"]
    )

    system_data["BBBW4"]["reed_value"] = RxData.get(
        "reed_value",
        system_data["BBBW4"]["reed_value"]
    )

    system_data["BBBW4"]["reed_status"] = RxData.get(
        "reed_status",
        system_data["BBBW4"]["reed_status"]
    )

    system_data["BBBW4"]["display_number"] = RxData.get(
        "display_number",
        system_data["BBBW4"]["display_number"]
    )

    system_data["BBBW4"]["last_seen"] = datetime.now().strftime("%H:%M:%S")

    analyse_plant()
    save_reading()

    socketio.emit("Web_DashboardEvent", system_data)
    socketio.emit("BBBW3Command", system_data["summary"])
    socketio.emit("BBBW4Command", system_data["summary"])


@socketio.event
def connect():
    print("Client connected")
    socketio.emit("Web_DashboardEvent", system_data)


@socketio.event
def disconnect():
    print("Client disconnected")


if __name__ == '__main__':
    init_db()
    print("SQLite database ready:", DB_PATH)
    wsgi.server(eventlet.listen(("192.168.72.243", 5000)), app)