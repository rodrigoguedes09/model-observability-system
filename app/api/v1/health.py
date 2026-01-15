"""Health check and system status endpoints."""

from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.cache.redis_client import redis_client
from app.models.schemas import HealthCheckResponse

router = APIRouter()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check(db: Session = Depends(get_db)):
    """
    Health check endpoint.
    
    Verifies connectivity to database and Redis.
    """
    # Check database
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    # Check Redis
    redis_status = "healthy"
    try:
        redis_healthy = await redis_client.ping()
        if not redis_healthy:
            redis_status = "unhealthy: connection failed"
    except Exception as e:
        redis_status = f"unhealthy: {str(e)}"

    # Overall status
    overall_status = (
        "healthy"
        if db_status == "healthy" and redis_status == "healthy"
        else "degraded"
    )

    return HealthCheckResponse(
        status=overall_status,
        timestamp=datetime.utcnow(),
        database=db_status,
        redis=redis_status,
        version="1.0.0",
    )


@router.get("/health/live")
async def liveness_probe():
    """
    Kubernetes liveness probe.
    
    Returns 200 if application is running.
    """
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness_probe(db: Session = Depends(get_db)):
    """
    Kubernetes readiness probe.
    
    Returns 200 if application is ready to serve traffic.
    """
    try:
        # Quick database check
        db.execute(text("SELECT 1"))
        
        # Quick Redis check
        redis_ready = await redis_client.ping()
        
        if redis_ready:
            return {"status": "ready"}
        else:
            return {"status": "not ready", "reason": "Redis unavailable"}, 503
            
    except Exception as e:
        return {"status": "not ready", "reason": str(e)}, 503
