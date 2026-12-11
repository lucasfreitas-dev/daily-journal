"""Weather from Open-Meteo (free, no key)."""

from datetime import date

from . import client

# WMO weather code → (Portuguese label, icon name)
WMO = {
    0: ("Céu limpo", "sun"),
    1: ("Predominantemente limpo", "sun"),
    2: ("Parcialmente nublado", "partly"),
    3: ("Nublado", "cloud"),
    45: ("Neblina", "fog"),
    48: ("Neblina", "fog"),
    51: ("Garoa fraca", "rain"),
    53: ("Garoa", "rain"),
    55: ("Garoa forte", "rain"),
    56: ("Garoa gelada", "rain"),
    57: ("Garoa gelada", "rain"),
    61: ("Chuva fraca", "rain"),
    63: ("Chuva", "rain"),
    65: ("Chuva forte", "rain"),
    66: ("Chuva gelada", "rain"),
    67: ("Chuva gelada", "rain"),
    71: ("Neve", "cloud"),
    73: ("Neve", "cloud"),
    75: ("Neve", "cloud"),
    77: ("Neve", "cloud"),
    80: ("Pancadas de chuva", "rain"),
    81: ("Pancadas de chuva", "rain"),
    82: ("Pancadas fortes", "storm"),
    85: ("Neve", "cloud"),
    86: ("Neve", "cloud"),
    95: ("Trovoadas", "storm"),
    96: ("Trovoadas com granizo", "storm"),
    99: ("Trovoadas com granizo", "storm"),
}
STRIP_HOURS = (6, 9, 12, 15, 18, 21)
WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _wmo(code) -> tuple[str, str]:
    return WMO.get(int(code or 0), ("—", "cloud"))


def fetch_weather(lat: float, lon: float, tz_name: str, day: date) -> dict:
    params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": tz_name,
        "start_date": day.isoformat(),
        "end_date": date.fromordinal(day.toordinal() + 7).isoformat(),
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                 "precipitation_sum,uv_index_max,sunrise,sunset",
        "hourly": "temperature_2m,precipitation_probability,weather_code",
    }
    with client() as http:
        resp = http.get("https://api.open-meteo.com/v1/forecast", params=params)
        resp.raise_for_status()
        data = resp.json()

    d, h = data["daily"], data["hourly"]
    label, icon = _wmo(d["weather_code"][0])
    hours = []
    for i, ts in enumerate(h["time"][:24]):
        hour = int(ts[11:13])
        if hour in STRIP_HOURS:
            hours.append({
                "hour": f"{hour:02d}h",
                "temp": round(h["temperature_2m"][i]),
                "rain": h["precipitation_probability"][i],
                "icon": _wmo(h["weather_code"][i])[1],
            })
    week = []
    for i, ds in enumerate(d["time"][1:8], start=1):
        wd = date.fromisoformat(ds)
        week.append({
            "day": WEEKDAYS[wd.weekday()],
            "date": ds,
            "tmin": round(d["temperature_2m_min"][i]),
            "tmax": round(d["temperature_2m_max"][i]),
            "rain": d["precipitation_probability_max"][i],
            "icon": _wmo(d["weather_code"][i])[1],
            "summary": _wmo(d["weather_code"][i])[0],
        })
    return {
        "summary": label,
        "icon": icon,
        "tmin": round(d["temperature_2m_min"][0]),
        "tmax": round(d["temperature_2m_max"][0]),
        "rain_prob": d["precipitation_probability_max"][0],
        "rain_mm": round(d["precipitation_sum"][0] or 0, 1),
        "uv": round(d["uv_index_max"][0] or 0),
        "sunrise": d["sunrise"][0][11:16],
        "sunset": d["sunset"][0][11:16],
        "hours": hours,
        "week": week,
    }
