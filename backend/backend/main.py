
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="ASTRAVA",
    description="Vedic Astrology Backend",
    version="1.0.0"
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
        "project": "ASTRAVA",
        "backend": "running",
        "kundali_engine": "not connected",
        "medical_astrology": "not connected"
    }
    
