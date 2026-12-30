# Smart Plant Care & Water-Saving Assistant

An IoT dashboard for urban home plant owners (HDB flats, condos, apartments) who
struggle with forgetting to water, overwatering, insufficient sunlight, or not
knowing whether their plant's environment is suitable. Four BeagleBone Black
Wireless (BBBW) nodes, each carrying two MikroE Click boards, stream sensor data
over a local WiFi access point to a PC running a Flask + Socket.IO web server,
which turns raw readings into plain-language care recommendations on a live
dashboard.

**Course:** EG2E15 — Smart Connected Systems Project (Sustainability), Nanyang
Polytechnic
**Team:** E3-4

## Demo

[Watch the full demo on YouTube](https://youtu.be/Gkh5MlAteo4) (made with my group)

![Live dashboard showing sensor readings and a watering alert](docs/dashboard-demo.gif)

[Watch the 27-second demo video](docs/dashboard-demo.mp4)

---

## 1. System Architecture

```
 BBBW1 ──┐                                          ┌── templates/index.html
 BBBW2 ──┤                                          │
 BBBW3 ──┼── WiFi Access Point ── PC (WebServer.py) ─┼── static/script.js
 BBBW4 ──┘      (no internet)     Flask + Socket.IO  │   static/css/style.css
                                         │           └── static/icons/*.svg
                                  plant_history.db
                                    (SQLite log)
```

Each BBBW node runs its own Python script, reads its two Click boards, and pushes
readings to `WebServer.py` over Socket.IO. The server keeps the latest reading
from every node in memory, runs it through a rule-based recommendation engine,
writes the result to SQLite, and pushes the combined state out to any browser
viewing the dashboard.

The access point network has **no internet route**. The dashboard therefore uses
**no external chart library** — all graphs are drawn with plain HTML5 canvas in
`script.js`, and all icons are local SVG files.

### Socket.IO events

| Direction | Event | Payload |
|---|---|---|
| BBBW1 → server | `BBBW1Event` | temperature, humidity, gas, soil_percent |
| BBBW2 → server | `BBBW2Event` | light_lux, proximity, motion |
| BBBW3 → server | `BBBW3Event` | alert_status, key_value, ack_status |
| BBBW4 → server | `BBBW4Event` | watering_status, reed_value, reed_status, display_number |
| server → browser | `Web_DashboardEvent` | the whole `system_data` object |
| server → BBBW3 | `BBBW3Command` | the `summary` block (drives the buzzer) |
| server → BBBW4 | `BBBW4Command` | the `summary` block (drives the 7Seg) |

## 2. Hardware — Click Boards Per Node

| Node | Click Board | Interface | Pin / Bus | Purpose |
|---|---|---|---|---|
| BBBW1 | Environment Click | I2C | 0x77 / 0x76 | Temperature, humidity, gas/VOC resistance |
| BBBW1 | Pot Click | Analog in | P9_37 | Simulates soil moisture (no dedicated soil-moisture Click board exists) |
| BBBW2 | Proximity 9 Click | I2C | bus 2, 0x60 | Ambient light level (lux) + proximity |
| BBBW2 | Motion Click | Digital in | P9_15 | Detects nearby movement, used for presence-aware alerts |
| BBBW3 | Buzz 2 Click | PWM out | P8_19 | Audible alert when the plant needs attention |
| BBBW3 | Analog Key Click | Analog in | P9_37 | Lets the user mute/acknowledge the alert |
| BBBW4 | Reed Click | Digital in | P8_10 | Detects if the plant's cover is open or closed (magnet) |
| BBBW4 | 7Seg Click | SPI out | SPI(0,0) | Displays plant condition as a number: 0 healthy, 1 watering needed, 2 alert |

> **Two proximity modules are supported.** `bbbw2(9).py` drives the **Proximity 9
> Click** (VCNL4040) and is the version currently in use — it reads the sensor
> through `i2ctransfer` rather than an Adafruit library, so `i2c-tools` must be
> installed on that board. `bbbw2.py` is the script for the other proximity
> module. Run whichever matches the hardware you have; keep both files.

## 3. File Structure

```
Group Project Code/
├── WebServer.py            # Flask + Socket.IO server, recommendation engine, SQLite logging
├── bbbw1.py                # Environment Click + Pot Click node
├── bbbw2.py                # Proximity Click + Motion Click node
├── bbbw2(9).py             # Proximity 9 Click (VCNL4040) + Motion Click node
├── bbbw3.py                # Buzz 2 Click + Analog Key Click node
├── bbbw4.py                # Reed Click + 7Seg Click node
├── plant_history.db        # SQLite log (auto-created on first run)
├── templates/
│   └── index.html          # Dashboard page
└── static/
    ├── script.js           # Dashboard logic: Socket.IO handlers, canvas charts, statistics
    ├── css/
    │   └── style.css       # Dashboard styling + SVG icon mask definitions
    └── icons/              # 14 local SVG icons
        ├── alert.svg        bbbw1.svg     bbbw2.svg     bbbw3.svg
        ├── bbbw4.svg        buzzer.svg    light.svg     magnet.svg
        ├── motion.svg       plant.svg     time.svg      water.svg
        └── cover-closed.svg               cover-open.svg
```

## 4. Setup

### On the PC (runs the web server)

```bash
pip install flask flask-socketio eventlet
python3 WebServer.py
```

The server binds to `192.168.72.243:5000` (set at the bottom of `WebServer.py` —
update to match your access point if different). Because it runs via
`eventlet.wsgi.server(...)` directly, **there is no auto-reload**: after any code
change, stop the process (`Ctrl+C`) and run `python3 WebServer.py` again.

On startup it prints `SQLite database ready: plant_history.db` and creates the
database automatically if it does not exist.

### On each BeagleBone Black Wireless node

```bash
pip install python-socketio Adafruit_BBIO adafruit-circuitpython-bme680

# Only on the BBBW2 board running the Proximity 9 Click:
sudo apt-get install -y i2c-tools
```

Check `SERVER_URL` at the top of each script matches the PC's IP, then run the
matching script on each board:

```bash
python3 bbbw1.py       # on BBBW1
python3 "bbbw2(9).py"  # on BBBW2 (Proximity 9 Click) — quote the filename
python3 bbbw3.py       # on BBBW3
python3 bbbw4.py       # on BBBW4
```

Each prints a connection message once it reaches the PC server, then keeps
reporting its readings every 1–2 seconds.

### Viewing the dashboard

```
http://192.168.72.243:5000
```

### Changing the IP address

The PC's IP on the access point network changes whenever you reconnect or use a
different room, so this usually needs updating before a demo.

**1. Find the PC's current IP**

Windows — open Command Prompt and run:

```
ipconfig
```

Look under the wireless adapter for **IPv4 Address**, e.g. `192.168.72.243`.

macOS / Linux:

```bash
ip addr        # or: ifconfig
```

**2. Update it in six places**

| File | Line | What to change |
|---|---|---|
| `WebServer.py` | 443 | `eventlet.listen(("192.168.72.243", 5000))` |
| `bbbw1.py` | 8 | `SERVER_URL = "http://192.168.72.243:5000"` |
| `bbbw2.py` | 7 | `SERVER_URL = "http://192.168.72.243:5000"` |
| `bbbw2(9).py` | 8 | `SERVER_URL = "http://192.168.72.243:5000"` |
| `bbbw3.py` | 6 | `SERVER_URL = "http://192.168.72.243:5000"` |
| `bbbw4.py` | 6 | `SERVER_URL = "http://192.168.72.243:5000"` |

The IP in `WebServer.py` and the IP in every `SERVER_URL` must match, otherwise
the boards will sit printing *"Trying to connect to PC server..."* forever.

> **Known mismatch:** `bbbw2.py` is currently set to `192.168.72.241` while
> everything else uses `.243`. Fix it before running that version of the
> proximity node.

**3. Restart everything**

Stop `WebServer.py` (`Ctrl+C`) and start it again, restart each `bbbwN.py`, then
open the dashboard at the new address.

## 5. Dashboard Features

- **Status ring + summary cards** — plant status, watering needed, alert status,
  soil condition, last updated
- **Statistical analysis** — current, average, minimum and maximum for
  temperature, soil moisture, light level and proximity over the **last 30
  readings**
- **Four live canvas charts**, one per BBBW node, drawn with plain HTML5 canvas
  (no Chart.js or any external library)
- **Plant condition icons** — the BBBW4 panel shows a large status icon that
  changes colour and shape for healthy / watering needed / alert, so the 7Seg
  digit is not the only indicator
- **Cover status** — open/closed icon driven by the Reed Click
- **SVG icons via CSS masking** — each icon is a single file in `static/icons/`
  applied with `mask-image`. The mask uses the icon's alpha channel, so one file
  can be tinted any colour with `background-color`. This is why the SVG files
  contain black strokes: the colour comes from CSS, not from the file.

## 6. HTTP Routes

| Route | Returns |
|---|---|
| `/` | The dashboard page |
| `/snapshot` | Current `system_data` as JSON |
| `/history` | The most recent 30 logged readings |
| `/history_all` | The most recent 500 logged readings |

## 7. Data Logging (SQLite)

Every sensor event calls `save_reading()`, which appends a row to the
`plant_readings` table in `plant_history.db`. Each row stores a full snapshot:
timestamp, all BBBW1–BBBW4 values, and the resulting plant status,
recommendation, alert and watering flags.

This is what makes historical analysis possible — the in-browser charts only hold
the last 30 readings and reset on refresh, whereas the database persists across
restarts.

## 8. Recommendation Engine (`analyse_plant()` in `WebServer.py`)

Every time a sensor update arrives, `analyse_plant()` re-evaluates all conditions
and rebuilds the recommendation text. Current thresholds:

| Condition | Trigger | Notes |
|---|---|---|
| Soil moisture | `< 35%` dry / `> 75%` too wet | Pot Click reading, scaled 0–100% |
| Temperature | `< 18°C` or `> 32°C` | |
| Humidity | `< 40%` or `> 85%` | |
| Gas / air quality | `< 500000 Ω` | **Lower resistance = more VOCs = worse air.** Placeholder — test with a real VOC source (alcohol swab, perfume) and set the threshold partway between the clean-air baseline and that lower reading. |
| Light | `< 100 lux` too dark / `> 5000 lux` too bright | |
| Cover (Reed Click) | Open → reminder to close it and retain moisture; Closed + watering needed → reminder to open, water, then close | Ties the cover state directly to the water-saving goal |
| Obstruction (Proximity) | Light is low **and** proximity `> 5000` | Placeholder threshold — calibrate against your enclosure |
| Presence (Motion) | Motion detected while an alert is active | Adds a "someone's nearby, check on it now" nudge |

Thresholds marked "placeholder" are starting guesses, not measured calibrations —
test each sensor against a known condition and adjust the constant before the
final demo.

## 9. Troubleshooting

- **Dashboard stuck on "Waiting" / values at 0** — first check the browser
  console (F12 → Console). `script.js` prints a version marker on load; if that
  line is missing, the browser is running a **cached** copy. Open DevTools →
  Network → tick **Disable cache**, then reload. The `?v=` number on the CSS and
  JS links in `index.html` exists for this reason — bump it after editing either
  file.
- **A node keeps printing "Trying to connect to PC server..."** — check
  `SERVER_URL` in that script matches the PC's actual IP, and that
  `WebServer.py` is already running.
- **Server shows data but the page does not update** — confirm the console logs
  `Web_DashboardEvent` arriving. If it does, the problem is in rendering; if it
  does not, the browser is not receiving events.
- **One node's panel stays empty** — that node is not connected. The other panels
  keep working normally; the statistics cards for its sensors will stay at 0.
- **Server code changes have no effect** — `eventlet.wsgi.server` does not
  auto-reload. Stop and restart the process.

## 10. Team

| Role | Name |
|---|---|
| Team Leader | Wong Hao Wei |
| Member | Goh Jin Quan Marcus |
| Member | Chiu Yi Bin, Kilien |
| Member | Ng Yhukit |
| Member | Duran Gerard Andrie Perez |
