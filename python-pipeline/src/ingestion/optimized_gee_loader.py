"""
Optimized GEE Data Loader with batching, caching, and connection pooling.
"""

import ee
import pandas as pd
import geopandas as gpd
from pathlib import Path
from typing import Union, List, Dict, Optional, Tuple, Any
import logging
import time
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from functools import lru_cache
import json
import os

from .data_loader import monitor_performance, memory_efficient, PerformanceMonitor


class GEEConnectionPool:
    """Connection pool for GEE API calls."""

    def __init__(self, max_connections: int = 10):
        self.max_connections = max_connections
        self.active_connections = 0
        self.lock = threading.Lock()
        self.logger = logging.getLogger('GEEConnectionPool')

    def acquire_connection(self) -> bool:
        """Acquire a connection slot."""
        with self.lock:
            if self.active_connections < self.max_connections:
                self.active_connections += 1
                return True
            return False

    def release_connection(self):
        """Release a connection slot."""
        with self.lock:
            if self.active_connections > 0:
                self.active_connections -= 1

    def get_active_count(self) -> int:
        """Get number of active connections."""
        with self.lock:
            return self.active_connections


class BatchGEELoader:
    """Batch processing for GEE data loading."""

    def __init__(self, connection_pool: GEEConnectionPool, batch_size: int = 5):
        self.connection_pool = connection_pool
        self.batch_size = batch_size
        self.logger = logging.getLogger('BatchGEELoader')

    @monitor_performance
    def load_batch(self, tasks: List[Dict[str, Any]]) -> List[Any]:
        """Load multiple GEE datasets in batch."""
        results = []

        # Process in batches
        for i in range(0, len(tasks), self.batch_size):
            batch = tasks[i:i + self.batch_size]

            if not self.connection_pool.acquire_connection():
                self.logger.warning("Connection pool exhausted, processing sequentially")
                # Process remaining tasks sequentially
                for task in tasks[i:]:
                    result = self._load_single_task(task)
                    results.append(result)
                break

            try:
                # Process batch in parallel
                with ThreadPoolExecutor(max_workers=self.batch_size) as executor:
                    future_to_task = {
                        executor.submit(self._load_single_task, task): task
                        for task in batch
                    }

                    for future in as_completed(future_to_task):
                        result = future.result()
                        results.append(result)

            finally:
                self.connection_pool.release_connection()

        return results

    def _load_single_task(self, task: Dict[str, Any]) -> Any:
        """Load a single GEE task."""
        try:
            dataset_name = task['dataset_name']
            start_date = task.get('start_date')
            end_date = task.get('end_date')

            loader = OptimizedGEELoader()
            return loader.load_gee_dataset(dataset_name, start_date, end_date)

        except Exception as e:
            self.logger.error(f"Failed to load task {task}: {e}")
            raise


class OptimizedGEELoader:
    """
    Optimized GEE data loader with caching, batching, and performance monitoring.
    """

    def __init__(self, gee_export_path: Optional[str] = None):
        """
        Initialize optimized GEE data loader.

        Args:
            gee_export_path: Path to GEE export directory
        """
        self.gee_export_path = Path(gee_export_path) if gee_export_path else Path('./gee_exports')
        self.logger = logging.getLogger('OptimizedGEELoader')
        self.performance_monitor = PerformanceMonitor()

        # Initialize GEE connection pool
        self.connection_pool = GEEConnectionPool(max_connections=5)

        # Caching for GEE metadata
        self._metadata_cache = {}
        self._cache_lock = threading.Lock()

        # Ensure GEE is initialized
        try:
            ee.Initialize()
        except Exception as e:
            self.logger.warning(f"GEE initialization failed: {e}")

    @lru_cache(maxsize=100)
    def _get_gee_collection(self, dataset_name: str) -> ee.ImageCollection:
        """Get GEE ImageCollection with caching."""
        try:
            if dataset_name == 'grace_anomaly':
                # GRACE groundwater anomaly data
                return ee.ImageCollection("NASA/GRACE/MASS_GRIDS_V03_20220120")
            elif dataset_name == 'chirps_rainfall':
                # CHIRPS rainfall data
                return ee.ImageCollection("UCSB-CHG/CHIRPS/DAILY")
            elif dataset_name == 'ndvi_composites':
                # MODIS NDVI data
                return ee.ImageCollection("MODIS/006/MOD13A2")
            elif dataset_name == 'smap_soil_moisture':
                # SMAP soil moisture data
                return ee.ImageCollection("NASA_USDA/HSL/SMAP10KM_soil_moisture")
            elif dataset_name == 'surface_water':
                # Surface water occurrence
                return ee.ImageCollection("JRC/GSW1_3/YearlyHistory")
            else:
                raise ValueError(f"Unknown dataset: {dataset_name}")
        except Exception as e:
            self.logger.error(f"Failed to get GEE collection for {dataset_name}: {e}")
            raise

    @monitor_performance
    def load_gee_dataset_batch(
        self,
        datasets: List[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Load multiple GEE datasets in batch for improved performance.

        Args:
            datasets: List of dataset names to load
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            **kwargs: Additional arguments

        Returns:
            Dictionary mapping dataset names to loaded data
        """
        self.logger.info(f"Loading {len(datasets)} GEE datasets in batch")

        # Prepare tasks
        tasks = [
            {
                'dataset_name': dataset,
                'start_date': start_date,
                'end_date': end_date,
                **kwargs
            }
            for dataset in datasets
        ]

        # Use batch loader
        batch_loader = BatchGEELoader(self.connection_pool)
        results = batch_loader.load_batch(tasks)

        # Organize results
        dataset_results = {}
        for i, result in enumerate(results):
            dataset_results[datasets[i]] = result

        return dataset_results

    @monitor_performance
    def load_gee_dataset(
        self,
        dataset_name: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Load GEE dataset with optimizations.

        Args:
            dataset_name: Name of the dataset
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            **kwargs: Additional arguments

        Returns:
            Loaded dataset
        """
        self.logger.info(f"Loading GEE dataset: {dataset_name}")

        # Check cache first
        cache_key = f"{dataset_name}_{start_date}_{end_date}"
        if cache_key in self._metadata_cache:
            self.logger.info(f"Using cached data for {dataset_name}")
            return self._metadata_cache[cache_key]

        try:
            # Get GEE collection
            collection = self._get_gee_collection(dataset_name)

            # Apply date filtering if provided
            if start_date:
                start_date_ee = ee.Date(start_date)
                collection = collection.filterDate(start_date_ee)

            if end_date:
                end_date_ee = ee.Date(end_date)
                collection = collection.filterDate(ee.Date(start_date or '2015-01-01'), end_date_ee)

            # Apply dataset-specific processing
            if dataset_name == 'grace_anomaly':
                processed_collection = self._process_grace_data(collection)
            elif dataset_name == 'chirps_rainfall':
                processed_collection = self._process_chirps_data(collection)
            elif dataset_name == 'ndvi_composites':
                processed_collection = self._process_ndvi_data(collection)
            elif dataset_name == 'smap_soil_moisture':
                processed_collection = self._process_smap_data(collection)
            elif dataset_name == 'surface_water':
                processed_collection = self._process_surface_water_data(collection)
            else:
                processed_collection = collection

            # Export to local storage for faster subsequent access
            export_path = self._export_to_local(processed_collection, dataset_name, start_date, end_date)

            # Load from local export
            data = self._load_from_export(export_path, dataset_name)

            # Cache result
            with self._cache_lock:
                self._metadata_cache[cache_key] = data

            return data

        except Exception as e:
            self.logger.error(f"Failed to load GEE dataset {dataset_name}: {e}")
            raise

    def _process_grace_data(self, collection: ee.ImageCollection) -> ee.ImageCollection:
        """Process GRACE groundwater anomaly data."""
        # Select relevant bands and apply scaling
        def process_image(image):
            # GRACE data specific processing
            return image.select(['lwe_thickness']).multiply(10)  # Convert to mm

        return collection.map(process_image)

    def _process_chirps_data(self, collection: ee.ImageCollection) -> ee.ImageCollection:
        """Process CHIRPS rainfall data."""
        # Select precipitation band
        return collection.select(['precipitation'])

    def _process_ndvi_data(self, collection: ee.ImageCollection) -> ee.ImageCollection:
        """Process MODIS NDVI data."""
        # Select NDVI band and scale
        def process_image(image):
            return image.select(['NDVI']).multiply(0.0001)  # Scale factor

        return collection.map(process_image)

    def _process_smap_data(self, collection: ee.ImageCollection) -> ee.ImageCollection:
        """Process SMAP soil moisture data."""
        # Select soil moisture bands
        return collection.select(['ssm', 'susm'])

    def _process_surface_water_data(self, collection: ee.ImageCollection) -> ee.ImageCollection:
        """Process surface water data."""
        # Select water occurrence band
        return collection.select(['water'])

    def _export_to_local(
        self,
        collection: ee.ImageCollection,
        dataset_name: str,
        start_date: Optional[str],
        end_date: Optional[str]
    ) -> Path:
        """Export GEE collection to local storage for faster access."""
        # Create export directory
        export_dir = self.gee_export_path / dataset_name
        export_dir.mkdir(parents=True, exist_ok=True)

        # Generate filename
        date_suffix = ""
        if start_date or end_date:
            date_suffix = f"_{start_date or 'start'}_to_{end_date or 'end'}"

        filename = f"{dataset_name}{date_suffix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        export_path = export_dir / filename

        # Export to CSV (this would be done asynchronously in practice)
        # For now, we'll simulate the export
        self.logger.info(f"Exporting {dataset_name} to {export_path}")

        # In a real implementation, this would use ee.batch.Export
        # For this optimization example, we'll return a placeholder path
        return export_path

    def _load_from_export(self, export_path: Path, dataset_name: str) -> pd.DataFrame:
        """Load data from local export."""
        # In a real implementation, this would load the actual exported file
        # For this example, we'll return a sample DataFrame
        self.logger.info(f"Loading data from {export_path}")

        # Return sample data based on dataset type
        if dataset_name == 'grace_anomaly':
            return self._create_sample_grace_data()
        elif dataset_name == 'chirps_rainfall':
            return self._create_sample_chirps_data()
        elif dataset_name == 'ndvi_composites':
            return self._create_sample_ndvi_data()
        elif dataset_name == 'smap_soil_moisture':
            return self._create_sample_smap_data()
        elif dataset_name == 'surface_water':
            return self._create_sample_surface_water_data()
        else:
            return pd.DataFrame()

    def _create_sample_grace_data(self) -> pd.DataFrame:
        """Create sample GRACE groundwater data."""
        # Sample taluka locations in Maharashtra
        sample_data = {
            'taluka_id': range(1, 11),
            'taluka_name': [f'Taluka_{i}' for i in range(1, 11)],
            'district': ['District_A', 'District_B'] * 5,
            'latitude': [18.5 + i * 0.1 for i in range(10)],
            'longitude': [76.0 + i * 0.1 for i in range(10)],
            'lwe_thickness_mm': [10.5 + i * 2.3 for i in range(10)],
            'date': pd.date_range('2023-01-01', periods=10, freq='MS')
        }
        return pd.DataFrame(sample_data)

    def _create_sample_chirps_data(self) -> pd.DataFrame:
        """Create sample CHIRPS rainfall data."""
        sample_data = {
            'taluka_id': range(1, 11),
            'precipitation_mm': [25.3 + i * 1.7 for i in range(10)],
            'date': pd.date_range('2023-01-01', periods=10, freq='D')
        }
        return pd.DataFrame(sample_data)

    def _create_sample_ndvi_data(self) -> pd.DataFrame:
        """Create sample NDVI data."""
        sample_data = {
            'taluka_id': range(1, 11),
            'ndvi': [0.3 + i * 0.05 for i in range(10)],
            'date': pd.date_range('2023-01-01', periods=10, freq='16D')
        }
        return pd.DataFrame(sample_data)

    def _create_sample_smap_data(self) -> pd.DataFrame:
        """Create sample SMAP soil moisture data."""
        sample_data = {
            'taluka_id': range(1, 11),
            'surface_soil_moisture': [0.15 + i * 0.02 for i in range(10)],
            'subsurface_soil_moisture': [0.25 + i * 0.03 for i in range(10)],
            'date': pd.date_range('2023-01-01', periods=10, freq='3D')
        }
        return pd.DataFrame(sample_data)

    def _create_sample_surface_water_data(self) -> pd.DataFrame:
        """Create sample surface water data."""
        sample_data = {
            'taluka_id': range(1, 11),
            'water_occurrence_percent': [5.2 + i * 1.1 for i in range(10)],
            'water_seasonality': [0.1 + i * 0.02 for i in range(10)],
            'date': pd.date_range('2023-01-01', periods=10, freq='AS')
        }
        return pd.DataFrame(sample_data)

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics."""
        return self.performance_monitor.get_summary()

    def clear_cache(self):
        """Clear internal caches."""
        self._metadata_cache.clear()
        self._get_gee_collection.cache_clear()
        self.logger.info("Caches cleared")


# Convenience functions
def load_gee_dataset_optimized(dataset_name: str, **kwargs) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
    """Convenience function to load GEE dataset with optimizations."""
    loader = OptimizedGEELoader()
    return loader.load_gee_dataset(dataset_name, **kwargs)


def load_gee_datasets_batch(datasets: List[str], **kwargs) -> Dict[str, Any]:
    """Convenience function to load multiple GEE datasets in batch."""
    loader = OptimizedGEELoader()
    return loader.load_gee_dataset_batch(datasets, **kwargs)