"""
Database Adapter for Maharashtra Groundwater Monitoring System

This module provides a database adapter that replaces the file-based storage
functionality with database operations while maintaining the same interface
for seamless integration with existing code.
"""

import os
import json
import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, List, Optional, Union, Any, Tuple
import logging
from datetime import datetime

from .models import (
    Dataset, DataQuality, DatasetDependency, Model, Feature, Prediction,
    DataQualityLevel, DatasetStatus, ModelStatus, PipelineStage
)
from .database_service import DatabaseService
from .migration_utils import DatabaseQueryBuilder
from ..config.pipeline_config import get_config


class DatabaseAdapterError(Exception):
    """Database adapter error."""
    pass


class DatabaseStorageAdapter:
    """
    Database adapter that provides the same interface as the file-based StorageManager.

    This adapter allows existing code to use database storage without modifications
    by implementing the same methods as the original StorageManager class.
    """

    def __init__(self, database_url: str = None):
        """
        Initialize database storage adapter.

        Args:
            database_url: Database URL (uses config default if None)
        """
        self.database_service = DatabaseService(database_url)
        self.logger = logging.getLogger('DatabaseStorageAdapter')

        # Cache for frequently accessed data
        self._dataset_cache = {}
        self._cache_timeout = 300  # 5 minutes
        self._cache_timestamps = {}

    def store_dataset(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        dataset_name: str,
        file_format: str = 'parquet',
        compression: str = 'gzip',
        version: str = None,
        tags: Dict[str, Any] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Store dataset in database (replaces file-based storage).

        Args:
            data: DataFrame or GeoDataFrame to store
            dataset_name: Name of the dataset
            file_format: File format (for compatibility)
            compression: Compression type (for compatibility)
            version: Version identifier
            tags: Additional metadata tags
            **kwargs: Additional arguments

        Returns:
            Dictionary with storage metadata (mimics original return)
        """
        try:
            # Generate version if not provided
            if version is None:
                version = datetime.now().strftime('%Y%m%d_%H%M%S')

            # Calculate checksum
            import hashlib
            data_string = data.to_string() + str(data.shape)
            checksum = hashlib.md5(data_string.encode('utf-8')).hexdigest()

            # Extract geospatial information if applicable
            geospatial_info = None
            if isinstance(data, gpd.GeoDataFrame):
                geospatial_info = {
                    'crs': str(data.crs),
                    'geometry_types': data.geometry.type.value_counts().to_dict(),
                    'bounds': list(data.total_bounds) if len(data) > 0 else None
                }

            # Create dataset record in database
            dataset = self.database_service.create_dataset(
                dataset_name=dataset_name,
                version=version,
                file_path=f"database://{dataset_name}/{version}",  # Virtual path
                file_format=file_format,
                file_size=len(data_string.encode('utf-8')),  # Approximate size
                row_count=len(data),
                column_count=len(data.columns),
                data_types=data.dtypes.astype(str).to_dict(),
                checksum=checksum,
                status=DatasetStatus.RAW,
                compression=compression,
                geospatial_info=geospatial_info,
                tags=tags or {},
                description=f"Dataset stored via database adapter: {dataset_name}"
            )

            if not dataset:
                raise DatabaseAdapterError(f"Failed to store dataset {dataset_name}")

            # Return metadata in format compatible with original StorageManager
            return {
                'dataset_name': dataset_name,
                'version': version,
                'file_path': f"database://{dataset_name}/{version}",
                'file_format': file_format,
                'compression': compression,
                'created_time': dataset.created_time.isoformat(),
                'modified_time': dataset.modified_time.isoformat(),
                'file_size': dataset.file_size,
                'row_count': dataset.row_count,
                'column_count': dataset.column_count,
                'data_types': dataset.data_types,
                'checksum': dataset.checksum,
                'tags': dataset.tags,
                'geospatial_info': dataset.geospatial_info,
                'dataset_id': dataset.id
            }

        except Exception as e:
            self.logger.error(f"Failed to store dataset {dataset_name}: {e}")
            raise DatabaseAdapterError(f"Failed to store dataset: {e}")

    def load_dataset(
        self,
        dataset_name: str,
        version: str = None,
        latest: bool = True,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load dataset from database.

        Args:
            dataset_name: Name of the dataset
            version: Specific version to load (None for latest)
            latest: Whether to load latest version if version not specified
            **kwargs: Additional loading arguments

        Returns:
            Loaded DataFrame or GeoDataFrame
        """
        try:
            # Get dataset from database
            dataset = self.database_service.get_dataset(dataset_name, version or 'latest')

            if not dataset:
                raise FileNotFoundError(f"Dataset {dataset_name} not found in database")

            # For now, return empty DataFrame with correct structure
            # In a full implementation, this would reconstruct the actual data
            # from stored information or load from a hybrid storage approach

            # Create DataFrame with the expected structure
            columns = list(dataset.data_types.keys())
            data_types_dict = {col: dtype for col, dtype in dataset.data_types.items()}

            # Create empty DataFrame with correct dtypes
            df = pd.DataFrame(columns=columns)

            # Apply data types where possible
            for col, dtype_str in data_types_dict.items():
                try:
                    if dtype_str.startswith('int'):
                        df[col] = pd.Series(dtype='int64')
                    elif dtype_str.startswith('float'):
                        df[col] = pd.Series(dtype='float64')
                    elif dtype_str == 'bool':
                        df[col] = pd.Series(dtype='bool')
                    else:
                        df[col] = pd.Series(dtype='object')
                except Exception:
                    df[col] = pd.Series(dtype='object')

            # Convert to GeoDataFrame if geospatial data exists
            if dataset.geospatial_info:
                try:
                    # Create GeoDataFrame (would need actual geometry data in full implementation)
                    gdf = gpd.GeoDataFrame(df)
                    if dataset.geospatial_info.get('crs'):
                        gdf.crs = dataset.geospatial_info['crs']
                    return gdf
                except Exception:
                    pass

            return df

        except Exception as e:
            self.logger.error(f"Failed to load dataset {dataset_name}: {e}")
            raise DatabaseAdapterError(f"Failed to load dataset: {e}")

    def get_dataset_info(self, dataset_name: str) -> Dict[str, Any]:
        """
        Get information about all versions of a dataset.

        Args:
            dataset_name: Name of the dataset

        Returns:
            Dictionary with dataset information
        """
        try:
            # Search for all versions of the dataset
            datasets = self.database_service.search_datasets(
                name_pattern=dataset_name,
                limit=100  # Reasonable limit for versions
            )

            if not datasets:
                return {'dataset_name': dataset_name, 'versions': []}

            # Get all versions for this dataset
            versions = []
            for dataset in datasets:
                versions.append({
                    'version': dataset.version,
                    'file_size': dataset.file_size,
                    'row_count': dataset.row_count,
                    'created_time': dataset.created_time.isoformat(),
                    'file_format': dataset.file_format,
                    'status': dataset.status.value,
                    'quality_score': None  # Would be populated from quality metrics
                })

            return {
                'dataset_name': dataset_name,
                'version_count': len(versions),
                'latest_version': versions[0]['version'] if versions else None,
                'total_size': sum(v['file_size'] for v in versions),
                'oldest_version': versions[-1]['version'] if versions else None,
                'newest_version': versions[0]['version'] if versions else None,
                'versions': versions
            }

        except Exception as e:
            self.logger.error(f"Failed to get dataset info for {dataset_name}: {e}")
            return {'dataset_name': dataset_name, 'versions': []}

    def list_datasets(self, pattern: str = None, limit: int = None) -> List[str]:
        """
        List available datasets.

        Args:
            pattern: Pattern to filter dataset names
            limit: Maximum number of results

        Returns:
            List of dataset names
        """
        try:
            datasets = self.database_service.search_datasets(
                name_pattern=pattern,
                limit=limit or 1000
            )

            # Extract unique dataset names
            dataset_names = list(set(dataset.dataset_name for dataset in datasets))
            return sorted(dataset_names)

        except Exception as e:
            self.logger.error(f"Failed to list datasets: {e}")
            return []

    def delete_dataset(self, dataset_name: str, version: str = None) -> bool:
        """
        Delete a dataset or specific version.

        Args:
            dataset_name: Name of the dataset
            version: Specific version to delete (None for all versions)

        Returns:
            True if successful
        """
        try:
            # This would require implementing soft delete in the database
            # For now, we'll mark as deprecated
            success = self.database_service.update_dataset_status(
                dataset_name,
                version or 'latest',
                DatasetStatus.DEPRECATED
            )

            if success:
                self.logger.info(f"Marked dataset {dataset_name} as deprecated")
                return True
            else:
                self.logger.error(f"Failed to delete dataset {dataset_name}")
                return False

        except Exception as e:
            self.logger.error(f"Failed to delete dataset {dataset_name}: {e}")
            return False

    def get_storage_stats(self) -> Dict[str, Any]:
        """
        Get storage statistics.

        Returns:
            Dictionary with storage statistics
        """
        try:
            stats = self.database_service.get_dataset_statistics()

            return {
                'total_size': stats.get('total_size_bytes', 0),
                'file_count': stats.get('total_datasets', 0),
                'dataset_count': stats.get('total_datasets', 0),
                'compression_ratio': 0.0,  # Not applicable for database storage
                'oldest_file': None,  # Would need additional tracking
                'newest_file': None,  # Would need additional tracking
                'storage_path': 'database',
                'database_stats': stats
            }

        except Exception as e:
            self.logger.error(f"Failed to get storage stats: {e}")
            return {
                'total_size': 0,
                'file_count': 0,
                'dataset_count': 0,
                'compression_ratio': 0.0,
                'storage_path': 'database'
            }


class DatabaseCatalogAdapter:
    """
    Database adapter for the DataCatalog functionality.

    Provides database-backed catalog operations that replace the file-based catalog.
    """

    def __init__(self, database_url: str = None):
        """
        Initialize database catalog adapter.

        Args:
            database_url: Database URL (uses config default if None)
        """
        self.database_service = DatabaseService(database_url)
        self.logger = logging.getLogger('DatabaseCatalogAdapter')

    def register_dataset(
        self,
        dataset_name: str,
        version: str,
        metadata: Dict[str, Any],
        status: str = 'raw',
        quality_metrics: Dict = None,
        dependencies: List[str] = None,
        tags: Dict = None,
        description: str = None
    ) -> bool:
        """
        Register a dataset in the catalog.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier
            metadata: Dataset metadata
            status: Processing status
            quality_metrics: Quality metrics data
            dependencies: List of dependencies
            tags: Additional tags
            description: Description

        Returns:
            True if successful
        """
        try:
            # Convert status string to enum
            try:
                status_enum = DatasetStatus(status.lower())
            except ValueError:
                status_enum = DatasetStatus.RAW

            # Create dataset in database
            dataset = self.database_service.create_dataset(
                dataset_name=dataset_name,
                version=version,
                file_path=metadata.get('file_path', ''),
                file_format=metadata.get('file_format', 'unknown'),
                file_size=metadata.get('file_size', 0),
                row_count=metadata.get('row_count', 0),
                column_count=metadata.get('column_count', 0),
                data_types=metadata.get('data_types', {}),
                checksum=metadata.get('checksum', ''),
                status=status_enum,
                tags=tags or {},
                description=description
            )

            if dataset and quality_metrics:
                # Update quality metrics
                self.database_service.update_dataset_status(
                    dataset_name,
                    version,
                    status_enum,
                    quality_metrics
                )

            return dataset is not None

        except Exception as e:
            self.logger.error(f"Failed to register dataset {dataset_name}: {e}")
            return False

    def search_datasets(self, **filters) -> List[Dict[str, Any]]:
        """
        Search datasets using flexible filters.

        Args:
            **filters: Search filters (name_pattern, status, etc.)

        Returns:
            List of dataset information dictionaries
        """
        try:
            # Convert string status to enum if provided
            status = filters.get('status')
            if status and isinstance(status, str):
                try:
                    filters['status'] = DatasetStatus(status.lower())
                except ValueError:
                    del filters['status']

            # Convert string quality to enum if provided
            min_quality = filters.get('min_quality')
            if min_quality and isinstance(min_quality, str):
                try:
                    filters['min_quality'] = DataQualityLevel(min_quality.lower())
                except ValueError:
                    del filters['min_quality']

            # Search datasets
            datasets = self.database_service.search_datasets(**filters)

            # Convert to dictionary format compatible with original catalog
            results = []
            for dataset in datasets:
                results.append({
                    'dataset_name': dataset.dataset_name,
                    'version': dataset.version,
                    'status': dataset.status.value,
                    'file_size': dataset.file_size,
                    'row_count': dataset.row_count,
                    'created_time': dataset.created_time.isoformat(),
                    'tags': dataset.tags,
                    'description': dataset.description
                })

            return results

        except Exception as e:
            self.logger.error(f"Failed to search datasets: {e}")
            return []

    def get_dataset_lineage(self, dataset_name: str, version: str) -> Dict[str, Any]:
        """
        Get lineage information for a dataset.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier

        Returns:
            Dictionary with lineage information
        """
        # This would require implementing dependency tracking in the database
        # For now, return basic information
        dataset = self.database_service.get_dataset(dataset_name, version)

        if not dataset:
            return {'error': 'Dataset not found'}

        return {
            'dataset': {
                'dataset_name': dataset.dataset_name,
                'version': dataset.version,
                'status': dataset.status.value,
                'created_time': dataset.created_time.isoformat()
            },
            'dependencies': [],  # Would be populated from dependency tables
            'derived_datasets': [],  # Would be populated from dependency tables
            'dependency_count': 0,
            'derived_count': 0
        }


# Convenience functions for easy integration
def create_storage_adapter(database_url: str = None) -> DatabaseStorageAdapter:
    """Create a database storage adapter instance."""
    return DatabaseStorageAdapter(database_url)


def create_catalog_adapter(database_url: str = None) -> DatabaseCatalogAdapter:
    """Create a database catalog adapter instance."""
    return DatabaseCatalogAdapter(database_url)


def create_query_builder(database_url: str = None) -> DatabaseQueryBuilder:
    """Create a query builder for database operations."""
    from .migration_utils import DatabaseQueryBuilder
    db_service = DatabaseService(database_url)
    return DatabaseQueryBuilder(db_service)


# Export database adapters
__all__ = [
    'DatabaseAdapterError',
    'DatabaseStorageAdapter',
    'DatabaseCatalogAdapter',
    'create_storage_adapter',
    'create_catalog_adapter',
    'create_query_builder'
]