from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone
import swisseph as swe
import threading

app = FastAPI(title="ASTRAVA", description="Vedic astrology calculation API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://shiksha-codes-dev.github.io", "http://127.0.0.1:8158", "http://localhost:8158"],
    allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["*"]
)

swe_lock = threading.Lock()
SIDEREAL_MODE = swe.SIDM_LAHIRI
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
NAKSHATRAS = ["Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"]
NAK_SIZE = 360.0 / 27.0
PLANETS = {"Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS, "Mercury": swe.MERCURY, "Jupiter": swe.JUPITER, "Venus": swe.VENUS, "Saturn": swe.SATURN}


def parse_utc_datetime(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Timezone is required. Provide an ISO datetime with UTC offset.")
    return dt.astimezone(timezone.utc)


def julian_day(dt: datetime) -> float:
    hour = dt.hour + dt.minute / 60 + dt.second / 3600 + dt.microsecond / 3600000000
    return swe.julday(dt.year, dt.month, dt.day, hour, swe.GREG_CAL)


def dms(value: float) -> dict:
    value = value % 30
    deg = int(value)
    minute_float = (value - deg) * 60
    minute = int(minute_float)
    second = (minute_float - minute) * 60
    return {"degrees": deg, "minutes": minute, "seconds": round(second, 2), "formatted": f"{deg:02d}° {minute:02d}' {second:05.2f}\""}


def position_data(longitude: float, latitude: float = 0.0, speed: float = 0.0, node: bool = False) -> dict:
    longitude %= 360.0
    sign_index = int(longitude // 30)
    degree = longitude % 30
    nak_index = min(26, int(longitude / NAK_SIZE))
    within_nak = longitude - nak_index * NAK_SIZE
    pada = min(4, int(within_nak / (NAK_SIZE / 4)) + 1)
    retrograde = speed < -0.00001
    return {
        "longitude_degrees": round(longitude, 8),
        "latitude_degrees": round(latitude, 8),
        "sign": SIGNS[sign_index],
        "sign_index": sign_index,
        "degree_in_sign": round(degree, 8),
        "degree_dms": dms(degree),
        "degree_formatted": dms(degree)["formatted"],
        "nakshatra": NAKSHATRAS[nak_index],
        "nakshatra_pada": pada,
        "speed_longitude_degrees_per_day": round(speed, 8),
        "motion": "Retrograde" if retrograde else "Direct",
        "retrograde": retrograde,
        "is_node": node
    }


def calculate_kundali(jd: float, latitude: float, longitude: float) -> dict:
    with swe_lock:
        swe.set_sid_mode(SIDEREAL_MODE, 0, 0)
        flags = swe.FLG_MOSEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
        ayanamsa = swe.get_ayanamsa_ut(jd)
        _, ascmc = swe.houses_ex(jd, latitude, longitude, b'W', swe.FLG_SIDEREAL)
        asc_lon = ascmc[0] % 360
        asc_sign_index = int(asc_lon // 30)
        asc = position_data(asc_lon)
        positions = {}
        for name, pid in PLANETS.items():
            vals, _ = swe.calc_ut(jd, pid, flags)
            positions[name] = position_data(vals[0], vals[1], vals[3])
        # True lunar node: Ketu is exactly opposite Rahu. The node's measured speed is retained.
        node_vals, _ = swe.calc_ut(jd, swe.TRUE_NODE, flags)
        rahu_lon = node_vals[0] % 360
        node_speed = node_vals[3]
        positions["Rahu"] = position_data(rahu_lon, node_vals[1], node_speed, True)
        positions["Ketu"] = position_data(rahu_lon + 180, -node_vals[1], node_speed, True)
        for p in positions.values():
            p["house"] = ((p["sign_index"] - asc_sign_index) % 12) + 1
        houses = []
        for i in range(12):
            sign_index = (asc_sign_index + i) % 12
            house_no = i + 1
            occupants = [name for name, p in positions.items() if p["house"] == house_no]
            houses.append({
                "house": house_no, "sign": SIGNS[sign_index], "sign_index": sign_index,
                "start_degree": 0, "end_degree": 30, "planets": occupants,
                "planet_details": [{"name": n, "degree_in_sign": positions[n]["degree_in_sign"], "degree_formatted": positions[n]["degree_formatted"], "retrograde": positions[n]["retrograde"]} for n in occupants]
            })
        rashi_wise = [{"planet": n, **p} for n, p in positions.items()]
        house_wise = [{"house": h["house"], "sign": h["sign"], "planets": h["planet_details"]} for h in houses]

        # Chandra Lagna (Moon as the 1st house) uses the same sidereal sign placements.
        moon_sign_index = positions["Moon"]["sign_index"]
        chandra_houses = []
        for i in range(12):
            sign_index = (moon_sign_index + i) % 12
            house_no = i + 1
            occupants = [name for name, p in positions.items() if ((p["sign_index"] - moon_sign_index) % 12) + 1 == house_no]
            chandra_houses.append({
                "house": house_no, "sign": SIGNS[sign_index], "sign_index": sign_index,
                "planets": occupants,
                "planet_details": [{"name": n, "degree_in_sign": positions[n]["degree_in_sign"], "degree_formatted": positions[n]["degree_formatted"], "retrograde": positions[n]["retrograde"]} for n in occupants]
            })

        return {
            "ayanamsa_degrees": round(ayanamsa, 8), "ascendant": asc,
            "houses": houses, "planetary_positions": positions,
            "rashi_wise": rashi_wise, "house_wise": house_wise,
            "chandra_lagna": {"sign": positions["Moon"]["sign"], "houses": chandra_houses},
            "chart_metadata": {"rashi_system": "Sidereal Lahiri", "house_system": "Whole Sign", "node_type": "True Node", "degree_format": "Sign degree, minutes and seconds"}
        }


@app.get("/")
def home():
    return {"status": "success", "message": "Welcome to ASTRAVA"}

@app.get("/health")
def health():
    return {"status": "healthy", "backend": "ASTRAVA API"}

@app.get("/api/status")
def api_status():
    return {"status": "success", "message": "ASTRAVA is ready"}

@app.get("/api/kundali")
def kundali(datetime_utc: str, latitude: float, longitude: float):
    try:
        if not -90 <= latitude <= 90: raise ValueError("Invalid latitude. Latitude must be between -90 and 90.")
        if not -180 <= longitude <= 180: raise ValueError("Invalid longitude. Longitude must be between -180 and 180.")
        dt = parse_utc_datetime(datetime_utc)
        jd = julian_day(dt)
        result = calculate_kundali(jd, latitude, longitude)
        return {"status": "success", "engine": "Swiss Ephemeris", "ephemeris": "Moshier", "zodiac": "Sidereal", "ayanamsa": "Standard Lahiri", "datetime_utc": dt.isoformat(), "julian_day": round(jd, 8), "birth_location": {"latitude": latitude, "longitude": longitude}, "house_system": "Whole Sign", **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation failed: {str(e)}")

@app.get("/api/sidereal-test")
def sidereal_test(datetime_utc: str):
    try:
        dt = parse_utc_datetime(datetime_utc)
        result = calculate_kundali(julian_day(dt), 0.0, 0.0)
        return {"status": "success", "engine": "Swiss Ephemeris", "ephemeris": "Moshier", "zodiac": "Sidereal", "ayanamsa": "Standard Lahiri", "datetime_utc": dt.isoformat(), **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calculation failed: {str(e)}")
