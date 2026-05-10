"""
Flight Finder — Search for flights using Google Flights.
"""

import webbrowser
import urllib.parse

def flight_finder(parameters=None, player=None, speak=None) -> str:
    params = parameters or {}
    origin = params.get("origin", "")
    destination = params.get("destination", "")
    date = params.get("date", "")
    return_date = params.get("return_date", "")
    passengers = params.get("passengers", 1)
    cabin = params.get("cabin", "economy")
    save = params.get("save", False)

    if not all([origin, destination, date]):
        return "Missing required parameters: origin, destination, date."

    if player:
        player.write_log(f"[Flights] {origin} → {destination} on {date}")

    try:
        # Build Google Flights URL
        base = "https://www.google.com/travel/flights"
        params_str = urllib.parse.urlencode({
            "q": f"flights from {origin} to {destination} on {date}"
        })
        url = f"{base}?{params_str}"
        webbrowser.open(url)

        result = (
            f"Searching flights from {origin} to {destination} on {date}. "
            f"Passengers: {passengers}, Class: {cabin}."
        )
        if return_date:
            result += f" Return: {return_date}."

        return result

    except Exception as e:
        return f"Flight search error: {e}"
