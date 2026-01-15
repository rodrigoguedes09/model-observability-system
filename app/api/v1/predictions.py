"""API endpoints for prediction logging."""

from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.database import Prediction
from app.models.schemas import (
    PredictionLogRequest,
    BatchPredictionLogRequest,
    PredictionLogResponse,
    BatchPredictionLogResponse,
    GroundTruthUpdateRequest,
    ErrorResponse,
)
from app.cache.redis_client import redis_client
from app.config import settings

router = APIRouter()


@router.post(
    "/predictions",
    response_model=PredictionLogResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def log_prediction(
    request: PredictionLogRequest,
    db: Session = Depends(get_db),
):
    """
    Log a single prediction from a model.
    
    This endpoint receives prediction data from production models and stores it
    for drift detection and performance monitoring.
    """
    try:
        # Create prediction record
        prediction = Prediction(
            model_id=request.model_id,
            timestamp=request.timestamp or datetime.utcnow(),
            features=request.features,
            prediction=request.prediction,
            ground_truth=request.ground_truth,
            ground_truth_timestamp=datetime.utcnow() if request.ground_truth else None,
            created_at=datetime.utcnow(),
        )

        db.add(prediction)
        db.commit()
        db.refresh(prediction)

        # Increment prediction counter in Redis
        cache_key = f"prediction_count:{request.model_id}:{datetime.utcnow().strftime('%Y%m%d%H')}"
        await redis_client.increment(cache_key)

        # Invalidate drift cache for this model
        await redis_client.delete(f"drift_status:{request.model_id}")

        return PredictionLogResponse(
            id=prediction.id,
            model_id=prediction.model_id,
            timestamp=prediction.timestamp,
            created_at=prediction.created_at,
            message="Prediction logged successfully",
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to log prediction: {str(e)}",
        )


@router.post(
    "/predictions/batch",
    response_model=BatchPredictionLogResponse,
    status_code=status.HTTP_201_CREATED,
)
async def log_predictions_batch(
    request: BatchPredictionLogRequest,
    db: Session = Depends(get_db),
):
    """
    Log multiple predictions in a single request.
    
    Efficient bulk logging for high-throughput scenarios.
    """
    prediction_ids = []
    failed_count = 0

    try:
        for pred_request in request.predictions:
            try:
                prediction = Prediction(
                    model_id=pred_request.model_id,
                    timestamp=pred_request.timestamp or datetime.utcnow(),
                    features=pred_request.features,
                    prediction=pred_request.prediction,
                    ground_truth=pred_request.ground_truth,
                    ground_truth_timestamp=datetime.utcnow()
                    if pred_request.ground_truth
                    else None,
                    created_at=datetime.utcnow(),
                )

                db.add(prediction)
                db.flush()  # Get ID without committing
                prediction_ids.append(prediction.id)

            except Exception as e:
                failed_count += 1
                print(f"Failed to log prediction: {e}")

        db.commit()

        return BatchPredictionLogResponse(
            logged_count=len(prediction_ids),
            failed_count=failed_count,
            prediction_ids=prediction_ids,
            message=f"Successfully logged {len(prediction_ids)} predictions",
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch logging failed: {str(e)}",
        )


@router.patch(
    "/predictions/{prediction_id}/ground-truth",
    response_model=PredictionLogResponse,
)
async def update_ground_truth(
    prediction_id: int,
    request: GroundTruthUpdateRequest,
    db: Session = Depends(get_db),
):
    """
    Update ground truth for a prediction.
    
    Use this endpoint when ground truth labels become available after
    the initial prediction (e.g., delayed feedback scenarios).
    """
    prediction = db.query(Prediction).filter(Prediction.id == prediction_id).first()

    if not prediction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction with ID {prediction_id} not found",
        )

    try:
        prediction.ground_truth = request.ground_truth
        prediction.ground_truth_timestamp = datetime.utcnow()

        db.commit()
        db.refresh(prediction)

        # Invalidate performance cache
        await redis_client.delete(f"performance:{prediction.model_id}")

        return PredictionLogResponse(
            id=prediction.id,
            model_id=prediction.model_id,
            timestamp=prediction.timestamp,
            created_at=prediction.created_at,
            message="Ground truth updated successfully",
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update ground truth: {str(e)}",
        )


@router.get("/predictions/{model_id}/count")
async def get_prediction_count(
    model_id: str,
    db: Session = Depends(get_db),
):
    """Get total prediction count for a model."""
    count = db.query(Prediction).filter(Prediction.model_id == model_id).count()

    return {
        "model_id": model_id,
        "total_predictions": count,
        "timestamp": datetime.utcnow(),
    }
