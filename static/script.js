console.log("SCRIPT JS V61 BIG ICON ONLY LOADED");

var MAX_READINGS = 30;

var historyData = {
    temp: [],
    soil: [],
    light: [],
    prox: [],
    alert: [],
    key: [],
    reed: [],
    display: []
};

function put(id, value) {
    var el = document.getElementById(id);
    if (el) {
        el.innerHTML = value;
    }
}

function cls(id, value) {
    var el = document.getElementById(id);
    if (el) {
        el.className = value;
    }
}

function sty(id, prop, value) {
    var el = document.getElementById(id);
    if (el && el.style) {
        el.style[prop] = value;
    }
}

function n(value) {
    var output = Number(value);
    if (isNaN(output)) {
        return 0;
    }
    return output;
}

function push(arr, value) {
    arr.push(value);
    while (arr.length > MAX_READINGS) {
        arr.shift();
    }
}

function updateRing(status) {
    var ring = document.getElementById("statusRing");

    if (!ring) {
        return;
    }

    if (status === "Healthy") {
        ring.style.setProperty("--ring-color", "#6fbf73");
        ring.style.setProperty("--pct", "100");
    } else if (status === "Needs Attention") {
        ring.style.setProperty("--ring-color", "#e2574c");
        ring.style.setProperty("--pct", "100");
    } else {
        ring.style.setProperty("--ring-color", "#e8a33d");
        ring.style.setProperty("--pct", "30");
    }
}

function recordHistory(data) {
    var b1 = data.BBBW1 || {};
    var b2 = data.BBBW2 || {};
    var b3 = data.BBBW3 || {};
    var b4 = data.BBBW4 || {};
    var s = data.summary || {};

    push(historyData.temp, n(b1.temperature));
    push(historyData.soil, n(b1.soil_percent));
    push(historyData.light, n(b2.light_lux));
    push(historyData.prox, n(b2.proximity));
    push(historyData.alert, s.alert === true ? 1 : 0);
    push(historyData.key, n(b3.key_value));
    push(historyData.reed, b4.reed_status === "Cover Closed" ? 1 : 0);
    push(historyData.display, n(b4.display_number));
}

function stat(arr) {
    if (!arr || arr.length === 0) {
        return {
            current: "-",
            avg: "-",
            min: "-",
            max: "-",
            count: 0
        };
    }

    var min = arr[0];
    var max = arr[0];
    var sum = 0;

    for (var i = 0; i < arr.length; i++) {
        if (arr[i] < min) {
            min = arr[i];
        }

        if (arr[i] > max) {
            max = arr[i];
        }

        sum += arr[i];
    }

    return {
        current: arr[arr.length - 1],
        avg: sum / arr.length,
        min: min,
        max: max,
        count: arr.length
    };
}

function applyStat(prefix, arr, decimals) {
    var s = stat(arr);

    if (s.count === 0) {
        put("stat" + prefix + "Current", "-");
        put("stat" + prefix + "Avg", "-");
        put("stat" + prefix + "Min", "-");
        put("stat" + prefix + "Max", "-");
        put("stat" + prefix + "N", "0");
        return;
    }

    put("stat" + prefix + "Current", Number(s.current).toFixed(decimals));
    put("stat" + prefix + "Avg", Number(s.avg).toFixed(decimals));
    put("stat" + prefix + "Min", Number(s.min).toFixed(decimals));
    put("stat" + prefix + "Max", Number(s.max).toFixed(decimals));
    put("stat" + prefix + "N", s.count);
}

function updateStats() {
    applyStat("Temp", historyData.temp, 1);
    applyStat("Soil", historyData.soil, 0);
    applyStat("Light", historyData.light, 1);
    applyStat("Prox", historyData.prox, 0);
}

function prepareCanvas(canvas) {
    var ratio = window.devicePixelRatio || 1;
    var width = canvas.clientWidth || canvas.parentNode.clientWidth || 300;
    var height = canvas.clientHeight || 130;

    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);

    var ctx = canvas.getContext("2d");

    if (!ctx) {
        return null;
    }

    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);

    return {
        ctx: ctx,
        w: width,
        h: height
    };
}

function drawGrid(ctx, w, h, pad) {
    ctx.strokeStyle = "rgba(143,166,150,0.16)";
    ctx.lineWidth = 1;

    for (var i = 0; i <= 3; i++) {
        var y = pad + (h - pad * 2) * (i / 3);

        ctx.beginPath();
        ctx.moveTo(pad, y);
        ctx.lineTo(w - pad, y);
        ctx.stroke();
    }
}

function drawChart(canvasId, series) {
    var canvas = document.getElementById(canvasId);

    if (!canvas || !canvas.getContext) {
        return;
    }

    var setup = prepareCanvas(canvas);

    if (!setup) {
        return;
    }

    var ctx = setup.ctx;
    var w = setup.w;
    var h = setup.h;
    var pad = 8;

    drawGrid(ctx, w, h, pad);

    var hasData = false;

    for (var s = 0; s < series.length; s++) {
        if (series[s].data && series[s].data.length > 0) {
            hasData = true;
        }
    }

    if (!hasData) {
        ctx.fillStyle = "rgba(143,166,150,0.7)";
        ctx.font = "12px Arial";
        ctx.textAlign = "center";
        ctx.fillText("Waiting for data...", w / 2, h / 2);
        return;
    }

    for (var si = 0; si < series.length; si++) {
        var cfg = series[si];
        var data = cfg.data || [];

        if (data.length === 0) {
            continue;
        }

        var min;
        var max;

        if (cfg.fixedMin !== undefined && cfg.fixedMax !== undefined) {
            min = cfg.fixedMin;
            max = cfg.fixedMax;
        } else {
            min = Math.min.apply(null, data);
            max = Math.max.apply(null, data);
        }

        if (max === min) {
            max = min + 1;
        }

        var innerW = w - pad * 2;
        var innerH = h - pad * 2;
        var stepX = data.length > 1 ? innerW / (data.length - 1) : 0;

        function pointX(i) {
            return pad + stepX * i;
        }

        function pointY(v) {
            var t = (v - min) / (max - min);

            if (t < 0) {
                t = 0;
            }

            if (t > 1) {
                t = 1;
            }

            return pad + innerH - t * innerH;
        }

        ctx.beginPath();
        ctx.moveTo(pointX(0), pointY(data[0]));

        for (var j = 1; j < data.length; j++) {
            if (cfg.stepped) {
                ctx.lineTo(pointX(j), pointY(data[j - 1]));
            }

            ctx.lineTo(pointX(j), pointY(data[j]));
        }

        ctx.strokeStyle = cfg.color;
        ctx.lineWidth = 2;
        ctx.lineJoin = "round";
        ctx.lineCap = "round";
        ctx.stroke();

        ctx.beginPath();
        ctx.arc(pointX(data.length - 1), pointY(data[data.length - 1]), 3, 0, Math.PI * 2);
        ctx.fillStyle = cfg.color;
        ctx.fill();
    }
}

function drawAllCharts() {
    drawChart("chartBBBW1", [
        { data: historyData.temp, color: "#e8a33d" },
        { data: historyData.soil, color: "#57b2e0" }
    ]);

    drawChart("chartBBBW2", [
        { data: historyData.light, color: "#6fbf73" },
        { data: historyData.prox, color: "#b98ee0" }
    ]);

    drawChart("chartBBBW3", [
        { data: historyData.alert, color: "#e2574c", stepped: true, fixedMin: 0, fixedMax: 1 },
        { data: historyData.key, color: "#e8a33d" }
    ]);

    drawChart("chartBBBW4", [
        { data: historyData.reed, color: "#57b2e0", stepped: true, fixedMin: 0, fixedMax: 1 },
        { data: historyData.display, color: "#6fbf73", stepped: true, fixedMin: 0, fixedMax: 2 }
    ]);
}

function updateBigStatusIcon(displayNumber) {
    if (Number(displayNumber) === 1) {
        cls("bigStatusIcon", "svg-icon icon-water");
        sty("bigStatusIcon", "backgroundColor", "#57b2e0");
    } else if (Number(displayNumber) === 2) {
        cls("bigStatusIcon", "svg-icon icon-alert");
        sty("bigStatusIcon", "backgroundColor", "#e2574c");
    } else {
        cls("bigStatusIcon", "svg-icon icon-plant");
        sty("bigStatusIcon", "backgroundColor", "#6fbf73");
    }

    sty("bigStatusIcon", "width", "115px");
    sty("bigStatusIcon", "height", "115px");
    sty("bigStatusIcon", "display", "inline-block");
    sty("bigStatusIcon", "flexShrink", "0");
}

function updateCoverStateIcon(reedStatus) {
    var icon = document.querySelector(".icon-cover-state");

    if (!icon) {
        return;
    }

    if (reedStatus === "Cover Open") {
        icon.className = "svg-icon icon-cover-open icon-cover-state";
        icon.style.backgroundColor = "#e8a33d";
    } else if (reedStatus === "Cover Closed") {
        icon.className = "svg-icon icon-cover-closed icon-cover-state";
        icon.style.backgroundColor = "#6fbf73";
    } else {
        icon.className = "svg-icon icon-magnet icon-cover-state";
        icon.style.backgroundColor = "#a8cdb0";
    }

    icon.style.width = "22px";
    icon.style.height = "22px";
    icon.style.display = "inline-block";
    icon.style.marginRight = "8px";
    icon.style.verticalAlign = "-4px";
}

function updateHeaderBadges() {
    put("bbbw3Badge", "Alert Node");
    cls("bbbw3Badge", "badge badge-waiting");

    put("bbbw4Badge", "Display Node");
    cls("bbbw4Badge", "badge badge-ok");
}

function updateDashboard(data) {
    console.log("DASHBOARD DATA:", data);

    var b1 = data.BBBW1 || {};
    var b2 = data.BBBW2 || {};
    var b3 = data.BBBW3 || {};
    var b4 = data.BBBW4 || {};
    var s = data.summary || {};

    recordHistory(data);

    put("connText", "Connected");
    cls("connDot", "conn-dot online");

    put("ringValue", s.plant_status || "Waiting");
    put("recommendation", s.recommendation || "Waiting for sensor data...");
    put("wateringNeeded", s.watering_needed === true ? "Yes" : "No");
    put("alertStatus", s.alert === true ? "Alert ON" : "Alert OFF");
    put("soilStatusHeadline", b1.soil_status || "Waiting");
    put("lastUpdated", s.last_updated || "-");

    updateRing(s.plant_status || "Waiting");

    cls("wateringCard", s.watering_needed === true ? "summary-card warning" : "summary-card normal");
    cls("alertCard", s.alert === true ? "summary-card alert" : "summary-card normal");
    cls("timeCard", "summary-card normal");

    if (b1.soil_status === "Dry" || b1.soil_status === "Too Wet") {
        cls("soilStatusCard", "summary-card warning");
    } else {
        cls("soilStatusCard", "summary-card normal");
    }

    put("temperature", b1.temperature || 0);
    put("humidity", b1.humidity || 0);
    put("gas", b1.gas || 0);
    put("soilPercent", b1.soil_percent || 0);
    put("soilStatus", b1.soil_status || "Waiting");
    put("bbbw1LastSeen", b1.last_seen || "-");

    put("lightLux", b2.light_lux || 0);
    put("proximity", b2.proximity || 0);
    put("motionText", Number(b2.motion) === 1 ? "Movement" : "No movement");
    put("lightStatus", b2.light_status || "Waiting");
    put("bbbw2LastSeen", b2.last_seen || "-");

    put("bbbw3Status", b3.alert_status || "Waiting");
    put("analogKeyValue", b3.key_value || 0);
    put("ackStatus", b3.ack_status || "Waiting");
    put("bbbw3LastSeen", b3.last_seen || "-");

    var keyPercent = n(b3.key_value) * 100;

    if (keyPercent > 100) {
        keyPercent = 100;
    }

    var keyBar = document.getElementById("analogKeyBar");

    if (keyBar) {
        keyBar.style.width = keyPercent + "%";
    }

    put("bbbw4PlantStatus", b4.watering_status || "Waiting");
    put("coverStatus", b4.reed_status || "Waiting");
    put("reedValue", b4.reed_value || 0);
    put("segValue", b4.display_number || 0);
    put("bbbw4LastSeen", b4.last_seen || "-");

    if (Number(b4.display_number) === 1) {
        put("segMeaning", "Watering Needed");
    } else if (Number(b4.display_number) === 2) {
        put("segMeaning", "Alert");
    } else {
        put("segMeaning", "Healthy");
    }

    updateBigStatusIcon(b4.display_number);
    updateCoverStateIcon(b4.reed_status);
    updateHeaderBadges();

    cls("coverIconClosed", "cover-icon");
    cls("coverIconOpen", "cover-icon");

    if (b4.reed_status === "Cover Open") {
        put("coverHint", "Close the cover after watering to reduce evaporation.");
        cls("coverCard", "cover-card open");
        cls("coverIconOpen", "cover-icon active");
    } else if (b4.reed_status === "Cover Closed") {
        put("coverHint", "Cover is closed — soil moisture is being retained.");
        cls("coverCard", "cover-card closed");
        cls("coverIconClosed", "cover-icon active");
    } else {
        put("coverHint", "Waiting for the Reed Click reading.");
        cls("coverCard", "cover-card");
    }

    updateStats();
    drawAllCharts();
}

function loadHistoryFromDatabase() {
    fetch("/history?t=" + Date.now(), { cache: "no-store" })
        .then(function(response) {
            return response.json();
        })
        .then(function(rows) {
            console.log("DATABASE HISTORY LOADED:", rows.length);

            historyData.temp = [];
            historyData.soil = [];
            historyData.light = [];
            historyData.prox = [];
            historyData.alert = [];
            historyData.key = [];
            historyData.reed = [];
            historyData.display = [];

            for (var i = 0; i < rows.length; i++) {
                var row = rows[i];

                push(historyData.temp, n(row.temperature));
                push(historyData.soil, n(row.soil_percent));
                push(historyData.light, n(row.light_lux));
                push(historyData.prox, n(row.proximity));
                push(historyData.alert, Number(row.alert));
                push(historyData.key, n(row.key_value));
                push(historyData.reed, row.reed_status === "Cover Closed" ? 1 : 0);
                push(historyData.display, n(row.display_number));
            }

            updateStats();
            drawAllCharts();
        })
        .catch(function(error) {
            console.log("History load error:", error);
        });
}

function getData() {
    fetch("/snapshot?t=" + Date.now(), { cache: "no-store" })
        .then(function(response) {
            return response.json();
        })
        .then(function(data) {
            updateDashboard(data);
        })
        .catch(function(error) {
            console.log("Snapshot error:", error);
            put("connText", "Disconnected");
            cls("connDot", "conn-dot offline");
        });
}

window.addEventListener("resize", function() {
    drawAllCharts();
});

loadHistoryFromDatabase();
setInterval(getData, 1000);
getData();