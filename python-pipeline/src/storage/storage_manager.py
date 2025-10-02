"""
Storage Manager for Maharashtra Groundwater Monitoring Pipeline

This module handles local file management with compression, data versioning,
archival strategies, metadata tracking, and automatic cleanup of old data.
"""

import os
import shutil
import pandas as pd
import geopandas as gpd
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union, Any
import logging
import json
import gzip
import hashlib
import pickle
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
import warnings

from ..config.pipeline_config import get_config


@dataclass
class DatasetMetadata:
    """Metadata for stored datasets."""

    dataset_name: str
    file_path: str
    file_format: str
    compression: Optional[str]
    created_time: datetime
    modified_time: datetime
    file_size: int
    row_count: int
    column_count: int
    data_types: Dict[str, str]
    checksum: str
    version: str
    tags: Dict[str, Any]
    geospatial_info: Optional[Dict[str, Any]] = None


@dataclass
class StorageStats:
    """Storage statistics and information."""

    total_size: int
    file_count: int
    dataset_count: int
    compression_ratio: float
    oldest_file: Optional[datetime]
    newest_file: Optional[datetime]
    storage_path: str


class CompressionHandler:
    """Handle data compression and decompression."""

    @staticmethod
    def compress_dataframe(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        format: str = 'parquet',
        compression: str = 'gzip',
        **kwargs
    ) -> bytes:
        """
        Compress DataFrame to bytes.

        Args:
            data: DataFrame or GeoDataFrame to compress
            format: Output format ('parquet', 'csv', 'json')
            compression: Compression type
            **kwargs: Additional arguments for format

        Returns:
            Compressed data as bytes
        """
        if format == 'parquet':
            return data.to_parquet(compression=compression, **kwargs)
        elif format == 'csv':
            csv_string = data.to_csv(compression=compression, **kwargs)
            return csv_string.encode('utf-8')
        elif format == 'json':
            json_string = data.to_json(compression=compression, **kwargs)
            return json_string.encode('utf-8')
        else:
            raise ValueError(f"Unsupported format: {format}")

    @staticmethod
    def decompress_dataframe(
        data_bytes: bytes,
        format: str = 'parquet',
        compression: str = 'gzip',
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Decompress bytes to DataFrame.

        Args:
            data_bytes: Compressed data bytes
            format: Original format ('parquet', 'csv', 'json')
            compression: Compression type
            **kwargs: Additional arguments for format

        Returns:
            Decompressed DataFrame or GeoDataFrame
        """
        if format == 'parquet':
            import io
            buffer = io.BytesIO(data_bytes)
            return pd.read_parquet(buffer, **kwargs)
        elif format == 'csv':
            csv_string = data_bytes.decode('utf-8')
            import io
            buffer = io.StringIO(csv_string)
            return pd.read_csv(buffer, **kwargs)
        elif format == 'json':
            json_string = data_bytes.decode('utf-8')
            return pd.read_json(io.StringIO(json_string), **kwargs)
        else:
            raise ValueError(f"Unsupported format: {format}")


class FileManager:
    """Handle file operations and organization."""

    def __init__(self, base_path: str = './data'):
        """
        Initialize file manager.

        Args:
            base_path: Base directory for data storage
        """
        self.base_path = Path(base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger('FileManager')

    def save_dataset(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        dataset_name: str,
        file_format: str = 'parquet',
        compression: str = 'gzip',
        version: Optional[str] = None,
        tags: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> str:
        """
        Save dataset to file with metadata.

        Args:
            data: DataFrame or GeoDataFrame to save
            dataset_name: Name of the dataset
            file_format: File format ('parquet', 'csv', 'geojson')
            compression: Compression type
            version: Version identifier
            tags: Additional metadata tags
            **kwargs: Additional arguments for save operation

        Returns:
            Path to saved file
        """
        # Generate version if not provided
        if version is None:
            version = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Create dataset directory
        dataset_dir = self.base_path / dataset_name / version
        dataset_dir.mkdir(parents=True, exist_ok=True)

        # Generate filename
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"{dataset_name}_{timestamp}.{file_format}"
        file_path = dataset_dir / filename

        # Save data
        if file_format == 'parquet':
            if isinstance(data, gpd.GeoDataFrame):
                data.to_parquet(file_path, compression=compression, **kwargs)
            else:
                data.to_parquet(file_path, compression=compression, **kwargs)
        elif file_format == 'csv':
            if isinstance(data, gpd.GeoDataFrame):
                data.to_csv(file_path, compression=compression, **kwargs)
            else:
                data.to_csv(file_path, compression=compression, **kwargs)
        elif file_format == 'geojson':
            if isinstance(data, gpd.GeoDataFrame):
                data.to_file(file_path, **kwargs)
            else:
                raise ValueError("GeoJSON format requires GeoDataFrame")
        else:
            raise ValueError(f"Unsupported file format: {file_format}")

        self.logger.info(f"Saved dataset {dataset_name} to {file_path}")
        return str(file_path)

    def load_dataset(
        self,
        dataset_name: str,
        version: Optional[str] = None,
        latest: bool = True,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load dataset from file.

        Args:
            dataset_name: Name of the dataset
            version: Specific version to load (None for latest)
            latest: Whether to load latest version if version not specified
            **kwargs: Additional arguments for load operation

        Returns:
            Loaded DataFrame or GeoDataFrame
        """
        if version is None and latest:
            version = self.get_latest_version(dataset_name)

        if version is None:
            raise ValueError(f"No version specified for dataset {dataset_name}")

        # Find file
        dataset_dir = self.base_path / dataset_name / version
        if not dataset_dir.exists():
            raise FileNotFoundError(f"Dataset {dataset_name} version {version} not found")

        # Find the data file
        data_files = list(dataset_dir.glob('*'))
        if not data_files:
            raise FileNotFoundError(f"No files found for dataset {dataset_name} version {version}")

        # Load the first (should be only) data file
        data_file = data_files[0]

        # Determine format from extension
        if data_file.suffix == '.parquet':
            return pd.read_parquet(data_file, **kwargs)
        elif data_file.suffix == '.csv':
            return pd.read_csv(data_file, **kwargs)
        elif data_file.suffix == '.geojson':
            return gpd.read_file(data_file, **kwargs)
        else:
            raise ValueError(f"Unsupported file format: {data_file.suffix}")

    def get_available_versions(self, dataset_name: str) -> List[str]:
        """Get list of available versions for a dataset."""
        dataset_dir = self.base_path / dataset_name
        if not dataset_dir.exists():
            return []

        versions = []
        for version_dir in dataset_dir.iterdir():
            if version_dir.is_dir():
                versions.append(version_dir.name)

        return sorted(versions, reverse=True)  # Latest first

    def get_latest_version(self, dataset_name: str) -> Optional[str]:
        """Get the latest version of a dataset."""
        versions = self.get_available_versions(dataset_name)
        return versions[0] if versions else None

    def delete_version(self, dataset_name: str, version: str) -> bool:
        """Delete a specific version of a dataset."""
        dataset_dir = self.base_path / dataset_name / version
        if not dataset_dir.exists():
            return False

        shutil.rmtree(dataset_dir)
        self.logger.info(f"Deleted dataset {dataset_name} version {version}")
        return True

    def archive_old_versions(
        self,
        dataset_name: str,
        keep_versions: int = 5
    ) -> int:
        """
        Archive old versions of a dataset, keeping only the most recent ones.

        Args:
            dataset_name: Name of the dataset
            keep_versions: Number of recent versions to keep

        Returns:
            Number of versions archived
        """
        versions = self.get_available_versions(dataset_name)

        if len(versions) <= keep_versions:
            return 0

        # Archive old versions
        archived_count = 0
        for version in versions[keep_versions:]:
            if self.delete_version(dataset_name, version):
                archived_count += 1

        if archived_count > 0:
            self.logger.info(f"Archived {archived_count} old versions of {dataset_name}")

        return archived_count


class MetadataManager:
    """Manage metadata for stored datasets."""

    def __init__(self, base_path: str = './data'):
        """
        Initialize metadata manager.

        Args:
            base_path: Base directory for data storage
        """
        self.base_path = Path(base_path)
        self.metadata_file = self.base_path / '.metadata' / 'datasets.json'
        self.metadata_file.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger('MetadataManager')

    def save_metadata(self, metadata: DatasetMetadata) -> None:
        """Save metadata for a dataset."""
        # Load existing metadata
        all_metadata = self.load_all_metadata()

        # Add new metadata
        dataset_key = f"{metadata.dataset_name}_{metadata.version}"
        all_metadata[dataset_key] = asdict(metadata)

        # Save to file
        with open(self.metadata_file, 'w') as f:
            json.dump(all_metadata, f, indent=2, default=str)

        self.logger.debug(f"Saved metadata for {metadata.dataset_name} version {metadata.version}")

    def load_metadata(self, dataset_name: str, version: str) -> Optional[DatasetMetadata]:
        """Load metadata for a specific dataset version."""
        all_metadata = self.load_all_metadata()

        dataset_key = f"{dataset_name}_{version}"
        if dataset_key not in all_metadata:
            return None

        metadata_dict = all_metadata[dataset_key]

        # Convert back to dataclass
        return DatasetMetadata(
            dataset_name=metadata_dict['dataset_name'],
            file_path=metadata_dict['file_path'],
            file_format=metadata_dict['file_format'],
            compression=metadata_dict['compression'],
            created_time=datetime.fromisoformat(metadata_dict['created_time']),
            modified_time=datetime.fromisoformat(metadata_dict['modified_time']),
            file_size=metadata_dict['file_size'],
            row_count=metadata_dict['row_count'],
            column_count=metadata_dict['column_count'],
            data_types=metadata_dict['data_types'],
            checksum=metadata_dict['checksum'],
            version=metadata_dict['version'],
            tags=metadata_dict['tags'],
            geospatial_info=metadata_dict.get('geospatial_info')
        )

    def load_all_metadata(self) -> Dict[str, Any]:
        """Load all dataset metadata."""
        if not self.metadata_file.exists():
            return {}

        try:
            with open(self.metadata_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            self.logger.warning(f"Could not load metadata file: {e}")
            return {}

    def get_dataset_versions(self, dataset_name: str) -> List[DatasetMetadata]:
        """Get metadata for all versions of a dataset."""
        all_metadata = self.load_all_metadata()

        dataset_metadata = []
        for key, metadata_dict in all_metadata.items():
            if metadata_dict['dataset_name'] == dataset_name:
                dataset_metadata.append(self._dict_to_metadata(metadata_dict))

        return sorted(dataset_metadata, key=lambda x: x.created_time, reverse=True)

    def _dict_to_metadata(self, metadata_dict: Dict[str, Any]) -> DatasetMetadata:
        """Convert metadata dictionary to DatasetMetadata object."""
        return DatasetMetadata(
            dataset_name=metadata_dict['dataset_name'],
            file_path=metadata_dict['file_path'],
            file_format=metadata_dict['file_format'],
            compression=metadata_dict['compression'],
            created_time=datetime.fromisoformat(metadata_dict['created_time']),
            modified_time=datetime.fromisoformat(metadata_dict['modified_time']),
            file_size=metadata_dict['file_size'],
            row_count=metadata_dict['row_count'],
            column_count=metadata_dict['column_count'],
            data_types=metadata_dict['data_types'],
            checksum=metadata_dict['checksum'],
            version=metadata_dict['version'],
            tags=metadata_dict['tags'],
            geospatial_info=metadata_dict.get('geospatial_info')
        )


class ChecksumCalculator:
    """Calculate and verify checksums for data integrity."""

    @staticmethod
    def calculate_dataframe_checksum(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        algorithm: str = 'md5'
    ) -> str:
        """
        Calculate checksum for DataFrame.

        Args:
            data: DataFrame or GeoDataFrame
            algorithm: Hash algorithm to use

        Returns:
            Hexadecimal checksum string
        """
        # Convert DataFrame to string representation for hashing
        data_string = data.to_string() + str(data.shape)

        if algorithm == 'md5':
            hash_obj = hashlib.md5(data_string.encode('utf-8'))
        elif algorithm == 'sha256':
            hash_obj = hashlib.sha256(data_string.encode('utf-8'))
        elif algorithm == 'sha1':
            hash_obj = hashlib.sha1(data_string.encode('utf-8'))
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")

        return hash_obj.hexdigest()

    @staticmethod
    def calculate_file_checksum(file_path: Union[str, Path], algorithm: str = 'md5') -> str:
        """
        Calculate checksum for file.

        Args:
            file_path: Path to file
            algorithm: Hash algorithm to use

        Returns:
            Hexadecimal checksum string
        """
        file_path = Path(file_path)

        if algorithm == 'md5':
            hash_obj = hashlib.md5()
        elif algorithm == 'sha256':
            hash_obj = hashlib.sha256()
        elif algorithm == 'sha1':
            hash_obj = hashlib.sha1()
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")

        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hash_obj.update(chunk)

        return hash_obj.hexdigest()


class CleanupManager:
    """Manage automatic cleanup of old data."""

    def __init__(self, base_path: str = './data', retention_days: int = 365):
        """
        Initialize cleanup manager.

        Args:
            base_path: Base directory for data storage
            retention_days: Number of days to retain data
        """
        self.base_path = Path(base_path)
        self.retention_days = retention_days
        self.logger = logging.getLogger('CleanupManager')

    def cleanup_old_data(self, dry_run: bool = True) -> Dict[str, Any]:
        """
        Clean up old data files based on retention policy.

        Args:
            dry_run: If True, only report what would be deleted

        Returns:
            Dictionary with cleanup statistics
        """
        cutoff_date = datetime.now() - timedelta(days=self.retention_days)

        files_to_delete = []
        total_size = 0

        # Find old files
        for file_path in self.base_path.rglob('*'):
            if file_path.is_file() and file_path.name != 'datasets.json':
                file_modified = datetime.fromtimestamp(file_path.stat().st_mtime)

                if file_modified < cutoff_date:
                    files_to_delete.append(file_path)
                    total_size += file_path.stat().st_size

        # Perform cleanup
        deleted_count = 0
        deleted_size = 0

        if not dry_run:
            for file_path in files_to_delete:
                try:
                    file_size = file_path.stat().st_size
                    file_path.unlink()
                    deleted_count += 1
                    deleted_size += file_size
                    self.logger.info(f"Deleted old file: {file_path}")
                except Exception as e:
                    self.logger.error(f"Could not delete file {file_path}: {e}")

        return {
            'files_found': len(files_to_delete),
            'files_deleted': deleted_count,
            'size_freed': deleted_size,
            'dry_run': dry_run,
            'cutoff_date': cutoff_date.isoformat()
        }

    def get_storage_stats(self) -> StorageStats:
        """Get storage statistics."""
        total_size = 0
        file_count = 0
        oldest_file = None
        newest_file = None

        for file_path in self.base_path.rglob('*'):
            if file_path.is_file():
                file_count += 1
                total_size += file_path.stat().st_size

                file_modified = datetime.fromtimestamp(file_path.stat().st_mtime)
                if oldest_file is None or file_modified < oldest_file:
                    oldest_file = file_modified
                if newest_file is None or file_modified > newest_file:
                    newest_file = file_modified

        return StorageStats(
            total_size=total_size,
            file_count=file_count,
            dataset_count=len([d for d in self.base_path.iterdir() if d.is_dir()]),
            compression_ratio=0.0,  # Would need to calculate based on uncompressed size
            oldest_file=oldest_file,
            newest_file=newest_file,
            storage_path=str(self.base_path)
        )


class StorageManager:
    """
    Main storage manager class that coordinates all storage operations.

    Handles file management, compression, metadata tracking, versioning,
    and automatic cleanup of old data.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize storage manager.

        Args:
            config: Configuration dictionary for storage settings
        """
        self.config = config or {}

        # Initialize components
        storage_config = self.config.get('storage', {})
        self.file_manager = FileManager(storage_config.get('base_path', './data'))
        self.metadata_manager = MetadataManager(storage_config.get('base_path', './data'))
        self.cleanup_manager = CleanupManager(
            storage_config.get('base_path', './data'),
            storage_config.get('retention_days', 365)
        )

        self.logger = logging.getLogger('StorageManager')

    def store_dataset(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        dataset_name: str,
        file_format: str = 'parquet',
        compression: str = 'gzip',
        version: Optional[str] = None,
        tags: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> DatasetMetadata:
        """
        Store dataset with full metadata tracking.

        Args:
            data: DataFrame or GeoDataFrame to store
            dataset_name: Name of the dataset
            file_format: File format for storage
            compression: Compression type
            version: Version identifier
            tags: Additional metadata tags
            **kwargs: Additional storage arguments

        Returns:
            DatasetMetadata object with storage information
        """
        # Save data file
        file_path = self.file_manager.save_dataset(
            data, dataset_name, file_format, compression, version, tags, **kwargs
        )

        # Calculate checksum
        checksum = ChecksumCalculator.calculate_file_checksum(file_path)

        # Extract geospatial information if applicable
        geospatial_info = None
        if isinstance(data, gpd.GeoDataFrame):
            geospatial_info = {
                'crs': str(data.crs),
                'geometry_types': data.geometry.type.value_counts().to_dict(),
                'bounds': list(data.total_bounds) if len(data) > 0 else None
            }

        # Create metadata
        metadata = DatasetMetadata(
            dataset_name=dataset_name,
            file_path=file_path,
            file_format=file_format,
            compression=compression,
            created_time=datetime.now(),
            modified_time=datetime.now(),
            file_size=os.path.getsize(file_path),
            row_count=len(data),
            column_count=len(data.columns),
            data_types=data.dtypes.astype(str).to_dict(),
            checksum=checksum,
            version=version or datetime.now().strftime('%Y%m%d_%H%M%S'),
            tags=tags or {},
            geospatial_info=geospatial_info
        )

        # Save metadata
        self.metadata_manager.save_metadata(metadata)

        self.logger.info(f"Stored dataset {dataset_name} with metadata")
        return metadata

    def load_dataset(
        self,
        dataset_name: str,
        version: Optional[str] = None,
        latest: bool = True,
        **kwargs
    ) -> Tuple[Union[pd.DataFrame, gpd.GeoDataFrame], Optional[DatasetMetadata]]:
        """
        Load dataset with metadata.

        Args:
            dataset_name: Name of the dataset
            version: Specific version to load
            latest: Whether to load latest version if version not specified
            **kwargs: Additional loading arguments

        Returns:
            Tuple of (data, metadata)
        """
        # Load data
        data = self.file_manager.load_dataset(dataset_name, version, latest, **kwargs)

        # Load metadata
        if version is None and latest:
            version = self.file_manager.get_latest_version(dataset_name)

        metadata = None
        if version:
            metadata = self.metadata_manager.load_metadata(dataset_name, version)

        return data, metadata

    def get_dataset_info(self, dataset_name: str) -> Dict[str, Any]:
        """Get information about all versions of a dataset."""
        versions = self.metadata_manager.get_dataset_versions(dataset_name)

        return {
            'dataset_name': dataset_name,
            'version_count': len(versions),
            'latest_version': versions[0].version if versions else None,
            'total_size': sum(v.file_size for v in versions),
            'oldest_version': versions[-1].version if versions else None,
            'newest_version': versions[0].version if versions else None,
            'versions': [
                {
                    'version': v.version,
                    'file_size': v.file_size,
                    'row_count': v.row_count,
                    'created_time': v.created_time.isoformat(),
                    'file_format': v.file_format
                }
                for v in versions
            ]
        }

    def cleanup_storage(self, dry_run: bool = True) -> Dict[str, Any]:
        """Clean up old data based on retention policy."""
        return self.cleanup_manager.cleanup_old_data(dry_run)

    def get_storage_stats(self) -> StorageStats:
        """Get comprehensive storage statistics."""
        return self.cleanup_manager.get_storage_stats()

    def archive_old_versions(
        self,
        dataset_name: str,
        keep_versions: int = 5
    ) -> int:
        """Archive old versions of a dataset."""
        return self.file_manager.archive_old_versions(dataset_name, keep_versions)

    def verify_data_integrity(self, dataset_name: str, version: str) -> bool:
        """
        Verify data integrity using checksums.

        Args:
            dataset_name: Name of the dataset
            version: Version to verify

        Returns:
            True if integrity check passes
        """
        metadata = self.metadata_manager.load_metadata(dataset_name, version)

        if metadata is None:
            return False

        # Calculate current checksum
        current_checksum = ChecksumCalculator.calculate_file_checksum(metadata.file_path)

        # Compare with stored checksum
        return current_checksum == metadata.checksum


# Convenience functions
def store_data(
    data: Union[pd.DataFrame, gpd.GeoDataFrame],
    dataset_name: str,
    **kwargs
) -> DatasetMetadata:
    """Convenience function to store data with default storage manager."""
    storage_manager = StorageManager()
    return storage_manager.store_dataset(data, dataset_name, **kwargs)


def load_data(
    dataset_name: str,
    **kwargs
) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
    """Convenience function to load data with default storage manager."""
    storage_manager = StorageManager()
    data, _ = storage_manager.load_dataset(dataset_name, **kwargs)
    return data