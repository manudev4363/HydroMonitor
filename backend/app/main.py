
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import stations, observations, health

app = FastAPI(
    title="HydroMonitor API",
    description="API de supervision hydrologique",
    version="1.0.0"
)

origins = [
    "http://localhost:5173",
    "https://hydromonitor-43-frontend.onrender.com",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    stations.router,
    prefix="/api/v1"
)

app.include_router(
    observations.router,
    prefix="/api/v1"
)

app.include_router(
    health.router,
    prefix="/api/v1"
)


@app.get("/")
async def root():
    return {
        "application": "HydroMonitor",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy"
    }
