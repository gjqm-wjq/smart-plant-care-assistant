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

---

## 1. System Architecture

```
 BBBW1 ──┐                          ┌── static/
 BBBW2 ──┤                          │     script.js
 BBBW3 ──┼── WiFi Access Point ──── PC (WebServer.py) ──┤     style.css
 BBBW4 ──┘      (no internet)        Flask + Socket.IO   └── vendor/ (Chart.js, Socket.IO client)
                                          │
                                     templates/index.html
                                     (served to browser)
```

Each BBBW node runs its own Python script (`bbbw1.py`–`bbbw4.py`), reads its two
Click boards, and pushes readings to `WebServer.py` over Socket.IO. The server
keeps the latest reading from every node in memory, runs it through a simple
rule-based recommendation engine, and pushes the combined result out to any
browser viewing the dashboard.

The access point network has **no internet route**, so the dashboard's
JavaScript dependencies (Socket.IO client, Chart.js) are vendored locally under
`static/vendor/` rather than loaded from a CDN.

## 2. Hardware — Click Boards Per Node

| Node | Click Board | Interface | Purpose |
|---|---|---|---|
| BBBW1 | Environment Click | I2C | Temperature, humidity, gas/VOC resistance |
| BBBW1 | Pot Click | Analog | Simulates soil moisture (no dedicated soil-moisture Click board exists) |
| BBBW2 | Proximity Click | I2C | Ambient light level (lux) + proximity/distance |
| BBBW2 | Motion Click | Digital in | Detects nearby movement, used for presence-aware alerts |
| BBBW3 | Buzz 2 Click | PWM out | Audible alert when the plant needs attention |
| BBBW3 | Analog Key Click | Analog in | Lets the user mute/acknowledge the alert |
| BBBW4 | Reed Click | Digital in | Detects if the plant's cover is open or closed (magnet) |
| BBBW4 | 7Seg Click | SPI out | Displays plant condition as a number: 0 healthy, 1 watering needed, 2 alert |

## 3. File Structure

```
project/
├── WebServer.py            # Flask + Socket.IO server, recommendation engine
├── bbbw1.py                # Environment Click + Pot Click node
├── bbbw2.py                # Proximity Click + Motion Click node
├── bbbw3.py                # Buzz 2 Click + Analog Key Click node
├── bbbw4.py                # Reed Click + 7Seg Click node
├── templates/
│   └── index.html          # Dashboard page
└── static/
    ├── script.js            # Dashboard client logic (Socket.IO handlers, charts)
    ├── css/
    │   └── style.css        # Dashboard styling
    └── vendor/               # Locally hosted JS libraries (no internet needed)
        ├── socket.io.min.js
        └── chart.umd.min.js
```

> `app.py` and `bbbw.py` are early single-file drafts, superseded by
> `bbbw1.py`–`bbbw4.py`. Remove them from the final submission so it's clear
> which files are the actual system.

## 4. Setup

### On the PC (runs the web server)

```bash
pip install flask flask-socketio eventlet
python3 WebServer.py
```

The server binds to a fixed IP (`192.168.72.241:5000` in `WebServer.py` —
update this to match your access point if different). Because it runs via
`eventlet.wsgi.server(...)` directly, **there is no auto-reload**: after any
code change, stop the process (`Ctrl+C`) and run `python3 WebServer.py` again.

### On each BeagleBone Black Wireless node

```bash
pip install python-socketio Adafruit_BBIO adafruit-circuitpython-bme680 \
            adafruit-circuitpython-vcnl4010 adafruit-circuitpython-ssd1306 Pillow
```

Update `SERVER_URL` at the top of each `bbbwN.py` if your PC's IP differs, then
run the matching script on each board:

```bash
python3 bbbw1.py   # on BBBW1
python3 bbbw2.py   # on BBBW2
python3 bbbw3.py   # on BBBW3
python3 bbbw4.py   # on BBBW4
```

Each will print a connection message once it reaches the PC server, and keep
logging its own readings every 1–2 seconds.

### Viewing the dashboard

With the server and all four nodes running, open a browser on any device on
the same access point network and go to:

```
http://192.168.72.241:5000
```

## 5. Recommendation Engine (`analyse_plant()` in `WebServer.py`)

Every time a sensor update arrives, `analyse_plant()` re-evaluates all
conditions and rebuilds the recommendation text. Current thresholds:

| Condition | Trigger | Notes |
|---|---|---|
| Soil moisture | `< 35%` dry / `> 75%` too wet | Pot Click reading, scaled 0–100% |
| Temperature | `< 18°C` or `> 32°C` | |
| Humidity | `< 40%` or `> 85%` | |
| Gas / air quality | `< 500000 Ω` | **Lower resistance = more VOCs = worse air.** This is a placeholder — test with a real VOC source (alcohol swab, perfume) near the sensor and set the threshold partway between your clean-air baseline and that lower reading. |
| Light | `< 100 lux` too dark / `> 5000 lux` too bright | |
| Cover (Reed Click) | Open → reminder to close it and retain moisture; Closed + watering needed → reminder to open, water, then close | Ties the cover state directly to the water-saving goal |
| Obstruction (Proximity) | Light is low **and** proximity `> 5000` | Placeholder threshold — calibrate against your enclosure |
| Presence (Motion) | Motion detected while an alert is active | Adds a "someone's nearby, check on it now" nudge |

All thresholds marked "placeholder" are starting guesses, not measured
calibrations — test each sensor against a known condition and adjust the
constant at the top of `analyse_plant()` before your final demo.

## 6. Troubleshooting

- **Dashboard stuck on "Connecting…" / all values at 0** — usually means the
  server process wasn't restarted after a code change (no auto-reload), or the
  browser tab is holding a stale connection. Restart `WebServer.py`, then hard
  refresh the browser (`Ctrl+Shift+R`).
- **A BBBW node keeps printing "Trying to connect to PC server..."** — check
  that `SERVER_URL` in that script matches the PC's actual IP on the access
  point, and that the PC's `WebServer.py` is already running.
- **Values update in the terminal but not on screen** — open the browser's own
  DevTools console (F12 → Console tab, on the dashboard page itself) and check
  for a red error; if libraries fail to load, verify `static/vendor/` contains
  both `socket.io.min.js` and `chart.umd.min.js`.

## 7. Team

| Role | Name |
|---|---|
| Team Leader | Wong Hao Wei |
| Member | Chiu Yi Bin, Kilien |
| Member | Ng Yhukit |
| Member | Goh Jin Quan Marcus |
