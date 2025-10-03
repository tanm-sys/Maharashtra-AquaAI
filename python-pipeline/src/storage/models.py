"""
SQLAlchemy ORM Models for Maharashtra Groundwater Monitoring System

This module defines the database models that represent the current data structures
and provide a foundation for migrating from file-based storage to database storage.
"""

from sqlalchemy import (
    Column, Integer, String, DateTime, Float, Boolean, Text,
    ForeignKey, JSON, Enum, create_engine, BigInteger
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from sqlalchemy.sql import func
from enum import Enum as PyEnum
from datetime import datetime
from typing import Dict, List, Optional, Any
import json

Base = declarative_base()


class DataQualityLevel(PyEnum):
    """Data quality levels."""
    EXCELLENT = 'excellent'
    GOOD = 'good'
    FAIR = 'fair'
    POOR = 'poor'
    UNKNOWN = 'unknown'


class DatasetStatus(PyEnum):
    """Dataset processing status."""
    RAW = 'raw'
    VALIDATED = 'validated'
    PROCESSED = 'processed'
    ARCHIVED = 'archived'
    DEPRECATED = 'deprecated'


class ModelStatus(PyEnum):
    """Model status levels."""
    TRAINING = 'training'
    TRAINED = 'trained'
    VALIDATED = 'validated'
    DEPLOYED = 'deployed'
    DEPRECATED = 'deprecated'


class PipelineStage(PyEnum):
    """Pipeline execution stages."""
    DATA_INGESTION = 'data_ingestion'
    DATA_VALIDATION = 'data_validation'
    FEATURE_ENGINEERING = 'feature_engineering'
    MODEL_TRAINING = 'model_training'
    PREDICTION = 'prediction'
    VALIDATION = 'validation'


class Dataset(Base):
    """
    Dataset model representing data files and their metadata.

    This replaces the current file-based DatasetMetadata and DatasetEntry system.
    """
    __tablename__ = 'datasets'

    id = Column(Integer, primary_key=True, index=True)
    dataset_name = Column(String(255), nullable=False, index=True)
    version = Column(String(50), nullable=False, index=True)
    file_path = Column(String(1000), nullable=False)
    file_format = Column(String(50), nullable=False)  # parquet, csv, geojson
    compression = Column(String(50))  # gzip, zstd, lz4, None

    # File metadata
    file_size = Column(BigInteger, nullable=False)
    row_count = Column(Integer, nullable=False)
    column_count = Column(Integer, nullable=False)

    # Data types stored as JSON
    data_types = Column(JSON, nullable=False)

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    modified_time = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Checksum for data integrity
    checksum = Column(String(128), nullable=False)

    # Geospatial information (for GeoDataFrames)
    geospatial_info = Column(JSON)  # crs, geometry_types, bounds

    # Processing status
    status = Column(Enum(DatasetStatus), default=DatasetStatus.RAW, nullable=False)

    # Additional metadata
    tags = Column(JSON, default=dict)  # Flexible key-value pairs
    description = Column(Text)

    # Access tracking
    access_count = Column(Integer, default=0, nullable=False)
    last_accessed = Column(DateTime(timezone=True))

    # Relationships
    quality_metrics = relationship("DataQuality", back_populates="dataset", uselist=False)
    dependencies = relationship("DatasetDependency", back_populates="dataset", foreign_keys="DatasetDependency.dataset_id")
    dependents = relationship("DatasetDependency", back_populates="dependent_dataset", foreign_keys="DatasetDependency.dependent_dataset_id")
    features = relationship("Feature", back_populates="dataset")
    predictions = relationship("Prediction", back_populates="dataset")

    # Unique constraint to prevent duplicate dataset-version combinations
    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<Dataset(name='{self.dataset_name}', version='{self.version}', status='{self.status.value}')>"


class DataQuality(Base):
    """
    Data quality metrics for datasets.

    Replaces the current QualityMetrics dataclass.
    """
    __tablename__ = 'data_quality'

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'), nullable=False, unique=True)

    # Quality scores (0.0 to 1.0)
    completeness_score = Column(Float, nullable=False)
    accuracy_score = Column(Float, nullable=False)
    consistency_score = Column(Float, nullable=False)
    timeliness_score = Column(Float, nullable=False)
    overall_score = Column(Float, nullable=False)

    # Quality level classification
    quality_level = Column(Enum(DataQualityLevel), nullable=False)

    # Validation details
    validation_errors = Column(JSON, default=list)  # List of error messages
    validation_status = Column(String(100), nullable=False)

    # Timestamps
    last_validation = Column(DateTime(timezone=True))
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationship
    dataset = relationship("Dataset", back_populates="quality_metrics")

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<DataQuality(dataset_id={self.dataset_id}, level='{self.quality_level.value}', score={self.overall_score:.3f})>"


class DatasetDependency(Base):
    """
    Dataset dependency relationships.

    Tracks which datasets depend on others and lineage information.
    """
    __tablename__ = 'dataset_dependencies'

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'), nullable=False)
    dependent_dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'), nullable=False)

    # Dependency type
    dependency_type = Column(String(50), nullable=False)  # 'input', 'derived_from', 'reference'

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    dataset = relationship("Dataset", back_populates="dependencies", foreign_keys=[dataset_id])
    dependent_dataset = relationship("Dataset", back_populates="dependents", foreign_keys=[dependent_dataset_id])

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<DatasetDependency({self.dataset_id} -> {self.dependent_dataset_id}, type='{self.dependency_type}')>"


class Model(Base):
    """
    Machine learning model information and metadata.

    Replaces the current file-based model persistence system.
    """
    __tablename__ = 'models'

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(255), nullable=False, index=True)
    version = Column(String(50), nullable=False, index=True)

    # Model details
    model_type = Column(String(100), nullable=False)  # xgboost, lightgbm, random_forest
    framework_version = Column(String(50))

    # Model parameters stored as JSON
    parameters = Column(JSON, nullable=False)

    # Model metrics
    training_metrics = Column(JSON)  # R2, RMSE, MAE, etc.
    validation_metrics = Column(JSON)
    test_metrics = Column(JSON)

    # Model file information
    model_path = Column(String(1000), nullable=False)
    model_size = Column(BigInteger, nullable=False)

    # Model status
    status = Column(Enum(ModelStatus), default=ModelStatus.TRAINING, nullable=False)

    # Feature information
    feature_names = Column(JSON)  # List of feature names used
    feature_importance = Column(JSON)  # Feature importance scores

    # Training information
    training_dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'))
    training_config = Column(JSON)  # Training configuration

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    trained_time = Column(DateTime(timezone=True))
    deployed_time = Column(DateTime(timezone=True))

    # Additional metadata
    tags = Column(JSON, default=dict)
    description = Column(Text)

    # Relationships
    training_dataset = relationship("Dataset", foreign_keys=[training_dataset_id])
    predictions = relationship("Prediction", back_populates="model")
    executions = relationship("PipelineExecution", back_populates="model")

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<Model(name='{self.model_name}', version='{self.version}', type='{self.model_type}', status='{self.status.value}')>"


class Feature(Base):
    """
    Feature engineering information.

    Tracks features created from datasets and their metadata.
    """
    __tablename__ = 'features'

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'), nullable=False)

    # Feature details
    feature_name = Column(String(255), nullable=False)
    feature_type = Column(String(100), nullable=False)  # lag, rolling, spatial, derived

    # Feature parameters
    parameters = Column(JSON, nullable=False)  # Parameters used to create feature

    # Feature statistics
    statistics = Column(JSON)  # mean, std, min, max, etc.

    # Temporal information
    temporal_window = Column(Integer)  # For time-based features (days/months)
    spatial_radius = Column(Float)  # For spatial features (meters)

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Additional metadata
    description = Column(Text)

    # Relationship
    dataset = relationship("Dataset", back_populates="features")

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<Feature(name='{self.feature_name}', type='{self.feature_type}', dataset_id={self.dataset_id})>"


class Prediction(Base):
    """
    Model predictions and their metadata.

    Tracks predictions made by models on datasets.
    """
    __tablename__ = 'predictions'

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey('groundwater.datasets.id'), nullable=False)
    model_id = Column(Integer, ForeignKey('groundwater.models.id'), nullable=False)

    # Prediction details
    prediction_type = Column(String(100), nullable=False)  # groundwater_level, anomaly, risk

    # Prediction data stored as JSON (for flexibility)
    predictions = Column(JSON, nullable=False)  # Array of prediction values
    prediction_metadata = Column(JSON)  # Additional prediction info

    # Prediction statistics
    statistics = Column(JSON)  # mean, std, confidence_intervals, etc.

    # Spatial/temporal coverage
    temporal_range = Column(JSON)  # start_date, end_date
    spatial_bounds = Column(JSON)  # bbox or geometry info

    # Prediction file information
    prediction_path = Column(String(1000))  # Path to prediction file if saved
    file_size = Column(BigInteger)

    # Quality metrics for predictions
    confidence_score = Column(Float)
    uncertainty_metrics = Column(JSON)

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Additional metadata
    tags = Column(JSON, default=dict)
    description = Column(Text)

    # Relationships
    dataset = relationship("Dataset", back_populates="predictions")
    model = relationship("Model", back_populates="predictions")

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<Prediction(dataset_id={self.dataset_id}, model_id={self.model_id}, type='{self.prediction_type}')>"


class PipelineExecution(Base):
    """
    Pipeline execution tracking.

    Tracks pipeline runs, their stages, and outcomes.
    """
    __tablename__ = 'pipeline_executions'

    id = Column(Integer, primary_key=True, index=True)

    # Execution identification
    execution_id = Column(String(100), nullable=False, unique=True, index=True)
    pipeline_name = Column(String(255), nullable=False)
    stage = Column(Enum(PipelineStage), nullable=False)

    # Execution details
    model_id = Column(Integer, ForeignKey('groundwater.models.id'))
    input_dataset_ids = Column(JSON)  # List of input dataset IDs
    output_dataset_ids = Column(JSON)  # List of output dataset IDs

    # Execution status
    status = Column(String(50), nullable=False)  # running, completed, failed, cancelled
    progress = Column(Float, default=0.0)  # 0.0 to 1.0

    # Execution metrics
    start_time = Column(DateTime(timezone=True), nullable=False)
    end_time = Column(DateTime(timezone=True))
    duration_seconds = Column(Integer)

    # Resource usage
    cpu_usage = Column(Float)  # Percentage
    memory_usage = Column(Float)  # MB
    disk_usage = Column(BigInteger)  # Bytes

    # Execution results
    success = Column(Boolean, nullable=False)
    error_message = Column(Text)
    log_output = Column(Text)

    # Configuration used
    configuration = Column(JSON)  # Pipeline configuration snapshot

    # Additional metadata
    tags = Column(JSON, default=dict)
    notes = Column(Text)

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    model = relationship("Model", back_populates="executions")

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<PipelineExecution(id='{self.execution_id}', stage='{self.stage.value}', status='{self.status}')>"


class SystemConfiguration(Base):
    """
    System configuration storage.

    Stores configuration settings that can be versioned and tracked.
    """
    __tablename__ = 'system_configurations'

    id = Column(Integer, primary_key=True, index=True)
    config_name = Column(String(255), nullable=False, index=True)
    version = Column(String(50), nullable=False, index=True)

    # Configuration content
    configuration = Column(JSON, nullable=False)

    # Configuration metadata
    description = Column(Text)
    is_active = Column(Boolean, default=False, nullable=False)

    # Timestamps
    created_time = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    activated_time = Column(DateTime(timezone=True))

    # Additional metadata
    tags = Column(JSON, default=dict)

    __table_args__ = (
        {'schema': 'groundwater'}
    )

    def __repr__(self):
        return f"<SystemConfiguration(name='{self.config_name}', version='{self.version}', active={self.is_active})>"


# Database connection and session management
class DatabaseManager:
    """
    Database connection and session management.

    Provides centralized database access with connection pooling and proper session handling.
    """

    def __init__(self, database_url: str = 'sqlite:///groundwater_monitor.db'):
        """
        Initialize database manager.

        Args:
            database_url: SQLAlchemy database URL
        """
        self.database_url = database_url
        self.engine = create_engine(
            database_url,
            pool_pre_ping=True,
            pool_recycle=3600,
            echo=False  # Set to True for SQL logging
        )

        # Create schema if it doesn't exist
        self._create_schema()

        Session = sessionmaker(bind=self.engine)
        self.Session = Session

    def _create_schema(self):
        """Create database schema."""
        # Create schema if using PostgreSQL
        if 'postgresql' in self.database_url:
            with self.engine.connect() as conn:
                conn.execute("CREATE SCHEMA IF NOT EXISTS groundwater")
                conn.commit()

        # Create all tables
        Base.metadata.create_all(bind=self.engine)

    def get_session(self):
        """Get a new database session."""
        return self.Session()

    def close_session(self, session):
        """Close database session."""
        session.close()

    def create_tables(self):
        """Create all database tables."""
        Base.metadata.create_all(bind=self.engine)

    def drop_tables(self):
        """Drop all database tables (for testing)."""
        Base.metadata.drop_all(bind=self.engine)


# Convenience functions for common operations
def get_database_manager(database_url: str = None) -> DatabaseManager:
    """Get or create database manager instance."""
    if database_url is None:
        database_url = 'sqlite:///groundwater_monitor.db'
    return DatabaseManager(database_url)


def create_session(database_url: str = None):
    """Create a database session."""
    db_manager = get_database_manager(database_url)
    return db_manager.get_session()


# Export all models and enums for easy importing
__all__ = [
    'Base',
    'DatabaseManager',
    'DataQualityLevel',
    'DatasetStatus',
    'ModelStatus',
    'PipelineStage',
    'Dataset',
    'DataQuality',
    'DatasetDependency',
    'Model',
    'Feature',
    'Prediction',
    'PipelineExecution',
    'SystemConfiguration',
    'get_database_manager',
    'create_session'
]