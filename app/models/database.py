"""Database models for ML Observability System."""

from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    DateTime,
    Boolean,
    JSON,
    Text,
    Index,
    CheckConstraint,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import JSONB

Base = declarative_base()


class Prediction(Base):
    """Stores individual prediction logs."""

    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True, default=datetime.utcnow)
    features = Column(JSONB, nullable=False)  # Input features as JSON
    prediction = Column(JSON, nullable=False)  # Model output
    ground_truth = Column(JSON, nullable=True)  # Actual label (if available)
    ground_truth_timestamp = Column(DateTime, nullable=True)  # When GT was added
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        Index("idx_model_timestamp", "model_id", "timestamp"),
        Index("idx_model_gt", "model_id", "ground_truth_timestamp"),
    )


class Baseline(Base):
    """Stores baseline distributions for drift detection."""

    __tablename__ = "baselines"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, unique=True, index=True)
    version = Column(String(100), nullable=False)
    feature_stats = Column(JSONB, nullable=False)  # Statistical properties per feature
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True, nullable=False)

    __table_args__ = (Index("idx_baseline_model_active", "model_id", "is_active"),)


class DriftResult(Base):
    """Stores drift detection results."""

    __tablename__ = "drift_results"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, index=True)
    feature_name = Column(String(255), nullable=False)
    test_type = Column(
        String(50), nullable=False
    )  # 'ks_test', 'psi', 'chi_square'
    statistic = Column(Float, nullable=False)
    p_value = Column(Float, nullable=True)  # Not applicable for PSI
    psi_value = Column(Float, nullable=True)  # PSI specific
    is_drifted = Column(Boolean, nullable=False)
    drift_severity = Column(String(20), nullable=False)  # 'low', 'moderate', 'high'
    sample_size = Column(Integer, nullable=False)
    window_start = Column(DateTime, nullable=False)
    window_end = Column(DateTime, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    metadata = Column(JSONB, nullable=True)  # Additional context

    __table_args__ = (
        Index("idx_drift_model_timestamp", "model_id", "timestamp"),
        Index("idx_drift_feature", "model_id", "feature_name", "timestamp"),
    )


class PerformanceMetric(Base):
    """Stores model performance metrics over time."""

    __tablename__ = "performance_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, index=True)
    window_start = Column(DateTime, nullable=False)
    window_end = Column(DateTime, nullable=False)
    metric_type = Column(
        String(50), nullable=False
    )  # 'accuracy', 'precision', 'recall', etc.
    metric_value = Column(Float, nullable=False)
    sample_count = Column(Integer, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    metadata = Column(JSONB, nullable=True)

    __table_args__ = (
        Index("idx_perf_model_timestamp", "model_id", "timestamp"),
        Index("idx_perf_metric_type", "model_id", "metric_type", "timestamp"),
        CheckConstraint("sample_count > 0", name="check_positive_samples"),
    )


class Alert(Base):
    """Stores generated alerts."""

    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, index=True)
    alert_type = Column(
        String(50), nullable=False
    )  # 'data_drift', 'concept_drift', 'performance', 'volume'
    severity = Column(String(20), nullable=False)  # 'low', 'medium', 'high', 'critical'
    title = Column(String(500), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSONB, nullable=True)  # Additional context
    is_active = Column(Boolean, default=True, nullable=False)
    is_acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    resolved_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_alert_model_active", "model_id", "is_active"),
        Index("idx_alert_type_severity", "alert_type", "severity", "created_at"),
    )


class ModelMetadata(Base):
    """Stores metadata about monitored models."""

    __tablename__ = "model_metadata"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(String(255), nullable=False, unique=True, index=True)
    model_name = Column(String(500), nullable=False)
    model_version = Column(String(100), nullable=False)
    model_type = Column(String(100), nullable=True)  # 'classification', 'regression'
    description = Column(Text, nullable=True)
    feature_schema = Column(JSONB, nullable=True)  # Expected feature types
    prediction_schema = Column(JSONB, nullable=True)  # Expected prediction format
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    metadata = Column(JSONB, nullable=True)  # Additional metadata

    __table_args__ = (Index("idx_model_active", "is_active", "created_at"),)
