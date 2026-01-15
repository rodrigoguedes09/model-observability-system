"""API endpoints for baseline management."""

from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.database import Baseline
from app.models.schemas import (
    BaselineRequest,
    BaselineResponse,
    ErrorResponse,
)
from app.cache.redis_client import redis_client

router = APIRouter()


@router.post(
    "/baselines",
    response_model=BaselineResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def register_baseline(
    request: BaselineRequest,
    db: Session = Depends(get_db),
):
    """
    Register or update baseline distribution for a model.
    
    Baselines are used as reference distributions for drift detection.
    Typically represents the training data distribution.
    """
    try:
        # Check if baseline exists
        existing_baseline = (
            db.query(Baseline)
            .filter(Baseline.model_id == request.model_id)
            .first()
        )

        # Convert features to storable format
        feature_stats = {}
        for feature_name, feature_data in request.features.items():
            feature_stats[feature_name] = feature_data.model_dump()

        if existing_baseline:
            # Update existing baseline
            existing_baseline.version = request.version
            existing_baseline.feature_stats = feature_stats
            existing_baseline.updated_at = datetime.utcnow()
            baseline = existing_baseline
        else:
            # Create new baseline
            baseline = Baseline(
                model_id=request.model_id,
                version=request.version,
                feature_stats=feature_stats,
                is_active=True,
                created_at=datetime.utcnow(),
            )
            db.add(baseline)

        db.commit()
        db.refresh(baseline)

        # Cache baseline in Redis
        cache_key = f"baseline:{request.model_id}"
        await redis_client.set(
            cache_key,
            {
                "version": baseline.version,
                "feature_stats": baseline.feature_stats,
                "updated_at": baseline.updated_at.isoformat(),
            },
            ttl=86400,  # 24 hours
        )

        return BaselineResponse(
            model_id=baseline.model_id,
            version=baseline.version,
            feature_count=len(feature_stats),
            created_at=baseline.created_at,
            updated_at=baseline.updated_at,
            is_active=baseline.is_active,
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to register baseline: {str(e)}",
        )


@router.get(
    "/baselines/{model_id}",
    response_model=dict,
    responses={404: {"model": ErrorResponse}},
)
async def get_baseline(
    model_id: str,
    db: Session = Depends(get_db),
):
    """
    Get current baseline for a model.
    
    Returns the active baseline distribution statistics.
    """
    # Try cache first
    cache_key = f"baseline:{model_id}"
    cached_baseline = await redis_client.get(cache_key)

    if cached_baseline:
        return {
            "model_id": model_id,
            "source": "cache",
            **cached_baseline,
        }

    # Query database
    baseline = (
        db.query(Baseline)
        .filter(Baseline.model_id == model_id, Baseline.is_active == True)
        .first()
    )

    if not baseline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No baseline found for model '{model_id}'",
        )

    response_data = {
        "model_id": baseline.model_id,
        "version": baseline.version,
        "feature_stats": baseline.feature_stats,
        "created_at": baseline.created_at.isoformat(),
        "updated_at": baseline.updated_at.isoformat(),
        "source": "database",
    }

    # Cache for future requests
    await redis_client.set(cache_key, response_data, ttl=86400)

    return response_data


@router.delete(
    "/baselines/{model_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deactivate_baseline(
    model_id: str,
    db: Session = Depends(get_db),
):
    """
    Deactivate baseline for a model.
    
    Use this when the baseline is no longer relevant (e.g., model retrained).
    """
    baseline = (
        db.query(Baseline)
        .filter(Baseline.model_id == model_id)
        .first()
    )

    if not baseline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No baseline found for model '{model_id}'",
        )

    try:
        baseline.is_active = False
        baseline.updated_at = datetime.utcnow()
        db.commit()

        # Clear cache
        await redis_client.delete(f"baseline:{model_id}")

        return None

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to deactivate baseline: {str(e)}",
        )
