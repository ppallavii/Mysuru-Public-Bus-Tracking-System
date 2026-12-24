import os
import firebase_admin

from firebase_admin import credentials, db

from flask import (
    Flask, render_template, request,
    redirect, url_for, jsonify, session
)

from datetime import datetime, timedelta
from geopy.distance import geodesic


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET_KEY",
    "change-this-to-a-private-random-secret"
)


# ==========================================
# FIREBASE CONNECTION
# ==========================================

# FIREBASE CONNECTION

if not firebase_admin._apps:
    key_path = "/etc/secrets/serviceAccountKey.json"

    if not os.path.exists(key_path):
        key_path = "serviceAccountKey.json"

    cred = credentials.Certificate(key_path)

    firebase_admin.initialize_app(cred, {
        "databaseURL": "https://mysuru-public-bus-tracking-default-rtdb.asia-southeast1.firebasedatabase.app/"
    })


# ==========================================
# LOGIN CREDENTIALS
# ==========================================

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"

DRIVERS = {
    "MYS001": "driver123",
    "MYS002": "driver123",
    "MYS003": "driver123",
    "MYS004": "driver123"
}


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    buses = db.reference("buses").get() or {}

    return render_template(
        "index.html",
        buses=buses
    )


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:

            session.clear()
            session["admin"] = True

            return redirect(url_for("admin"))

        return render_template(
            "admin_login.html",
            error="Invalid username or password"
        )

    return render_template("admin_login.html")


# ==========================================
# ADMIN LOGOUT
# ==========================================

@app.route("/admin_logout")
def admin_logout():

    session.pop("admin", None)

    return redirect(url_for("home"))


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
@app.route("/admin/")
def admin():

    if not session.get("admin"):

        return redirect(url_for("admin_login"))

    buses = db.reference("buses").get() or {}

    return render_template(
        "admin.html",
        buses=buses
    )


# ==========================================
# ADD BUS
# ==========================================

@app.route("/add_bus", methods=["POST"])
def add_bus():

    if not session.get("admin"):

        return redirect(url_for("admin_login"))

    bus = {

        "bus_number": request.form.get("bus_number"),
        "source": request.form.get("source"),
        "destination": request.form.get("destination"),
        "route": request.form.get("route"),
        "timing": request.form.get("timing")

    }

    db.reference("buses").push(bus)

    return redirect(url_for("admin"))


# ==========================================
# EDIT BUS
# ==========================================

@app.route("/edit_bus/<key>", methods=["GET", "POST"])
def edit_bus(key):

    if not session.get("admin"):

        return redirect(url_for("admin_login"))

    bus_ref = db.reference("buses").child(key)

    if request.method == "POST":

        updated_bus = {

            "bus_number": request.form.get("bus_number"),
            "source": request.form.get("source"),
            "destination": request.form.get("destination"),
            "route": request.form.get("route"),
            "timing": request.form.get("timing")

        }

        bus_ref.update(updated_bus)

        return redirect(url_for("admin"))

    bus = bus_ref.get()

    if not bus:

        return "Bus not found", 404

    return render_template(
        "edit_bus.html",
        bus=bus,
        key=key
    )


# ==========================================
# DELETE BUS
# ==========================================

@app.route("/delete_bus/<key>", methods=["GET", "POST"])
def delete_bus(key):

    if not session.get("admin"):

        return redirect(url_for("admin_login"))

    db.reference("buses").child(key).delete()

    return redirect(url_for("admin"))


# ==========================================
# DRIVER LOGIN
# ==========================================

@app.route("/driver_login", methods=["GET", "POST"])
def driver_login():

    if request.method == "POST":

        driver_id = request.form.get("driver_id")
        password = request.form.get("password")

        if DRIVERS.get(driver_id) == password:

            session.clear()
            session["driver"] = driver_id

            return redirect(url_for("driver"))

        return render_template(
            "driver_login.html",
            error="Invalid Driver ID or Password"
        )

    return render_template("driver_login.html")


# ==========================================
# DRIVER LOGOUT
# ==========================================

@app.route("/driver_logout")
def driver_logout():

    session.pop("driver", None)

    return redirect(url_for("home"))


# ==========================================
# DRIVER GPS PAGE
# ==========================================

@app.route("/driver")
def driver():

    if not session.get("driver"):

        return redirect(url_for("driver_login"))

    return render_template(
        "driver.html",
        session_driver=session["driver"]
    )


# ==========================================
# UPDATE BUS LOCATION
# ==========================================

@app.route("/update_location", methods=["POST"])
def update_location():

    driver_id = session.get("driver")

    if not driver_id:

        return jsonify({
            "error": "Driver login required"
        }), 401

    data = request.get_json(silent=True) or {}

    bus_number = data.get("bus_number")

    if not bus_number:

        return jsonify({
            "error": "Bus number required"
        }), 400

    try:

        latitude = float(data.get("latitude"))
        longitude = float(data.get("longitude"))

        if not (-90 <= latitude <= 90):
            raise ValueError()

        if not (-180 <= longitude <= 180):
            raise ValueError()

    except (TypeError, ValueError):

        return jsonify({
            "error": "Invalid GPS coordinates"
        }), 400

    location = {

        "driver_id": driver_id,
        "bus_number": bus_number,
        "latitude": latitude,
        "longitude": longitude,

        "updated_at":
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    }

    db.reference("bus_locations").child(bus_number).set(location)

    return jsonify({
        "status": "success"
    })


# ==========================================
# LIVE MAP
# ==========================================

@app.route("/live_map")
def live_map():

    return render_template("live_map.html")


# ==========================================
# GET BUS LOCATION
# ==========================================

@app.route("/get_location/<bus_number>")
def get_location(bus_number):

    location = (
        db.reference("bus_locations")
        .child(bus_number)
        .get()
    )

    return jsonify(location or {})


# ==========================================
# ETA PAGE
# ==========================================

@app.route("/eta")
def eta():

    return render_template("eta.html")


# ==========================================
# CALCULATE ETA
# ==========================================

@app.route("/calculate_eta/<bus_number>")
def calculate_eta(bus_number):

    destination = request.args.get("destination", "")

    location = (
        db.reference("bus_locations")
        .child(bus_number)
        .get()
    )

    if not location:

        return jsonify({
            "error": "Bus location not available"
        })

    destinations = {

        "Hootagalli": (12.3235, 76.5850),

        "Vijayanagar": (12.3375, 76.6190),

        "Nanjangud": (12.1200, 76.6800),

        "Bannur": (12.3320, 76.8620),

        "Mysuru City Bus Stand": (12.3050, 76.6550)

    }

    if destination not in destinations:

        return jsonify({
            "error": "Destination not found"
        })

    try:

        current = (
            float(location["latitude"]),
            float(location["longitude"])
        )

    except (KeyError, TypeError, ValueError):

        return jsonify({
            "error": "Invalid bus location"
        })

    distance = geodesic(
        current,
        destinations[destination]
    ).km

    minutes = (distance / 25) * 60

    arrival = datetime.now() + timedelta(minutes=minutes)

    return jsonify({

        "distance": round(distance, 2),

        "minutes": round(minutes, 0),

        "arrival": arrival.strftime("%I:%M %p"),

        "status": "Estimated arrival"

    })


# ==========================================
# REPORT BUS DELAY
# ==========================================

@app.route("/report_delay", methods=["GET", "POST"])
def report_delay():

    if request.method == "POST":

        report = {

            "bus_number": request.form.get("bus_number"),

            "delay": request.form.get("delay"),

            "reason": request.form.get("reason"),

            "reported_at":
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        }

        db.reference("delay_reports").push(report)

        return """
        <script>
        alert('Delay report submitted successfully!');
        window.location.href='/';
        </script>
        """

    return render_template("report_delay.html")


# ==========================================
# PASSENGER FEEDBACK
# ==========================================

@app.route("/feedback", methods=["GET", "POST"])
def feedback():

    if request.method == "POST":

        feedback_data = {

            "name": request.form.get("name"),

            "bus_number": request.form.get("bus_number"),

            "rating": request.form.get("rating"),

            "comments": request.form.get("comments"),

            "submitted_at":
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        }

        db.reference("feedback").push(feedback_data)

        return """
        <script>
        alert('Feedback submitted successfully!');
        window.location.href='/';
        </script>
        """

    return render_template("feedback.html")


# ==========================================
# FIREBASE CONNECTION TEST
# ==========================================

@app.route("/test")
def test():

    db.reference("connection_test").set("Connected")

    return "Firebase Connected Successfully!"


# ==========================================
# HEALTH CHECK
# ==========================================

@app.route("/health")
def health():

    return jsonify({
        "status": "Application Running"
    })


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
        use_reloader=False
    )