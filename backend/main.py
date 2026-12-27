
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone
import swisseph as swe
import threading
import math

app = FastAPI(
    title="ASTRAVA",
    description="Vedic Astrology Backend"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://shiksha-codes-dev.github.io",
        "http://127.0.0.1:8158",
        "http://localhost:8158"
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"]
)

swe_lock = threading.Lock()

SIDEREAL_MODE = swe.SIDM_LAHIRI

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer",
    "Leo", "Virgo", "Libra", "Scorpio",
    "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]

PLANETS = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mercury": swe.MERCURY,
    "Venus": swe.VENUS,
    "Mars": swe.MARS,
    "Jupiter": swe.JUPITER,
    "Saturn": swe.SATURN
}


def parse_utc_datetime(value):
    birth_time = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if birth_time.tzinfo is None:
        raise ValueError(
            "Timezone is required. Provide UTC time."
        )

    return birth_time.astimezone(timezone.utc)


def get_julian_day(dt):
    decimal_hour = (
        dt.hour
        + dt.minute / 60
        + dt.second / 3600
        + dt.microsecond / 3600000000
    )

    return swe.julday(
        dt.year,
        dt.month,
        dt.day,
        decimal_hour,
        swe.GREG_CAL
    )


def format_position(longitude, latitude=0):
    longitude %= 360

    sign_index = int(longitude // 30)
    degree = longitude % 30

    return {
        "longitude_degrees": round(longitude, 8),
        "latitude_degrees": round(latitude, 8),
        "sign": SIGNS[sign_index],
        "degree_in_sign": round(degree, 8)
    }


def calculate_planet(jd, planet, flags):
    values, returned_flags = swe.calc_ut(
        jd, planet, flags
    )
    return values


def calculate_kundali(jd, latitude, longitude):
    with swe_lock:
        swe.set_sid_mode(SIDEREAL_MODE, 0, 0)

        flags = (
            swe.FLG_MOSEPH
            | swe.FLG_SIDEREAL
            | swe.FLG_SPEED
        )

        ayanamsa = swe.get_ayanamsa_ut(jd)

        # Calculate sidereal Ascendant and Whole Sign houses
        cusps, ascmc = swe.houses_ex(
            jd,
            latitude,
            longitude,
            b'W',
            swe.FLG_SIDEREAL
        )

        ascendant_longitude = ascmc[0] % 360
        ascendant_sign_index = int(
            ascendant_longitude // 30
        )

        ascendant = format_position(
            ascendant_longitude
        )

        # Calculate planets
        positions = {}

        for name, planet_id in PLANETS.items():
            values = calculate_planet(
                jd, planet_id, flags
            )

            positions[name] = format_position(
                values[0], values[1]
            )

        # True Rahu and Ketu
        true_node = calculate_planet(
            jd, swe.TRUE_NODE, flags
        )

        rahu_longitude = true_node[0] % 360
        ketu_longitude = (rahu_longitude + 180) % 360

        positions["Rahu"] = format_position(
            rahu_longitude, true_node[1]
        )

        positions["Ketu"] = format_position(
            ketu_longitude, -true_node[1]
        )

        # Assign planetary houses
        for name, position in positions.items():
            planet_sign_index = int(
                position["longitude_degrees"] // 30
            )

            house_number = (
                (planet_sign_index - ascendant_sign_index)
                % 12
            ) + 1

            position["house"] = house_number

        # Create 12 Whole Sign houses
        houses = []

        for i in range(12):
            sign_index = (
                ascendant_sign_index + i
            ) % 12

            house_number = i + 1

            houses.append({
                "house": house_number,
                "sign": SIGNS[sign_index],
                "start_degree": 0,
                "end_degree": 30,
                "planets": [
                    name
                    for name, position in positions.items()
                    if position["house"] == house_number
                ]
            })

        return {
            "ayanamsa_degrees": round(ayanamsa, 8),
            "ascendant": ascendant,
            "houses": houses,
            "planetary_positions": positions
        }


@app.get("/")
def home():
    return {
        "status": "success",
        "message": "Welcome to ASTRAVA"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "backend": "ASTRAVA API"
    }


@app.get("/api/status")
def api_status():
    return {
        "message": "ASTRAVA API is working",
        "ephemeris_engine": "Swiss Ephemeris",
        "ephemeris": "Moshier",
        "ayanamsa": "Standard Lahiri",
        "kundali_engine": "Lagna and Whole Sign houses enabled",
        "medical_astrology": "Coming soon"
    }


@app.get("/api/kundali")
def kundali(
    datetime_utc: str,
    latitude: float,
    longitude: float
):
    try:
        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

        birth_time = parse_utc_datetime(datetime_utc)
        jd = get_julian_day(birth_time)

        results = calculate_kundali(
            jd, latitude, longitude
        )

        return {
            "status": "success",
            "engine": "Swiss Ephemeris",
            "ephemeris": "Moshier",
            "zodiac": "Sidereal",
            "ayanamsa": "Standard Lahiri",
            "datetime_utc": birth_time.isoformat(),
            "julian_day": round(jd, 8),
            "birth_location": {
                "latitude": latitude,
                "longitude": longitude
            },
            "house_system": "Whole Sign",
            **results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Calculation failed: {str(error)}"
        )


@app.get("/api/sidereal-test")
def sidereal_test(datetime_utc: str):
    try:
        birth_time = parse_utc_datetime(datetime_utc)
        jd = get_julian_day(birth_time)

        with swe_lock:
            swe.set_sid_mode(SIDEREAL_MODE, 0, 0)

            ayanamsa = swe.get_ayanamsa_ut(jd)

            flags = (
                swe.FLG_MOSEPH
                | swe.FLG_SIDEREAL
                | swe.FLG_SPEED
            )

            results = {}

            for name, planet_id in PLANETS.items():
                values = calculate_planet(
                    jd, planet_id, flags
                )

                results[name] = format_position(
                    values[0], values[1]
                )

            true_node = calculate_planet(
                jd, swe.TRUE_NODE, flags
            )

            results["Rahu"] = format_position(
                true_node[0], true_node[1]
            )

            results["Ketu"] = format_position(
                true_node[0] + 180,
                -true_node[1]
            )

        return {
            "status": "success",
            "engine": "Swiss Ephemeris",
            "ephemeris": "Moshier",
            "zodiac": "Sidereal",
            "ayanamsa": "Standard Lahiri",
            "ayanamsa_degrees": round(ayanamsa, 8),
            "datetime_utc": birth_time.isoformat(),
            "julian_day": round(jd, 8),
            "planetary_positions": results
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Calculation failed: {str(error)}"
        )
