"""
FastAPI application entry point for ML Observability System.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.config import settings
from app.db.session import init_db, close_db
from app.cache.redis_client import redis_client
from app.api.v1 import predictions, baselines, drift, performance, alerts, health


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    init_db()
    await redis_client.connect()
    print("✓ Database initialized")
    print("✓ Redis connected")
    
    yield
    
    # Shutdown
    await redis_client.disconnect()
    close_db()
    print("✓ Connections closed")


# Create FastAPI app
app = FastAPI(
    title="ML Observability System",
    description="Production-grade model monitoring and drift detection platform",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Prometheus metrics endpoint
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)

# Include API routers
app.include_router(predictions.router, prefix="/api/v1", tags=["Predictions"])
app.include_router(baselines.router, prefix="/api/v1", tags=["Baselines"])
app.include_router(drift.router, prefix="/api/v1", tags=["Drift Detection"])
app.include_router(performance.router, prefix="/api/v1", tags=["Performance"])
app.include_router(alerts.router, prefix="/api/v1", tags=["Alerts"])
app.include_router(health.router, tags=["Health"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "ML Observability System",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=True,
        log_level=settings.log_level.lower(),
    )
