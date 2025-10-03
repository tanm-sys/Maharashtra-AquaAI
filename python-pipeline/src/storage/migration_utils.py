"""
Migration Utilities for Maharashtra Groundwater Monitoring System

This module provides utilities to migrate from the file-based storage system
to the new SQLAlchemy ORM-based database system while preserving all functionality.
"""

import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import logging
from datetime import datetime

from .models import (
    Dataset, DataQuality, DatasetDependency, Model, Feature, Prediction,
    DataQualityLevel, DatasetStatus, ModelStatus, PipelineStage
)
from .database_service import DatabaseService, create_dataset_from_metadata
from ..config.pipeline_config import get_config


class DataMigrationError(Exception):
    """Data migration error."""
    pass


class MigrationReport:
    """
    Report for migration operations.

    Tracks migration progress, success/failure counts, and errors.
    """

    def __init__(self, migration_type: str):
        """
        Initialize migration report.

        Args:
            migration_type: Type of migration being performed
        """
        self.migration_type = migration_type
        self.start_time = datetime.now()
        self.end_time: Optional[datetime] = None

        # Counters
        self.total_items = 0
        self.successful_items = 0
        self.failed_items = 0
        self.skipped_items = 0

        # Details
        self.errors: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []
        self.migrated_items: List[str] = []

    def add_success(self, item_id: str, message: str = None):
        """Add successful migration."""
        self.successful_items += 1
        self.migrated_items.append(item_id)
        if message:
            self.warnings.append({'item_id': item_id, 'message': message, 'type': 'success'})

    def add_failure(self, item_id: str, error: str):
        """Add failed migration."""
        self.failed_items += 1
        self.errors.append({'item_id': item_id, 'error': error, 'type': 'error'})

    def add_skip(self, item_id: str, reason: str):
        """Add skipped migration."""
        self.skipped_items += 1
        self.warnings.append({'item_id': item_id, 'message': reason, 'type': 'skip'})

    def add_warning(self, item_id: str, message: str):
        """Add warning during migration."""
        self.warnings.append({'item_id': item_id, 'message': message, 'type': 'warning'})

    def finalize(self):
        """Finalize migration report."""
        self.end_time = datetime.now()

    @property
    def duration_seconds(self) -> float:
        """Get migration duration in seconds."""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return (datetime.now() - self.start_time).total_seconds()

    @property
    def success_rate(self) -> float:
        """Get migration success rate as percentage."""
        if self.total_items == 0:
            return 100.0
        return (self.successful_items / self.total_items) * 100.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary."""
        return {
            'migration_type': self.migration_type,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration_seconds': self.duration_seconds,
            'total_items': self.total_items,
            'successful_items': self.successful_items,
            'failed_items': self.failed_items,
            'skipped_items': self.skipped_items,
            'success_rate': self.success_rate,
            'errors': self.errors,
            'warnings': self.warnings,
            'migrated_items': self.migrated_items
        }


class FileBasedStorageScanner:
    """
    Scanner for existing file-based storage system.

    Scans the current file-based storage to identify datasets and metadata
    that need to be migrated to the database.
    """

    def __init__(self, base_path: str = None):
        """
        Initialize storage scanner.

        Args:
            base_path: Base path for data storage (uses config default if None)
        """
        if base_path is None:
            config = get_config()
            base_path = config.get('data', {}).get('processed_data_path', '../../data/processed')

        self.base_path = Path(base_path)
        self.logger = logging.getLogger('FileBasedStorageScanner')

    def scan_datasets(self) -> List[Dict[str, Any]]:
        """
        Scan for existing datasets in file-based storage.

        Returns:
            List of dataset metadata dictionaries
        """
        datasets = []

        if not self.base_path.exists():
            self.logger.warning(f"Data path {self.base_path} does not exist")
            return datasets

        # Look for dataset directories
        for dataset_dir in self.base_path.iterdir():
            if dataset_dir.is_dir() and not dataset_dir.name.startswith('.'):
                dataset_info = self._scan_dataset_directory(dataset_dir)
                if dataset_info:
                    datasets.append(dataset_info)

        self.logger.info(f"Found {len(datasets)} datasets to migrate")
        return datasets

    def _scan_dataset_directory(self, dataset_dir: Path) -> Optional[Dict[str, Any]]:
        """Scan a single dataset directory for metadata and files."""
        try:
            dataset_name = dataset_dir.name

            # Look for metadata files
            metadata_files = list(dataset_dir.glob('**/datasets.json'))
            if not metadata_files:
                self.logger.warning(f"No metadata found for dataset {dataset_name}")
                return None

            # Use the most recent metadata file
            metadata_file = max(metadata_files, key=lambda f: f.stat().st_mtime)

            # Load metadata
            with open(metadata_file, 'r') as f:
                all_metadata = json.load(f)

            # Get all versions for this dataset
            dataset_versions = []
            for key, metadata in all_metadata.items():
                if metadata.get('dataset_name') == dataset_name:
                    dataset_versions.append(metadata)

            if not dataset_versions:
                self.logger.warning(f"No versions found for dataset {dataset_name}")
                return None

            # Return the most recent version
            latest_version = max(dataset_versions, key=lambda v: v.get('created_time', ''))

            # Verify file exists
            file_path = latest_version.get('file_path', '')
            if file_path and not Path(file_path).exists():
                self.logger.warning(f"Data file not found: {file_path}")
                return None

            return latest_version

        except Exception as e:
            self.logger.error(f"Error scanning dataset {dataset_dir}: {e}")
            return None

    def scan_model_files(self) -> List[Dict[str, Any]]:
        """
        Scan for existing model files.

        Returns:
            List of model metadata dictionaries
        """
        models = []

        # Get model path from config
        config = get_config()
        model_path = Path(config.get('data', {}).get('model_path', '../../data/models'))

        if not model_path.exists():
            self.logger.warning(f"Model path {model_path} does not exist")
            return models

        # Look for model directories
        for model_dir in model_path.iterdir():
            if model_dir.is_dir() and not model_dir.name.startswith('.'):
                model_info = self._scan_model_directory(model_dir)
                if model_info:
                    models.append(model_info)

        self.logger.info(f"Found {len(models)} models to migrate")
        return models

    def _scan_model_directory(self, model_dir: Path) -> Optional[Dict[str, Any]]:
        """Scan a single model directory for metadata and files."""
        try:
            model_name = model_dir.name

            # Look for metadata files
            metadata_files = list(model_dir.glob('**/metadata.json'))
            if not metadata_files:
                self.logger.warning(f"No metadata found for model {model_name}")
                return None

            # Use the most recent metadata file
            metadata_file = max(metadata_files, key=lambda f: f.stat().st_mtime)

            # Load metadata
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)

            # Verify model file exists
            model_file = metadata.get('model_path', '')
            if model_file and not Path(model_file).exists():
                self.logger.warning(f"Model file not found: {model_file}")
                return None

            return metadata

        except Exception as e:
            self.logger.error(f"Error scanning model {model_dir}: {e}")
            return None


class DatabaseMigrator:
    """
    Main migrator class for transitioning from file-based to database storage.

    Handles the complete migration process while preserving all existing functionality.
    """

    def __init__(self, database_url: str = None):
        """
        Initialize database migrator.

        Args:
            database_url: Database URL (uses config default if None)
        """
        self.database_service = DatabaseService(database_url)
        self.scanner = FileBasedStorageScanner()
        self.logger = logging.getLogger('DatabaseMigrator')

    def migrate_datasets(self, dry_run: bool = False) -> MigrationReport:
        """
        Migrate datasets from file-based storage to database.

        Args:
            dry_run: If True, only scan and report without migrating

        Returns:
            Migration report with results
        """
        report = MigrationReport('dataset_migration')

        try:
            # Scan existing datasets
            datasets = self.scanner.scan_datasets()
            report.total_items = len(datasets)

            if dry_run:
                self.logger.info(f"Dry run: Found {len(datasets)} datasets to migrate")
                for dataset in datasets:
                    report.add_success(dataset.get('dataset_name', 'unknown'), "Would migrate")
                report.finalize()
                return report

            # Migrate each dataset
            for dataset_metadata in datasets:
                try:
                    dataset_name = dataset_metadata.get('dataset_name', 'unknown')
                    version = dataset_metadata.get('version', 'unknown')

                    # Check if already exists in database
                    existing = self.database_service.get_dataset(dataset_name, version)
                    if existing:
                        report.add_skip(f"{dataset_name}_{version}", "Already exists in database")
                        continue

                    # Create dataset in database
                    dataset = create_dataset_from_metadata(dataset_metadata)
                    if dataset:
                        report.add_success(f"{dataset_name}_{version}", "Successfully migrated")

                        # Migrate quality metrics if available
                        self._migrate_quality_metrics(dataset.id, dataset_metadata)

                    else:
                        report.add_failure(f"{dataset_name}_{version}", "Failed to create dataset")

                except Exception as e:
                    dataset_name = dataset_metadata.get('dataset_name', 'unknown')
                    version = dataset_metadata.get('version', 'unknown')
                    report.add_failure(f"{dataset_name}_{version}", str(e))

            report.finalize()
            self.logger.info(f"Dataset migration completed: {report.success_rate:.1f}% success rate")
            return report

        except Exception as e:
            self.logger.error(f"Dataset migration failed: {e}")
            report.add_failure('migration_process', str(e))
            report.finalize()
            return report

    def _migrate_quality_metrics(self, dataset_id: int, dataset_metadata: Dict[str, Any]):
        """Migrate quality metrics for a dataset."""
        # This would be implemented when we have quality metrics in the file-based system
        # For now, it's a placeholder for future implementation
        pass

    def migrate_models(self, dry_run: bool = False) -> MigrationReport:
        """
        Migrate models from file-based storage to database.

        Args:
            dry_run: If True, only scan and report without migrating

        Returns:
            Migration report with results
        """
        report = MigrationReport('model_migration')

        try:
            # Scan existing models
            models = self.scanner.scan_model_files()
            report.total_items = len(models)

            if dry_run:
                self.logger.info(f"Dry run: Found {len(models)} models to migrate")
                for model in models:
                    report.add_success(model.get('model_name', 'unknown'), "Would migrate")
                report.finalize()
                return report

            # Migrate each model
            for model_metadata in models:
                try:
                    model_name = model_metadata.get('model_name', 'unknown')
                    version = model_metadata.get('version', 'unknown')

                    # Check if already exists in database
                    existing = self.database_service.get_model(model_name, version)
                    if existing:
                        report.add_skip(f"{model_name}_{version}", "Already exists in database")
                        continue

                    # Create model in database
                    model = self.database_service.create_model(
                        model_name=model_name,
                        version=version,
                        model_type=model_metadata.get('model_type', 'unknown'),
                        parameters=model_metadata.get('parameters', {}),
                        model_path=model_metadata.get('model_path', ''),
                        model_size=model_metadata.get('model_size', 0),
                        feature_names=model_metadata.get('feature_names', []),
                        training_config=model_metadata.get('training_config', {}),
                        tags=model_metadata.get('tags', {}),
                        description=model_metadata.get('description', '')
                    )

                    if model:
                        report.add_success(f"{model_name}_{version}", "Successfully migrated")
                    else:
                        report.add_failure(f"{model_name}_{version}", "Failed to create model")

                except Exception as e:
                    model_name = model_metadata.get('model_name', 'unknown')
                    version = model_metadata.get('version', 'unknown')
                    report.add_failure(f"{model_name}_{version}", str(e))

            report.finalize()
            self.logger.info(f"Model migration completed: {report.success_rate:.1f}% success rate")
            return report

    def migrate_all(self, dry_run: bool = False) -> Dict[str, MigrationReport]:
        """
        Migrate all data from file-based storage to database.

        Args:
            dry_run: If True, only scan and report without migrating

        Returns:
            Dictionary of migration reports by type
        """
        reports = {}

        self.logger.info("Starting complete migration from file-based to database storage")

        # Migrate datasets
        reports['datasets'] = self.migrate_datasets(dry_run)

        # Migrate models
        reports['models'] = self.migrate_models(dry_run)

        # Log summary
        total_success = sum(r.successful_items for r in reports.values())
        total_items = sum(r.total_items for r in reports.values())

        if dry_run:
            self.logger.info(f"Dry run completed: {total_items} items would be migrated")
        else:
            self.logger.info(f"Migration completed: {total_success}/{total_items} items migrated successfully")

        return reports


class DatabaseQueryBuilder:
    """
    Query builder for database operations.

    Provides a fluent interface for building complex queries while maintaining
    compatibility with the existing file-based query patterns.
    """

    def __init__(self, database_service: DatabaseService):
        """
        Initialize query builder.

        Args:
            database_service: Database service instance
        """
        self.database_service = database_service
        self.query_parts = []
        self.filters = {}
        self.order_by = None
        self.limit_value = None

    def filter_by_name(self, pattern: str):
        """Filter by dataset name pattern."""
        self.filters['name_pattern'] = pattern
        return self

    def filter_by_status(self, status: DatasetStatus):
        """Filter by dataset status."""
        self.filters['status'] = status
        return self

    def filter_by_quality(self, min_quality: DataQualityLevel):
        """Filter by minimum quality level."""
        self.filters['min_quality'] = min_quality
        return self

    def filter_by_date_range(self, start_date: datetime = None, end_date: datetime = None):
        """Filter by creation date range."""
        if start_date:
            self.filters['start_date'] = start_date
        if end_date:
            self.filters['end_date'] = end_date
        return self

    def sort_by_date(self, order: str = 'desc'):
        """Sort by creation date."""
        self.order_by = ('created_time', order)
        return self

    def sort_by_size(self, order: str = 'desc'):
        """Sort by file size."""
        self.order_by = ('file_size', order)
        return self

    def limit_results(self, limit: int):
        """Limit number of results."""
        self.limit_value = limit
        return self

    def execute(self) -> List[Dataset]:
        """Execute the built query."""
        return self.database_service.search_datasets(
            name_pattern=self.filters.get('name_pattern'),
            status=self.filters.get('status'),
            min_quality=self.filters.get('min_quality'),
            date_from=self.filters.get('start_date'),
            date_to=self.filters.get('end_date'),
            limit=self.limit_value
        )


# Convenience functions for easy migration
def migrate_datasets_to_database(database_url: str = None, dry_run: bool = False) -> MigrationReport:
    """Migrate datasets from file-based storage to database."""
    migrator = DatabaseMigrator(database_url)
    return migrator.migrate_datasets(dry_run)


def migrate_models_to_database(database_url: str = None, dry_run: bool = False) -> MigrationReport:
    """Migrate models from file-based storage to database."""
    migrator = DatabaseMigrator(database_url)
    return migrator.migrate_models(dry_run)


def perform_full_migration(database_url: str = None, dry_run: bool = False) -> Dict[str, MigrationReport]:
    """Perform complete migration from file-based to database storage."""
    migrator = DatabaseMigrator(database_url)
    return migrator.migrate_all(dry_run)


def create_query_builder(database_url: str = None) -> DatabaseQueryBuilder:
    """Create a query builder for database operations."""
    db_service = DatabaseService(database_url)
    return DatabaseQueryBuilder(db_service)


# Export migration utilities
__all__ = [
    'MigrationReport',
    'FileBasedStorageScanner',
    'DatabaseMigrator',
    'DatabaseQueryBuilder',
    'DataMigrationError',
    'migrate_datasets_to_database',
    'migrate_models_to_database',
    'perform_full_migration',
    'create_query_builder'
]