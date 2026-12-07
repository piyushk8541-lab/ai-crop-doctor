"""
agents/weather_service.py — Bihar District Weather & Crop Disease Risk Evaluator.

Supports:
- Live Open-Meteo API (no API key needed) or OpenWeatherMap (when OPENWEATHER_API_KEY is set)
- Honest, deterministic regional seasonal baseline fallback when outbound weather APIs
  are unreachable (e.g. offline/sandboxed rural deployments), clearly tagged `is_live=False`.
- Agronomic disease risk scoring using temperature, relative humidity, and rainfall.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from models.disease_catalog import BIHAR_DISTRICTS

logger = logging.getLogger(__name__)


def normalize_district(district: Optional[str]) -> str:
    """Resolve user-provided district name (Hindi or English) to canonical Bihar district key."""
    if not district:
        return "Patna"
    cleaned = district.strip().lower()
    for key, meta in BIHAR_DISTRICTS.items():
        if cleaned == key.lower() or cleaned == meta["name_hi"].lower():
            return key
    for key, meta in BIHAR_DISTRICTS.items():
        if cleaned in key.lower() or cleaned in meta["name_hi"].lower():
            return key
    return "Patna"


def compute_disease_risks(temp_c: float, humidity: float, rain_mm: float) -> List[Dict[str, Any]]:
    """Compute interpretable agronomic outbreak risk scores (0..100) for major Bihar crop diseases."""
    # Late Blight (Phytophthora infestans): optimal 12-21°C, RH >= 80%, fog/rain
    lb_temp = 1.0 if 11 <= temp_c <= 21 else max(0.2, 1.0 - abs(temp_c - 16) / 18.0)
    lb_hum = min(1.0, max(0.15, (humidity - 55) / 32.0))
    lb_rain = min(0.18, rain_mm * 0.05)
    late_blight_score = int(round(min(98, (0.45 * lb_temp + 0.55 * lb_hum + lb_rain) * 100)))

    # Wheat Yellow Rust (Puccinia striiformis): optimal 10-18°C, RH >= 75%
    yr_temp = 1.0 if 9 <= temp_c <= 18 else max(0.15, 1.0 - abs(temp_c - 14) / 16.0)
    yr_hum = min(1.0, max(0.15, (humidity - 50) / 38.0))
    yellow_rust_score = int(round(min(96, (0.55 * yr_temp + 0.45 * yr_hum + min(0.12, rain_mm * 0.04)) * 100)))

    # Rice Leaf Blast (Magnaporthe oryzae): optimal 20-26°C, RH >= 85%
    rb_temp = 1.0 if 20 <= temp_c <= 26 else max(0.2, 1.0 - abs(temp_c - 23) / 16.0)
    rb_hum = min(1.0, max(0.15, (humidity - 58) / 30.0))
    rice_blast_score = int(round(min(95, (0.40 * rb_temp + 0.60 * rb_hum + min(0.15, rain_mm * 0.04)) * 100)))

    # Early Blight (Alternaria solani): warm days 22-30°C + alternating humidity
    eb_temp = 1.0 if 21 <= temp_c <= 30 else max(0.25, 1.0 - abs(temp_c - 25) / 18.0)
    eb_hum = min(1.0, max(0.2, (humidity - 48) / 40.0))
    early_blight_score = int(round(min(92, (0.50 * eb_temp + 0.50 * eb_hum) * 100)))

    def _level(score: int) -> str:
        if score >= 78:
            return "high"
        if score >= 55:
            return "moderate"
        return "low"

    risks = [
        {
            "disease_key": "Potato___Late_blight",
            "crop_en": "Potato & Tomato",
            "crop_hi": "आलू व टमाटर",
            "disease_en": "Late Blight",
            "disease_hi": "पछेती झुलसा",
            "risk_score": late_blight_score,
            "risk_level": _level(late_blight_score),
            "trigger_en": "Cool night temperatures (11–21°C) combined with high humidity/fog (>80%).",
            "trigger_hi": "ठंडा तापमान (11–21°C) और अधिक नमी/कोहरा (>80%)।",
        },
        {
            "disease_key": "Wheat___Yellow_Rust",
            "crop_en": "Wheat",
            "crop_hi": "गेहूँ",
            "disease_en": "Yellow (Stripe) Rust",
            "disease_hi": "पीला रतुआ",
            "risk_score": yellow_rust_score,
            "risk_level": _level(yellow_rust_score),
            "trigger_en": "Cool winter mornings (10–18°C) with heavy dew favor spore germination.",
            "trigger_hi": "ठंडी सुबह (10–18°C) और घनी ओस से बीजाणु तेजी से फैलते हैं।",
        },
        {
            "disease_key": "Rice___Leaf_Blast",
            "crop_en": "Rice (Paddy)",
            "crop_hi": "धान",
            "disease_en": "Leaf Blast",
            "disease_hi": "झोंका (ब्लास्ट)",
            "risk_score": rice_blast_score,
            "risk_level": _level(rice_blast_score),
            "trigger_en": "High relative humidity (>85%), cloudy skies, and leaf wetness.",
            "trigger_hi": "अधिक नमी (>85%), बादल और पत्तियों पर लंबे समय तक गीलापन।",
        },
        {
            "disease_key": "Tomato___Early_blight",
            "crop_en": "Tomato & Potato",
            "crop_hi": "टमाटर व आलू",
            "disease_en": "Early Blight",
            "disease_hi": "अगेती झुलसा",
            "risk_score": early_blight_score,
            "risk_level": _level(early_blight_score),
            "trigger_en": "Warm humid spells alternating with dry afternoons.",
            "trigger_hi": "गर्म-नम मौसम और पोषक तत्वों का तनाव।",
        },
    ]
    return sorted(risks, key=lambda r: r["risk_score"], reverse=True)


class WeatherService:
    """Fetches live Bihar district weather when reachable, else regional baseline fallback."""

    def __init__(self, timeout_seconds: float = 2.0, allow_network: bool = True) -> None:
        self.timeout_seconds = timeout_seconds
        self.allow_network = allow_network and os.getenv("WEATHER_OFFLINE_ONLY", "false").lower() != "true"
        self.openweather_key = os.getenv("OPENWEATHER_API_KEY", "").strip()

    def get_district_weather(self, district: Optional[str] = "Patna") -> Dict[str, Any]:
        canon = normalize_district(district)
        meta = BIHAR_DISTRICTS[canon]

        temp_c = float(meta["baseline_temp_c"])
        humidity = float(meta["baseline_humidity"])
        rain_mm = float(meta["baseline_rain_mm"])
        wind_kmh = float(meta["baseline_wind_kmh"])
        condition_en = "Morning mist / cool humid air" if humidity >= 80 else "Partly cloudy mild air"
        condition_hi = "सुबह हल्का कोहरा / नम मौसम" if humidity >= 80 else "आंशिक बादल / सामान्य मौसम"
        source = "Bihar Agro-Climatic Regional Baseline (Offline Fallback)"
        is_live = False

        if self.allow_network:
            live = self._try_fetch_live(meta["lat"], meta["lng"])
            if live is not None:
                temp_c = live["temp_c"]
                humidity = live["humidity"]
                rain_mm = live["rain_mm"]
                wind_kmh = live["wind_kmh"]
                condition_en = live["condition_en"]
                condition_hi = live["condition_hi"]
                source = live["source"]
                is_live = True

        disease_risks = compute_disease_risks(temp_c, humidity, rain_mm)
        top_risk = disease_risks[0]
        overall_risk = top_risk["risk_level"]

        # Simple 5-day trajectory summary
        forecast: List[Dict[str, Any]] = []
        day_deltas = [(0, 0, 0.0), (1, -0.6, 2), (2, -1.1, 3), (3, 0.4, -2), (4, 1.0, -4)]
        for offset, dt, dh in day_deltas:
            f_temp = round(temp_c + dt, 1)
            f_hum = int(max(35, min(98, round(humidity + dh))))
            f_rain = round(max(0.0, rain_mm + (0.6 if dh > 0 else -0.3)), 1)
            f_risks = compute_disease_risks(f_temp, f_hum, f_rain)
            forecast.append(
                {
                    "day_offset": offset,
                    "label_en": "Today" if offset == 0 else f"Day +{offset}",
                    "label_hi": "आज" if offset == 0 else f"+{offset} दिन",
                    "temp_c": f_temp,
                    "humidity_pct": f_hum,
                    "rain_mm": f_rain,
                    "top_risk_level": f_risks[0]["risk_level"],
                }
            )

        advisory_en = (
            f"High fungal moisture risk in {meta['name_en']} (RH {int(round(humidity))}%). "
            f"Inspect {top_risk['crop_en']} leaves early morning for {top_risk['disease_en']} and avoid evening overhead irrigation."
            if overall_risk == "high"
            else f"Moderate weather risk in {meta['name_en']}. Continue regular morning scouting and balanced irrigation."
        )
        advisory_hi = (
            f"{meta['name_hi']} में अधिक नमी ({int(round(humidity))}%) के कारण फफूंद रोग का खतरा अधिक है। "
            f"सुबह {top_risk['crop_hi']} की पत्तियों की {top_risk['disease_hi']} हेतु जाँच करें और शाम को सिंचाई से बचें।"
            if overall_risk == "high"
            else f"{meta['name_hi']} में मौसम जोखिम मध्यम है। नियमित सुबह निगरानी व संतुलित सिंचाई जारी रखें।"
        )

        return {
            "district": meta["name_en"],
            "district_hi": meta["name_hi"],
            "state": "Bihar",
            "agro_climatic_zone": meta["zone"],
            "kvk_center": meta["kvk"],
            "major_crops": meta["major_crops"],
            "coarse_lat": meta["lat"],
            "coarse_lng": meta["lng"],
            "temperature_c": round(temp_c, 1),
            "humidity_pct": int(round(humidity)),
            "rainfall_mm": round(rain_mm, 1),
            "wind_kmh": round(wind_kmh, 1),
            "condition_en": condition_en,
            "condition_hi": condition_hi,
            "overall_risk": overall_risk,
            "advisory_en": advisory_en,
            "advisory_hi": advisory_hi,
            "disease_risks": disease_risks,
            "forecast": forecast,
            "is_live": is_live,
            "data_source": source,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }

    def _try_fetch_live(self, lat: float, lng: float) -> Optional[Dict[str, Any]]:
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                if self.openweather_key:
                    resp = client.get(
                        "https://api.openweathermap.org/data/2.5/weather",
                        params={"lat": lat, "lon": lng, "appid": self.openweather_key, "units": "metric"},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        desc = (data.get("weather") or [{}])[0].get("description", "Clear").capitalize()
                        return {
                            "temp_c": float(data["main"]["temp"]),
                            "humidity": float(data["main"]["humidity"]),
                            "rain_mm": float((data.get("rain") or {}).get("1h", 0.0)),
                            "wind_kmh": float((data.get("wind") or {}).get("speed", 0.0)) * 3.6,
                            "condition_en": desc,
                            "condition_hi": desc,
                            "source": "OpenWeatherMap Live API",
                        }
                resp = client.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": lat,
                        "longitude": lng,
                        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
                    },
                )
                if resp.status_code == 200:
                    cur = resp.json().get("current", {})
                    if "temperature_2m" in cur:
                        hum = float(cur.get("relative_humidity_2m", 75))
                        return {
                            "temp_c": float(cur["temperature_2m"]),
                            "humidity": hum,
                            "rain_mm": float(cur.get("precipitation", 0.0)),
                            "wind_kmh": float(cur.get("wind_speed_10m", 8.0)),
                            "condition_en": "Humid conditions" if hum >= 80 else "Fair conditions",
                            "condition_hi": "नम मौसम" if hum >= 80 else "सामान्य मौसम",
                            "source": "Open-Meteo Live API",
                        }
        except Exception as exc:
            logger.debug("Live weather unavailable (%s); using Bihar regional baseline.", exc)
        return None
