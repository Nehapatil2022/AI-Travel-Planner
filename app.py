from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
USERS_FILE = DATA_DIR / "users.json"
TRIPS_FILE = DATA_DIR / "trips.json"

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

DESTINATION_IMAGES = [
    "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1488646953014-85cb44e25828?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1517760444937-f6397edcbbcd?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1469474968028-56623f02e42e?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1526772662000-3f88f10405ff?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1527631746610-bca00a040d60?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1500534314209-a25ddb2bd429?auto=format&fit=crop&w=900&q=80",
]

SOURCE_LINKS = [
    ("Google Travel", "https://www.google.com/travel/"),
    ("Rome2Rio routes", "https://www.rome2rio.com/"),
    ("Google Flights", "https://www.google.com/travel/flights"),
    ("Skyscanner", "https://www.skyscanner.com/"),
    ("Booking.com", "https://www.booking.com/"),
    ("Tripadvisor", "https://www.tripadvisor.com/"),
]


def ensure_data_files() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    if not USERS_FILE.exists():
        USERS_FILE.write_text("[]", encoding="utf-8")
    if not TRIPS_FILE.exists():
        TRIPS_FILE.write_text("[]", encoding="utf-8")


def read_json(path: Path) -> list[dict]:
    ensure_data_files()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def write_json(path: Path, data: list[dict]) -> None:
    ensure_data_files()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def image_for_destination(destination: str) -> str:
    key = sum(ord(char) for char in destination.lower())
    return DESTINATION_IMAGES[key % len(DESTINATION_IMAGES)]


def trip_days(trip: dict) -> int:
    try:
        start = datetime.fromisoformat(trip["start_date"])
        end = datetime.fromisoformat(trip["end_date"])
        return max((end - start).days + 1, 1)
    except (KeyError, ValueError):
        return 1


def trip_month(trip: dict) -> int:
    try:
        return datetime.fromisoformat(trip["start_date"]).month
    except (KeyError, ValueError):
        return datetime.utcnow().month


def weather_plan(trip: dict) -> dict:
    destination = trip.get("destination", "").lower()
    month = trip_month(trip)
    if month in [6, 7, 8, 9] or any(word in destination for word in ["goa", "kerala", "mumbai", "maharashtra"]):
        return {
            "title": "Rain-ready plan",
            "summary": "Keep outdoor sightseeing flexible and place museums, cafes, indoor markets, and spa time as backup options.",
            "packing": "Umbrella, light rain jacket, quick-dry clothes, waterproof footwear, phone pouch, and extra socks.",
        }
    if month in [4, 5] or any(word in destination for word in ["rajasthan", "dubai", "desert"]):
        return {
            "title": "Heat-smart plan",
            "summary": "Start early, rest indoors during the hottest hours, and keep sunset viewpoints or markets for evening.",
            "packing": "Sunscreen, cap, sunglasses, breathable clothes, electrolyte sachets, and a reusable water bottle.",
        }
    if month in [11, 12, 1, 2] or any(word in destination for word in ["shimla", "manali", "kashmir", "leh", "ladakh"]):
        return {
            "title": "Cool-weather plan",
            "summary": "Use late mornings for outdoor activities, keep travel buffers for fog or snow, and book warm stays.",
            "packing": "Layered clothes, jacket, warm socks, moisturizer, medicines, and shoes with good grip.",
        }
    return {
        "title": "Balanced-weather plan",
        "summary": "Mix outdoor sightseeing with relaxed indoor breaks and keep one flexible slot each day for weather changes.",
        "packing": "Comfortable shoes, light layers, sun protection, compact umbrella, and day bag.",
    }


def hotel_recommendations(trip: dict) -> list[dict]:
    destination = trip.get("destination") or "your destination"
    budget = trip.get("budget", "").lower()
    stay_type = trip.get("stay_type") or "balanced hotel"
    travelers = trip.get("travelers") or "your group"

    if any(word in budget for word in ["low", "cheap", "budget", "hostel"]) or any(char.isdigit() for char in budget):
        price_note = "compare total price, taxes, cancellation, and distance from main attractions"
    else:
        price_note = "prioritize comfort, location, breakfast, reviews, and flexible cancellation"

    return [
        {
            "name": f"Central {stay_type.title()}",
            "why": f"Best for first-time visitors to {destination}; saves transport time for {travelers} traveler(s).",
            "tip": f"Choose a stay near the city center, metro, old town, or main beach and {price_note}.",
        },
        {
            "name": "Local Neighbourhood Stay",
            "why": "Good for food streets, markets, cafes, and a more local feeling.",
            "tip": "Check night safety, recent reviews, and public transport before booking.",
        },
        {
            "name": "Relaxed Scenic Stay",
            "why": "Better when the trip is slower, romantic, family-focused, or nature-heavy.",
            "tip": "Confirm pickup options, breakfast timing, Wi-Fi, and distance from your planned activities.",
        },
    ]


def local_experiences(trip: dict) -> list[dict]:
    interests = (trip.get("interests") or "").lower()
    destination = trip.get("destination") or "the destination"
    ideas = [
        {"title": "Food walk", "detail": f"Try a guided food lane, market breakfast, or regional dinner in {destination}."},
        {"title": "Culture stop", "detail": "Add a museum, heritage walk, temple/church/monument visit, or local craft area."},
        {"title": "Nature break", "detail": "Keep one sunrise, sunset, beach, lake, garden, or scenic viewpoint slot."},
    ]
    if any(word in interests for word in ["adventure", "trek", "hike", "sport"]):
        ideas.insert(0, {"title": "Adventure pick", "detail": "Add a trek, water sport, cycling route, zipline, or guided outdoor activity."})
    if any(word in interests for word in ["shopping", "market", "souvenir"]):
        ideas.insert(0, {"title": "Market trail", "detail": "Visit a local market for souvenirs, snacks, textiles, crafts, and street photos."})
    if any(word in interests for word in ["beach", "sea", "water"]):
        ideas.insert(0, {"title": "Coastal evening", "detail": "Plan a clean beach, sunset point, seafood/local dinner, or boat experience."})
    return ideas[:4]


def enrich_trip(trip: dict) -> dict:
    enriched = dict(trip)
    enriched.setdefault("image_url", image_for_destination(enriched.get("destination", "")))
    enriched.setdefault("stay_type", "hotel")
    enriched.setdefault("experience_style", "mixed")
    enriched.setdefault("pace", "balanced")
    enriched["days"] = trip_days(enriched)
    enriched["weather"] = weather_plan(enriched)
    enriched["hotels"] = hotel_recommendations(enriched)
    enriched["experiences"] = local_experiences(enriched)
    return enriched


def current_user() -> dict | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return next((user for user in read_json(USERS_FILE) if user["id"] == user_id), None)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Admin login required.", "error")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def inject_globals():
    return {"user": current_user(), "admin_logged_in": session.get("admin_logged_in")}


@app.get("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("All fields are required.", "error")
            return redirect(url_for("register"))

        users = read_json(USERS_FILE)
        if any(user["email"] == email for user in users):
            flash("An account with this email already exists.", "error")
            return redirect(url_for("register"))

        users.append(
            {
                "id": uuid.uuid4().hex,
                "name": name,
                "email": email,
                "password_hash": generate_password_hash(password),
                "created_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            }
        )
        write_json(USERS_FILE, users)
        flash("Registration complete. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = next((item for item in read_json(USERS_FILE) if item["email"] == email), None)

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]
        flash("Welcome back.", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.get("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("home"))


@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():
    user = current_user()
    trips = read_json(TRIPS_FILE)

    if request.method == "POST":
        trip = {
            "id": uuid.uuid4().hex,
            "user_id": user["id"],
            "destination": request.form.get("destination", "").strip(),
            "start_date": request.form.get("start_date", "").strip(),
            "end_date": request.form.get("end_date", "").strip(),
            "budget": request.form.get("budget", "").strip(),
            "travelers": request.form.get("travelers", "").strip(),
            "interests": request.form.get("interests", "").strip(),
            "stay_type": request.form.get("stay_type", "").strip(),
            "experience_style": request.form.get("experience_style", "").strip(),
            "pace": request.form.get("pace", "").strip(),
            "notes": request.form.get("notes", "").strip(),
            "image_url": image_for_destination(request.form.get("destination", "").strip()),
            "created_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        }

        if not trip["destination"] or not trip["start_date"] or not trip["end_date"]:
            flash("Destination, start date, and end date are required.", "error")
            return redirect(url_for("dashboard"))

        trips.append(trip)
        write_json(TRIPS_FILE, trips)
        flash("Trip saved.", "success")
        return redirect(url_for("dashboard"))

    my_trips = [trip for trip in trips if trip["user_id"] == user["id"]]
    my_trips.sort(key=lambda item: item["created_at"], reverse=True)
    stats = {
        "count": len(my_trips),
        "destinations": len({trip["destination"].lower() for trip in my_trips}),
        "days": sum(trip_days(trip) for trip in my_trips),
    }
    my_trips = [enrich_trip(trip) for trip in my_trips]
    return render_template("dashboard.html", trips=my_trips, stats=stats)


@app.post("/trips/<trip_id>/delete")
@login_required
def delete_trip(trip_id: str):
    user = current_user()
    trips = read_json(TRIPS_FILE)
    updated = [trip for trip in trips if not (trip["id"] == trip_id and trip["user_id"] == user["id"])]
    write_json(TRIPS_FILE, updated)
    flash("Trip deleted.", "success")
    return redirect(url_for("dashboard"))


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session.clear()
            session["admin_logged_in"] = True
            flash("Admin login successful.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin credentials.", "error")
        return redirect(url_for("admin_login"))

    return render_template("admin_login.html")


@app.get("/admin/dashboard")
@admin_required
def admin_dashboard():
    users = read_json(USERS_FILE)
    trips = read_json(TRIPS_FILE)
    users_by_id = {user["id"]: user for user in users}
    enriched_trips = [enrich_trip(trip) for trip in trips]
    trip_rows = [{**trip, "user": users_by_id.get(trip["user_id"])} for trip in enriched_trips]
    admin_stats = {
        "users": len(users),
        "trips": len(trips),
        "destinations": len({trip.get("destination", "").lower() for trip in trips if trip.get("destination")}),
        "days": sum(trip_days(trip) for trip in trips),
    }
    popular_destinations = {}
    for trip in trips:
        destination = trip.get("destination", "Unknown")
        popular_destinations[destination] = popular_destinations.get(destination, 0) + 1
    popular_destinations = sorted(popular_destinations.items(), key=lambda item: item[1], reverse=True)[:5]
    return render_template(
        "admin_dashboard.html",
        users=users,
        trips=trip_rows,
        stats=admin_stats,
        popular_destinations=popular_destinations,
    )


@app.get("/admin/logout")
def admin_logout():
    session.clear()
    flash("Admin logged out.", "success")
    return redirect(url_for("admin_login"))


def trip_answer(query: str, trips: list[dict]) -> str:
    q = query.lower()
    words = set(re.findall(r"[a-zA-Z]+", q))

    def general_travel_answer() -> str:
        if any(word in q for word in ["visa", "passport", "immigration"]):
            return (
                "For visa/passport questions, check the destination country's official embassy or immigration website. "
                "Confirm passport validity, visa type, application time, photos, travel insurance, hotel booking, return ticket, "
                "and financial proof before booking non-refundable travel."
            )

        if any(word in q for word in ["weather", "wheater", "season", "rain", "summer", "winter", "monsoon"]):
            return (
                "For weather planning, check the destination's monthly climate, rainy season, and current forecast before packing. "
                "Carry layers, comfortable shoes, sun protection, and rain protection if the trip falls near monsoon or winter months."
            )

        if any(word in q for word in ["hotel", "stay", "accommodation", "room", "resort"]):
            return (
                "For hotels, compare location first, then reviews, cancellation policy, breakfast, safety, public transport access, "
                "and total price including taxes. Stay near the places you will visit most often to save time and transport cost."
            )

        if any(word in q for word in ["flight", "train", "bus", "route", "transport", "cab", "taxi"]):
            return (
                "For transport, compare travel time, luggage rules, station or airport distance, cancellation policy, and arrival time. "
                "Use Rome2Rio for route ideas, Google Flights or Skyscanner for flights, and official railway/bus websites for final booking."
            )

        if any(word in q for word in ["food", "restaurant", "eat", "meal", "veg", "nonveg", "halal", "jain"]):
            return (
                "For food planning, search recent reviews, save a few restaurants near your hotel, and keep one flexible meal each day. "
                "If you have dietary needs, check menus before visiting and keep snacks for long travel days."
            )

        if any(word in q for word in ["safe", "safety", "scam", "emergency", "alone", "solo"]):
            return (
                "Safety basics: keep ID copies, share your itinerary with someone trusted, avoid isolated areas late at night, "
                "use verified transport, save local emergency numbers, and keep cash/cards split across two places."
            )

        if any(word in q for word in ["budget", "cheap", "cost", "money", "expense", "save"]):
            return (
                "To control budget, divide money into stay, transport, food, activities, shopping, and emergency buffer. "
                "Book major transport early, use public transit where safe, and keep 15-20% extra for changes."
            )

        if any(word in q for word in ["place", "places", "visit", "attraction", "sightseeing", "things"]):
            return (
                "For places to visit, choose a mix of famous attractions, one local market or food street, one cultural stop, "
                "and one relaxed experience. Group nearby places together so you do not waste the day in traffic."
            )

        if any(word in q for word in ["honeymoon", "family", "friends", "kids", "couple"]):
            return (
                "Match the plan to the group: families need slower days and convenient stays, couples may prefer scenic dinners and relaxed pacing, "
                "friends can add nightlife or adventure, and trips with kids need short transfers and flexible breaks."
            )

        return (
            "I can help with that travel question. A practical answer is to plan around destination, dates, budget, travelers, "
            "interests, transport, stay, food, safety, documents, and backup options. If you ask with a destination name or save a trip first, "
            "I can give a more specific plan."
        )

    if not trips:
        if any(word in q for word in ["hello", "hi", "help", "what can you do"]):
            return (
                "I can answer travel questions about itineraries, budgets, hotels, transport, food, safety, documents, packing, "
                "weather, sources, and saved trips. You can ask any travel question, and saved trips make my answers more personal."
            )
        return general_travel_answer()

    destination_matches = [
        trip for trip in trips if trip.get("destination", "").lower() in q or q in trip.get("destination", "").lower()
    ]
    selected = destination_matches or trips

    def trip_line(trip: dict) -> str:
        return (
            f"{trip['destination']} | {trip['start_date']} to {trip['end_date']} | "
            f"{trip_days(trip)} day(s) | budget {trip.get('budget') or 'not set'} | "
            f"{trip.get('travelers') or 'not set'} traveler(s) | interests: {trip.get('interests') or 'not set'}"
        )

    if any(word in q for word in ["pack", "packing", "carry", "luggage", "bag"]):
        trip = selected[0]
        weather = weather_plan(trip)
        return (
            f"Packing list for {trip['destination']}: ID/passport, booking confirmations, charger and power bank, "
            "comfortable shoes, weather-appropriate clothes, medicines, small first-aid kit, reusable bottle, "
            f"offline maps, emergency contacts, and a small day bag. Weather add-on: {weather['packing']}"
        )

    if any(word in q for word in ["hotel", "stay", "accommodation", "room", "resort", "hostel"]):
        trip = selected[0]
        lines = [f"Hotel and stay recommendations for {trip['destination']}:"]
        for item in hotel_recommendations(trip):
            lines.append(f"- {item['name']}: {item['why']} Tip: {item['tip']}")
        return "\n".join(lines)

    if any(word in q for word in ["local", "experience", "experiences", "discover", "hidden", "culture", "market"]):
        trip = selected[0]
        lines = [f"Local experience ideas for {trip['destination']}:"]
        for item in local_experiences(trip):
            lines.append(f"- {item['title']}: {item['detail']}")
        return "\n".join(lines)

    if any(word in q for word in ["weather", "wheater", "season", "rain", "sunny", "summer", "winter", "monsoon"]):
        trip = selected[0]
        weather = weather_plan(trip)
        return (
            f"{weather['title']} for {trip['destination']}: {weather['summary']} "
            f"Packing focus: {weather['packing']}"
        )

    if any(word in q for word in ["all", "list", "trips", "show", "summary", "summarize"]):
        lines = ["Here are the saved trips I found:"]
        for trip in selected:
            lines.append(f"- {trip_line(trip)}")
        return "\n".join(lines)

    if any(word in q for word in ["compare", "best", "longest", "shortest"]):
        ordered = sorted(selected, key=trip_days, reverse="shortest" not in q)
        lines = ["Trip comparison:"]
        for trip in ordered:
            lines.append(f"- {trip['destination']}: {trip_days(trip)} day(s), budget {trip.get('budget') or 'not set'}")
        return "\n".join(lines)

    if any(word in q for word in ["budget", "cost", "price", "money", "expense"]):
        return "\n".join(
            f"{trip['destination']}: budget is {trip.get('budget') or 'not set'}. "
            "Keep 15-20% aside for transport changes, tips, snacks, tickets, and emergencies."
            for trip in selected
        )

    if any(word in q for word in ["date", "when", "schedule", "time"]):
        return "\n".join(
            f"{trip['destination']} is planned from {trip['start_date']} to {trip['end_date']} "
            f"for {trip_days(trip)} day(s)." for trip in selected
        )

    if any(word in q for word in ["itinerary", "plan", "day", "activity", "activities", "tour"]):
        trip = selected[0]
        interests = trip.get("interests") or "local food, sightseeing, culture, and relaxed exploration"
        days = min(trip_days(trip), 5)
        lines = [f"Suggested itinerary for {trip['destination']} around {interests}:"]
        daily_themes = [
            "Arrival, easy check-in, nearby landmark walk, and a relaxed local dinner.",
            "Main attractions early, lunch near the old town or city center, evening viewpoint or market.",
            "Culture day: museum, heritage area, guided experience, and one signature food stop.",
            "Nature or day trip: beach, hike, garden, lake, fort, or scenic route based on the destination.",
            "Flexible final day: shopping, photos, cafe time, and travel buffer before departure.",
        ]
        for index in range(days):
            lines.append(f"Day {index + 1}: {daily_themes[index]}")
        if trip.get("notes"):
            lines.append(f"Your note to include: {trip['notes']}")
        return "\n".join(lines)

    if any(word in q for word in ["food", "eat", "restaurant", "meal"]):
        trip = selected[0]
        return (
            f"For {trip['destination']}, plan one local breakfast, one street-food or market stop, "
            "one highly rated regional restaurant, and one flexible cafe break. Check recent reviews and keep dietary needs in your notes."
        )

    if any(word in q for word in ["transport", "route", "flight", "train", "bus", "cab", "taxi"]):
        trip = selected[0]
        return (
            f"For {trip['destination']}, compare flights/trains first, then local metro/bus passes, airport transfers, "
            "and one backup cab option. Rome2Rio is useful for route comparison; official transit sites are best for live rules and passes."
        )

    if any(word in q for word in ["safe", "safety", "emergency", "document", "documents"]):
        return (
            "Safety checklist: save hotel address offline, keep digital and paper ID copies, share itinerary with someone trusted, "
            "verify local emergency numbers, avoid carrying all cash in one place, and check official government travel advisories."
        )

    if any(word in q for word in ["source", "sources", "website", "where", "book"]):
        source_text = ", ".join(f"{name}: {url}" for name, url in SOURCE_LINKS)
        return (
            "Useful travel sources: official tourism boards, local transit authority websites, and these tools: "
            f"{source_text}."
        )

    if any(word in q for word in ["hello", "hi", "help", "what can you do"]):
        return (
            "I can show all trips, summarize destinations, compare trip lengths, explain budgets and dates, "
            "create itineraries, suggest packing lists, recommend food ideas, give transport guidance, share safety checks, and list booking sources."
        )

    ranked = sorted(
        trips,
        key=lambda trip: len(words.intersection(set(re.findall(r"[a-zA-Z]+", json.dumps(trip).lower())))),
        reverse=True,
    )
    if ranked:
        best_score = len(words.intersection(set(re.findall(r"[a-zA-Z]+", json.dumps(ranked[0]).lower()))))
        if best_score == 0:
            return general_travel_answer()

    trip = ranked[0]
    return (
        f"I found the closest saved trip: {trip['destination']} from {trip['start_date']} to {trip['end_date']}. "
        f"Budget: {trip.get('budget') or 'not set'}. Travelers: {trip.get('travelers') or 'not set'}. "
        f"Interests: {trip.get('interests') or 'not set'}. Notes: {trip.get('notes') or 'none'}. "
        "Ask for itinerary, budget, food, transport, packing, safety, or sources for a more focused answer."
    )


def matching_trips(query: str, trips: list[dict]) -> list[dict]:
    q = query.lower()
    matches = [trip for trip in trips if trip.get("destination", "").lower() in q]
    return matches or trips


def explicit_trip_matches(query: str, trips: list[dict]) -> list[dict]:
    q = query.lower()
    return [trip for trip in trips if trip.get("destination", "").lower() in q]


def compare_trips_answer(trips: list[dict]) -> str:
    if len(trips) < 2:
        return "Add one more trip and I can compare destinations, days, budget, stay type, weather plan, and interests."

    ordered = sorted(trips, key=trip_days, reverse=True)
    lines = ["Trip comparison:"]
    for trip in ordered:
        weather = weather_plan(trip)
        lines.append(
            f"- {trip['destination']}: {trip_days(trip)} day(s), budget {trip.get('budget') or 'not set'}, "
            f"stay {trip.get('stay_type') or 'hotel'}, pace {trip.get('pace') or 'balanced'}, weather: {weather['title']}."
        )

    longest = ordered[0]
    shortest = ordered[-1]
    lines.append(
        f"Best quick-read: {longest['destination']} is the longest trip, while {shortest['destination']} is the shortest. "
        "Choose the longer trip for relaxed exploration and the shorter one for a focused break."
    )
    return "\n".join(lines)


def chat_options(trips: list[dict]) -> list[dict]:
    return []
    options = []
    for trip in trips[:6]:
        destination = trip.get("destination", "Trip")
        options.append({"label": destination, "prompt": f"Tell me about {destination}"})
    if len(trips) > 1:
        options.insert(0, {"label": "Compare trips", "prompt": "Compare my trips"})
    options.extend(
        [
            {"label": "Show photos", "prompt": "Show photos for my trips"},
            {"label": "Ask more", "prompt": "What else can you help me with?"},
        ]
    )
    return options


def trip_action_options(trip: dict, all_trips: list[dict]) -> list[dict]:
    return []
    destination = trip.get("destination", "this trip")
    options = [
        {"label": f"{destination} itinerary", "prompt": f"Make itinerary for {destination}"},
        {"label": f"{destination} hotels", "prompt": f"Recommend hotel and stay for {destination}"},
        {"label": f"{destination} local", "prompt": f"Local experiences in {destination}"},
        {"label": f"{destination} weather", "prompt": f"Weather based planning for {destination}"},
        {"label": f"{destination} photos", "prompt": f"Show photos for {destination}"},
    ]
    if len(all_trips) > 1:
        options.append({"label": "Compare trips", "prompt": "Compare my trips"})
    options.append({"label": "Ask more", "prompt": "What else can you help me with?"})
    return options


def trip_image_cards(query: str, trips: list[dict]) -> list[dict]:
    selected = matching_trips(query, trips)
    return [
        {
            "title": trip.get("destination", "Trip"),
            "url": trip.get("image_url") or image_for_destination(trip.get("destination", "")),
            "caption": f"{trip.get('start_date', '')} to {trip.get('end_date', '')} | {trip_days(trip)} day(s)",
        }
        for trip in selected[:6]
    ]


def trip_overview_answer(trip: dict) -> str:
    weather = weather_plan(trip)
    hotels = hotel_recommendations(trip)
    experiences = local_experiences(trip)
    return (
        f"{trip['destination']} trip overview:\n"
        f"- Dates: {trip['start_date']} to {trip['end_date']} ({trip_days(trip)} day(s))\n"
        f"- Budget: {trip.get('budget') or 'not set'}\n"
        f"- Stay match: {hotels[0]['name']} - {hotels[0]['why']}\n"
        f"- Local idea: {experiences[0]['title']} - {experiences[0]['detail']}\n"
        f"- Weather plan: {weather['title']} - {weather['summary']}\n"
        "Use the buttons below for itinerary, hotel, local experience, weather, or photos for this trip."
    )


def chat_response(query: str, trips: list[dict]) -> dict:
    q = query.lower()
    enriched_trips = [enrich_trip(trip) for trip in trips]
    has_image_request = any(word in q for word in ["image", "images", "photo", "photos", "picture", "pictures", "pic"])
    has_engine_request = any(
        word in q
        for word in [
            "hotel",
            "stay",
            "accommodation",
            "room",
            "resort",
            "hostel",
            "local",
            "experience",
            "experiences",
            "weather",
            "wheater",
            "season",
            "rain",
            "itinerary",
            "plan",
            "tour",
            "activity",
            "activities",
        ]
    )
    has_compare_request = any(word in q for word in ["compare", "comparison", "versus", "vs"]) or (
        any(word in q for word in ["better", "best"]) and any(word in q for word in ["trip", "trips", "destination"])
    )

    if not enriched_trips:
        return {
            "reply": trip_answer(query, []),
            "images": [],
            "options": [
                {"label": "Hotel tips", "prompt": "Recommend hotel and stay"},
                {"label": "Weather plan", "prompt": "Weather based planning"},
                {"label": "Travel sources", "prompt": "Give travel sources"},
            ],
        }

    exact_matches = explicit_trip_matches(query, enriched_trips)
    selected_trips = exact_matches or enriched_trips

    if has_image_request:
        cards = trip_image_cards(query, selected_trips)
        names = ", ".join(card["title"] for card in cards)
        options = trip_action_options(selected_trips[0], enriched_trips) if len(selected_trips) == 1 else chat_options(enriched_trips)
        return {
            "reply": f"Here are travel photos for {names}.",
            "images": cards,
            "options": options,
        }

    if len(exact_matches) == 1 and not has_engine_request and not has_compare_request:
        trip = exact_matches[0]
        return {
            "reply": trip_overview_answer(trip),
            "images": trip_image_cards(query, [trip]),
            "options": trip_action_options(trip, enriched_trips),
        }

    if len(exact_matches) == 1 and has_engine_request:
        trip = exact_matches[0]
        return {
            "reply": trip_answer(query, [trip]),
            "images": trip_image_cards(query, [trip]),
            "options": trip_action_options(trip, enriched_trips),
        }

    if has_compare_request or (len(enriched_trips) > 1 and any(word in q for word in ["all", "trips", "show"])):
        comparison_trips = exact_matches if len(exact_matches) > 1 else enriched_trips
        return {
            "reply": compare_trips_answer(comparison_trips),
            "images": trip_image_cards(query, comparison_trips),
            "options": chat_options(enriched_trips),
        }

    reply = trip_answer(query, enriched_trips)
    if len(enriched_trips) > 1:
        reply += "\n\nYou have multiple saved trips. Use the Compare trips option to compare them with each other."

    return {
        "reply": reply,
        "images": [],
        "options": chat_options(enriched_trips),
    }


@app.post("/chat")
@login_required
def chat():
    message = request.json.get("message", "").strip() if request.is_json else ""
    if not message:
        return jsonify({"reply": "Please ask a travel question."}), 400

    user = current_user()
    trips = [trip for trip in read_json(TRIPS_FILE) if trip["user_id"] == user["id"]]
    return jsonify(chat_response(message, trips))


if __name__ == "__main__":
    ensure_data_files()
    app.run(debug=True)
