"""
Configuration management for ML Observability System.
Loads settings from environment variables with validation.
"""

from typing import List
from pydantic_settings import BaseSettings
from pydantic import Field, PostgresDsn, RedisDsn


class Settings(BaseSettings):
    """Application settings with validation."""

    # Database Configuration
    database_url: PostgresDsn = Field(
        default="postgresql://ml_obs_user:password@localhost:5432/ml_observability"
    )
    database_pool_size: int = Field(default=20, ge=1)
    database_max_overflow: int = Field(default=10, ge=0)

    # Redis Configuration
    redis_url: RedisDsn = Field(default="redis://localhost:6379/0")
    redis_max_connections: int = Field(default=50, ge=1)

    # API Configuration
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000, ge=1, le=65535)
    api_workers: int = Field(default=4, ge=1)
    log_level: str = Field(default="INFO")
    cors_origins: List[str] = Field(default=["*"])

    # Drift Detection Configuration
    ks_test_threshold: float = Field(default=0.05, ge=0.0, le=1.0)
    psi_threshold_moderate: float = Field(default=0.1, ge=0.0)
    psi_threshold_high: float = Field(default=0.25, ge=0.0)
    chi_square_threshold: float = Field(default=0.05, ge=0.0, le=1.0)
    drift_check_interval: int = Field(default=900, ge=60)  # seconds
    min_samples_for_drift_check: int = Field(default=100, ge=10)

    # Performance Monitoring Configuration
    min_samples_for_eval: int = Field(default=100, ge=10)
    accuracy_drop_threshold: float = Field(default=0.05, ge=0.0, le=1.0)
    performance_evaluation_interval: int = Field(default=3600, ge=300)  # seconds

    # Volume Monitoring
    prediction_volume_window: int = Field(default=3600, ge=300)  # seconds
    volume_anomaly_std_threshold: float = Field(default=3.0, ge=1.0)

    # Alerting Configuration
    enable_alerts: bool = Field(default=True)
    alert_webhook_url: str | None = Field(default=None)
    alert_email: str | None = Field(default=None)
    smtp_host: str = Field(default="smtp.gmail.com")
    smtp_port: int = Field(default=587)
    smtp_user: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)

    # Data Retention
    prediction_logs_retention_days: int = Field(default=90, ge=1)
    drift_results_retention_days: int = Field(default=365, ge=1)
    aggregated_metrics_retention_days: int = Field(default=730, ge=1)

    # Feature Flags
    enable_async_processing: bool = Field(default=True)
    enable_sampling: bool = Field(default=False)
    sampling_rate: float = Field(default=0.1, ge=0.0, le=1.0)

    # Celery Configuration
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")

    # Cache TTL (seconds)
    cache_ttl_realtime: int = Field(default=300, ge=10)
    cache_ttl_hourly: int = Field(default=3600, ge=300)
    cache_ttl_daily: int = Field(default=86400, ge=3600)

    # Security
    secret_key: str = Field(default="change-me-in-production")
    api_key_header: str = Field(default="X-API-Key")
    require_api_key: bool = Field(default=False)

    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()
