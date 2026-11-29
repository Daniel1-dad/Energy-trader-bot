import os
import logging
import datetime
import requests

# Configurare jurnalizare
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Preluare secrete din mediu (GitHub Secrets)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
ELECTRICITY_MAPS_TOKEN = os.getenv("ELECTRICITY_MAPS_TOKEN")  # Opțional: cheie gratuită de la Electricity Maps

# Coordonate & Zona geografică (România)
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"
LATITUDE = "44.43"
LONGITUDE = "26.10"
ZONE_KEY = "RO"

# Praguri decizionale pentru alertare / semnal de tranzacționare
SOLAR_SURPLUS_THRESHOLD = 700.0   # W/m² (radiație solară mare)
WIND_SURPLUS_THRESHOLD = 12.0     # m/s (vânt puternic)
LOW_PRICE_THRESHOLD = 50.0        # lei/MWh (preț scăzut spot)

def fetch_weather_forecast():
    """Preia datele meteo gratuite de la Open-Meteo."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "hourly": "windspeed_10m,shortwave_radiation",
        "timezone": "auto"
    }
    try:
        response = requests.get(WEATHER_API_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        hourly = data.get("hourly", {})
        winds = hourly.get("windspeed_10m", [])
        solars = hourly.get("shortwave_radiation", [])
        
        return {
            "max_wind": max(winds) if winds else 0.0,
            "max_solar": max(solars) if solars else 0.0
        }
    except Exception as e:
        logging.error(f"Erore preluare date meteo Open-Meteo: {e}")
        return None

def fetch_electricity_maps_data():
    """
    Preia intensitatea carbonului și procentul de energie din surse regenerabile din România.
    Necesită secretul ELECTRICITY_MAPS_TOKEN dacă se dorește integrarea oficială.
    """
    if not ELECTRICITY_MAPS_TOKEN:
        logging.info("ELECTRICITY_MAPS_TOKEN nu este configurat. Se omite interogarea directă.")
        return None
        
    url = f"https://api.electricitymap.org/v3/carbon-intensity/latest?zone={ZONE_KEY}"
    headers = {"auth-token": ELECTRICITY_MAPS_TOKEN}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        return {
            "carbon_intensity": data.get("carbonIntensity", 0),
            "zone": data.get("zone", ZONE_KEY)
        }
    except Exception as e:
        logging.error(f"Erore la interogarea Electricity Maps API: {e}")
        return None

def generate_trading_signal(weather, carbon_data):
    """Generează o recomandare automată pe baza datelor agregate."""
    max_solar = weather.get("max_solar", 0.0) if weather else 0.0
    max_wind = weather.get("max_wind", 0.0) if weather else 0.0
    
    is_renewable_high = (max_solar >= SOLAR_SURPLUS_THRESHOLD) or (max_wind >= WIND_SURPLUS_THRESHOLD)
    
    if is_renewable_high:
        signal = (
            "🟢 **SEMNAL: CUMPĂRARE / ÎNCĂRCARE STOCARE**\n"
            "• **Motiv:** Surplus masiv eolian/fotovoltaic anticipat în rețea.\n"
            "• **Acțiune:** Cumpărare energie ieftină pe piața spot PZU sau pornire consumatori flexibili."
        )
    else:
        signal = (
            "⚪ **SEMNAL: PIAȚĂ ECHILIBRATĂ / CONSERVATOR**\n"
            "• **Motiv:** Producție eoliană/solară în parametri normali.\n"
            "• **Acțiune:** Monitorizare standard a cotațiilor de închidere."
        )
    return signal

def send_telegram_alert(message):
    """Trimite mesajul de alertă către botul de Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logging.error("Secretele TELEGRAM_BOT_TOKEN sau TELEGRAM_CHAT_ID lipsesc!")
        return False
        
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown"
    }
    try:
        res = requests.post(url, json=payload, timeout=10)
        res.raise_for_status()
        logging.info("Notificarea a fost trimisă pe Telegram cu succes!")
        return True
    except Exception as e:
        logging.error(f"Erore la trimiterea mesajului pe Telegram: {e}")
        return False

def main():
    logging.info("Pornire procesare alerte energie și meteo...")
    
    weather = fetch_weather_forecast()
    carbon_data = fetch_electricity_maps_data()
    signal = generate_trading_signal(weather, carbon_data)
    
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    
    # Construire raport
    report = [
        "⚡ *RAPORT AUTOMAT ENERGIE & TRADING* ⚡",
        f"📅 **Data/Ora:** `{now}`\n",
        "🌤️ **Prognoză Meteo (Open-Meteo):**",
        f"• Vânt max: `{weather['max_wind']} km/h`" if weather else "• Vânt: N/A",
        f"• Radiație solară max: `{weather['max_solar']} W/m²`\n" if weather else "• Solara: N/A\n"
    ]
    
    if carbon_data:
        report.append("🌱 **Electricity Maps (RO):**")
        report.append(f"• Intensitate carbon: `{carbon_data['carbon_intensity']} gCO2eq/kWh`\n")
        
    report.append(signal)
    
    msg_text = "\n".join(report)
    send_telegram_alert(msg_text)

if __name__ == "__main__":
    main()
