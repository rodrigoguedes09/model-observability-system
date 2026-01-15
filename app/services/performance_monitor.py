"""Performance monitoring service for model accuracy and metrics."""

from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from app.models.database import Prediction, PerformanceMetric
from app.models.schemas import AlertType, AlertSeverity
from app.config import settings
import numpy as np


class PerformanceMonitor:
    """Monitor model performance metrics over time."""

    def __init__(self, db: Session):
        self.db = db
        self.min_samples = settings.min_samples_for_eval
        self.accuracy_drop_threshold = settings.accuracy_drop_threshold

    def calculate_metrics(
        self,
        model_id: str,
        window_start: datetime,
        window_end: datetime,
    ) -> Optional[Dict[str, float]]:
        """
        Calculate performance metrics for a time window.
        
        Args:
            model_id: Model identifier
            window_start: Start of evaluation window
            window_end: End of evaluation window
            
        Returns:
            Dictionary of metrics or None if insufficient data
        """
        # Query predictions with ground truth in the window
        predictions = (
            self.db.query(Prediction)
            .filter(
                and_(
                    Prediction.model_id == model_id,
                    Prediction.ground_truth.isnot(None),
                    Prediction.timestamp >= window_start,
                    Prediction.timestamp <= window_end,
                )
            )
            .all()
        )

        if len(predictions) < self.min_samples:
            return None

        # Extract predictions and ground truth
        y_pred = [p.prediction for p in predictions]
        y_true = [p.ground_truth for p in predictions]

        # Calculate metrics (assuming classification for now)
        metrics = self._calculate_classification_metrics(y_true, y_pred)
        metrics["sample_count"] = len(predictions)

        return metrics

    def _calculate_classification_metrics(
        self, y_true: List, y_pred: List
    ) -> Dict[str, float]:
        """Calculate classification metrics."""
        y_true_arr = np.array(y_true)
        y_pred_arr = np.array(y_pred)

        # Accuracy
        accuracy = float(np.mean(y_true_arr == y_pred_arr))

        # For binary classification, calculate precision and recall
        if set(y_true) == {0, 1}:
            true_positives = np.sum((y_true_arr == 1) & (y_pred_arr == 1))
            false_positives = np.sum((y_true_arr == 0) & (y_pred_arr == 1))
            false_negatives = np.sum((y_true_arr == 1) & (y_pred_arr == 0))

            precision = (
                float(true_positives / (true_positives + false_positives))
                if (true_positives + false_positives) > 0
                else 0.0
            )

            recall = (
                float(true_positives / (true_positives + false_negatives))
                if (true_positives + false_negatives) > 0
                else 0.0
            )

            f1_score = (
                float(2 * (precision * recall) / (precision + recall))
                if (precision + recall) > 0
                else 0.0
            )

            return {
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1_score": f1_score,
            }

        return {"accuracy": accuracy}

    def store_metrics(
        self,
        model_id: str,
        window_start: datetime,
        window_end: datetime,
        metrics: Dict[str, float],
    ) -> None:
        """Store calculated metrics in database."""
        sample_count = int(metrics.pop("sample_count", 0))

        for metric_type, metric_value in metrics.items():
            perf_metric = PerformanceMetric(
                model_id=model_id,
                window_start=window_start,
                window_end=window_end,
                metric_type=metric_type,
                metric_value=metric_value,
                sample_count=sample_count,
                timestamp=datetime.utcnow(),
            )
            self.db.add(perf_metric)

        self.db.commit()

    def detect_performance_degradation(
        self, model_id: str, current_window_hours: int = 24
    ) -> Optional[Tuple[bool, Dict]]:
        """
        Detect performance degradation by comparing current vs. historical performance.
        
        Args:
            model_id: Model identifier
            current_window_hours: Hours for current performance window
            
        Returns:
            Tuple of (is_degraded, details) or None if insufficient data
        """
        now = datetime.utcnow()
        current_start = now - timedelta(hours=current_window_hours)

        # Calculate current performance
        current_metrics = self.calculate_metrics(model_id, current_start, now)
        if not current_metrics:
            return None

        # Get historical baseline (e.g., last 30 days before current window)
        baseline_end = current_start
        baseline_start = baseline_end - timedelta(days=30)

        # Query historical performance
        historical_metrics = (
            self.db.query(
                PerformanceMetric.metric_type,
                func.avg(PerformanceMetric.metric_value).label("avg_value"),
            )
            .filter(
                and_(
                    PerformanceMetric.model_id == model_id,
                    PerformanceMetric.timestamp >= baseline_start,
                    PerformanceMetric.timestamp <= baseline_end,
                )
            )
            .group_by(PerformanceMetric.metric_type)
            .all()
        )

        if not historical_metrics:
            return None

        # Compare current vs. baseline
        baseline_dict = {m.metric_type: m.avg_value for m in historical_metrics}
        
        is_degraded = False
        details = {
            "current_metrics": current_metrics,
            "baseline_metrics": baseline_dict,
            "degradation_details": {},
        }

        for metric_type in ["accuracy", "precision", "recall", "f1_score"]:
            if metric_type in current_metrics and metric_type in baseline_dict:
                current_value = current_metrics[metric_type]
                baseline_value = baseline_dict[metric_type]
                drop = baseline_value - current_value

                if drop > self.accuracy_drop_threshold:
                    is_degraded = True
                    details["degradation_details"][metric_type] = {
                        "current": current_value,
                        "baseline": baseline_value,
                        "drop": drop,
                        "drop_percentage": (drop / baseline_value) * 100
                        if baseline_value > 0
                        else 0,
                    }

        return (is_degraded, details)

    def get_performance_trends(
        self, model_id: str, days: int = 30
    ) -> List[Dict]:
        """Get performance trends over time."""
        start_date = datetime.utcnow() - timedelta(days=days)

        metrics = (
            self.db.query(PerformanceMetric)
            .filter(
                and_(
                    PerformanceMetric.model_id == model_id,
                    PerformanceMetric.timestamp >= start_date,
                )
            )
            .order_by(PerformanceMetric.timestamp)
            .all()
        )

        # Group by time windows
        trends = {}
        for metric in metrics:
            key = metric.window_start.isoformat()
            if key not in trends:
                trends[key] = {
                    "window_start": metric.window_start,
                    "window_end": metric.window_end,
                    "metrics": {},
                }
            trends[key]["metrics"][metric.metric_type] = metric.metric_value

        return list(trends.values())
