"""Pydantic schemas for API request/response validation."""

from datetime import datetime
from typing import Dict, Any, List, Optional, Union
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict, field_validator


class FeatureType(str, Enum):
    """Feature data types."""

    NUMERICAL = "numerical"
    CATEGORICAL = "categorical"


class TestType(str, Enum):
    """Statistical test types."""

    KS_TEST = "ks_test"
    PSI = "psi"
    CHI_SQUARE = "chi_square"


class DriftSeverity(str, Enum):
    """Drift severity levels."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class AlertType(str, Enum):
    """Alert types."""

    DATA_DRIFT = "data_drift"
    CONCEPT_DRIFT = "concept_drift"
    PERFORMANCE = "performance"
    VOLUME = "volume"


class AlertSeverity(str, Enum):
    """Alert severity levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# Request Schemas


class PredictionLogRequest(BaseModel):
    """Request schema for logging a prediction."""

    model_id: str = Field(..., min_length=1, max_length=255)
    features: Dict[str, Any] = Field(..., description="Input features as key-value pairs")
    prediction: Union[int, float, str, Dict[str, Any]] = Field(
        ..., description="Model prediction output"
    )
    ground_truth: Optional[Union[int, float, str, Dict[str, Any]]] = Field(
        default=None, description="Actual label if available"
    )
    timestamp: Optional[datetime] = Field(
        default=None, description="Prediction timestamp, defaults to current time"
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "model_id": "fraud_detector_v2",
            "features": {
                "transaction_amount": 150.50,
                "merchant_category": "retail",
                "user_age": 35,
            },
            "prediction": 0,
            "ground_truth": None,
        }
    })


class BatchPredictionLogRequest(BaseModel):
    """Request schema for logging multiple predictions."""

    predictions: List[PredictionLogRequest] = Field(..., min_length=1, max_length=1000)


class GroundTruthUpdateRequest(BaseModel):
    """Request schema for updating ground truth."""

    ground_truth: Union[int, float, str, Dict[str, Any]] = Field(
        ..., description="Actual label"
    )


class NumericalFeatureStats(BaseModel):
    """Statistical properties for numerical features."""

    type: FeatureType = Field(default=FeatureType.NUMERICAL)
    mean: float
    std: float
    min: float
    max: float
    quantiles: Dict[str, float] = Field(
        default_factory=lambda: {}
    )  # e.g., {"0.25": 10, "0.5": 20, "0.75": 30}
    sample_data: Optional[List[float]] = Field(
        default=None, description="Sample data for distribution comparison"
    )


class CategoricalFeatureStats(BaseModel):
    """Statistical properties for categorical features."""

    type: FeatureType = Field(default=FeatureType.CATEGORICAL)
    categories: Dict[str, float] = Field(
        ..., description="Category frequencies as proportions"
    )
    total_count: int = Field(..., ge=1)

    @field_validator("categories")
    def validate_proportions(cls, v):
        """Ensure proportions sum to approximately 1.0."""
        total = sum(v.values())
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Category proportions must sum to 1.0, got {total}")
        return v


class BaselineRequest(BaseModel):
    """Request schema for registering a baseline."""

    model_id: str = Field(..., min_length=1, max_length=255)
    version: str = Field(..., min_length=1, max_length=100)
    features: Dict[str, Union[NumericalFeatureStats, CategoricalFeatureStats]] = Field(
        ..., description="Feature statistics for each feature"
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "model_id": "fraud_detector_v2",
            "version": "v2.1.0",
            "features": {
                "transaction_amount": {
                    "type": "numerical",
                    "mean": 125.30,
                    "std": 89.45,
                    "min": 0.01,
                    "max": 9999.99,
                }
            },
        }
    })


# Response Schemas


class PredictionLogResponse(BaseModel):
    """Response schema for logged prediction."""

    id: int
    model_id: str
    timestamp: datetime
    created_at: datetime
    message: str = "Prediction logged successfully"

    model_config = ConfigDict(from_attributes=True)


class BatchPredictionLogResponse(BaseModel):
    """Response schema for batch prediction logging."""

    logged_count: int
    failed_count: int
    prediction_ids: List[int]
    message: str


class BaselineResponse(BaseModel):
    """Response schema for baseline."""

    model_id: str
    version: str
    feature_count: int
    created_at: datetime
    updated_at: datetime
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class FeatureDriftResult(BaseModel):
    """Drift detection result for a single feature."""

    feature_name: str
    test_type: TestType
    statistic: float
    p_value: Optional[float] = None
    psi_value: Optional[float] = None
    is_drifted: bool
    drift_severity: DriftSeverity
    sample_size: int
    window_start: datetime
    window_end: datetime


class DriftStatusResponse(BaseModel):
    """Response schema for drift status."""

    model_id: str
    timestamp: datetime
    has_drift: bool
    features: List[FeatureDriftResult]
    alerts: List[Dict[str, Any]] = Field(default_factory=list)


class PerformanceMetricResponse(BaseModel):
    """Response schema for performance metrics."""

    model_id: str
    window_start: datetime
    window_end: datetime
    metrics: Dict[str, float]  # e.g., {"accuracy": 0.95, "precision": 0.93}
    sample_count: int
    timestamp: datetime


class AlertResponse(BaseModel):
    """Response schema for an alert."""

    id: int
    model_id: str
    alert_type: AlertType
    severity: AlertSeverity
    title: str
    message: str
    details: Optional[Dict[str, Any]] = None
    is_active: bool
    is_acknowledged: bool
    created_at: datetime
    acknowledged_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class HealthCheckResponse(BaseModel):
    """Response schema for health check."""

    status: str
    timestamp: datetime
    database: str
    redis: str
    version: str = "1.0.0"


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
