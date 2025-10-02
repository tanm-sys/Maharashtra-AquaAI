"""
Pytest configuration and shared fixtures for Python pipeline tests.
"""
import pytest
import pandas as pd
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, Point
import tempfile
import os
from pathlib import Path
import yaml


@pytest.fixture
def sample_geodataframe():
    """Create a sample GeoDataFrame for testing."""
    # Create sample polygon geometries for Maharashtra talukas
    polygons = [
        Polygon([(73.0, 18.0), (74.0, 18.0), (74.0, 19.0), (73.0, 19.0)]),
        Polygon([(74.0, 18.0), (75.0, 18.0), (75.0, 19.0), (74.0, 19.0)]),
        Polygon([(75.0, 18.0), (76.0, 18.0), (76.0, 19.0), (75.0, 19.0)])
    ]

    data = {
        'taluka_id': ['TLK001', 'TLK002', 'TLK003'],
        'taluka_name': ['Test Taluka 1', 'Test Taluka 2', 'Test Taluka 3'],
        'district': ['Pune', 'Pune', 'Satara'],
        'area_sqkm': [100.5, 150.2, 120.8],
        'geometry': polygons
    }

    return gpd.GeoDataFrame(data, crs='EPSG:4326')


@pytest.fixture
def sample_timeseries_data():
    """Create sample time series data for testing."""
    dates = pd.date_range('2020-01-01', '2023-12-31', freq='MS')

    # Generate realistic groundwater level data with seasonal patterns
    np.random.seed(42)
    trend = np.linspace(0, -2, len(dates))  # Slight decline over time
    seasonal = 1 * np.sin(2 * np.pi * np.arange(len(dates)) / 12)  # Annual cycle
    noise = np.random.normal(0, 0.5, len(dates))

    gw_levels = 10 + trend + seasonal + noise  # Baseline around 10m

    return pd.DataFrame({
        'date': dates,
        'taluka_id': 'TLK001',
        'groundwater_level': gw_levels,
        'rainfall_mm': np.random.exponential(50, len(dates)),
        'temperature_c': 25 + 5 * np.sin(2 * np.pi * np.arange(len(dates)) / 12) + np.random.normal(0, 2, len(dates))
    })


@pytest.fixture
def sample_fri_data():
    """Create sample FRI calculation data."""
    return pd.DataFrame({
        'taluka_id': ['TLK001', 'TLK002', 'TLK003'],
        'date': pd.date_range('2023-01-01', periods=3, freq='MS'),
        'ndvi_anomaly': [-0.2, 0.1, -0.15],
        'rainfall_anomaly': [-1.5, 0.5, -0.8],
        'soil_moisture_anomaly': [-0.3, 0.2, -0.25],
        'grace_anomaly': [-0.1, 0.05, -0.08],
        'surface_water_anomaly': [-0.4, 0.3, -0.2]
    })


@pytest.fixture
def sample_model_data():
    """Create sample data for ML model testing."""
    np.random.seed(42)
    n_samples = 1000

    data = {
        'taluka_id': np.random.choice(['TLK001', 'TLK002', 'TLK003'], n_samples),
        'date': pd.date_range('2020-01-01', periods=n_samples, freq='D'),
        'groundwater_level': np.random.normal(10, 2, n_samples),
        'rainfall_mm': np.random.exponential(50, n_samples),
        'temperature_c': np.random.normal(25, 5, n_samples),
        'humidity_percent': np.random.normal(60, 15, n_samples),
        'ndvi': np.random.normal(0.6, 0.1, n_samples),
        'soil_moisture': np.random.normal(0.3, 0.05, n_samples),
        'elevation_m': np.random.normal(500, 100, n_samples),
        'slope_degrees': np.random.normal(2, 1, n_samples),
        'land_use_category': np.random.choice(['Agricultural', 'Forest', 'Urban', 'Water'], n_samples)
    }

    return pd.DataFrame(data)


@pytest.fixture
def temp_directory():
    """Create a temporary directory for file operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_config():
    """Create sample pipeline configuration."""
    return {
        'data_sources': {
            'gee': {
                'project_id': 'test-project',
                'credentials_path': '/path/to/credentials.json'
            },
            'local': {
                'data_path': '/test/data/path',
                'output_path': '/test/output/path'
            }
        },
        'processing': {
            'chunk_size': 1000,
            'parallel_workers': 2,
            'cache_enabled': True
        },
        'models': {
            'groundwater_model': {
                'type': 'xgboost',
                'features': ['rainfall', 'temperature', 'ndvi', 'soil_moisture'],
                'target': 'groundwater_level',
                'hyperparameters': {
                    'n_estimators': 100,
                    'max_depth': 6,
                    'learning_rate': 0.1
                }
            }
        },
        'validation': {
            'cross_validation_folds': 5,
            'test_size': 0.2,
            'min_r2_score': 0.7
        }
    }


@pytest.fixture
def mock_gee_response():
    """Mock Google Earth Engine API response."""
    return {
        'type': 'ImageCollection',
        'id': 'MODIS/006/MOD13A2',
        'properties': {
            'system:time_start': 1609459200000,
            'system:time_end': 1640995200000
        }
    }


@pytest.fixture
def performance_baseline():
    """Performance baseline metrics for testing."""
    return {
        'max_processing_time_minutes': 10,
        'max_memory_usage_mb': 2048,
        'min_throughput_records_per_second': 100,
        'max_cpu_usage_percent': 80
    }