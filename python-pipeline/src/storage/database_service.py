"""
Database Service Layer for Maharashtra Groundwater Monitoring System

This module provides a high-level service layer for database operations,
including connection management, transaction handling, and data access methods.
"""

import os
from typing import Dict, List, Optional, Any, Union, Tuple
from contextlib import contextmanager
import logging
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, and_, or_, desc, asc, func, text
from sqlalchemy.orm import sessionmaker, Session, joinedload, subqueryload
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy.pool import QueuePool

from .models import (
    Base, DatabaseManager, Dataset, DataQuality, DatasetDependency,
    Model, Feature, Prediction, PipelineExecution, SystemConfiguration,
    DataQualityLevel, DatasetStatus, ModelStatus, PipelineStage
)
from .migrations import DatabaseMigrationService


class DatabaseConnectionError(Exception):
    """Database connection error."""
    pass


class DatabaseTransactionError(Exception):
    """Database transaction error."""
    pass


class DatabaseService:
    """
    High-level database service for the groundwater monitoring system.

    Provides methods for all database operations with proper error handling,
    connection management, and transaction support.
    """

    def __init__(self, database_url: str = None, **engine_kwargs):
        """
        Initialize database service.

        Args:
            database_url: Database URL (uses config default if None)
            **engine_kwargs: Additional engine configuration options
        """
        if database_url is None:
            # Get database URL from configuration
            from ..config.pipeline_config import get_config
            config = get_config()
            db_config = config.get('database', {})
            database_url = db_config.get('url', 'sqlite:///groundwater_monitor.db')

        # Initialize database manager
        self.db_manager = DatabaseManager(database_url)

        # Initialize migration service
        self.migration_service = DatabaseMigrationService(database_url)

        # Set up logging
        self.logger = logging.getLogger('DatabaseService')

        # Default engine configuration
        default_engine_kwargs = {
            'poolclass': QueuePool,
            'pool_pre_ping': True,
            'pool_recycle': 3600,
            'pool_size': 10,
            'max_overflow': 20,
            'echo': False  # Set to True for SQL logging in development
        }
        default_engine_kwargs.update(engine_kwargs)

        # Reconfigure engine with custom settings
        self.db_manager.engine = create_engine(
            database_url,
            **default_engine_kwargs
        )

        # Recreate session factory
        Session = sessionmaker(bind=self.db_manager.engine)
        self.db_manager.Session = Session

    # Context manager for database sessions
    @contextmanager
    def get_session(self):
        """
        Get database session with automatic cleanup.

        Usage:
            with db_service.get_session() as session:
                # Use session for database operations
                pass
        """
        session = self.db_manager.get_session()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            self.logger.error(f"Database session error: {e}")
            raise
        finally:
            self.db_manager.close_session(session)

    # Transaction management
    @contextmanager
    def transaction(self):
        """
        Context manager for database transactions.

        Usage:
            with db_service.transaction() as session:
                # Perform multiple operations in a transaction
                pass
        """
        with self.get_session() as session:
            try:
                yield session
                # Transaction will be committed automatically by get_session()
            except Exception as e:
                self.logger.error(f"Transaction failed: {e}")
                raise DatabaseTransactionError(f"Transaction failed: {e}")

    # Dataset operations
    def create_dataset(
        self,
        dataset_name: str,
        version: str,
        file_path: str,
        file_format: str,
        file_size: int,
        row_count: int,
        column_count: int,
        data_types: Dict[str, str],
        checksum: str,
        status: DatasetStatus = DatasetStatus.RAW,
        compression: str = None,
        geospatial_info: Dict = None,
        tags: Dict = None,
        description: str = None
    ) -> Optional[Dataset]:
        """
        Create a new dataset record.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier
            file_path: Path to the data file
            file_format: File format (parquet, csv, geojson)
            file_size: Size of file in bytes
            row_count: Number of rows in dataset
            column_count: Number of columns in dataset
            data_types: Dictionary of column names to data types
            checksum: File checksum for integrity verification
            status: Processing status
            compression: Compression algorithm used
            geospatial_info: Geospatial metadata
            tags: Additional metadata tags
            description: Human-readable description

        Returns:
            Created Dataset object or None if failed
        """
        try:
            with self.transaction() as session:
                # Check for existing dataset
                existing = session.query(Dataset).filter(
                    and_(Dataset.dataset_name == dataset_name, Dataset.version == version)
                ).first()

                if existing:
                    self.logger.warning(f"Dataset {dataset_name} version {version} already exists")
                    return existing

                # Create new dataset
                dataset = Dataset(
                    dataset_name=dataset_name,
                    version=version,
                    file_path=file_path,
                    file_format=file_format,
                    compression=compression,
                    file_size=file_size,
                    row_count=row_count,
                    column_count=column_count,
                    data_types=data_types,
                    checksum=checksum,
                    status=status,
                    geospatial_info=geospatial_info,
                    tags=tags or {},
                    description=description
                )

                session.add(dataset)
                session.flush()  # Get the ID without committing

                self.logger.info(f"Created dataset {dataset_name} version {version}")
                return dataset

        except Exception as e:
            self.logger.error(f"Failed to create dataset: {e}")
            return None

    def get_dataset(self, dataset_name: str, version: str) -> Optional[Dataset]:
        """
        Get dataset by name and version.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier

        Returns:
            Dataset object or None if not found
        """
        try:
            with self.get_session() as session:
                dataset = session.query(Dataset).filter(
                    and_(Dataset.dataset_name == dataset_name, Dataset.version == version)
                ).first()

                if dataset:
                    # Update access tracking
                    dataset.last_accessed = datetime.now()
                    dataset.access_count += 1

                return dataset

        except Exception as e:
            self.logger.error(f"Failed to get dataset: {e}")
            return None

    def list_datasets(
        self,
        status: DatasetStatus = None,
        limit: int = None,
        offset: int = 0
    ) -> List[Dataset]:
        """
        List datasets with optional filtering.

        Args:
            status: Filter by status
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of Dataset objects
        """
        try:
            with self.get_session() as session:
                query = session.query(Dataset)

                if status:
                    query = query.filter(Dataset.status == status)

                query = query.order_by(desc(Dataset.created_time))

                if limit:
                    query = query.limit(limit)

                if offset:
                    query = query.offset(offset)

                return query.all()

        except Exception as e:
            self.logger.error(f"Failed to list datasets: {e}")
            return []

    def update_dataset_status(
        self,
        dataset_name: str,
        version: str,
        status: DatasetStatus,
        quality_metrics: Dict = None
    ) -> bool:
        """
        Update dataset status and optionally quality metrics.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier
            status: New status
            quality_metrics: Quality metrics data

        Returns:
            True if successful
        """
        try:
            with self.transaction() as session:
                dataset = session.query(Dataset).filter(
                    and_(Dataset.dataset_name == dataset_name, Dataset.version == version)
                ).first()

                if not dataset:
                    self.logger.warning(f"Dataset {dataset_name} version {version} not found")
                    return False

                # Update status
                dataset.status = status
                dataset.modified_time = datetime.now()

                # Update quality metrics if provided
                if quality_metrics:
                    self._update_or_create_quality_metrics(session, dataset.id, quality_metrics)

                self.logger.info(f"Updated dataset {dataset_name} status to {status.value}")
                return True

        except Exception as e:
            self.logger.error(f"Failed to update dataset status: {e}")
            return False

    def _update_or_create_quality_metrics(
        self,
        session: Session,
        dataset_id: int,
        quality_data: Dict
    ) -> DataQuality:
        """Update or create data quality metrics."""
        # Check if quality metrics already exist
        quality = session.query(DataQuality).filter(
            DataQuality.dataset_id == dataset_id
        ).first()

        if quality:
            # Update existing metrics
            for key, value in quality_data.items():
                if hasattr(quality, key):
                    setattr(quality, key, value)
        else:
            # Create new quality metrics
            quality = DataQuality(
                dataset_id=dataset_id,
                **quality_data
            )
            session.add(quality)

        return quality

    # Model operations
    def create_model(
        self,
        model_name: str,
        version: str,
        model_type: str,
        parameters: Dict,
        model_path: str,
        model_size: int,
        feature_names: List[str] = None,
        training_dataset_id: int = None,
        training_config: Dict = None,
        tags: Dict = None,
        description: str = None
    ) -> Optional[Model]:
        """
        Create a new model record.

        Args:
            model_name: Name of the model
            version: Version identifier
            model_type: Type of model (xgboost, lightgbm, etc.)
            parameters: Model parameters
            model_path: Path to model file
            model_size: Size of model file in bytes
            feature_names: List of feature names
            training_dataset_id: ID of training dataset
            training_config: Training configuration
            tags: Additional metadata tags
            description: Human-readable description

        Returns:
            Created Model object or None if failed
        """
        try:
            with self.transaction() as session:
                # Check for existing model
                existing = session.query(Model).filter(
                    and_(Model.model_name == model_name, Model.version == version)
                ).first()

                if existing:
                    self.logger.warning(f"Model {model_name} version {version} already exists")
                    return existing

                # Create new model
                model = Model(
                    model_name=model_name,
                    version=version,
                    model_type=model_type,
                    parameters=parameters,
                    model_path=model_path,
                    model_size=model_size,
                    feature_names=feature_names or [],
                    training_dataset_id=training_dataset_id,
                    training_config=training_config,
                    tags=tags or {},
                    description=description
                )

                session.add(model)
                session.flush()

                self.logger.info(f"Created model {model_name} version {version}")
                return model

        except Exception as e:
            self.logger.error(f"Failed to create model: {e}")
            return None

    def get_model(self, model_name: str, version: str) -> Optional[Model]:
        """
        Get model by name and version.

        Args:
            model_name: Name of the model
            version: Version identifier

        Returns:
            Model object or None if not found
        """
        try:
            with self.get_session() as session:
                return session.query(Model).filter(
                    and_(Model.model_name == model_name, Model.version == version)
                ).first()

        except Exception as e:
            self.logger.error(f"Failed to get model: {e}")
            return None

    # Pipeline execution operations
    def create_pipeline_execution(
        self,
        execution_id: str,
        pipeline_name: str,
        stage: PipelineStage,
        model_id: int = None,
        input_dataset_ids: List[int] = None,
        output_dataset_ids: List[int] = None,
        configuration: Dict = None,
        tags: Dict = None,
        notes: str = None
    ) -> Optional[PipelineExecution]:
        """
        Create a new pipeline execution record.

        Args:
            execution_id: Unique execution identifier
            pipeline_name: Name of the pipeline
            stage: Current pipeline stage
            model_id: Associated model ID
            input_dataset_ids: List of input dataset IDs
            output_dataset_ids: List of output dataset IDs
            configuration: Pipeline configuration
            tags: Additional metadata tags
            notes: Execution notes

        Returns:
            Created PipelineExecution object or None if failed
        """
        try:
            with self.transaction() as session:
                # Check for existing execution
                existing = session.query(PipelineExecution).filter(
                    PipelineExecution.execution_id == execution_id
                ).first()

                if existing:
                    self.logger.warning(f"Execution {execution_id} already exists")
                    return existing

                # Create new execution
                execution = PipelineExecution(
                    execution_id=execution_id,
                    pipeline_name=pipeline_name,
                    stage=stage,
                    model_id=model_id,
                    input_dataset_ids=input_dataset_ids or [],
                    output_dataset_ids=output_dataset_ids or [],
                    status='running',
                    progress=0.0,
                    start_time=datetime.now(),
                    configuration=configuration,
                    tags=tags or {},
                    notes=notes
                )

                session.add(execution)
                session.flush()

                self.logger.info(f"Created pipeline execution {execution_id}")
                return execution

        except Exception as e:
            self.logger.error(f"Failed to create pipeline execution: {e}")
            return None

    def update_pipeline_execution(
        self,
        execution_id: str,
        status: str = None,
        progress: float = None,
        end_time: datetime = None,
        success: bool = None,
        error_message: str = None,
        cpu_usage: float = None,
        memory_usage: float = None,
        disk_usage: int = None
    ) -> bool:
        """
        Update pipeline execution status and metrics.

        Args:
            execution_id: Execution identifier
            status: Execution status
            progress: Progress percentage (0.0-1.0)
            end_time: End time
            success: Whether execution was successful
            error_message: Error message if failed
            cpu_usage: CPU usage percentage
            memory_usage: Memory usage in MB
            disk_usage: Disk usage in bytes

        Returns:
            True if successful
        """
        try:
            with self.transaction() as session:
                execution = session.query(PipelineExecution).filter(
                    PipelineExecution.execution_id == execution_id
                ).first()

                if not execution:
                    self.logger.warning(f"Execution {execution_id} not found")
                    return False

                # Update fields if provided
                if status is not None:
                    execution.status = status
                if progress is not None:
                    execution.progress = progress
                if end_time is not None:
                    execution.end_time = end_time
                    # Calculate duration if both start and end times are available
                    if execution.start_time:
                        duration = end_time - execution.start_time
                        execution.duration_seconds = int(duration.total_seconds())
                if success is not None:
                    execution.success = success
                if error_message is not None:
                    execution.error_message = error_message
                if cpu_usage is not None:
                    execution.cpu_usage = cpu_usage
                if memory_usage is not None:
                    execution.memory_usage = memory_usage
                if disk_usage is not None:
                    execution.disk_usage = disk_usage

                self.logger.info(f"Updated pipeline execution {execution_id}")
                return True

        except Exception as e:
            self.logger.error(f"Failed to update pipeline execution: {e}")
            return False

    # Search and query operations
    def search_datasets(
        self,
        name_pattern: str = None,
        status: DatasetStatus = None,
        min_quality: DataQualityLevel = None,
        date_from: datetime = None,
        date_to: datetime = None,
        tags: Dict = None,
        limit: int = None
    ) -> List[Dataset]:
        """
        Search datasets with flexible filtering.

        Args:
            name_pattern: Pattern to match dataset names
            status: Filter by status
            min_quality: Minimum quality level
            date_from: Created after this date
            date_to: Created before this date
            tags: Tags to match (all must be present)
            limit: Maximum number of results

        Returns:
            List of matching Dataset objects
        """
        try:
            with self.get_session() as session:
                query = session.query(Dataset)

                # Apply filters
                if name_pattern:
                    query = query.filter(Dataset.dataset_name.ilike(f'%{name_pattern}%'))

                if status:
                    query = query.filter(Dataset.status == status)

                if date_from:
                    query = query.filter(Dataset.created_time >= date_from)

                if date_to:
                    query = query.filter(Dataset.created_time <= date_to)

                if tags:
                    for key, value in tags.items():
                        query = query.filter(
                            Dataset.tags[key].astext == str(value)
                        )

                # Join with quality metrics for quality filtering
                if min_quality:
                    query = query.join(DataQuality).filter(
                        DataQuality.quality_level == min_quality
                    )

                # Order by creation time (newest first)
                query = query.order_by(desc(Dataset.created_time))

                if limit:
                    query = query.limit(limit)

                return query.all()

        except Exception as e:
            self.logger.error(f"Failed to search datasets: {e}")
            return []

    def get_dataset_statistics(self) -> Dict[str, Any]:
        """
        Get comprehensive dataset statistics.

        Returns:
            Dictionary with dataset statistics
        """
        try:
            with self.get_session() as session:
                # Basic counts
                total_datasets = session.query(func.count(Dataset.id)).scalar()
                datasets_by_status = session.query(
                    Dataset.status, func.count(Dataset.id)
                ).group_by(Dataset.status).all()

                # Size statistics
                total_size = session.query(func.sum(Dataset.file_size)).scalar() or 0
                avg_size = session.query(func.avg(Dataset.file_size)).scalar() or 0

                # Quality statistics
                quality_stats = session.query(
                    DataQuality.quality_level, func.count(DataQuality.id)
                ).group_by(DataQuality.quality_level).all()

                # Recent activity
                recent_datasets = session.query(Dataset).filter(
                    Dataset.created_time >= datetime.now() - timedelta(days=7)
                ).count()

                return {
                    'total_datasets': total_datasets,
                    'total_size_bytes': total_size,
                    'average_size_bytes': avg_size,
                    'datasets_by_status': dict(datasets_by_status),
                    'datasets_by_quality': dict(quality_stats),
                    'recent_datasets_7d': recent_datasets,
                    'last_updated': datetime.now()
                }

        except Exception as e:
            self.logger.error(f"Failed to get dataset statistics: {e}")
            return {}

    # Health check and maintenance
    def health_check(self) -> Dict[str, Any]:
        """
        Perform database health check.

        Returns:
            Dictionary with health check results
        """
        try:
            with self.get_session() as session:
                # Test basic connectivity
                start_time = datetime.now()
                result = session.execute(text("SELECT 1")).fetchone()
                query_time = (datetime.now() - start_time).total_seconds()

                # Get database info
                db_info = {
                    'connected': result is not None,
                    'query_time_seconds': query_time,
                    'database_url': self.db_manager.database_url.split('://')[0] + '://***',  # Hide credentials
                }

                # Get migration status
                migration_status = self.migration_service.get_status()

                # Get table counts
                table_counts = {}
                for table_name in ['datasets', 'models', 'pipeline_executions', 'data_quality']:
                    try:
                        count = session.execute(
                            text(f"SELECT COUNT(*) FROM groundwater.{table_name}")
                        ).scalar()
                        table_counts[table_name] = count
                    except Exception:
                        table_counts[table_name] = 0

                return {
                    'healthy': db_info['connected'],
                    'database': db_info,
                    'migration_status': migration_status,
                    'table_counts': table_counts,
                    'timestamp': datetime.now()
                }

        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return {
                'healthy': False,
                'error': str(e),
                'timestamp': datetime.now()
            }

    def cleanup_old_records(self, days_to_keep: int = 365) -> Dict[str, int]:
        """
        Clean up old records based on retention policy.

        Args:
            days_to_keep: Number of days of data to retain

        Returns:
            Dictionary with cleanup statistics
        """
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            deleted_counts = {}

            with self.transaction() as session:
                # Clean up old pipeline executions
                executions_deleted = session.query(PipelineExecution).filter(
                    PipelineExecution.created_time < cutoff_date
                ).delete()

                deleted_counts['pipeline_executions'] = executions_deleted

                # Clean up deprecated datasets (older than cutoff and not recently accessed)
                datasets_deleted = session.query(Dataset).filter(
                    and_(
                        Dataset.created_time < cutoff_date,
                        or_(
                            Dataset.last_accessed.is_(None),
                            Dataset.last_accessed < cutoff_date - timedelta(days=30)
                        ),
                        Dataset.status == DatasetStatus.DEPRECATED
                    )
                ).delete()

                deleted_counts['datasets'] = datasets_deleted

                self.logger.info(f"Cleaned up {sum(deleted_counts.values())} old records")
                return deleted_counts

        except Exception as e:
            self.logger.error(f"Failed to cleanup old records: {e}")
            return {}


# Convenience functions
def get_database_service(database_url: str = None) -> DatabaseService:
    """Get or create database service instance."""
    return DatabaseService(database_url)


def create_dataset_from_metadata(metadata_dict: Dict[str, Any]) -> Optional[Dataset]:
    """
    Create a dataset from metadata dictionary (for migration from file-based system).

    Args:
        metadata_dict: Metadata dictionary in the format used by the file-based system

    Returns:
        Created Dataset object or None if failed
    """
    db_service = DatabaseService()

    try:
        return db_service.create_dataset(
            dataset_name=metadata_dict['dataset_name'],
            version=metadata_dict['version'],
            file_path=metadata_dict['file_path'],
            file_format=metadata_dict['file_format'],
            file_size=metadata_dict['file_size'],
            row_count=metadata_dict['row_count'],
            column_count=metadata_dict['column_count'],
            data_types=metadata_dict['data_types'],
            checksum=metadata_dict['checksum'],
            compression=metadata_dict.get('compression'),
            geospatial_info=metadata_dict.get('geospatial_info'),
            tags=metadata_dict.get('tags', {}),
            description=f"Migrated from file-based system: {metadata_dict.get('created_time', '')}"
        )
    except Exception as e:
        logging.error(f"Failed to create dataset from metadata: {e}")
        return None


# Export database service and functions
__all__ = [
    'DatabaseService',
    'DatabaseConnectionError',
    'DatabaseTransactionError',
    'get_database_service',
    'create_dataset_from_metadata'
]