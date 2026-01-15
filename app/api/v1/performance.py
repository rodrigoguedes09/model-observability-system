"""API endpoints for performance monitoring."""

from datetime import datetime, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.schemas import (
    PerformanceMetricResponse,
    ErrorResponse,
)
from app.services.performance_monitor import PerformanceMonitor
from app.services.alerting import AlertingService
from app.cache.redis_client import redis_client
from app.config import settings

router = APIRouter()


@router.get(
    "/performance/{model_id}",
    response_model=PerformanceMetricResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_performance_metrics(
    model_id: str,
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    """
    Get current performance metrics for a model.
    
    Calculates accuracy, precision, recall, and other metrics
    based on predictions with ground truth labels.
    """
    # Check cache
    cache_key = f"performance:{model_id}:{window_hours}"
    cached_result = await redis_client.get(cache_key)

    if cached_result:
        return PerformanceMetricResponse(**cached_result)

    # Calculate performance
    monitor = PerformanceMonitor(db)
    window_end = datetime.utcnow()
    window_start = window_end - timedelta(hours=window_hours)

    metrics = monitor.calculate_metrics(model_id, window_start, window_end)

    if not metrics:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Insufficient data with ground truth for model '{model_id}'. "
            f"Required: {settings.min_samples_for_eval} samples.",
        )

    sample_count = metrics.pop("sample_count", 0)

    response = PerformanceMetricResponse(
        model_id=model_id,
        window_start=window_start,
        window_end=window_end,
        metrics=metrics,
        sample_count=sample_count,
        timestamp=datetime.utcnow(),
    )

    # Store metrics in database
    monitor.store_metrics(model_id, window_start, window_end, {**metrics, "sample_count": sample_count})

    # Cache result
    await redis_client.set(
        cache_key,
        response.model_dump(),
        ttl=settings.cache_ttl_hourly,
    )

    return response


@router.get(
    "/performance/{model_id}/trends",
    response_model=List[dict],
)
async def get_performance_trends(
    model_id: str,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """
    Get performance trends over time.
    
    Returns historical performance metrics for trend analysis
    and degradation detection.
    """
    monitor = PerformanceMonitor(db)
    trends = monitor.get_performance_trends(model_id, days)

    if not trends:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No performance history found for model '{model_id}'",
        )

    return trends


@router.post(
    "/performance/{model_id}/check-degradation",
    response_model=dict,
)
async def check_performance_degradation(
    model_id: str,
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    """
    Check for performance degradation.
    
    Compares current performance against historical baseline
    and triggers alerts if significant degradation is detected.
    """
    monitor = PerformanceMonitor(db)
    result = monitor.detect_performance_degradation(model_id, window_hours)

    if not result:
        return {
            "model_id": model_id,
            "is_degraded": False,
            "message": "Insufficient data for degradation detection",
        }

    is_degraded, details = result

    # Create alert if degradation detected
    if is_degraded:
        alerting_service = AlertingService(db)
        alerting_service.create_performance_alert(model_id, details)

    return {
        "model_id": model_id,
        "is_degraded": is_degraded,
        "details": details,
        "timestamp": datetime.utcnow(),
    }
