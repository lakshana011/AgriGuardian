import os
import sqlite3
import secrets
import math
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)
DATABASE = INSTANCE_DIR / "agri_guardian.db"

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-key-before-deployment")


def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS farmers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                phone TEXT UNIQUE NOT NULL,
                village TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id TEXT NOT NULL,
                soil_moisture REAL NOT NULL,
                temperature REAL NOT NULL,
                humidity REAL NOT NULL,
                water_level REAL NOT NULL,
                current_crop TEXT,
                soil_health TEXT NOT NULL,
                recommended_crop TEXT NOT NULL,
                fertilizer TEXT NOT NULL,
                irrigation TEXT NOT NULL,
                flood_risk TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS sensor_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id TEXT NOT NULL,
                soil_raw INTEGER,
                water_raw INTEGER,
                soil_moisture REAL,
                water_level REAL,
                soil_temperature REAL,
                air_temperature REAL,
                humidity REAL,
                pump_status TEXT DEFAULT 'OFF',
                created_at TEXT NOT NULL
            )
        """)


init_db()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "farmer_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_farmer():
    if not session.get("farmer_id"):
        return None
    with get_db() as db:
        return db.execute(
            "SELECT * FROM farmers WHERE farmer_id = ?", (session["farmer_id"],)
        ).fetchone()


def make_farmer_id():
    while True:
        candidate = "AG-" + secrets.token_hex(3).upper()
        with get_db() as db:
            exists = db.execute(
                "SELECT 1 FROM farmers WHERE farmer_id = ?", (candidate,)
            ).fetchone()
        if not exists:
            return candidate


@app.route("/")
def home():
    return redirect(url_for("dashboard") if session.get("farmer_id") else url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        village = request.form.get("village", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([name, phone, village, password, confirm]):
            flash("Please complete all fields.", "error")
        elif not phone.isdigit() or len(phone) != 10:
            flash("Enter a valid 10-digit phone number.", "error")
        elif len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            farmer_id = make_farmer_id()
            try:
                with get_db() as db:
                    db.execute("""
                        INSERT INTO farmers (farmer_id, name, phone, village, password_hash, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (farmer_id, name, phone, village,
                          generate_password_hash(password),
                          datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                flash(f"Account created! Your Farmer ID is {farmer_id}. Keep it safe.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That phone number is already registered.", "error")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("farmer_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        identifier = request.form.get("farmer_id", "").strip()
        password = request.form.get("password", "")
        with get_db() as db:
            farmer = db.execute(
                "SELECT * FROM farmers WHERE farmer_id = ? OR phone = ?",
                (identifier, identifier)
            ).fetchone()
        if farmer and check_password_hash(farmer["password_hash"], password):
            session.clear()
            session["farmer_id"] = farmer["farmer_id"]
            session["farmer_name"] = farmer["name"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid Farmer ID / phone number or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


def analyse_values(moisture, temperature, humidity, water_level, crop=""):
    if moisture < 30:
        irrigation = "Irrigation may be needed soon. Check the root-zone moisture before watering."
        health = "Low moisture"
    elif moisture > 75:
        irrigation = "Avoid additional irrigation for now. Check drainage around the field."
        health = "High moisture"
    else:
        irrigation = "Moisture is in a moderate range. Continue regular monitoring."
        health = "Moderate moisture"

    if water_level > 80 and humidity > 80:
        flood = "Elevated"
    elif water_level > 60:
        flood = "Monitor"
    else:
        flood = "Low"

    if temperature >= 25 and moisture >= 40:
        recommended = "Rice or another locally suitable crop"
    elif temperature >= 20:
        recommended = "Maize or a locally suitable crop"
    else:
        recommended = "A suitable cool-season crop"

    fertilizer = "Use a soil test to identify nutrient needs before selecting fertilizer."
    return {
        "soil_health": health,
        "recommended_crop": recommended,
        "fertilizer": fertilizer,
        "irrigation": irrigation,
        "flood_risk": flood
    }


@app.route("/dashboard")
@login_required
def dashboard():
    farmer = current_farmer()

    with get_db() as db:
        report = db.execute(
            "SELECT * FROM reports WHERE farmer_id = ? ORDER BY id DESC LIMIT 1",
            (session["farmer_id"],)
        ).fetchone()

        sensor = db.execute(
            "SELECT * FROM sensor_readings WHERE farmer_id = ? ORDER BY id DESC LIMIT 1",
            (session["farmer_id"],)
        ).fetchone()

    return render_template(
        "index.html",
        farmer=farmer,
        report=report,
        sensor=sensor,
        active="dashboard"
    )

@app.route("/field-analysis")
@login_required
def field_analysis():
    return render_template("field_analysis.html", farmer=current_farmer(), active="field_analysis")


@app.route("/analyze", methods=["POST"])
@login_required
def analyze():
    data = request.get_json(silent=True) or request.form
    try:
        moisture = float(data["soil_moisture"])
        temperature = float(data["temperature"])
        humidity = float(data["humidity"])
        water = float(data["water_level"])
        values = [moisture, temperature, humidity, water]
        if not all(math.isfinite(v) for v in values):
            raise ValueError
        if not 0 <= moisture <= 100 or not -20 <= temperature <= 70:
            raise ValueError
        if not 0 <= humidity <= 100 or not 0 <= water <= 100:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Enter valid values: moisture, humidity and water level 0–100; temperature -20–70."), 400

    crop = (data.get("current_crop", "") or "").strip()
    result = analyse_values(moisture, temperature, humidity, water, crop)
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as db:
        cursor = db.execute("""
            INSERT INTO reports
            (farmer_id, soil_moisture, temperature, humidity, water_level, current_crop,
             soil_health, recommended_crop, fertilizer, irrigation, flood_risk, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (session["farmer_id"], moisture, temperature, humidity, water, crop,
              result["soil_health"], result["recommended_crop"], result["fertilizer"],
              result["irrigation"], result["flood_risk"], created))
        report_id = cursor.lastrowid
    return jsonify({**result, "report_id": report_id, "created_at": created})


@app.route("/crop-report")
@login_required
def crop_report():
    with get_db() as db:
        reports = db.execute(
            "SELECT * FROM reports WHERE farmer_id = ? ORDER BY id DESC LIMIT 20",
            (session["farmer_id"],)
        ).fetchall()
    return render_template("crop_report.html", farmer=current_farmer(), reports=reports, active="crop_report")


@app.route("/insights")
@login_required
def insights():
    with get_db() as db:
        reports = db.execute(
            "SELECT * FROM reports WHERE farmer_id = ? ORDER BY id DESC LIMIT 10",
            (session["farmer_id"],)
        ).fetchall()
    return render_template("insights.html", farmer=current_farmer(), reports=reports, active="insights")


@app.route("/live-sensors")
@login_required
def live_sensors():
    return render_template("live_sensors.html", farmer=current_farmer(), active="live_sensors")


@app.route("/api/latest-sensor-data")
@login_required
def latest_sensor_data():
    with get_db() as db:
        reading = db.execute(
            "SELECT * FROM sensor_readings WHERE farmer_id = ? ORDER BY id DESC LIMIT 1",
            (session["farmer_id"],)
        ).fetchone()
    if not reading:
        return jsonify(available=False, message="Waiting for the first sensor reading.")
    return jsonify(available=True, **dict(reading))


@app.route("/api/sensor-data", methods=["POST"])
@login_required
def add_demo_sensor_data():
    """Demo endpoint for testing the UI. Replace with authenticated ESP32 bridge in deployment."""
    data = request.get_json(silent=True) or {}
    try:
        soil_raw = int(data.get("soil_raw", 1995))
        water_raw = int(data.get("water_raw", 0))
        soil_moisture = float(data.get("soil_moisture", 72))
        water_level = float(data.get("water_level", 0))
        soil_temp = float(data.get("soil_temperature", 30))
        air_temp = float(data.get("temperature", 31.4))
        humidity = float(data.get("humidity", 59))
        if not 0 <= soil_moisture <= 100 or not 0 <= humidity <= 100 or not 0 <= water_level <= 100:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify(error="Invalid sensor values."), 400
    created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as db:
        db.execute("""
            INSERT INTO sensor_readings
            (farmer_id, soil_raw, water_raw, soil_moisture, water_level,
             soil_temperature, air_temperature, humidity, pump_status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (session["farmer_id"], soil_raw, water_raw, soil_moisture, water_level,
              soil_temp, air_temp, humidity, data.get("pump_status", "OFF"), created))
    return jsonify(message="Sensor reading saved.", created_at=created), 201


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
