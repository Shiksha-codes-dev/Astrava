
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from skyfield.api import load
from datetime import datetime, timezone

app = FastAPI(
    title="ASTRAVA",
    description="Vedic Astrology Backend",
    version="1.1.0"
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

# Load ephemeris only when first requested
ephemeris = None
timescale = None


def get_ephemeris():
    global ephemeris, timescale

    if ephemeris is None:
        timescale = load.timescale()
        ephemeris = load("de421.bsp")

    return ephemeris, timescale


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
        "version": "1.1.0"
    }


@app.get("/api/status")
def api_status():
    return {
        "message": "ASTRAVA API is working",
        "ephemeris_engine": "Skyfield",
        "kundali_engine": "Under testing",
        "medical_astrology": "Coming soon"
    }


@app.get("/api/engine-test")
def engine_test(datetime_utc: str):
    try:
        birth_time = datetime.fromisoformat(
            datetime_utc.replace("Z", "+00:00")
        )

        if birth_time.tzinfo is None:
            raise ValueError("Timezone is required. Use UTC.")

        birth_time = birth_time.astimezone(timezone.utc)

        eph, ts = get_ephemeris()
        t = ts.from_datetime(birth_time)

        earth = eph["earth"]

        planets = {
            "Sun": eph["sun"],
            "Moon": eph["moon"],
            "Mercury": eph["mercury"],
            "Venus": eph["venus"],
            "Mars": eph["mars barycenter"],
            "Jupiter": eph["jupiter barycenter"],
            "Saturn": eph["saturn barycenter"]
        }

        results = {}

        for name, planet in planets.items():
            apparent = earth.at(t).observe(planet).apparent()
            latitude, longitude, distance = (
                apparent.ecliptic_latlon()
            )

            results[name] = {
                "longitude_degrees": round(
                    longitude.degrees % 360, 6
                ),
                "latitude_degrees": round(
                    latitude.degrees, 6
                )
            }

        return {
            "status": "success",
            "engine": "Skyfield DE421",
            "zodiac": "Tropical",
            "calculation": "Geocentric apparent positions",
            "warning": (
                "Testing only. Lahiri Ayanamsa, "
                "sidereal positions and Lagna are not implemented."
            ),
            "datetime_utc": birth_time.isoformat(),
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
            detail=f"Ephemeris test failed: {str(error)}"
        )
