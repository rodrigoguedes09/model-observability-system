"""API endpoints for drift detection."""

from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.db.session import get_db
from app.models.database import Baseline, Prediction, DriftResult
from app.models.schemas import (
    DriftStatusResponse,
    FeatureDriftResult,
    TestType,
    DriftSeverity,
    ErrorResponse,
)
from app.services.drift_detection import (
    KolmogorovSmirnovTest,
    PopulationStabilityIndex,
    ChiSquareTest,
)
from app.services.alerting import AlertingService
from app.cache.redis_client import redis_client
from app.config import settings

router = APIRouter()


@router.get(
    "/drift/{model_id}",
    response_model=DriftStatusResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_drift_status(
    model_id: str,
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    """
    Get current drift status for a model.
    
    Compares recent predictions (within window_hours) against the baseline
    distribution to detect data drift.
    """
    # Check cache first
    cache_key = f"drift_status:{model_id}:{window_hours}"
    cached_result = await redis_client.get(cache_key)

    if cached_result:
        return DriftStatusResponse(**cached_result)

    # Get baseline
    baseline = (
        db.query(Baseline)
        .filter(Baseline.model_id == model_id, Baseline.is_active == True)
        .first()
    )

    if not baseline:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active baseline found for model '{model_id}'",
        )

    # Get recent predictions
    window_start = datetime.utcnow() - timedelta(hours=window_hours)
    predictions = (
        db.query(Prediction)
        .filter(
            and_(
                Prediction.model_id == model_id,
                Prediction.timestamp >= window_start,
            )
        )
        .all()
    )

    if len(predictions) < settings.min_samples_for_drift_check:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient data for drift detection. "
            f"Required: {settings.min_samples_for_drift_check}, "
            f"Available: {len(predictions)}",
        )

    # Perform drift detection
    drift_results = await _perform_drift_detection(
        baseline=baseline,
        predictions=predictions,
        window_start=window_start,
        window_end=datetime.utcnow(),
        db=db,
    )

    # Check if any features drifted
    has_drift = any(result.is_drifted for result in drift_results)

    # Create alerts for drifted features
    if has_drift:
        alerting_service = AlertingService(db)
        for result in drift_results:
            if result.is_drifted and result.drift_severity in ["moderate", "high"]:
                alerting_service.create_drift_alert(
                    model_id=model_id,
                    feature_name=result.feature_name,
                    drift_result={
                        "test_type": result.test_type.value,
                        "statistic": result.statistic,
                        "p_value": result.p_value,
                        "psi_value": result.psi_value,
                        "drift_severity": result.drift_severity.value,
                        "sample_size": result.sample_size,
                    },
                )

    response = DriftStatusResponse(
        model_id=model_id,
        timestamp=datetime.utcnow(),
        has_drift=has_drift,
        features=drift_results,
        alerts=[],
    )

    # Cache result
    await redis_client.set(
        cache_key,
        response.model_dump(),
        ttl=settings.cache_ttl_realtime,
    )

    return response


@router.post(
    "/drift/{model_id}/check",
    response_model=DriftStatusResponse,
)
async def trigger_drift_check(
    model_id: str,
    window_hours: int = Query(default=24, ge=1, le=168),
    db: Session = Depends(get_db),
):
    """
    Manually trigger drift detection.
    
    Forces drift check and bypasses cache.
    """
    # Invalidate cache
    await redis_client.delete_pattern(f"drift_status:{model_id}:*")

    # Perform drift detection
    return await get_drift_status(model_id, window_hours, db)


@router.get(
    "/drift/{model_id}/history",
    response_model=List[FeatureDriftResult],
)
async def get_drift_history(
    model_id: str,
    feature_name: Optional[str] = None,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """
    Get historical drift detection results.
    
    Returns time-series of drift metrics for trend analysis.
    """
    start_date = datetime.utcnow() - timedelta(days=days)

    query = db.query(DriftResult).filter(
        and_(
            DriftResult.model_id == model_id,
            DriftResult.timestamp >= start_date,
        )
    )

    if feature_name:
        query = query.filter(DriftResult.feature_name == feature_name)

    results = query.order_by(DriftResult.timestamp.desc()).all()

    return [
        FeatureDriftResult(
            feature_name=r.feature_name,
            test_type=TestType(r.test_type),
            statistic=r.statistic,
            p_value=r.p_value,
            psi_value=r.psi_value,
            is_drifted=r.is_drifted,
            drift_severity=DriftSeverity(r.drift_severity),
            sample_size=r.sample_size,
            window_start=r.window_start,
            window_end=r.window_end,
        )
        for r in results
    ]


async def _perform_drift_detection(
    baseline: Baseline,
    predictions: List[Prediction],
    window_start: datetime,
    window_end: datetime,
    db: Session,
) -> List[FeatureDriftResult]:
    """Perform drift detection for all features."""
    drift_results = []

    # Initialize detectors
    ks_test = KolmogorovSmirnovTest(threshold=settings.ks_test_threshold)
    psi_calc = PopulationStabilityIndex(
        moderate_threshold=settings.psi_threshold_moderate,
        high_threshold=settings.psi_threshold_high,
    )
    chi_square = ChiSquareTest(threshold=settings.chi_square_threshold)

    # Extract production features
    production_features = {}
    for pred in predictions:
        for feature_name, feature_value in pred.features.items():
            if feature_name not in production_features:
                production_features[feature_name] = []
            production_features[feature_name].append(feature_value)

    # Check each feature
    for feature_name, feature_stats in baseline.feature_stats.items():
        if feature_name not in production_features:
            continue

        production_data = production_features[feature_name]
        feature_type = feature_stats.get("type")

        # Perform appropriate test based on feature type
        if feature_type == "numerical":
            # KS Test
            baseline_samples = feature_stats.get("sample_data", [])
            if baseline_samples and len(baseline_samples) > 0:
                result = ks_test.detect_drift(baseline_samples, production_data)

                drift_results.append(
                    FeatureDriftResult(
                        feature_name=feature_name,
                        test_type=TestType.KS_TEST,
                        statistic=result.statistic,
                        p_value=result.p_value,
                        psi_value=None,
                        is_drifted=result.is_drifted,
                        drift_severity=DriftSeverity(result.severity),
                        sample_size=len(production_data),
                        window_start=window_start,
                        window_end=window_end,
                    )
                )

                # Store result in database
                _store_drift_result(
                    db,
                    baseline.model_id,
                    feature_name,
                    "ks_test",
                    result,
                    len(production_data),
                    window_start,
                    window_end,
                )

            # PSI for numerical
            psi_result = psi_calc.detect_drift_numerical(baseline_samples, production_data)
            
            drift_results.append(
                FeatureDriftResult(
                    feature_name=feature_name,
                    test_type=TestType.PSI,
                    statistic=psi_result.statistic,
                    p_value=None,
                    psi_value=psi_result.psi_value,
                    is_drifted=psi_result.is_drifted,
                    drift_severity=DriftSeverity(psi_result.severity),
                    sample_size=len(production_data),
                    window_start=window_start,
                    window_end=window_end,
                )
            )

            _store_drift_result(
                db,
                baseline.model_id,
                feature_name,
                "psi",
                psi_result,
                len(production_data),
                window_start,
                window_end,
            )

        elif feature_type == "categorical":
            # Calculate production distribution
            from collections import Counter

            prod_counts = Counter(production_data)
            total = sum(prod_counts.values())
            prod_distribution = {k: v / total for k, v in prod_counts.items()}

            # PSI for categorical
            baseline_dist = feature_stats.get("categories", {})
            psi_result = psi_calc.detect_drift_categorical(
                baseline_dist, prod_distribution
            )

            drift_results.append(
                FeatureDriftResult(
                    feature_name=feature_name,
                    test_type=TestType.PSI,
                    statistic=psi_result.statistic,
                    p_value=None,
                    psi_value=psi_result.psi_value,
                    is_drifted=psi_result.is_drifted,
                    drift_severity=DriftSeverity(psi_result.severity),
                    sample_size=len(production_data),
                    window_start=window_start,
                    window_end=window_end,
                )
            )

            _store_drift_result(
                db,
                baseline.model_id,
                feature_name,
                "psi",
                psi_result,
                len(production_data),
                window_start,
                window_end,
            )

    return drift_results


def _store_drift_result(
    db: Session,
    model_id: str,
    feature_name: str,
    test_type: str,
    result,
    sample_size: int,
    window_start: datetime,
    window_end: datetime,
):
    """Store drift detection result in database."""
    drift_record = DriftResult(
        model_id=model_id,
        feature_name=feature_name,
        test_type=test_type,
        statistic=result.statistic,
        p_value=result.p_value,
        psi_value=result.psi_value,
        is_drifted=result.is_drifted,
        drift_severity=result.severity,
        sample_size=sample_size,
        window_start=window_start,
        window_end=window_end,
        timestamp=datetime.utcnow(),
        metadata=result.metadata,
    )

    db.add(drift_record)
    db.commit()
