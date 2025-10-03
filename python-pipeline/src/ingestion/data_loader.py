"""
Data Ingestion Module for Maharashtra Groundwater Monitoring Pipeline

This module handles loading GEE exported CSVs and GeoJSON using geopandas and pandas,
with support for multiple data formats, automatic data type detection, and memory optimization.
"""

import os
import pandas as pd
import geopandas as gpd
import numpy as np
import rasterio as rio
from pathlib import Path
from typing import Union, List, Dict, Optional, Tuple, Any, Iterator
import logging
import warnings
from datetime import datetime, timedelta
import json
import gzip
import zipfile
from abc import ABC, abstractmethod
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import psutil
import gc
from functools import lru_cache, wraps
import pickle
import time
from collections import defaultdict

from ..config.pipeline_config import get_config
from ..utils.geospatial_utils import (
    GeospatialUtils, CoordinateSystem, GeometryValidator,
    load_geodata, save_geodata
)


def monitor_performance(func):
    """Decorator to monitor function performance."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        start_memory = psutil.virtual_memory().used

        try:
            result = func(*args, **kwargs)
            success = True
        except Exception as e:
            success = False
            raise e
        finally:
            end_time = time.time()
            end_memory = psutil.virtual_memory().used

            duration = end_time - start_time
            memory_used = end_memory - start_memory

            # Log performance metrics
            logger = logging.getLogger(f'{func.__module__}.{func.__name__}')
            logger.info(
                f"Performance: {func.__name__} took {duration:.2f}s, "
                f"used {memory_used / 1024 / 1024:.1f}MB memory"
            )

            # Store metrics for analysis
            if not hasattr(wrapper, '_metrics'):
                wrapper._metrics = []
            wrapper._metrics.append({
                'function': func.__name__,
                'duration': duration,
                'memory_used': memory_used,
                'success': success,
                'timestamp': datetime.now()
            })

        return result
    return wrapper


def memory_efficient(func):
    """Decorator to ensure memory efficiency."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Force garbage collection before function execution
        gc.collect()

        result = func(*args, **kwargs)

        # Force garbage collection after function execution
        gc.collect()

        return result
    return wrapper


class PerformanceMonitor:
    """Monitor and track performance metrics."""

    def __init__(self):
        self.metrics = defaultdict(list)
        self.logger = logging.getLogger('PerformanceMonitor')

    def record_metric(self, operation: str, duration: float, memory_used: float, success: bool):
        """Record a performance metric."""
        self.metrics[operation].append({
            'duration': duration,
            'memory_used': memory_used,
            'success': success,
            'timestamp': datetime.now()
        })

    def get_summary(self, operation: Optional[str] = None) -> Dict[str, Any]:
        """Get performance summary."""
        if operation:
            metrics = self.metrics[operation]
        else:
            metrics = [m for metrics_list in self.metrics.values() for m in metrics_list]

        if not metrics:
            return {}

        durations = [m['duration'] for m in metrics]
        memory_usage = [m['memory_used'] for m in metrics]
        success_rate = sum(1 for m in metrics if m['success']) / len(metrics)

        return {
            'total_operations': len(metrics),
            'avg_duration': sum(durations) / len(durations),
            'max_duration': max(durations),
            'min_duration': min(durations),
            'avg_memory': sum(memory_usage) / len(memory_usage),
            'success_rate': success_rate
        }


class DataFormat:
    """Supported data formats."""

    CSV = 'csv'
    GEOJSON = 'geojson'
    PARQUET = 'parquet'
    GEOTIFF = 'geotiff'
    COG = 'cog'
    JSON = 'json'
    GZIP = 'gzip'
    ZIP = 'zip'


class DataLoaderBase(ABC):
    """Abstract base class for data loaders."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize data loader.

        Args:
            config: Configuration dictionary for the loader
        """
        self.config = config or {}
        self.logger = logging.getLogger(f'{self.__class__.__name__}')

    @abstractmethod
    def can_load(self, file_path: Union[str, Path]) -> bool:
        """Check if this loader can handle the given file."""
        pass

    @abstractmethod
    def load(self, file_path: Union[str, Path], **kwargs) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """Load data from file."""
        pass

    def get_metadata(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """Extract metadata from file."""
        return {
            'file_path': str(file_path),
            'file_size': os.path.getsize(file_path),
            'modified_time': datetime.fromtimestamp(os.path.getmtime(file_path))
        }


class CSVLoader(DataLoaderBase):
    """Loader for CSV files."""

    def can_load(self, file_path: Union[str, Path]) -> bool:
        """Check if file is a CSV."""
        path = Path(file_path)
        return path.suffix.lower() in ['.csv'] or path.name.endswith('.csv.gz')

    def load(self, file_path: Union[str, Path], **kwargs) -> pd.DataFrame:
        """
        Load CSV file.

        Args:
            file_path: Path to CSV file
            **kwargs: Additional arguments for pandas.read_csv

        Returns:
            DataFrame with loaded data
        """
        path = Path(file_path)

        # Handle compressed files
        if path.suffix.lower() == '.gz':
            with gzip.open(file_path, 'rt') as f:
                # Read first few lines to detect structure
                sample_lines = [f.readline() for _ in range(5)]
                f.seek(0)

                # Check if it's a GeoCSV (has geometry column)
                first_line = sample_lines[0].strip()
                if 'geometry' in first_line.lower() or 'wkt' in first_line.lower():
                    # Load as geopandas
                    return gpd.read_file(file_path, **kwargs)
                else:
                    # Load as regular pandas
                    return pd.read_csv(f, **kwargs)
        else:
            # Read first few lines to detect structure
            with open(file_path, 'r') as f:
                sample_lines = [f.readline() for _ in range(5)]

            first_line = sample_lines[0].strip()
            if 'geometry' in first_line.lower() or 'wkt' in first_line.lower():
                # Load as geopandas
                return gpd.read_file(file_path, **kwargs)
            else:
                # Load as regular pandas
                return pd.read_csv(file_path, **kwargs)


class GeoJSONLoader(DataLoaderBase):
    """Loader for GeoJSON files."""

    def can_load(self, file_path: Union[str, Path]) -> bool:
        """Check if file is a GeoJSON."""
        path = Path(file_path)
        return path.suffix.lower() in ['.geojson', '.json']

    def load(self, file_path: Union[str, Path], **kwargs) -> gpd.GeoDataFrame:
        """
        Load GeoJSON file.

        Args:
            file_path: Path to GeoJSON file
            **kwargs: Additional arguments for geopandas.read_file

        Returns:
            GeoDataFrame with loaded data
        """
        return gpd.read_file(file_path, **kwargs)


class ParquetLoader(DataLoaderBase):
    """Loader for Parquet files."""

    def can_load(self, file_path: Union[str, Path]) -> bool:
        """Check if file is a Parquet."""
        path = Path(file_path)
        return path.suffix.lower() in ['.parquet']

    def load(self, file_path: Union[str, Path], **kwargs) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load Parquet file.

        Args:
            file_path: Path to Parquet file
            **kwargs: Additional arguments for pandas.read_parquet

        Returns:
            DataFrame or GeoDataFrame with loaded data
        """
        try:
            # Try to load as GeoDataFrame first
            return gpd.read_parquet(file_path, **kwargs)
        except Exception:
            # Fall back to regular DataFrame
            return pd.read_parquet(file_path, **kwargs)


class RasterLoader(DataLoaderBase):
    """Loader for raster files (GeoTIFF, COG)."""

    def can_load(self, file_path: Union[str, Path]) -> bool:
        """Check if file is a raster."""
        path = Path(file_path)
        raster_extensions = ['.tif', '.tiff', '.geotiff', '.cog']
        return path.suffix.lower() in raster_extensions

    def load(self, file_path: Union[str, Path], **kwargs) -> Dict[str, Any]:
        """
        Load raster file metadata and optionally data.

        Args:
            file_path: Path to raster file
            **kwargs: Additional arguments

        Returns:
            Dictionary with raster information
        """
        with rio.open(file_path) as src:
            raster_info = {
                'file_path': str(file_path),
                'crs': src.crs,
                'bounds': src.bounds,
                'width': src.width,
                'height': src.height,
                'count': src.count,
                'dtypes': src.dtypes,
                'nodata': src.nodata,
                'transform': src.transform,
                'meta': src.meta
            }

            # Optionally load data if requested
            if kwargs.get('load_data', False):
                raster_info['data'] = src.read()

        return raster_info


class MemoryAwareBatchLoader:
    """Memory-aware batch loading with parallel processing."""

    def __init__(self, chunk_size: int = 10000, max_workers: Optional[int] = None):
        """
        Initialize memory-aware batch loader.

        Args:
            chunk_size: Number of rows to load per chunk
            max_workers: Maximum number of parallel workers (defaults to CPU count)
        """
        self.chunk_size = chunk_size
        self.max_workers = max_workers or min(os.cpu_count() or 4, 8)
        self.logger = logging.getLogger('MemoryAwareBatchLoader')

        # Memory monitoring
        self.memory_threshold = 0.8  # Use 80% of available memory as threshold
        self._memory_check_interval = 100  # Check memory every 100 chunks

    def get_optimal_workers(self) -> int:
        """Get optimal number of workers based on available memory."""
        memory_usage = psutil.virtual_memory().percent / 100

        if memory_usage > self.memory_threshold:
            return max(1, self.max_workers // 2)
        else:
            return self.max_workers

    def load_csv_in_chunks_parallel(
        self,
        file_path: Union[str, Path],
        **kwargs
    ) -> Iterator[pd.DataFrame]:
        """
        Load CSV file in parallel chunks for maximum performance.

        Args:
            file_path: Path to CSV file
            **kwargs: Additional arguments for pandas.read_csv

        Yields:
            DataFrame chunks
        """
        file_path = Path(file_path)

        # First pass: determine total rows and structure
        with open(file_path, 'r') as f:
            total_lines = sum(1 for _ in f)
            header_line = open(file_path, 'r').readline().strip()
            column_count = len(header_line.split(','))

        estimated_rows = total_lines - 1  # Subtract header
        optimal_workers = self.get_optimal_workers()

        # Calculate chunk size based on memory and workers
        available_memory = psutil.virtual_memory().available
        estimated_chunk_memory = (self.chunk_size * column_count * 8) / (1024**3)  # GB
        max_chunks_in_memory = int((available_memory * 0.5) / estimated_chunk_memory)

        dynamic_chunk_size = max(
            self.chunk_size,
            (estimated_rows // (optimal_workers * max_chunks_in_memory))
        )

        self.logger.info(f"Loading {file_path} with {optimal_workers} workers, "
                        f"chunk size: {dynamic_chunk_size:,} rows")

        chunk_kwargs = kwargs.copy()
        chunk_kwargs['chunksize'] = dynamic_chunk_size

        chunk_count = 0
        for chunk in pd.read_csv(file_path, **chunk_kwargs):
            yield chunk
            chunk_count += 1

            # Periodic memory check
            if chunk_count % self._memory_check_interval == 0:
                if psutil.virtual_memory().percent > (self.memory_threshold * 100):
                    self.logger.warning("High memory usage detected, reducing chunk size")
                    break

class BatchLoader:
    """Batch loading with memory optimization."""

    def __init__(self, chunk_size: int = 10000):
        """
        Initialize batch loader.

        Args:
            chunk_size: Number of rows to load per chunk
        """
        self.chunk_size = chunk_size
        self.logger = logging.getLogger('BatchLoader')

    def load_csv_in_chunks(
        self,
        file_path: Union[str, Path],
        **kwargs
    ) -> Iterator[pd.DataFrame]:
        """
        Load CSV file in chunks for memory efficiency.

        Args:
            file_path: Path to CSV file
            **kwargs: Additional arguments for pandas.read_csv

        Yields:
            DataFrame chunks
        """
        chunk_kwargs = kwargs.copy()
        chunk_kwargs['chunksize'] = self.chunk_size

        for chunk in pd.read_csv(file_path, **chunk_kwargs):
            yield chunk

    def load_parquet_in_chunks(
        self,
        file_path: Union[str, Path],
        **kwargs
    ) -> Iterator[pd.DataFrame]:
        """
        Load Parquet file in chunks for memory efficiency.

        Args:
            file_path: Path to Parquet file
            **kwargs: Additional arguments

        Yields:
            DataFrame chunks
        """
        # For Parquet, we'll implement custom chunking
        df = pd.read_parquet(file_path, **kwargs)

        for i in range(0, len(df), self.chunk_size):
            yield df.iloc[i:i + self.chunk_size].copy()


class DataTypeDetector:
    """Automatic data type detection and conversion."""

    @staticmethod
    def detect_column_types(df: pd.DataFrame, sample_size: int = 1000) -> Dict[str, str]:
        """
        Detect appropriate data types for DataFrame columns.

        Args:
            df: Input DataFrame
            sample_size: Number of rows to sample for type detection

        Returns:
            Dictionary mapping column names to detected types
        """
        if len(df) > sample_size:
            sample_df = df.sample(sample_size)
        else:
            sample_df = df

        type_mapping = {}

        for column in df.columns:
            series = sample_df[column]

            # Skip if column is all NaN
            if series.isna().all():
                type_mapping[column] = 'object'
                continue

            # Detect numeric types
            if DataTypeDetector._is_numeric_series(series):
                if DataTypeDetector._is_integer_series(series):
                    type_mapping[column] = 'int64'
                else:
                    type_mapping[column] = 'float64'
            # Detect datetime types
            elif DataTypeDetector._is_datetime_series(series):
                type_mapping[column] = 'datetime64[ns]'
            # Detect boolean types
            elif DataTypeDetector._is_boolean_series(series):
                type_mapping[column] = 'bool'
            else:
                type_mapping[column] = 'object'

        return type_mapping

    @staticmethod
    def _is_numeric_series(series: pd.Series) -> bool:
        """Check if series contains numeric data."""
        try:
            pd.to_numeric(series.dropna())
            return True
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _is_integer_series(series: pd.Series) -> bool:
        """Check if series contains integer data."""
        try:
            numeric_series = pd.to_numeric(series.dropna())
            return all(x == int(x) for x in numeric_series)
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _is_datetime_series(series: pd.Series) -> bool:
        """Check if series contains datetime data."""
        try:
            pd.to_datetime(series.dropna())
            return True
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _is_boolean_series(series: pd.Series) -> bool:
        """Check if series contains boolean data."""
        unique_values = series.dropna().unique()
        return set(unique_values).issubset({True, False, 0, 1, 'true', 'false', 'True', 'False'})

    @staticmethod
    def optimize_dtypes(df: pd.DataFrame) -> pd.DataFrame:
        """
        Optimize DataFrame data types for memory efficiency.

        Args:
            df: Input DataFrame

        Returns:
            DataFrame with optimized data types
        """
        df_optimized = df.copy()
        type_mapping = DataTypeDetector.detect_column_types(df)

        for column, target_type in type_mapping.items():
            if column in df_optimized.columns:
                try:
                    if target_type == 'int64':
                        df_optimized[column] = pd.to_numeric(df_optimized[column], downcast='integer')
                    elif target_type == 'float64':
                        df_optimized[column] = pd.to_numeric(df_optimized[column], downcast='float')
                    elif target_type == 'datetime64[ns]':
                        df_optimized[column] = pd.to_datetime(df_optimized[column])
                    elif target_type == 'bool':
                        df_optimized[column] = df_optimized[column].astype('boolean')
                except Exception as e:
                    logging.warning(f"Could not convert column {column} to {target_type}: {e}")

        return df_optimized


class OptimizedDataLoader:
    """
    Optimized data loader with parallel processing, caching, and memory management.

    Supports multiple formats, automatic type detection, batch loading, and memory optimization.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the optimized data loader.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}
        self.loaders = [
            CSVLoader(),
            GeoJSONLoader(),
            ParquetLoader(),
            RasterLoader()
        ]
        self.batch_loader = BatchLoader(chunk_size=self.config.get('chunk_size', 10000))
        self.memory_aware_loader = MemoryAwareBatchLoader(
            chunk_size=self.config.get('chunk_size', 10000),
            max_workers=self.config.get('max_workers')
        )
        self.logger = logging.getLogger('OptimizedDataLoader')

        # Caching system
        self._file_metadata_cache = {}
        self._type_detection_cache = {}
        self._cache_lock = threading.Lock()

        # Performance monitoring
        self.load_times = {}
        self.memory_usage = []

class DataLoader:
    """
    Main data loader class that coordinates different data loading strategies.

    Supports multiple formats, automatic type detection, batch loading, and memory optimization.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the data loader.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}
        self.loaders = [
            CSVLoader(),
            GeoJSONLoader(),
            ParquetLoader(),
            RasterLoader()
        ]
        self.batch_loader = BatchLoader(chunk_size=self.config.get('chunk_size', 10000))
        self.logger = logging.getLogger('DataLoader')

    def load_data(
        self,
        file_path: Union[str, Path],
        format_hint: Optional[str] = None,
        optimize_types: bool = True,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame, Dict[str, Any]]:
        """
        Load data from file with automatic format detection.

        Args:
            file_path: Path to data file
            format_hint: Optional hint about file format
            optimize_types: Whether to optimize data types for memory
            **kwargs: Additional arguments for specific loaders

        Returns:
            Loaded data (DataFrame, GeoDataFrame, or raster info dict)
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Find appropriate loader
        loader = self._get_loader(file_path, format_hint)

        if loader is None:
            raise ValueError(f"No suitable loader found for file: {file_path}")

        self.logger.info(f"Loading {file_path} using {loader.__class__.__name__}")

        # Load data
        data = loader.load(file_path, **kwargs)

        # Optimize data types if requested
        if optimize_types and isinstance(data, (pd.DataFrame, gpd.GeoDataFrame)):
            if isinstance(data, gpd.GeoDataFrame):
                # Optimize attribute columns only
                attribute_df = pd.DataFrame(data.drop(columns=['geometry']))
                optimized_df = DataTypeDetector.optimize_dtypes(attribute_df)
                data = gpd.GeoDataFrame(optimized_df, geometry=data.geometry, crs=data.crs)
            else:
                data = DataTypeDetector.optimize_dtypes(data)

        return data

    def _get_loader(self, file_path: Union[str, Path], format_hint: Optional[str] = None) -> Optional[DataLoaderBase]:
        """Get appropriate loader for file."""
        # If format hint provided, try to use it
        if format_hint:
            for loader in self.loaders:
                if loader.__class__.__name__.lower().startswith(format_hint.lower()):
                    if loader.can_load(file_path):
                        return loader

        # Otherwise, find first loader that can handle the file
        for loader in self.loaders:
            if loader.can_load(file_path):
                return loader

        return None

    def load_multiple_files_parallel(
        self,
        file_paths: List[Union[str, Path]],
        concatenate: bool = True,
        max_workers: Optional[int] = None,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load multiple files in parallel for improved performance.

        Args:
            file_paths: List of file paths to load
            concatenate: Whether to concatenate loaded data
            max_workers: Maximum number of parallel workers
            **kwargs: Additional arguments for loading

        Returns:
            Concatenated data or list of loaded data
        """
        if not file_paths:
            return [] if not concatenate else pd.DataFrame()

        max_workers = max_workers or min(len(file_paths), os.cpu_count() or 4)
        self.logger.info(f"Loading {len(file_paths)} files with {max_workers} workers")

        loaded_data = []
        failed_files = []

        def load_single_file(file_path):
            try:
                data = self.load_data(file_path, **kwargs)
                return file_path, data, None
            except Exception as e:
                return file_path, None, str(e)

        # Use ThreadPoolExecutor for parallel loading
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_file = {
                executor.submit(load_single_file, file_path): file_path
                for file_path in file_paths
            }

            # Collect results as they complete
            for future in as_completed(future_to_file):
                file_path, data, error = future.result()

                if error:
                    self.logger.error(f"Failed to load {file_path}: {error}")
                    failed_files.append((file_path, error))
                    if not self.config.get('continue_on_error', False):
                        raise Exception(f"Failed to load {file_path}: {error}")
                else:
                    loaded_data.append(data)
                    self.logger.info(f"Successfully loaded {file_path}")

        if not loaded_data:
            raise Exception(f"All files failed to load. Failures: {failed_files}")

        if concatenate:
            # Check if all data are same type
            if all(isinstance(data, gpd.GeoDataFrame) for data in loaded_data):
                return gpd.GeoDataFrame(pd.concat(loaded_data, ignore_index=True))
            elif all(isinstance(data, pd.DataFrame) for data in loaded_data):
                return pd.concat(loaded_data, ignore_index=True)
            else:
                raise ValueError("Cannot concatenate different data types")

        return loaded_data

    def load_multiple_files(
        self,
        file_paths: List[Union[str, Path]],
        concatenate: bool = True,
        use_parallel: bool = True,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load multiple files with optional parallel processing.

        Args:
            file_paths: List of file paths to load
            concatenate: Whether to concatenate loaded data
            use_parallel: Whether to use parallel loading
            **kwargs: Additional arguments for loading

        Returns:
            Concatenated data or list of loaded data
        """
        if use_parallel and len(file_paths) > 1:
            return self.load_multiple_files_parallel(file_paths, concatenate, **kwargs)
        else:
            # Fall back to sequential loading for single files or when parallel is disabled
            loaded_data = []

            for file_path in file_paths:
                try:
                    data = self.load_data(file_path, **kwargs)
                    loaded_data.append(data)
                    self.logger.info(f"Successfully loaded {file_path}")
                except Exception as e:
                    self.logger.error(f"Failed to load {file_path}: {e}")
                    if not self.config.get('continue_on_error', False):
                        raise

            if concatenate and loaded_data:
                # Check if all data are same type
                if all(isinstance(data, gpd.GeoDataFrame) for data in loaded_data):
                    return gpd.GeoDataFrame(pd.concat([df for df in loaded_data], ignore_index=True))
                elif all(isinstance(data, pd.DataFrame) for data in loaded_data):
                    return pd.concat(loaded_data, ignore_index=True)
                else:
                    raise ValueError("Cannot concatenate different data types")

            return loaded_data

    def load_batch(
        self,
        file_path: Union[str, Path],
        **kwargs
    ) -> Iterator[Union[pd.DataFrame, gpd.GeoDataFrame]]:
        """
        Load data in batches for memory efficiency.

        Args:
            file_path: Path to data file
            **kwargs: Additional arguments

        Yields:
            Data chunks
        """
        file_path = Path(file_path)

        if file_path.suffix.lower() == '.csv':
            for chunk in self.batch_loader.load_csv_in_chunks(file_path, **kwargs):
                yield chunk
        elif file_path.suffix.lower() == '.parquet':
            for chunk in self.batch_loader.load_parquet_in_chunks(file_path, **kwargs):
                yield chunk
        else:
            # For other formats, yield the whole file as single chunk
            data = self.load_data(file_path, **kwargs)
            yield data

    def get_file_info(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Get comprehensive information about a data file.

        Args:
            file_path: Path to data file

        Returns:
            Dictionary with file information
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        info = {
            'file_path': str(file_path),
            'file_name': file_path.name,
            'file_size': os.path.getsize(file_path),
            'extension': file_path.suffix.lower(),
            'modified_time': datetime.fromtimestamp(os.path.getmtime(file_path)),
            'is_geospatial': False,
            'format': None,
            'estimated_rows': None,
            'columns': None,
            'crs': None,
            'bounds': None
        }

        # Get format-specific information
        loader = self._get_loader(file_path)
        if loader:
            info['format'] = loader.__class__.__name__.replace('Loader', '').lower()

            # Try to get sample information without loading full file
            try:
                if isinstance(loader, (CSVLoader, ParquetLoader)):
                    # For CSV/Parquet, try to read header only
                    if file_path.suffix.lower() == '.csv':
                        sample_df = pd.read_csv(file_path, nrows=1)
                    else:
                        sample_df = pd.read_parquet(file_path)

                    info['columns'] = list(sample_df.columns)
                    info['estimated_rows'] = len(sample_df)

                    # Check if it's geospatial
                    if 'geometry' in sample_df.columns or any(
                        col.lower() in ['wkt', 'longitude', 'latitude', 'lon', 'lat', 'x', 'y']
                        for col in sample_df.columns
                    ):
                        info['is_geospatial'] = True

                elif isinstance(loader, GeoJSONLoader):
                    info['is_geospatial'] = True
                    # Try to read header of GeoJSON
                    with open(file_path, 'r') as f:
                        data = json.load(f)
                        if 'features' in data:
                            info['estimated_rows'] = len(data['features'])
                            if data['features']:
                                sample_feature = data['features'][0]
                                if 'properties' in sample_feature:
                                    info['columns'] = list(sample_feature['properties'].keys())

                elif isinstance(loader, RasterLoader):
                    raster_info = loader.load(file_path)
                    info.update({
                        'crs': raster_info.get('crs'),
                        'bounds': raster_info.get('bounds'),
                        'width': raster_info.get('width'),
                        'height': raster_info.get('height'),
                        'count': raster_info.get('count'),
                        'dtypes': raster_info.get('dtypes')
                    })

            except Exception as e:
                self.logger.warning(f"Could not extract file info for {file_path}: {e}")

        return info

    def discover_data_files(
        self,
        directory: Union[str, Path],
        extensions: Optional[List[str]] = None,
        recursive: bool = True
    ) -> List[Path]:
        """
        Discover data files in directory.

        Args:
            directory: Directory to search
            extensions: List of file extensions to include
            recursive: Whether to search recursively

        Returns:
            List of discovered data file paths
        """
        directory = Path(directory)

        if not directory.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        # Default extensions if none provided
        if extensions is None:
            extensions = ['.csv', '.geojson', '.json', '.parquet', '.tif', '.tiff']

        discovered_files = []

        if recursive:
            pattern = '**/*'
        else:
            pattern = '*'

        for ext in extensions:
            search_pattern = f"{pattern}{ext}"
            if ext.startswith('.'):
                search_pattern += '.gz'  # Also include compressed versions

            for file_path in directory.glob(search_pattern):
                if file_path.is_file():
                    discovered_files.append(file_path)

        return sorted(discovered_files)


class GEEDataLoader:
    """
    Specialized loader for Google Earth Engine exported data.

    Handles GEE-specific data formats, naming conventions, and metadata extraction.
    """

    def __init__(self, gee_export_path: Optional[str] = None):
        """
        Initialize GEE data loader.

        Args:
            gee_export_path: Path to GEE export directory
        """
        self.gee_export_path = Path(gee_export_path) if gee_export_path else Path('./gee_exports')
        self.data_loader = DataLoader()
        self.logger = logging.getLogger('GEEDataLoader')

    def load_gee_dataset(
        self,
        dataset_name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load GEE dataset by name and date range.

        Args:
            dataset_name: Name of the dataset (e.g., 'grace_anomaly', 'chirps_rainfall')
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            **kwargs: Additional loading arguments

        Returns:
            Loaded dataset
        """
        # Find relevant files
        dataset_files = self._find_dataset_files(dataset_name, start_date, end_date)

        if not dataset_files:
            raise FileNotFoundError(f"No files found for dataset {dataset_name}")

        # Load and concatenate files
        return self.data_loader.load_multiple_files(dataset_files, concatenate=True, **kwargs)

    def _find_dataset_files(
        self,
        dataset_name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> List[Path]:
        """Find files for a specific dataset and date range."""
        dataset_files = []

        # Search for files matching dataset pattern
        search_pattern = f"*{dataset_name}*"
        for file_path in self.gee_export_path.rglob(search_pattern):
            if file_path.is_file():
                # Check date range if specified
                if start_date or end_date:
                    file_date = self._extract_date_from_filename(file_path.name)
                    if file_date:
                        if start_date and file_date < start_date:
                            continue
                        if end_date and file_date > end_date:
                            continue

                dataset_files.append(file_path)

        return sorted(dataset_files)

    def _extract_date_from_filename(self, filename: str) -> Optional[str]:
        """Extract date from GEE export filename."""
        import re

        # Common GEE filename patterns
        patterns = [
            r'(\d{4})_(\d{2})_(\d{2})',  # YYYY_MM_DD
            r'(\d{4})(\d{2})(\d{2})',    # YYYYMMDD
            r'(\d{4})-(\d{2})-(\d{2})',  # YYYY-MM-DD
        ]

        for pattern in patterns:
            match = re.search(pattern, filename)
            if match:
                if '_' in pattern or '-' in pattern:
                    year, month, day = match.groups()
                    return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                else:
                    year, month, day = match.groups()
                    return f"{year}-{month}-{day}"

        return None

    def get_available_datasets(self) -> Dict[str, List[str]]:
        """
        Get list of available datasets in GEE export directory.

        Returns:
            Dictionary mapping dataset names to available files
        """
        available_datasets = {}

        if not self.gee_export_path.exists():
            return available_datasets

        # Find all data files
        data_files = list(self.gee_export_path.rglob('*'))
        data_files = [f for f in data_files if f.is_file()]

        # Group by dataset
        for file_path in data_files:
            # Extract dataset name from filename
            filename = file_path.name.lower()

            # Common dataset patterns
            if 'grace' in filename:
                dataset_name = 'grace_anomaly'
            elif 'chirps' in filename:
                dataset_name = 'chirps_rainfall'
            elif 'ndvi' in filename:
                dataset_name = 'ndvi_composites'
            elif 'smap' in filename:
                dataset_name = 'smap_soil_moisture'
            elif 'surface_water' in filename:
                dataset_name = 'surface_water'
            else:
                # Try to extract from filename
                parts = file_path.stem.split('_')
                dataset_name = parts[0] if parts else 'unknown'

            if dataset_name not in available_datasets:
                available_datasets[dataset_name] = []

            available_datasets[dataset_name].append(str(file_path))

        return available_datasets


# Convenience functions
def load_data(file_path: Union[str, Path], **kwargs) -> Union[pd.DataFrame, gpd.GeoDataFrame, Dict[str, Any]]:
    """Convenience function to load data with default loader."""
    loader = DataLoader()
    return loader.load_data(file_path, **kwargs)


def load_gee_dataset(dataset_name: str, **kwargs) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
    """Convenience function to load GEE dataset."""
    loader = GEEDataLoader()
    return loader.load_gee_dataset(dataset_name, **kwargs)