import requests
import time

# Cache simple en memoria para evitar saturar Open-Meteo
_weather_cache = {}

def obtener_clima(lat, lon):
    cache_key = f"{lat}_{lon}"
    current_time = time.time()

    # 30 minutos de cache
    if cache_key in _weather_cache:
        cached_data, timestamp = _weather_cache[cache_key]
        if current_time - timestamp < 1800:
            return cached_data

    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}"
        f"&longitude={lon}"
        f"&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,shortwave_radiation,weather_code"
        f"&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
        f"&timezone=auto"
    )

    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json()

        current = data["current"]
        daily = data["daily"]

        # Mapping WMO codes
        wmo_codes = {
            0: "Despejado",
            1: "Poco nuboso", 2: "Parcialmente nublado", 3: "Nublado",
            45: "Niebla", 48: "Escarcha",
            51: "Llovizna ligera", 53: "Llovizna moderada", 55: "Llovizna densa",
            61: "Lluvia ligera", 63: "Lluvia moderada", 65: "Lluvia fuerte",
            80: "Chubascos ligeros", 81: "Chubascos moderados", 82: "Chubascos fuertes"
        }

        condition = wmo_codes.get(current["weather_code"], "Despejado")

        result = {
            "temp": current["temperature_2m"],
            "humidity": current["relative_humidity_2m"],
            "precip": current["precipitation"],
            "ws": current["wind_speed_10m"],
            "rs": current["shortwave_radiation"],
            "condition": condition,
            "forecast": []
        }

        # Pronóstico extendido (3, 7, 14, 30 días - Open-Meteo suele dar 7 o 14)
        for i in range(min(len(daily["time"]), 14)):
            result["forecast"].append({
                "date": daily["time"][i],
                "temp_max": daily["temperature_2m_max"][i],
                "temp_min": daily["temperature_2m_min"][i],
                "rain_prob": daily["precipitation_probability_max"][i],
                "condition": wmo_codes.get(daily["weather_code"][i], "Despejado")
            })

        _weather_cache[cache_key] = (result, current_time)
        return result

    except Exception as e:
        print(f"Error Open-Meteo: {e}")
        return {
            "temp": 25.0, "humidity": 50, "precip": 0.0, "ws": 5.0, "rs": 15.0,
            "condition": "Despejado", "forecast": []
        }
