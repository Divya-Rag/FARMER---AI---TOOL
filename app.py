from __future__ import annotations

import os
from datetime import datetime
from typing import Any

import requests
from flask import Flask, jsonify, render_template, request


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-before-deploy")

# Paste your Government Mandi API URL below.
# Example APIs often support query parameters for commodity/crop and state.
# Use a data API URL, not a catalog page URL.
# Correct shape:
# https://api.data.gov.in/resource/RESOURCE_ID?api-key=YOUR_KEY&format=json
api_url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070?api-key=579b464db66ec23bdd0000011c370abdab8c4d6f5fa38aed1eae21b3&format=json"
MANDI_API_URL = os.environ.get("MANDI_API_URL", api_url)
PLACEHOLDER_API_URL = "PASTE_API_HERE"


class MarketDataError(Exception):
    """Raised when mandi API data cannot be fetched or parsed safely."""


SAMPLE_MARKET_DATA = [
    {
        "commodity": "Wheat",
        "state": "Maharashtra",
        "market": "Pune Mandi",
        "district": "Pune",
        "modal_price": "2450",
    },
    {
        "commodity": "Wheat",
        "state": "Maharashtra",
        "market": "Nashik Agricultural Market",
        "district": "Nashik",
        "modal_price": "2385",
    },
    {
        "commodity": "Wheat",
        "state": "Maharashtra",
        "market": "Nagpur Mandi",
        "district": "Nagpur",
        "modal_price": "2310",
    },
    {
        "commodity": "Rice",
        "state": "Punjab",
        "market": "Ludhiana Grain Market",
        "district": "Ludhiana",
        "modal_price": "3120",
    },
    {
        "commodity": "Rice",
        "state": "Punjab",
        "market": "Amritsar Mandi",
        "district": "Amritsar",
        "modal_price": "3065",
    },
    {
        "commodity": "Cotton",
        "state": "Gujarat",
        "market": "Rajkot Cotton Market",
        "district": "Rajkot",
        "modal_price": "7020",
    },
]


CROP_GUIDE = {
    "wheat": {
        "season": "Wheat is usually grown in the rabi season and prefers cool weather during growth with dry weather near harvest.",
        "water": "Give irrigation at important stages like crown root initiation, tillering, flowering, and grain filling. Avoid waterlogging.",
        "fertilizer": "Use balanced fertilizer based on soil testing. Nitrogen supports growth, while phosphorus and potash improve root and grain development.",
        "pest": "Watch for rust, aphids, and termites. Use certified seed, field sanitation, and recommended treatment from local agriculture officers.",
        "storage": "Store only well-dried grain in clean bags or bins. Keep moisture low and protect from insects.",
    },
    "rice": {
        "season": "Rice grows well in warm and humid conditions. It is commonly grown during the kharif season in many regions.",
        "water": "Maintain proper field moisture, but avoid unnecessary standing water where direct seeded rice is used.",
        "fertilizer": "Split nitrogen application generally works better. Use soil-test recommendations for exact fertilizer dose.",
        "pest": "Monitor stem borer, leaf folder, blast, and bacterial leaf blight. Early detection helps reduce loss.",
        "storage": "Dry paddy properly before storage. High moisture can reduce quality and invite fungus.",
    },
    "cotton": {
        "season": "Cotton prefers warm weather, good sunlight, and well-drained soil. It is sensitive to waterlogging.",
        "water": "Irrigate according to soil moisture, especially during flowering and boll formation. Avoid excess water.",
        "fertilizer": "Balanced nutrition is important. Too much nitrogen can increase vegetative growth and pest attack.",
        "pest": "Regularly monitor sucking pests, pink bollworm, and bollworms. Use pheromone traps and integrated pest management where possible.",
        "storage": "Keep kapas clean and dry. Avoid mixing wet cotton, as it reduces market quality.",
    },
    "maize": {
        "season": "Maize can be grown in kharif, rabi, or spring depending on region and irrigation availability.",
        "water": "Critical stages are knee-high, tasseling, silking, and grain filling. Moisture stress at silking can reduce yield.",
        "fertilizer": "Maize responds well to balanced nutrition. Apply nitrogen in splits and follow soil-test advice.",
        "pest": "Watch for fall armyworm, stem borer, and leaf diseases. Inspect whorls regularly.",
        "storage": "Dry cobs or grain thoroughly before storage to prevent fungal damage.",
    },
    "soybean": {
        "season": "Soybean is mostly a kharif crop and needs well-drained soil. Waterlogging can damage roots.",
        "water": "Avoid standing water. Moisture is important during flowering and pod filling.",
        "fertilizer": "Use rhizobium culture where recommended and apply phosphorus and potash based on soil testing.",
        "pest": "Monitor girdle beetle, semilooper, and yellow mosaic disease. Remove infected plants early when advised.",
        "storage": "Dry soybean properly and store in a cool, dry place to maintain seed and grain quality.",
    },
    "onion": {
        "season": "Onion needs cool weather during early growth and dry weather during maturity and harvest.",
        "water": "Give regular light irrigation. Stop irrigation before harvest to improve storage life.",
        "fertilizer": "Balanced fertilizer and sulphur improve bulb development. Follow local recommendations.",
        "pest": "Thrips and purple blotch are common issues. Good spacing and field hygiene help.",
        "storage": "Cure onions properly after harvest and store in a ventilated place.",
    },
    "tomato": {
        "season": "Tomato grows best in moderate temperatures. Very high heat or frost can affect flowering and fruit set.",
        "water": "Keep soil moisture uniform. Irregular watering may cause fruit cracking or blossom end rot.",
        "fertilizer": "Avoid excess nitrogen after flowering. Calcium and potash support fruit quality.",
        "pest": "Watch fruit borer, whitefly, leaf curl, and blight. Use clean seedlings and regular monitoring.",
        "storage": "Harvest according to market need. Mature green or turning stage fruit travels better.",
    },
    "potato": {
        "season": "Potato prefers cool weather and loose, well-drained soil.",
        "water": "Maintain even moisture during tuber formation. Avoid waterlogging.",
        "fertilizer": "Potato needs balanced nutrition, especially potash for tuber quality.",
        "pest": "Late blight, early blight, and aphids need regular monitoring.",
        "storage": "Cure potatoes in shade and store in a cool, dark, ventilated place.",
    },
}


GENERAL_CROP_ADVICE = {
    "price": "For a better selling price, compare at least 2-3 nearby mandis, check modal price, and avoid distress selling immediately after heavy arrivals if storage is safe.",
    "sell": "Before selling, check today's mandi price, crop moisture, quality grade, and expected arrivals. Prefer the market that gives a strong price and reliable sale opportunity.",
    "storage": "Store only clean and dry produce. Keep bags on pallets, avoid floor moisture, ensure ventilation, and inspect regularly for insects or fungus.",
    "water": "Irrigation depends on crop stage, soil type, and weather. Avoid both water stress and waterlogging, especially during flowering or grain/fruit formation.",
    "fertilizer": "Use fertilizer after soil testing when possible. Balanced nutrition is better than applying only nitrogen, because crop quality also depends on phosphorus, potash, and micronutrients.",
    "pest": "Inspect fields regularly. Use integrated pest management: clean field, resistant varieties, traps where useful, and chemical spray only as recommended by local agriculture experts.",
    "disease": "For disease problems, note symptoms, crop stage, and weather. Remove heavily infected plants when advised and consult the local agriculture office for exact treatment.",
    "harvest": "Harvest at the correct maturity and moisture level. Proper harvesting and drying can improve quality and selling price.",
}


def create_app() -> Flask:
    return app


def parse_price(value: Any) -> float:
    """Convert API price values like '2,450' or 2450 into a sortable number."""
    if value is None:
        return 0

    cleaned = str(value).replace(",", "").replace("INR", "").replace("Rs.", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return 0


def normalize_record(record: dict[str, Any]) -> dict[str, Any]:
    """Normalize common Government Mandi API field names into app-friendly keys."""
    price = (
        record.get("modal_price")
        or record.get("Modal Price")
        or record.get("modalPrice")
        or record.get("price")
        or 0
    )

    return {
        "crop": record.get("commodity") or record.get("Commodity") or record.get("crop") or "Unknown Crop",
        "state": record.get("state") or record.get("State") or "Unknown State",
        "market": record.get("market") or record.get("Market") or record.get("market_name") or "Unknown Market",
        "district": record.get("district") or record.get("District") or "Unknown District",
        "arrival_date": record.get("arrival_date") or record.get("Arrival_Date") or record.get("date") or "Latest",
        "variety": record.get("variety") or record.get("Variety") or "Standard",
        "modal_price": parse_price(price),
    }


def extract_records(payload: Any) -> list[dict[str, Any]]:
    """Handle common JSON shapes returned by public data APIs."""
    if isinstance(payload, list):
        return payload

    if isinstance(payload, dict):
        for key in ("records", "data", "results", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return value

    return []


def fetch_market_data(crop: str, state: str) -> list[dict[str, Any]]:
    """
    Fetch market data from the configured API.

    When the API URL is still a placeholder, sample data keeps the demo fully usable.
    """
    if MANDI_API_URL == PLACEHOLDER_API_URL:
        return SAMPLE_MARKET_DATA

    # data.gov.in supports filters in this format. Other APIs usually ignore
    # unknown params, so the generic crop/state params are kept as fallbacks.
    params = {
        "format": "json",
        "limit": 10,
        "commodity": crop,
        "crop": crop,
        "state": state,
        "filters[commodity]": crop,
        "filters[state]": state,
    }

    headers = {
        "User-Agent": "FarmAI-Markets/1.0",
        "Accept": "application/json",
    }

    try:
        response = requests.get(MANDI_API_URL, params=params, headers=headers, timeout=12)
        response.raise_for_status()
    except requests.Timeout as exc:
        raise MarketDataError("The mandi API request timed out. Please check your internet connection or try again.") from exc
    except requests.HTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        raise MarketDataError(f"The mandi API returned HTTP status {status_code}. Please check the API URL and API key.") from exc
    except requests.RequestException as exc:
        raise MarketDataError(f"Could not connect to the mandi API. Technical detail: {exc}") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise MarketDataError("The mandi API did not return valid JSON. Please confirm the URL includes format=json.") from exc

    return extract_records(payload)


def build_recommendations(crop: str, state: str) -> list[dict[str, Any]]:
    records = fetch_market_data(crop, state)
    normalized = [normalize_record(record) for record in records if isinstance(record, dict)]

    crop_lower = crop.casefold()
    state_lower = state.casefold()

    filtered = [
        item
        for item in normalized
        if crop_lower in item["crop"].casefold() and state_lower in item["state"].casefold()
    ]

    if not filtered:
        filtered = [
            item
            for item in normalized
            if crop_lower in item["crop"].casefold() or state_lower in item["state"].casefold()
        ]

    sorted_markets = sorted(filtered, key=lambda item: item["modal_price"], reverse=True)
    top_markets = sorted_markets[:3]

    if not top_markets:
        return []

    highest_price = top_markets[0]["modal_price"] or 1

    for index, market in enumerate(top_markets):
        market["rank"] = index + 1
        market["score"] = round((market["modal_price"] / highest_price) * 100)
        market["confidence"] = max(78, min(98, market["score"] - (index * 4)))
        market["is_best"] = index == 0
        market["price_gap"] = round(highest_price - market["modal_price"])

    return top_markets


def find_crop_in_message(text: str) -> str | None:
    for crop in CROP_GUIDE:
        if crop in text:
            return crop
    return None


def chatbot_reply(message: str) -> str:
    """Farmer-facing crop assistant. Replace with a real AI API later if desired."""
    text = message.casefold().strip()

    if not text:
        return "Please ask me about your crop, mandi selling, storage, irrigation, fertilizer, pest, disease, or harvest."

    if any(word in text for word in ("hello", "hi", "namaste", "hey")):
        return "Namaste! Tell me your crop name and what you want to know: price, selling time, storage, irrigation, fertilizer, pest, disease, or harvest."

    crop = find_crop_in_message(text)
    crop_info = CROP_GUIDE.get(crop) if crop else None

    if crop_info:
        if any(word in text for word in ("water", "irrigation", "pani")):
            return f"For {crop.title()}: {crop_info['water']}"
        if any(word in text for word in ("fertilizer", "nutrition", "urea", "dap", "npk", "manure")):
            return f"For {crop.title()}: {crop_info['fertilizer']}"
        if any(word in text for word in ("pest", "insect", "worm", "borer", "aphid")):
            return f"For {crop.title()}: {crop_info['pest']}"
        if any(word in text for word in ("store", "storage", "warehouse", "godown")):
            return f"For {crop.title()}: {crop_info['storage']}"
        if any(word in text for word in ("season", "sowing", "plant", "grow", "climate")):
            return f"For {crop.title()}: {crop_info['season']}"
        if any(word in text for word in ("price", "market", "mandi", "sell", "selling")):
            return f"For {crop.title()}, first compare nearby mandi modal prices. {GENERAL_CROP_ADVICE['sell']}"
        return (
            f"{crop.title()} guidance: {crop_info['season']} "
            f"{crop_info['water']} {crop_info['storage']} "
            "Ask me specifically about irrigation, fertilizer, pest, storage, or selling for more focused advice."
        )

    if any(word in text for word in ("price", "market", "mandi", "sell", "selling", "rate")):
        return GENERAL_CROP_ADVICE["sell"]

    if "storage" in text or "store" in text:
        return GENERAL_CROP_ADVICE["storage"]

    if any(word in text for word in ("water", "irrigation", "pani")):
        return GENERAL_CROP_ADVICE["water"]

    if any(word in text for word in ("fertilizer", "urea", "dap", "npk", "manure")):
        return GENERAL_CROP_ADVICE["fertilizer"]

    if any(word in text for word in ("pest", "insect", "disease", "fungus", "worm")):
        return f"{GENERAL_CROP_ADVICE['pest']} {GENERAL_CROP_ADVICE['disease']}"

    if any(word in text for word in ("harvest", "cutting", "maturity")):
        return GENERAL_CROP_ADVICE["harvest"]

    if "weather" in text or "rain" in text:
        return "Weather can affect crop transport and mandi arrivals. Before selling, check local weather and avoid moving produce during heavy rain if quality may be damaged."

    return (
        "I can help with crop selling, mandi price decisions, storage, irrigation, fertilizer, pests, disease, and harvest. "
        "Please mention your crop name, for example: 'How to store wheat?' or 'When should I sell onion?'"
    )


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/search")
def search():
    return render_template("search.html")


@app.route("/recommend", methods=["POST"])
def recommend():
    crop = request.form.get("crop", "").strip()
    state = request.form.get("state", "").strip()

    if not crop or not state:
        return render_template(
            "error.html",
            title="Missing Search Details",
            message="Please enter both crop name and state to find the best market.",
        ), 400

    if len(crop) < 2 or len(state) < 2:
        return render_template(
            "error.html",
            title="Search Too Short",
            message="Please enter a valid crop and state name with at least two characters.",
        ), 400

    try:
        recommendations = build_recommendations(crop, state)
    except MarketDataError as error:
        return render_template(
            "error.html",
            title="Market Data Unavailable",
            message=str(error),
        ), 502

    if not recommendations:
        return render_template(
            "error.html",
            title="No Markets Found",
            message=f"No mandi records were found for {crop} in {state}. Try another crop or state.",
        ), 404

    return render_template(
        "result.html",
        crop=crop.title(),
        state=state.title(),
        recommendations=recommendations,
        best_market=recommendations[0],
        searched_at=datetime.now().strftime("%d %b %Y, %I:%M %p"),
        data_source="Government Mandi API" if MANDI_API_URL != PLACEHOLDER_API_URL else "Demo sample data",
    )


@app.route("/loading")
def loading():
    return render_template("loading.html")


@app.route("/chatbot", methods=["POST"])
def chatbot():
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip()

    return jsonify(
        {
            "reply": chatbot_reply(message),
            "status": "success",
        }
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.errorhandler(404)
def page_not_found(_error):
    return render_template(
        "error.html",
        title="Page Not Found",
        message="The page you are looking for does not exist.",
    ), 404


@app.errorhandler(500)
def internal_error(_error):
    return render_template(
        "error.html",
        title="Server Error",
        message="Something went wrong while processing your request.",
    ), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
