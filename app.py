import csv
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent

app = Flask(__name__)
app.config.update(
    SECRET_KEY="development-secret-key-change-in-production",
    SQLALCHEMY_DATABASE_URI=f"sqlite:///{BASE_DIR / 'tourism.db'}",
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
)

db = SQLAlchemy(app)


class UserData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    user_name = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    interesting_places = db.Column(db.String(200), nullable=False)
    interesting_categories = db.Column(db.String(200), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)


def read_csv(path):
    try:
        encoding = "utf-8-sig"
        with path.open("r", encoding=encoding, newline="") as csv_file:
            return list(csv.DictReader(csv_file))
    except UnicodeDecodeError:
        with path.open("r", encoding="cp1252", newline="") as csv_file:
            return list(csv.DictReader(csv_file))


places = read_csv(BASE_DIR / "data" / "book5.csv")
descriptions = read_csv(BASE_DIR / "data" / "descrption_2.csv")

location_names = sorted({row["location"] for row in places if row.get("location")})
category_names = sorted({row["category"] for row in places if row.get("category")})
description_map = {row["Place"]: row["Description"] for row in descriptions}


def recommendation_data(rows):
    result = {}
    for row in rows:
        place_name = row["places"]
        result[place_name] = [
            row["img_1"],
            row["img_2"],
            row["img_3"],
            row["location"],
            row["category"],
            description_map.get(place_name, "No description is available for this place yet."),
        ]
    return result


def personalized_recommendations():
    locations = [item.strip() for item in (session.get("interesting_places") or "").split(",") if item.strip()]
    categories = [item.strip() for item in (session.get("categories") or "").split(",") if item.strip()]

    if not locations and not categories:
        return {}

    filtered = [
        row
        for row in places
        if (row["location"] in locations if locations else False)
        or (row["category"] in categories if categories else False)
    ]
    return recommendation_data(filtered)


@app.route("/")
def index():
    return redirect(url_for("register"))


@app.route("/output")
def output():
    if not session.get("name"):
        return redirect(url_for("login"))
    locations = session.get("interesting_places")
    return render_template(
        "output.html",
        per_name=session["name"].capitalize(),
        interesting_places=locations,
        locations_data=personalized_recommendations(),
    )


@app.route("/exploring", methods=["GET", "POST"])
def exploring():
    place_name = request.form.get("name", "").strip()
    if not place_name:
        return render_template("exploring.html")

    matches = [row for row in places if row["places"].lower() == place_name.lower()]
    if not matches:
        image_urls = []
    else:
        row = matches[0]
        image_urls = [row["img_1"], row["img_2"], row["img_3"]]

    description = description_map.get(place_name, f"{place_name} is a tourist destination in India.")
    return render_template(
        "exploring.html",
        place=place_name.capitalize(),
        image_urls=image_urls,
        description_part1=description,
        description_part3="The best visiting time depends on the season, local festivals, and weather conditions.",
        description_part4="Plan your route in advance, allow enough time for travel, and check opening hours before visiting.",
    )


@app.route("/explore", methods=["GET", "POST"])
def explore():
    if request.method == "POST":
        place_name = request.form.get("place", "").strip()
        if place_name:
            place_match = [row for row in places if row["places"].lower() == place_name.lower()]
            location_match = [row for row in places if row["location"].lower() == place_name.lower()]
            matches = place_match if place_match else location_match

            if not matches:
                image_urls = []
            else:
                row = matches[0]
                image_urls = [row["img_1"], row["img_2"], row["img_3"]]

            return render_template(
                "explore.html",
                place=place_name.capitalize(),
                image_urls=image_urls,
                description_part1=description_map.get(place_name, f"{place_name} is a destination in India."),
                description_part2="Nearby attractions are available in the tourism dataset.",
                description_part3="Check weather, opening hours, travel time, and local entry fees before planning your visit.",
            )
    return render_template("explore.html")


@app.route("/quick_recommend", methods=["GET", "POST"])
def quick_recommend():
    if request.method == "POST":
        selected_locations = request.form.getlist("location")
        selected_categories = request.form.getlist("categories")

        if "All" in selected_locations:
            selected_locations = location_names
        if "All" in selected_categories:
            selected_categories = category_names

        filtered = places
        if selected_locations:
            filtered = [row for row in filtered if row["location"] in selected_locations]
        if selected_categories:
            filtered = [row for row in filtered if row["category"] in selected_categories]

        rows = filtered
        locations_data = recommendation_data(rows)
        return render_template("quick_recommend.html", places=list(locations_data), locations_data=locations_data)

    return render_template("quick_recommend.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    error_message = None
    if request.method == "POST":
        user_name = request.form.get("user_name", "").strip()
        password = request.form.get("password", "")
        user = db.session.execute(db.select(UserData).where(UserData.user_name == user_name)).scalar_one_or_none()

        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            session["interesting_places"] = user.interesting_places
            session["categories"] = user.interesting_categories
            session["name"] = user.name
            return redirect(url_for("output"))

        error_message = "Invalid username or password." if user else "User not found. Please register before login."

    return render_template("login.html", error=error_message)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        user_name = request.form.get("user_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        interesting_places = request.form.getlist("interesting_places")
        interesting_categories = request.form.getlist("interesting_categories")
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            flash("Password and Confirm Password do not match.", "error")
            return redirect(url_for("register"))

        if db.session.execute(db.select(UserData).where(UserData.email == email)).scalar_one_or_none():
            flash("Email is already registered. Please Login.", "error")
            return redirect(url_for("login"))

        if db.session.execute(db.select(UserData).where(UserData.user_name == user_name)).scalar_one_or_none():
            flash("Username is already registered. Please try with another name.", "error")
            return redirect(url_for("register"))

        user = UserData(
            name=name,
            user_name=user_name,
            email=email,
            phone=phone,
            interesting_places=", ".join(interesting_places),
            interesting_categories=", ".join(interesting_categories),
            password_hash=generate_password_hash(password),
        )
        db.session.add(user)
        db.session.commit()
        flash("Registration successful. Please login.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
