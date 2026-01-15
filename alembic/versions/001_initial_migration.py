"""Initial migration

Revision ID: 001
Revises: 
Create Date: 2026-01-15

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create predictions table
    op.create_table(
        'predictions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('features', JSONB, nullable=False),
        sa.Column('prediction', sa.JSON(), nullable=False),
        sa.Column('ground_truth', sa.JSON(), nullable=True),
        sa.Column('ground_truth_timestamp', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_model_timestamp', 'predictions', ['model_id', 'timestamp'])
    op.create_index('idx_model_gt', 'predictions', ['model_id', 'ground_truth_timestamp'])

    # Create baselines table
    op.create_table(
        'baselines',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('version', sa.String(100), nullable=False),
        sa.Column('feature_stats', JSONB, nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('model_id')
    )
    op.create_index('idx_baseline_model_active', 'baselines', ['model_id', 'is_active'])

    # Create drift_results table
    op.create_table(
        'drift_results',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('feature_name', sa.String(255), nullable=False),
        sa.Column('test_type', sa.String(50), nullable=False),
        sa.Column('statistic', sa.Float(), nullable=False),
        sa.Column('p_value', sa.Float(), nullable=True),
        sa.Column('psi_value', sa.Float(), nullable=True),
        sa.Column('is_drifted', sa.Boolean(), nullable=False),
        sa.Column('drift_severity', sa.String(20), nullable=False),
        sa.Column('sample_size', sa.Integer(), nullable=False),
        sa.Column('window_start', sa.DateTime(), nullable=False),
        sa.Column('window_end', sa.DateTime(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('metadata', JSONB, nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_drift_model_timestamp', 'drift_results', ['model_id', 'timestamp'])
    op.create_index('idx_drift_feature', 'drift_results', ['model_id', 'feature_name', 'timestamp'])

    # Create performance_metrics table
    op.create_table(
        'performance_metrics',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('window_start', sa.DateTime(), nullable=False),
        sa.Column('window_end', sa.DateTime(), nullable=False),
        sa.Column('metric_type', sa.String(50), nullable=False),
        sa.Column('metric_value', sa.Float(), nullable=False),
        sa.Column('sample_count', sa.Integer(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('metadata', JSONB, nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('sample_count > 0', name='check_positive_samples')
    )
    op.create_index('idx_perf_model_timestamp', 'performance_metrics', ['model_id', 'timestamp'])
    op.create_index('idx_perf_metric_type', 'performance_metrics', ['model_id', 'metric_type', 'timestamp'])

    # Create alerts table
    op.create_table(
        'alerts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('alert_type', sa.String(50), nullable=False),
        sa.Column('severity', sa.String(20), nullable=False),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('details', JSONB, nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_acknowledged', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('acknowledged_at', sa.DateTime(), nullable=True),
        sa.Column('acknowledged_by', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_alert_model_active', 'alerts', ['model_id', 'is_active'])
    op.create_index('idx_alert_type_severity', 'alerts', ['alert_type', 'severity', 'created_at'])

    # Create model_metadata table
    op.create_table(
        'model_metadata',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('model_id', sa.String(255), nullable=False),
        sa.Column('model_name', sa.String(500), nullable=False),
        sa.Column('model_version', sa.String(100), nullable=False),
        sa.Column('model_type', sa.String(100), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('feature_schema', JSONB, nullable=True),
        sa.Column('prediction_schema', JSONB, nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('metadata', JSONB, nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('model_id')
    )
    op.create_index('idx_model_active', 'model_metadata', ['is_active', 'created_at'])


def downgrade() -> None:
    op.drop_table('model_metadata')
    op.drop_table('alerts')
    op.drop_table('performance_metrics')
    op.drop_table('drift_results')
    op.drop_table('baselines')
    op.drop_table('predictions')
