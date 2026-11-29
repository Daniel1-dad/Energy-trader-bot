import os
import logging
import datetime
import requests

# Configurare jurnalizare
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Sursă meteo gratuită (Open-Meteo) fără cheie API - coordonate București
WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"
LATITUDE = "44.43"
LONGITUDE = "26.10"
def fetch_weather_forecast():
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
        times = hourly.get("time", [])
        winds = hourly.get("windspeed_10m", [])
        solars = hourly.get("shortwave_radiation", [])
        
        max_wind = max(winds) if winds else 0
        max_solar = max(solars) if solars else 0
        
        return {
            "max_wind": max_wind,
            "max_solar": max_solar,
            "count": len(times)
        }
    except Exception as e:
        logging.error(f"Erore meteo: {e}")
        return None

def send_telegram_alert(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logging.error("Secretele Telegram lipsesc!")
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
        logging.info("Mesaj trimis pe Telegram cu succes!")
        return True
    except Exception as e:
        logging.error(f"Erore trimitere Telegram: {e}")
        return False

def main():
    logging.info("Pornire procesare alerte energie...")
    weather = fetch_weather_forecast()
    
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    
    if weather:
        msg = (
            f"⚡ *Raport Automat Energie & Meteo* ⚡\n"
            f"📅 Data/Ora: `{now}`\n\n"
            f"🌤️ *Prognoză Open-Meteo (24h):*\n"
            f"• Vânt max: `{weather['max_wind']} km/h`\n"
            f"• Radiație solară max: `{weather['max_solar']} W/m²`\n\n"
            f"✅ *Status sistem:* GitHub Actions funcționează perfect!"
        )
    else:
        msg = f"⚠️ *Alertă:* Nu s-au putut prelua datele meteo la `{now}`."
        
    send_telegram_alert(msg)

if __name__ == "__main__":
    main()
import os
import requests
import logging

# Praguri decizionale stabilite de "comisie"
SOLAR_SURPLUS_THRESHOLD = 700.0  # W/m² (radiație mare -> producție fotovoltaică masivă)
WIND_SURPLUS_THRESHOLD = 10.0    # m/s (vânt puternic -> eoliene în blană)
LOW_PRICE_THRESHOLD = 50.0       # lei/MWh (prag atractiv pentru consum sau stocare)

def evaluate_market_signal(weather_data, current_pzu_price):
    """
    Analizează datele meteo și prețul OPCOM pentru a genera un semnal de tranzacționare.
    """
    max_solar = weather_data.get("max_solar", 0)
    max_wind = weather_data.get("max_wind", 0)
    
    # Condiția de surplus / preț mic în piață
    is_renewable_surplus = (max_solar >= SOLAR_SURPLUS_THRESHOLD) or (max_wind >= WIND_SURPLUS_THRESHOLD)
    is_price_cheap = current_pzu_price <= LOW_PRICE_THRESHOLD
    
    if is_renewable_surplus and is_price_cheap:
        return (
            "🟢 **SEMNAL DE CUMPĂRARE / STOCARE**\n"
            "• Motiv: Surplus masiv de regenerabile detectat (vânt/soare ridicat).\n"
            "• Acțiune recomandată: Achiziție energie ieftină sau pornire consumatori flexibili."
        )
    elif not is_renewable_surplus and current_pzu_price > 400.0:
        return (
            "🔴 **SEMNAL DE ALERTĂ / REDUCERE CONSUM**\n"
            "• Motiv: Producție regenerabilă scăzută și preț PZU ridicat.\n"
            "• Acțiune recomandată: Evitare consum în bandă, valorificare eventuală stocare."
        )
    else:
        return (
            "⚪ **PIAȚĂ NEUTRĂ**\n"
            "• Condiții normale de echilibru între cerere, ofertă și mixul energetic."
        )
