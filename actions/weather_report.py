"""
Weather Report — Fetches weather data for any city.
"""

import requests


def weather_action(parameters=None, player=None, response=None) -> str:
    """Get weather report for a city."""
    city = (parameters or {}).get("city", "").strip()
    if not city:
        return "Please specify a city, sir."

    try:
        # Use wttr.in — free weather API
        url = f"https://wttr.in/{city}?format=j1"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        current = data.get("current_condition", [{}])[0]
        temp_c = current.get("temp_C", "?")
        feels_like = current.get("FeelsLikeC", "?")
        humidity = current.get("humidity", "?")
        desc = current.get("weatherDesc", [{}])[0].get("value", "")
        wind_kmph = current.get("windspeedKmph", "?")

        report = (
            f"Weather in {city}: {desc}. "
            f"Temperature: {temp_c}°C (feels like {feels_like}°C). "
            f"Humidity: {humidity}%. Wind: {wind_kmph} km/h."
        )

        if player:
            player.write_log(f"[Weather] {city}: {temp_c}°C, {desc}")

        return report

    except requests.exceptions.RequestException as e:
        return f"Could not fetch weather for {city}: {e}"
    except Exception as e:
        return f"Weather lookup failed: {e}"
