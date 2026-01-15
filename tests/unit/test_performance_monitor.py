"""Unit tests for performance monitoring."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock
from app.services.performance_monitor import PerformanceMonitor


class TestPerformanceMonitor:
    """Tests for performance monitoring service."""

    def test_calculate_binary_classification_metrics(self):
        """Test metric calculation for binary classification."""
        # Mock database session
        db_mock = MagicMock()

        # Create mock predictions
        mock_predictions = []
        for i in range(200):
            pred = Mock()
            pred.prediction = i % 2  # Alternate 0 and 1
            pred.ground_truth = i % 2  # Perfect predictions
            mock_predictions.append(pred)

        # Mock query chain
        query_mock = MagicMock()
        query_mock.filter.return_value = query_mock
        query_mock.all.return_value = mock_predictions
        db_mock.query.return_value = query_mock

        monitor = PerformanceMonitor(db_mock)

        # Calculate metrics
        window_start = datetime.utcnow() - timedelta(hours=24)
        window_end = datetime.utcnow()

        metrics = monitor.calculate_metrics("test_model", window_start, window_end)

        assert metrics is not None
        assert "accuracy" in metrics
        assert "precision" in metrics
        assert "recall" in metrics
        assert "f1_score" in metrics
        assert metrics["accuracy"] == 1.0  # Perfect predictions

    def test_insufficient_samples(self):
        """Test handling of insufficient samples."""
        db_mock = MagicMock()

        # Mock query with insufficient data
        query_mock = MagicMock()
        query_mock.filter.return_value = query_mock
        query_mock.all.return_value = []  # No predictions
        db_mock.query.return_value = query_mock

        monitor = PerformanceMonitor(db_mock)

        window_start = datetime.utcnow() - timedelta(hours=24)
        window_end = datetime.utcnow()

        metrics = monitor.calculate_metrics("test_model", window_start, window_end)

        assert metrics is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
