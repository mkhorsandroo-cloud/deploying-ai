# 05_src/assignment_chat/services/weather_service.py
import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen, Request

# --- helpers -------------------------------------------------

def _http_get_json(url: str, timeout: int = 20) -> dict:
    req = Request(url, headers={"User-Agent": "InsightBot/1.0"})
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _geocode_city(city: str) -> dict:
    """
    Uses Open-Meteo Geocoding API (free, no key) to turn a city name into lat/lon.
    """
    params = {"name": city, "count": 1, "language": "en", "format": "json"}
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode(params)
    data = _http_get_json(url)
    results = data.get("results") or []
    if not results:
        raise ValueError(f"Couldn't find location for: {city}")
    r = results[0]
    return {
        "name": r.get("name"),
        "country": r.get("country"),
        "admin1": r.get("admin1"),
        "lat": r.get("latitude"),
        "lon": r.get("longitude"),
        "timezone": r.get("timezone") or "auto",
    }

def _parse_city(message: str) -> str:
    """
    Very simple city extraction:
    - "weather in Toronto"
    - "Toronto weather"
    - "What is the weather in New York?"
    Fallback: Toronto
    """
    msg = message.strip()

    m = re.search(r"weather\s+in\s+([A-Za-z .'-]+)\??$", msg, re.IGNORECASE)
    if m:
        return m.group(1).strip()

    m = re.search(r"([A-Za-z .'-]+)\s+weather\??$", msg, re.IGNORECASE)
    if m:
        return m.group(1).strip()

    # fallback
    return "Toronto"

def _wmo_to_text(code: int) -> str:
    # WMO Weather interpretation codes (summary)
    mapping = {
        0: "Clear sky",
        1: "Mostly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        56: "Light freezing drizzle",
        57: "Dense freezing drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        66: "Light freezing rain",
        67: "Heavy freezing rain",
        71: "Slight snow fall",
        73: "Moderate snow fall",
        75: "Heavy snow fall",
        77: "Snow grains",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        85: "Slight snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail",
    }
    return mapping.get(code, f"Weather code {code}")

def _style_advice(temp_c: float, wind_kmh: float, precip_mm: float) -> str:
    tips = []
    if temp_c <= 0:
        tips.append("Bundle up—it's below freezing.")
    elif temp_c <= 10:
        tips.append("A jacket or hoodie is a good idea.")
    elif temp_c >= 28:
        tips.append("Stay hydrated—it's quite warm.")

    if wind_kmh >= 30:
        tips.append("It’s windy—consider a windbreaker.")
    if precip_mm >= 1:
        tips.append("Carry an umbrella or a rain jacket.")

    return " ".join(tips) if tips else "Comfortable conditions for most people."

# --- main service --------------------------------------------

def weather_service(message: str) -> str:
    """
    API Service #1 (Open-Meteo):
    - geocode city -> lat/lon
    - fetch current weather
    - return a natural-language summary (no verbatim JSON)
    """
    city = _parse_city(message)

    try:
        place = _geocode_city(city)
        lat, lon = place["lat"], place["lon"]
        tz = place["timezone"]

        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
            "timezone": tz,
        }
        url = "https://api.open-meteo.com/v1/forecast?" + urlencode(params)
        data = _http_get_json(url)

        cur = (data.get("current") or {})
        temp = cur.get("temperature_2m")
        feels = cur.get("apparent_temperature")
        precip = cur.get("precipitation")
        wcode = cur.get("weather_code")
        wind = cur.get("wind_speed_10m")
        time_str = cur.get("time")

        # Build a friendly response (rephrased)
        loc_bits = [place["name"]]
        if place.get("admin1"):
            loc_bits.append(place["admin1"])
        if place.get("country"):
            loc_bits.append(place["country"])
        loc = ", ".join(loc_bits)

        desc = _wmo_to_text(int(wcode)) if wcode is not None else "Current conditions"
        advice = _style_advice(float(temp), float(wind), float(precip))

        return (
            f"**Weather in {loc}** (as of {time_str}):\n"
            f"- Conditions: {desc}\n"
            f"- Temperature: {temp:.1f}°C (feels like {feels:.1f}°C)\n"
            f"- Wind: {wind:.0f} km/h\n"
            f"- Precipitation: {precip:.1f} mm\n\n"
            f"Tip: {advice}"
        )

    except Exception as e:
        return (
            "I couldn't fetch the weather right now. "
            f"Try rephrasing the city name (e.g., 'weather in Toronto').\n"
            f"Debug: {repr(e)}"
        )