

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime, timezone
import swisseph as swe
import threading
import math

app = FastAPI(
    title="ASTRAVA",
    description="Vedic Astrology Backend",
    version="1.2.0"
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

# Swiss Ephemeris shared-state protection
swe_lock = threading.Lock()

# Standard Lahiri ayanamsa
SIDEREAL_MODE = swe.SIDM_LAHIRI

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer",
    "Leo", "Virgo", "Libra", "Scorpio",
    "Sagittarius", "Capricorn", "Aquarius", "Pisces"
]


def parse_utc_datetime(value):
    try:
        birth_time = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if birth_time.tzinfo is None:
            raise ValueError(
                "Timezone is required. Provide UTC time."
            )

        return birth_time.astimezone(timezone.utc)

    except ValueError as error:
        raise ValueError(str(error))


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


def format_position(longitude, latitude):
    longitude = longitude % 360

    sign_index = int(longitude // 30)
    degree_in_sign = longitude % 30

    return {
        "longitude_degrees": round(longitude, 8),
        "latitude_degrees": round(latitude, 8),
        "sign": SIGNS[sign_index],
        "degree_in_sign": round(degree_in_sign, 8)
    }


def calculate_planet(jd, planet, flags):
    values, returned_flags = swe.calc_ut(
        jd,
        planet,
        flags
    )

    return values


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
        "backend": "ASTRAVA API",
        "version": "1.2.0"
    }


@app.get("/api/status")
def api_status():
    return {
        "message": "ASTRAVA API is working",
        "ephemeris_engine": "Swiss Ephemeris",
        "ayanamsa": "Standard Lahiri",
        "kundali_engine": "Planetary calculation testing",
        "medical_astrology": "Coming soon"
    }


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

            planets = {
                "Sun": swe.SUN,
                "Moon": swe.MOON,
                "Mercury": swe.MERCURY,
                "Venus": swe.VENUS,
                "Mars": swe.MARS,
                "Jupiter": swe.JUPITER,
                "Saturn": swe.SATURN
            }

            results = {}

            for name, planet_id in planets.items():
                values = calculate_planet(
                    jd, planet_id, flags
                )

                results[name] = format_position(
                    values[0], values[1]
                )

            # Mean and True lunar nodes
            mean_node = calculate_planet(
                jd, swe.MEAN_NODE, flags
            )

            true_node = calculate_planet(
                jd, swe.TRUE_NODE, flags
            )

            results["Rahu_Mean"] = format_position(
                mean_node[0], mean_node[1]
            )

            results["Ketu_Mean"] = format_position(
                mean_node[0] + 180,
                -mean_node[1]
            )

            results["Rahu_True"] = format_position(
                true_node[0], true_node[1]
            )

            results["Ketu_True"] = format_position(
                true_node[0] + 180,
                -true_node[1]
            )

        return {
            "status": "success",
            "engine": "Swiss Ephemeris",
            "ephemeris": "Moshier",
            "zodiac": "Sidereal",
            "ayanamsa": "Standard Lahiri",
            "ayanamsa_degrees": round(
                ayanamsa, 8
            ),
            "datetime_utc": birth_time.isoformat(),
            "julian_day": round(jd, 8),
            "planetary_positions": results,
            "node_note": (
                "Both mean and true lunar nodes are returned. "
                "Final chart convention is not selected yet."
            ),
            "calculation_note": (
                "Planetary positions only. Ascendant, "
                "houses and divisional charts are not "
                "implemented yet."
            )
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
