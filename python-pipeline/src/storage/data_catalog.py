"""
Data Catalog for Maharashtra Groundwater Monitoring Pipeline

This module tracks available datasets and their metadata, handles version management,
data quality metrics, validation status, and provides search and query capabilities.
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union, Any, Set
import logging
import json
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import re

from ..config.pipeline_config import get_config
from .storage_manager import DatasetMetadata, StorageManager


class DataQuality(Enum):
    """Data quality levels."""

    EXCELLENT = 'excellent'
    GOOD = 'good'
    FAIR = 'fair'
    POOR = 'poor'
    UNKNOWN = 'unknown'


class DatasetStatus(Enum):
    """Dataset processing status."""

    RAW = 'raw'
    VALIDATED = 'validated'
    PROCESSED = 'processed'
    ARCHIVED = 'archived'
    DEPRECATED = 'deprecated'


@dataclass
class QualityMetrics:
    """Data quality metrics for a dataset."""

    completeness_score: float
    accuracy_score: float
    consistency_score: float
    timeliness_score: float
    overall_score: float
    quality_level: DataQuality
    validation_errors: List[str]
    last_validation: Optional[datetime]
    validation_status: str


@dataclass
class DatasetEntry:
    """Catalog entry for a dataset."""

    dataset_name: str
    version: str
    metadata: DatasetMetadata
    status: DatasetStatus
    quality_metrics: Optional[QualityMetrics]
    dependencies: List[str]
    derived_from: List[str]
    tags: Dict[str, Any]
    description: Optional[str]
    created_time: datetime
    last_accessed: Optional[datetime]
    access_count: int


class CatalogQuery:
    """Query builder for dataset catalog."""

    def __init__(self):
        """Initialize query builder."""
        self.filters = {}
        self.sort_by = None
        self.sort_order = 'desc'
        self.limit = None

    def filter_by_name(self, pattern: str) -> 'CatalogQuery':
        """Filter by dataset name pattern."""
        self.filters['name_pattern'] = pattern
        return self

    def filter_by_status(self, status: DatasetStatus) -> 'CatalogQuery':
        """Filter by dataset status."""
        self.filters['status'] = status
        return self

    def filter_by_quality(self, min_quality: DataQuality) -> 'CatalogQuery':
        """Filter by minimum quality level."""
        self.filters['min_quality'] = min_quality
        return self

    def filter_by_date_range(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> 'CatalogQuery':
        """Filter by creation date range."""
        if start_date:
            self.filters['start_date'] = start_date
        if end_date:
            self.filters['end_date'] = end_date
        return self

    def filter_by_tags(self, tags: Dict[str, Any]) -> 'CatalogQuery':
        """Filter by tags (all must match)."""
        self.filters['tags'] = tags
        return self

    def filter_by_size(self, min_size: Optional[int] = None, max_size: Optional[int] = None) -> 'CatalogQuery':
        """Filter by file size range."""
        if min_size:
            self.filters['min_size'] = min_size
        if max_size:
            self.filters['max_size'] = max_size
        return self

    def sort_by_date(self, order: str = 'desc') -> 'CatalogQuery':
        """Sort by creation date."""
        self.sort_by = 'created_time'
        self.sort_order = order
        return self

    def sort_by_size(self, order: str = 'desc') -> 'CatalogQuery':
        """Sort by file size."""
        self.sort_by = 'file_size'
        self.sort_order = order
        return self

    def sort_by_quality(self, order: str = 'desc') -> 'CatalogQuery':
        """Sort by quality score."""
        self.sort_by = 'quality_score'
        self.sort_order = order
        return self

    def limit_results(self, limit: int) -> 'CatalogQuery':
        """Limit number of results."""
        self.limit = limit
        return self


class DataCatalog:
    """
    Data catalog for tracking and managing datasets in the pipeline.

    Provides search, query, and metadata management capabilities for all datasets.
    """

    def __init__(self, storage_manager: Optional[StorageManager] = None):
        """
        Initialize data catalog.

        Args:
            storage_manager: Storage manager instance (creates new one if None)
        """
        self.storage_manager = storage_manager or StorageManager()
        self.catalog_file = Path(self.storage_manager.file_manager.base_path) / '.catalog' / 'catalog.json'
        self.catalog_file.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger('DataCatalog')

        # In-memory cache of catalog entries
        self._entries = {}
        self._load_catalog()

    def _load_catalog(self) -> None:
        """Load catalog from file."""
        if not self.catalog_file.exists():
            self._entries = {}
            return

        try:
            with open(self.catalog_file, 'r') as f:
                catalog_data = json.load(f)

            # Convert to DatasetEntry objects
            for key, entry_data in catalog_data.items():
                entry = self._dict_to_entry(entry_data)
                self._entries[key] = entry

        except Exception as e:
            self.logger.warning(f"Could not load catalog file: {e}")
            self._entries = {}

    def _save_catalog(self) -> None:
        """Save catalog to file."""
        # Convert entries to dictionaries
        catalog_data = {}
        for key, entry in self._entries.items():
            catalog_data[key] = {
                'dataset_name': entry.dataset_name,
                'version': entry.version,
                'metadata': asdict(entry.metadata),
                'status': entry.status.value,
                'quality_metrics': asdict(entry.quality_metrics) if entry.quality_metrics else None,
                'dependencies': entry.dependencies,
                'derived_from': entry.derived_from,
                'tags': entry.tags,
                'description': entry.description,
                'created_time': entry.created_time.isoformat(),
                'last_accessed': entry.last_accessed.isoformat() if entry.last_accessed else None,
                'access_count': entry.access_count
            }

        # Ensure directory exists
        self.catalog_file.parent.mkdir(parents=True, exist_ok=True)

        # Save to file
        with open(self.catalog_file, 'w') as f:
            json.dump(catalog_data, f, indent=2)

    def _dict_to_entry(self, entry_dict: Dict[str, Any]) -> DatasetEntry:
        """Convert dictionary to DatasetEntry object."""
        # Convert metadata
        metadata_dict = entry_dict['metadata']
        metadata = DatasetMetadata(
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

        # Convert quality metrics
        quality_dict = entry_dict.get('quality_metrics')
        quality_metrics = None
        if quality_dict:
            quality_metrics = QualityMetrics(
                completeness_score=quality_dict['completeness_score'],
                accuracy_score=quality_dict['accuracy_score'],
                consistency_score=quality_dict['consistency_score'],
                timeliness_score=quality_dict['timeliness_score'],
                overall_score=quality_dict['overall_score'],
                quality_level=DataQuality(quality_dict['quality_level']),
                validation_errors=quality_dict['validation_errors'],
                last_validation=datetime.fromisoformat(quality_dict['last_validation']) if quality_dict['last_validation'] else None,
                validation_status=quality_dict['validation_status']
            )

        return DatasetEntry(
            dataset_name=entry_dict['dataset_name'],
            version=entry_dict['version'],
            metadata=metadata,
            status=DatasetStatus(entry_dict['status']),
            quality_metrics=quality_metrics,
            dependencies=entry_dict['dependencies'],
            derived_from=entry_dict['derived_from'],
            tags=entry_dict['tags'],
            description=entry_dict.get('description'),
            created_time=datetime.fromisoformat(entry_dict['created_time']),
            last_accessed=datetime.fromisoformat(entry_dict['last_accessed']) if entry_dict.get('last_accessed') else None,
            access_count=entry_dict['access_count']
        )

    def register_dataset(
        self,
        metadata: DatasetMetadata,
        status: DatasetStatus = DatasetStatus.RAW,
        quality_metrics: Optional[QualityMetrics] = None,
        dependencies: Optional[List[str]] = None,
        derived_from: Optional[List[str]] = None,
        tags: Optional[Dict[str, Any]] = None,
        description: Optional[str] = None
    ) -> DatasetEntry:
        """
        Register a new dataset in the catalog.

        Args:
            metadata: Dataset metadata from storage manager
            status: Current processing status
            quality_metrics: Data quality metrics
            dependencies: List of datasets this depends on
            derived_from: List of datasets this was derived from
            tags: Additional metadata tags
            description: Human-readable description

        Returns:
            DatasetEntry object
        """
        entry = DatasetEntry(
            dataset_name=metadata.dataset_name,
            version=metadata.version,
            metadata=metadata,
            status=status,
            quality_metrics=quality_metrics,
            dependencies=dependencies or [],
            derived_from=derived_from or [],
            tags=tags or {},
            description=description,
            created_time=datetime.now(),
            last_accessed=None,
            access_count=0
        )

        # Add to catalog
        entry_key = f"{metadata.dataset_name}_{metadata.version}"
        self._entries[entry_key] = entry

        # Save catalog
        self._save_catalog()

        self.logger.info(f"Registered dataset {metadata.dataset_name} version {metadata.version}")
        return entry

    def update_dataset_status(
        self,
        dataset_name: str,
        version: str,
        status: DatasetStatus,
        quality_metrics: Optional[QualityMetrics] = None
    ) -> bool:
        """
        Update status and quality metrics for a dataset.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier
            status: New status
            quality_metrics: Updated quality metrics

        Returns:
            True if update was successful
        """
        entry_key = f"{dataset_name}_{version}"

        if entry_key not in self._entries:
            return False

        # Update entry
        self._entries[entry_key].status = status
        if quality_metrics:
            self._entries[entry_key].quality_metrics = quality_metrics

        # Save catalog
        self._save_catalog()

        self.logger.info(f"Updated status for {dataset_name} version {version} to {status.value}")
        return True

    def record_access(self, dataset_name: str, version: str) -> bool:
        """
        Record access to a dataset for tracking usage patterns.

        Args:
            dataset_name: Name of the dataset
            version: Version identifier

        Returns:
            True if access was recorded
        """
        entry_key = f"{dataset_name}_{version}"

        if entry_key not in self._entries:
            return False

        # Update access information
        self._entries[entry_key].last_accessed = datetime.now()
        self._entries[entry_key].access_count += 1

        # Save catalog
        self._save_catalog()

        return True

    def search_datasets(self, query: CatalogQuery) -> List[DatasetEntry]:
        """
        Search datasets using query builder.

        Args:
            query: CatalogQuery object with search criteria

        Returns:
            List of matching DatasetEntry objects
        """
        results = []

        for entry in self._entries.values():
            # Apply filters
            if not self._matches_filters(entry, query.filters):
                continue

            results.append(entry)

        # Apply sorting
        if query.sort_by:
            results = self._sort_results(results, query.sort_by, query.sort_order)

        # Apply limit
        if query.limit:
            results = results[:query.limit]

        return results

    def _matches_filters(self, entry: DatasetEntry, filters: Dict[str, Any]) -> bool:
        """Check if entry matches filter criteria."""
        # Name pattern filter
        if 'name_pattern' in filters:
            pattern = filters['name_pattern']
            if not re.search(pattern, entry.dataset_name, re.IGNORECASE):
                return False

        # Status filter
        if 'status' in filters:
            if entry.status != filters['status']:
                return False

        # Quality filter
        if 'min_quality' in filters and entry.quality_metrics:
            quality_hierarchy = {
                DataQuality.EXCELLENT: 4,
                DataQuality.GOOD: 3,
                DataQuality.FAIR: 2,
                DataQuality.POOR: 1,
                DataQuality.UNKNOWN: 0
            }

            entry_quality_level = quality_hierarchy.get(entry.quality_metrics.quality_level, 0)
            min_quality_level = quality_hierarchy.get(filters['min_quality'], 0)

            if entry_quality_level < min_quality_level:
                return False

        # Date range filter
        if 'start_date' in filters:
            if entry.created_time < filters['start_date']:
                return False

        if 'end_date' in filters:
            if entry.created_time > filters['end_date']:
                return False

        # Tags filter (all must match)
        if 'tags' in filters:
            required_tags = filters['tags']
            for key, value in required_tags.items():
                if key not in entry.tags or entry.tags[key] != value:
                    return False

        # Size filter
        if 'min_size' in filters:
            if entry.metadata.file_size < filters['min_size']:
                return False

        if 'max_size' in filters:
            if entry.metadata.file_size > filters['max_size']:
                return False

        return True

    def _sort_results(self, results: List[DatasetEntry], sort_by: str, order: str) -> List[DatasetEntry]:
        """Sort search results."""
        reverse = order.lower() == 'desc'

        if sort_by == 'created_time':
            return sorted(results, key=lambda x: x.created_time, reverse=reverse)
        elif sort_by == 'file_size':
            return sorted(results, key=lambda x: x.metadata.file_size, reverse=reverse)
        elif sort_by == 'quality_score':
            return sorted(
                results,
                key=lambda x: x.quality_metrics.overall_score if x.quality_metrics else 0,
                reverse=reverse
            )
        else:
            return results

    def get_dataset_lineage(self, dataset_name: str, version: str) -> Dict[str, Any]:
        """
        Get lineage information for a dataset (dependencies and derivations).

        Args:
            dataset_name: Name of the dataset
            version: Version identifier

        Returns:
            Dictionary with lineage information
        """
        entry_key = f"{dataset_name}_{version}"

        if entry_key not in self._entries:
            return {'error': 'Dataset not found'}

        entry = self._entries[entry_key]

        # Find dependencies
        dependencies = []
        for dep_name, dep_version in [(d.split('_')[0], d.split('_')[1]) for d in entry.dependencies]:
            dep_entry_key = f"{dep_name}_{dep_version}"
            if dep_entry_key in self._entries:
                dependencies.append(self._entries[dep_entry_key])

        # Find datasets derived from this one
        derived_datasets = []
        for other_entry in self._entries.values():
            if (entry_key in other_entry.derived_from and
                other_entry.dataset_name != entry.dataset_name):
                derived_datasets.append(other_entry)

        return {
            'dataset': entry,
            'dependencies': dependencies,
            'derived_datasets': derived_datasets,
            'dependency_count': len(dependencies),
            'derived_count': len(derived_datasets)
        }

    def get_quality_summary(self) -> Dict[str, Any]:
        """Get summary of data quality across all datasets."""
        if not self._entries:
            return {'message': 'No datasets in catalog'}

        quality_counts = {quality.value: 0 for quality in DataQuality}
        status_counts = {status.value: 0 for status in DatasetStatus}

        total_size = 0
        total_rows = 0
        quality_scores = []

        for entry in self._entries.values():
            # Count by quality
            if entry.quality_metrics:
                quality_counts[entry.quality_metrics.quality_level.value] += 1
                quality_scores.append(entry.quality_metrics.overall_score)
            else:
                quality_counts[DataQuality.UNKNOWN.value] += 1

            # Count by status
            status_counts[entry.status.value] += 1

            # Accumulate totals
            total_size += entry.metadata.file_size
            total_rows += entry.metadata.row_count

        return {
            'total_datasets': len(self._entries),
            'quality_distribution': quality_counts,
            'status_distribution': status_counts,
            'total_size_bytes': total_size,
            'total_rows': total_rows,
            'average_quality_score': sum(quality_scores) / len(quality_scores) if quality_scores else 0,
            'quality_score_std': pd.Series(quality_scores).std() if quality_scores else 0
        }

    def find_similar_datasets(
        self,
        dataset_name: str,
        version: str,
        similarity_threshold: float = 0.7
    ) -> List[Tuple[DatasetEntry, float]]:
        """
        Find datasets similar to the specified one based on metadata.

        Args:
            dataset_name: Name of the reference dataset
            version: Version of the reference dataset
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of (dataset_entry, similarity_score) tuples
        """
        entry_key = f"{dataset_name}_{version}"

        if entry_key not in self._entries:
            return []

        reference_entry = self._entries[entry_key]
        similar_datasets = []

        for entry in self._entries.values():
            if entry.dataset_name == dataset_name:
                continue  # Skip same dataset

            # Calculate similarity score
            similarity = self._calculate_similarity(reference_entry, entry)

            if similarity >= similarity_threshold:
                similar_datasets.append((entry, similarity))

        # Sort by similarity score (descending)
        similar_datasets.sort(key=lambda x: x[1], reverse=True)

        return similar_datasets

    def _calculate_similarity(self, entry1: DatasetEntry, entry2: DatasetEntry) -> float:
        """Calculate similarity score between two dataset entries."""
        score = 0.0
        factors = 0

        # Compare file size (within 50% is considered similar)
        size_ratio = min(entry1.metadata.file_size, entry2.metadata.file_size) / max(entry1.metadata.file_size, entry2.metadata.file_size)
        if size_ratio >= 0.5:
            score += size_ratio
            factors += 1

        # Compare column count (exact match or within 20%)
        col_diff = abs(entry1.metadata.column_count - entry2.metadata.column_count)
        col_ratio = 1 - (col_diff / max(entry1.metadata.column_count, entry2.metadata.column_count))
        if col_ratio >= 0.8:
            score += col_ratio
            factors += 1

        # Compare data types (Jaccard similarity)
        types1 = set(entry1.metadata.data_types.values())
        types2 = set(entry2.metadata.data_types.values())
        if types1 or types2:
            type_intersection = len(types1.intersection(types2))
            type_union = len(types1.union(types2))
            type_similarity = type_intersection / type_union if type_union > 0 else 0
            score += type_similarity
            factors += 1

        # Compare tags (Jaccard similarity)
        tags1 = set(entry1.tags.keys())
        tags2 = set(entry2.tags.keys())
        if tags1 or tags2:
            tag_intersection = len(tags1.intersection(tags2))
            tag_union = len(tags1.union(tags2))
            tag_similarity = tag_intersection / tag_union if tag_union > 0 else 0
            score += tag_similarity
            factors += 1

        return score / factors if factors > 0 else 0

    def get_datasets_by_tag(self, tag_key: str, tag_value: Optional[str] = None) -> List[DatasetEntry]:
        """Get all datasets with a specific tag."""
        matching_datasets = []

        for entry in self._entries.values():
            if tag_key in entry.tags:
                if tag_value is None or entry.tags[tag_key] == tag_value:
                    matching_datasets.append(entry)

        return matching_datasets

    def get_outdated_datasets(self, max_age_days: int = 30) -> List[DatasetEntry]:
        """Get datasets that haven't been updated recently."""
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        outdated_datasets = []

        for entry in self._entries.values():
            if entry.metadata.modified_time < cutoff_date:
                outdated_datasets.append(entry)

        return outdated_datasets

    def cleanup_catalog(self, dry_run: bool = True) -> Dict[str, Any]:
        """
        Clean up catalog entries for non-existent files.

        Args:
            dry_run: If True, only report what would be deleted

        Returns:
            Dictionary with cleanup statistics
        """
        entries_to_remove = []

        for entry_key, entry in self._entries.items():
            # Check if file exists
            if not Path(entry.metadata.file_path).exists():
                entries_to_remove.append(entry_key)

        # Remove entries
        removed_count = 0
        if not dry_run:
            for entry_key in entries_to_remove:
                del self._entries[entry_key]
                removed_count += 1

            # Save catalog
            if removed_count > 0:
                self._save_catalog()

        return {
            'entries_found': len(entries_to_remove),
            'entries_removed': removed_count,
            'dry_run': dry_run
        }

    def export_catalog(self, format: str = 'json') -> Union[str, Dict[str, Any]]:
        """
        Export catalog data.

        Args:
            format: Export format ('json', 'csv')

        Returns:
            Exported catalog data
        """
        if format == 'json':
            # Return dictionary representation
            export_data = {}
            for key, entry in self._entries.items():
                export_data[key] = {
                    'dataset_name': entry.dataset_name,
                    'version': entry.version,
                    'status': entry.status.value,
                    'file_size': entry.metadata.file_size,
                    'row_count': entry.metadata.row_count,
                    'created_time': entry.created_time.isoformat(),
                    'quality_score': entry.quality_metrics.overall_score if entry.quality_metrics else None,
                    'tags': entry.tags
                }
            return export_data

        elif format == 'csv':
            # Create DataFrame for CSV export
            rows = []
            for entry in self._entries.values():
                rows.append({
                    'dataset_name': entry.dataset_name,
                    'version': entry.version,
                    'status': entry.status.value,
                    'file_size': entry.metadata.file_size,
                    'row_count': entry.metadata.row_count,
                    'created_time': entry.created_time.isoformat(),
                    'quality_score': entry.quality_metrics.overall_score if entry.quality_metrics else None,
                    'description': entry.description
                })

            df = pd.DataFrame(rows)
            return df.to_csv(index=False)

        else:
            raise ValueError(f"Unsupported export format: {format}")


# Convenience functions
def search_catalog(**kwargs) -> List[DatasetEntry]:
    """Convenience function to search catalog with default instance."""
    catalog = DataCatalog()
    query = CatalogQuery()

    # Apply filters from kwargs
    if 'name_pattern' in kwargs:
        query.filter_by_name(kwargs['name_pattern'])
    if 'status' in kwargs:
        query.filter_by_status(DatasetStatus(kwargs['status']))
    if 'min_quality' in kwargs:
        query.filter_by_quality(DataQuality(kwargs['min_quality']))

    return catalog.search_datasets(query)


def get_dataset_info(dataset_name: str) -> Dict[str, Any]:
    """Convenience function to get dataset information."""
    catalog = DataCatalog()
    return catalog.storage_manager.get_dataset_info(dataset_name)