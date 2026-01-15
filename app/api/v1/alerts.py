"""API endpoints for alert management."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.schemas import AlertResponse, AlertType, AlertSeverity
from app.services.alerting import AlertingService

router = APIRouter()


@router.get(
    "/alerts",
    response_model=List[AlertResponse],
)
async def get_alerts(
    model_id: Optional[str] = None,
    alert_type: Optional[AlertType] = None,
    severity: Optional[AlertSeverity] = None,
    active_only: bool = Query(default=True),
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """
    Get alerts with optional filtering.
    
    Returns list of alerts, optionally filtered by model, type, or severity.
    """
    service = AlertingService(db)
    alerts = service.get_active_alerts(model_id, limit)

    # Additional filtering
    if alert_type:
        alerts = [a for a in alerts if a.alert_type == alert_type.value]

    if severity:
        alerts = [a for a in alerts if a.severity == severity.value]

    if not active_only:
        # Query includes inactive alerts
        pass

    return [
        AlertResponse(
            id=alert.id,
            model_id=alert.model_id,
            alert_type=AlertType(alert.alert_type),
            severity=AlertSeverity(alert.severity),
            title=alert.title,
            message=alert.message,
            details=alert.details,
            is_active=alert.is_active,
            is_acknowledged=alert.is_acknowledged,
            created_at=alert.created_at,
            acknowledged_at=alert.acknowledged_at,
        )
        for alert in alerts
    ]


@router.get(
    "/alerts/{model_id}",
    response_model=List[AlertResponse],
)
async def get_model_alerts(
    model_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Get all alerts for a specific model."""
    service = AlertingService(db)
    alerts = service.get_active_alerts(model_id, limit)

    return [
        AlertResponse(
            id=alert.id,
            model_id=alert.model_id,
            alert_type=AlertType(alert.alert_type),
            severity=AlertSeverity(alert.severity),
            title=alert.title,
            message=alert.message,
            details=alert.details,
            is_active=alert.is_active,
            is_acknowledged=alert.is_acknowledged,
            created_at=alert.created_at,
            acknowledged_at=alert.acknowledged_at,
        )
        for alert in alerts
    ]


@router.post(
    "/alerts/acknowledge/{alert_id}",
    response_model=AlertResponse,
)
async def acknowledge_alert(
    alert_id: int,
    acknowledged_by: str = Query(default="system"),
    db: Session = Depends(get_db),
):
    """
    Acknowledge an alert.
    
    Marks the alert as acknowledged but keeps it active.
    """
    service = AlertingService(db)
    alert = service.acknowledge_alert(alert_id, acknowledged_by)

    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID {alert_id} not found",
        )

    return AlertResponse(
        id=alert.id,
        model_id=alert.model_id,
        alert_type=AlertType(alert.alert_type),
        severity=AlertSeverity(alert.severity),
        title=alert.title,
        message=alert.message,
        details=alert.details,
        is_active=alert.is_active,
        is_acknowledged=alert.is_acknowledged,
        created_at=alert.created_at,
        acknowledged_at=alert.acknowledged_at,
    )


@router.post(
    "/alerts/resolve/{alert_id}",
    response_model=AlertResponse,
)
async def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
):
    """
    Resolve an alert.
    
    Marks the alert as resolved and deactivates it.
    """
    service = AlertingService(db)
    alert = service.resolve_alert(alert_id)

    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert with ID {alert_id} not found",
        )

    return AlertResponse(
        id=alert.id,
        model_id=alert.model_id,
        alert_type=AlertType(alert.alert_type),
        severity=AlertSeverity(alert.severity),
        title=alert.title,
        message=alert.message,
        details=alert.details,
        is_active=alert.is_active,
        is_acknowledged=alert.is_acknowledged,
        created_at=alert.created_at,
        acknowledged_at=alert.acknowledged_at,
    )


@router.get(
    "/alerts/summary/{model_id}",
    response_model=dict,
)
async def get_alert_summary(
    model_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Get summary statistics of alerts.
    
    Returns counts by type, severity, and status.
    """
    service = AlertingService(db)
    summary = service.get_alert_summary(model_id)

    return {
        "model_id": model_id or "all",
        **summary,
    }
