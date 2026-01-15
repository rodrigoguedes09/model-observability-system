"""Alerting service for drift and performance alerts."""

from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.database import Alert
from app.models.schemas import AlertType, AlertSeverity
from app.config import settings
import httpx
import asyncio


class AlertingService:
    """Generate and manage alerts for drift and performance issues."""

    def __init__(self, db: Session):
        self.db = db
        self.enabled = settings.enable_alerts

    def create_alert(
        self,
        model_id: str,
        alert_type: AlertType,
        severity: AlertSeverity,
        title: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> Alert:
        """
        Create a new alert.
        
        Args:
            model_id: Model identifier
            alert_type: Type of alert
            severity: Alert severity level
            title: Alert title
            message: Detailed alert message
            details: Additional context
            
        Returns:
            Created alert object
        """
        alert = Alert(
            model_id=model_id,
            alert_type=alert_type.value,
            severity=severity.value,
            title=title,
            message=message,
            details=details,
            is_active=True,
            is_acknowledged=False,
            created_at=datetime.utcnow(),
        )

        self.db.add(alert)
        self.db.commit()
        self.db.refresh(alert)

        # Send alert notification asynchronously
        if self.enabled:
            asyncio.create_task(self._send_alert_notification(alert))

        return alert

    def create_drift_alert(
        self,
        model_id: str,
        feature_name: str,
        drift_result: Dict[str, Any],
    ) -> Alert:
        """Create alert for data drift detection."""
        severity_map = {
            "low": AlertSeverity.LOW,
            "moderate": AlertSeverity.MEDIUM,
            "high": AlertSeverity.HIGH,
        }

        severity = severity_map.get(
            drift_result.get("drift_severity", "low"), AlertSeverity.MEDIUM
        )

        title = f"Data Drift Detected: {feature_name}"
        message = (
            f"Feature '{feature_name}' in model '{model_id}' has experienced "
            f"{drift_result.get('drift_severity', 'unknown')} drift. "
            f"Test: {drift_result.get('test_type', 'unknown')}, "
            f"Statistic: {drift_result.get('statistic', 'N/A')}"
        )

        return self.create_alert(
            model_id=model_id,
            alert_type=AlertType.DATA_DRIFT,
            severity=severity,
            title=title,
            message=message,
            details=drift_result,
        )

    def create_performance_alert(
        self,
        model_id: str,
        degradation_details: Dict[str, Any],
    ) -> Alert:
        """Create alert for performance degradation."""
        # Determine severity based on magnitude of degradation
        max_drop = 0.0
        for metric_details in degradation_details.get("degradation_details", {}).values():
            drop = metric_details.get("drop", 0.0)
            max_drop = max(max_drop, drop)

        if max_drop >= 0.15:
            severity = AlertSeverity.CRITICAL
        elif max_drop >= 0.10:
            severity = AlertSeverity.HIGH
        elif max_drop >= 0.05:
            severity = AlertSeverity.MEDIUM
        else:
            severity = AlertSeverity.LOW

        title = f"Performance Degradation: {model_id}"
        
        # Build detailed message
        degradation_summary = []
        for metric_name, metric_info in degradation_details.get("degradation_details", {}).items():
            degradation_summary.append(
                f"{metric_name}: {metric_info['current']:.3f} "
                f"(baseline: {metric_info['baseline']:.3f}, "
                f"drop: {metric_info['drop_percentage']:.1f}%)"
            )

        message = (
            f"Model '{model_id}' has experienced performance degradation. "
            f"Metrics affected: {', '.join(degradation_summary)}"
        )

        return self.create_alert(
            model_id=model_id,
            alert_type=AlertType.PERFORMANCE,
            severity=severity,
            title=title,
            message=message,
            details=degradation_details,
        )

    def create_volume_alert(
        self,
        model_id: str,
        current_volume: int,
        expected_volume: float,
        std_dev: float,
    ) -> Alert:
        """Create alert for unusual prediction volume."""
        deviation = abs(current_volume - expected_volume) / std_dev if std_dev > 0 else 0

        if deviation >= 5:
            severity = AlertSeverity.CRITICAL
        elif deviation >= 4:
            severity = AlertSeverity.HIGH
        elif deviation >= 3:
            severity = AlertSeverity.MEDIUM
        else:
            severity = AlertSeverity.LOW

        title = f"Unusual Prediction Volume: {model_id}"
        message = (
            f"Model '{model_id}' has unusual prediction volume. "
            f"Current: {current_volume}, Expected: {expected_volume:.0f}, "
            f"Deviation: {deviation:.1f} standard deviations"
        )

        return self.create_alert(
            model_id=model_id,
            alert_type=AlertType.VOLUME,
            severity=severity,
            title=title,
            message=message,
            details={
                "current_volume": current_volume,
                "expected_volume": expected_volume,
                "std_dev": std_dev,
                "deviation": deviation,
            },
        )

    def get_active_alerts(
        self, model_id: Optional[str] = None, limit: int = 100
    ) -> List[Alert]:
        """Get active alerts, optionally filtered by model."""
        query = self.db.query(Alert).filter(Alert.is_active == True)

        if model_id:
            query = query.filter(Alert.model_id == model_id)

        return query.order_by(Alert.created_at.desc()).limit(limit).all()

    def acknowledge_alert(
        self, alert_id: int, acknowledged_by: str = "system"
    ) -> Optional[Alert]:
        """Acknowledge an alert."""
        alert = self.db.query(Alert).filter(Alert.id == alert_id).first()

        if alert:
            alert.is_acknowledged = True
            alert.acknowledged_at = datetime.utcnow()
            alert.acknowledged_by = acknowledged_by
            self.db.commit()
            self.db.refresh(alert)

        return alert

    def resolve_alert(self, alert_id: int) -> Optional[Alert]:
        """Resolve and deactivate an alert."""
        alert = self.db.query(Alert).filter(Alert.id == alert_id).first()

        if alert:
            alert.is_active = False
            alert.resolved_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(alert)

        return alert

    async def _send_alert_notification(self, alert: Alert) -> None:
        """Send alert notification via webhook or email."""
        if settings.alert_webhook_url:
            await self._send_webhook_notification(alert)

        # Email notification can be implemented similarly
        # if settings.alert_email:
        #     await self._send_email_notification(alert)

    async def _send_webhook_notification(self, alert: Alert) -> None:
        """Send alert to webhook URL."""
        try:
            payload = {
                "alert_id": alert.id,
                "model_id": alert.model_id,
                "alert_type": alert.alert_type,
                "severity": alert.severity,
                "title": alert.title,
                "message": alert.message,
                "details": alert.details,
                "timestamp": alert.created_at.isoformat(),
            }

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    settings.alert_webhook_url,
                    json=payload,
                    timeout=5.0,
                )
                
                if response.status_code != 200:
                    print(
                        f"Failed to send webhook notification: {response.status_code}"
                    )

        except Exception as e:
            print(f"Error sending webhook notification: {e}")

    def get_alert_summary(self, model_id: Optional[str] = None) -> Dict[str, Any]:
        """Get summary of alert statistics."""
        query = self.db.query(Alert)

        if model_id:
            query = query.filter(Alert.model_id == model_id)

        all_alerts = query.all()

        summary = {
            "total_alerts": len(all_alerts),
            "active_alerts": sum(1 for a in all_alerts if a.is_active),
            "acknowledged_alerts": sum(1 for a in all_alerts if a.is_acknowledged),
            "by_severity": {},
            "by_type": {},
        }

        for alert in all_alerts:
            # Count by severity
            severity = alert.severity
            summary["by_severity"][severity] = (
                summary["by_severity"].get(severity, 0) + 1
            )

            # Count by type
            alert_type = alert.alert_type
            summary["by_type"][alert_type] = summary["by_type"].get(alert_type, 0) + 1

        return summary
