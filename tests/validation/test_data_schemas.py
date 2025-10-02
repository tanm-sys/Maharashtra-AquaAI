"""
Data schema validation tests for all data formats and structures.
"""
import pytest
import pandas as pd
import numpy as np
import json
from jsonschema import validate, ValidationError
import geopandas as gpd
from shapely.geometry import Polygon, Point
from datetime import datetime, timedelta
import re


class TestDataSchemaValidation:
    """Test cases for data schema validation."""

    def test_groundwater_data_schema(self, sample_timeseries_data):
        """Test groundwater time series data schema validation."""
        # Define expected schema
        expected_schema = {
            'type': 'object',
            'properties': {
                'date': {'type': 'string', 'format': 'date'},
                'taluka_id': {'type': 'string'},
                'groundwater_level': {'type': 'number', 'minimum': 0},
                'rainfall_mm': {'type': 'number', 'minimum': 0},
                'temperature_c': {'type': 'number'},
                'humidity_percent': {'type': 'number', 'minimum': 0, 'maximum': 100},
                'ndvi': {'type': 'number', 'minimum': -1, 'maximum': 1},
                'soil_moisture': {'type': 'number', 'minimum': 0, 'maximum': 1}
            },
            'required': ['date', 'taluka_id', 'groundwater_level']
        }

        # Validate each row against schema
        for _, row in sample_timeseries_data.iterrows():
            row_dict = row.to_dict()

            # Validate required fields
            for field in expected_schema['required']:
                assert field in row_dict
                assert pd.notna(row_dict[field])

            # Validate data types and ranges
            if 'groundwater_level' in row_dict:
                assert isinstance(row_dict['groundwater_level'], (int, float))
                assert row_dict['groundwater_level'] > 0

            if 'rainfall_mm' in row_dict:
                assert isinstance(row_dict['rainfall_mm'], (int, float))
                assert row_dict['rainfall_mm'] >= 0

            if 'temperature_c' in row_dict:
                assert isinstance(row_dict['temperature_c'], (int, float))
                assert -10 <= row_dict['temperature_c'] <= 60

            if 'humidity_percent' in row_dict:
                assert isinstance(row_dict['humidity_percent'], (int, float))
                assert 0 <= row_dict['humidity_percent'] <= 100

            if 'ndvi' in row_dict:
                assert isinstance(row_dict['ndvi'], (int, float))
                assert -1 <= row_dict['ndvi'] <= 1

            if 'soil_moisture' in row_dict:
                assert isinstance(row_dict['soil_moisture'], (int, float))
                assert 0 <= row_dict['soil_moisture'] <= 1

    def test_taluka_boundary_schema(self, sample_geodataframe):
        """Test taluka boundary GeoJSON schema validation."""
        # Define GeoJSON schema
        geojson_schema = {
            'type': 'object',
            'properties': {
                'type': {'type': 'string', 'enum': ['FeatureCollection']},
                'features': {
                    'type': 'array',
                    'items': {
                        'type': 'object',
                        'properties': {
                            'type': {'type': 'string', 'enum': ['Feature']},
                            'properties': {
                                'type': 'object',
                                'properties': {
                                    'taluka_id': {'type': 'string'},
                                    'taluka_name': {'type': 'string'},
                                    'district': {'type': 'string'},
                                    'area_sqkm': {'type': 'number', 'minimum': 0}
                                },
                                'required': ['taluka_id', 'taluka_name', 'district', 'area_sqkm']
                            },
                            'geometry': {
                                'type': 'object',
                                'properties': {
                                    'type': {'type': 'string', 'enum': ['Polygon']},
                                    'coordinates': {'type': 'array'}
                                },
                                'required': ['type', 'coordinates']
                            }
                        },
                        'required': ['type', 'properties', 'geometry']
                    }
                }
            },
            'required': ['type', 'features']
        }

        # Convert GeoDataFrame to GeoJSON-like structure for validation
        geojson_data = json.loads(sample_geodataframe.to_json())

        # Validate against schema
        assert geojson_data['type'] == 'FeatureCollection'
        assert 'features' in geojson_data
        assert len(geojson_data['features']) > 0

        # Validate each feature
        for feature in geojson_data['features']:
            assert feature['type'] == 'Feature'
            assert 'properties' in feature
            assert 'geometry' in feature

            # Validate properties
            properties = feature['properties']
            required_props = ['taluka_id', 'taluka_name', 'district', 'area_sqkm']
            for prop in required_props:
                assert prop in properties
                assert properties[prop] is not None

            # Validate geometry
            geometry = feature['geometry']
            assert geometry['type'] == 'Polygon'
            assert 'coordinates' in geometry
            assert len(geometry['coordinates']) > 0
            assert len(geometry['coordinates'][0]) >= 4  # Valid polygon

    def test_fri_data_schema(self, sample_fri_data):
        """Test FRI calculation data schema validation."""
        # Define FRI schema
        fri_schema = {
            'type': 'object',
            'properties': {
                'taluka_id': {'type': 'string'},
                'date': {'type': 'string', 'format': 'date'},
                'ndvi_anomaly': {'type': 'number'},
                'rainfall_anomaly': {'type': 'number'},
                'soil_moisture_anomaly': {'type': 'number'},
                'grace_anomaly': {'type': 'number'},
                'surface_water_anomaly': {'type': 'number'},
                'fri_score': {'type': 'number'},
                'risk_category': {'type': 'string', 'enum': ['High Risk', 'Moderate Risk', 'Low Risk', 'No Risk']}
            },
            'required': ['taluka_id', 'date', 'fri_score']
        }

        # Validate FRI data structure
        for _, row in sample_fri_data.iterrows():
            row_dict = row.to_dict()

            # Validate required fields
            required_fields = ['taluka_id', 'date', 'fri_score']
            for field in required_fields:
                assert field in row_dict
                assert pd.notna(row_dict[field])

            # Validate anomaly ranges
            anomaly_fields = ['ndvi_anomaly', 'rainfall_anomaly', 'soil_moisture_anomaly',
                            'grace_anomaly', 'surface_water_anomaly']

            for field in anomaly_fields:
                if field in row_dict:
                    assert isinstance(row_dict[field], (int, float))
                    # Anomalies can be any value, but should be reasonable
                    assert -10 <= row_dict[field] <= 10

            # Validate FRI score
            if 'fri_score' in row_dict:
                assert isinstance(row_dict['fri_score'], (int, float))
                assert -5 <= row_dict['fri_score'] <= 5  # Reasonable FRI range

            # Validate risk category if present
            if 'risk_category' in row_dict:
                valid_categories = ['High Risk', 'Moderate Risk', 'Low Risk', 'No Risk']
                assert row_dict['risk_category'] in valid_categories

    def test_model_prediction_schema(self, sample_model_data):
        """Test ML model prediction data schema validation."""
        # Define model prediction schema
        prediction_schema = {
            'type': 'object',
            'properties': {
                'taluka_id': {'type': 'string'},
                'date': {'type': 'string', 'format': 'date'},
                'predicted_groundwater_level': {'type': 'number', 'minimum': 0},
                'prediction_confidence': {'type': 'number', 'minimum': 0, 'maximum': 1},
                'model_version': {'type': 'string'},
                'prediction_timestamp': {'type': 'string', 'format': 'date-time'}
            },
            'required': ['taluka_id', 'date', 'predicted_groundwater_level']
        }

        # Create sample prediction data
        prediction_data = sample_model_data.copy()
        prediction_data['predicted_groundwater_level'] = np.random.normal(10, 2, len(prediction_data))
        prediction_data['prediction_confidence'] = np.random.uniform(0.5, 0.95, len(prediction_data))
        prediction_data['model_version'] = 'v1.0'
        prediction_data['prediction_timestamp'] = datetime.now().isoformat()

        # Validate prediction data
        for _, row in prediction_data.iterrows():
            row_dict = row.to_dict()

            # Validate required fields
            required_fields = ['taluka_id', 'date', 'predicted_groundwater_level']
            for field in required_fields:
                assert field in row_dict
                assert pd.notna(row_dict[field])

            # Validate prediction ranges
            if 'predicted_groundwater_level' in row_dict:
                assert isinstance(row_dict['predicted_groundwater_level'], (int, float))
                assert row_dict['predicted_groundwater_level'] > 0

            if 'prediction_confidence' in row_dict:
                assert isinstance(row_dict['prediction_confidence'], (int, float))
                assert 0 <= row_dict['prediction_confidence'] <= 1

            # Validate model version format
            if 'model_version' in row_dict:
                assert isinstance(row_dict['model_version'], str)
                assert row_dict['model_version'].startswith('v')

    def test_gee_export_schema(self):
        """Test GEE export data schema validation."""
        # Mock GEE export data
        gee_export = {
            'type': 'FeatureCollection',
            'columns': {
                'taluka_id': 'String',
                'date': 'Date',
                'ndvi_mean': 'Float',
                'ndvi_std': 'Float',
                'rainfall_total': 'Float',
                'soil_moisture_mean': 'Float',
                'grace_anomaly': 'Float',
                'system:index': 'String',
                'system:time_start': 'Date'
            },
            'features': [
                {
                    'type': 'Feature',
                    'properties': {
                        'taluka_id': 'TLK001',
                        'date': '2023-01-01',
                        'ndvi_mean': 0.65,
                        'ndvi_std': 0.12,
                        'rainfall_total': 45.2,
                        'soil_moisture_mean': 0.32,
                        'grace_anomaly': -0.15
                    }
                }
            ]
        }

        # Validate GEE export structure
        assert gee_export['type'] == 'FeatureCollection'
        assert 'columns' in gee_export
        assert 'features' in gee_export

        # Validate column definitions
        columns = gee_export['columns']
        expected_columns = ['taluka_id', 'date', 'ndvi_mean', 'rainfall_total', 'soil_moisture_mean', 'grace_anomaly']

        for col in expected_columns:
            assert col in columns

        # Validate feature data
        for feature in gee_export['features']:
            assert feature['type'] == 'Feature'
            assert 'properties' in feature

            properties = feature['properties']

            # Validate data types
            assert isinstance(properties['taluka_id'], str)
            assert isinstance(properties['ndvi_mean'], (int, float))
            assert isinstance(properties['rainfall_total'], (int, float))
            assert isinstance(properties['soil_moisture_mean'], (int, float))
            assert isinstance(properties['grace_anomaly'], (int, float))

            # Validate data ranges
            assert 0 <= properties['ndvi_mean'] <= 1
            assert properties['rainfall_total'] >= 0
            assert 0 <= properties['soil_moisture_mean'] <= 1

    def test_csv_export_schema(self, sample_timeseries_data):
        """Test CSV export data schema validation."""
        # Define CSV schema
        csv_schema = {
            'taluka_id': str,
            'date': 'datetime64[ns]',
            'groundwater_level': 'float64',
            'rainfall_mm': 'float64',
            'temperature_c': 'float64',
            'humidity_percent': 'float64',
            'ndvi': 'float64',
            'soil_moisture': 'float64'
        }

        # Validate CSV data structure
        for column, expected_type in csv_schema.items():
            assert column in sample_timeseries_data.columns

            # Check data types
            if expected_type == 'datetime64[ns]':
                assert pd.api.types.is_datetime64_any_dtype(sample_timeseries_data[column])
            elif expected_type in ['float64', 'int64']:
                assert pd.api.types.is_numeric_dtype(sample_timeseries_data[column])
            elif expected_type == str:
                assert sample_timeseries_data[column].dtype == 'object'

        # Validate data completeness
        total_values = sample_timeseries_data.shape[0] * sample_timeseries_data.shape[1]
        missing_values = sample_timeseries_data.isnull().sum().sum()
        completeness_ratio = 1 - (missing_values / total_values)

        assert completeness_ratio >= 0.95  # At least 95% complete

    def test_api_response_schema(self):
        """Test API response schema validation."""
        # Mock API response schemas
        api_schemas = {
            'groundwater_data': {
                'type': 'object',
                'properties': {
                    'status': {'type': 'string', 'enum': ['success', 'error']},
                    'data': {'type': 'array'},
                    'timestamp': {'type': 'string', 'format': 'date-time'},
                    'metadata': {
                        'type': 'object',
                        'properties': {
                            'total_records': {'type': 'integer'},
                            'page': {'type': 'integer'},
                            'per_page': {'type': 'integer'}
                        }
                    }
                },
                'required': ['status', 'data', 'timestamp']
            },
            'fri_data': {
                'type': 'object',
                'properties': {
                    'status': {'type': 'string', 'enum': ['success', 'error']},
                    'data': {
                        'type': 'array',
                        'items': {
                            'type': 'object',
                            'properties': {
                                'taluka_id': {'type': 'string'},
                                'fri_score': {'type': 'number'},
                                'risk_category': {'type': 'string'}
                            }
                        }
                    },
                    'timestamp': {'type': 'string', 'format': 'date-time'}
                },
                'required': ['status', 'data', 'timestamp']
            }
        }

        # Test groundwater data API response
        mock_response = {
            'status': 'success',
            'data': [
                {
                    'taluka_id': 'TLK001',
                    'date': '2023-01-01',
                    'groundwater_level': 15.5,
                    'rainfall_mm': 45.2
                }
            ],
            'timestamp': datetime.now().isoformat(),
            'metadata': {
                'total_records': 100,
                'page': 1,
                'per_page': 50
            }
        }

        # Validate response structure
        assert mock_response['status'] in ['success', 'error']
        assert isinstance(mock_response['data'], list)
        assert 'timestamp' in mock_response

        # Validate data items
        for item in mock_response['data']:
            assert 'taluka_id' in item
            assert 'date' in item
            assert 'groundwater_level' in item
            assert isinstance(item['groundwater_level'], (int, float))

    def test_configuration_schema(self, sample_config):
        """Test configuration file schema validation."""
        # Define configuration schema
        config_schema = {
            'type': 'object',
            'properties': {
                'data_sources': {
                    'type': 'object',
                    'properties': {
                        'gee': {'type': 'object'},
                        'local': {'type': 'object'}
                    },
                    'required': ['gee', 'local']
                },
                'processing': {
                    'type': 'object',
                    'properties': {
                        'chunk_size': {'type': 'integer', 'minimum': 1},
                        'parallel_workers': {'type': 'integer', 'minimum': 1},
                        'cache_enabled': {'type': 'boolean'}
                    }
                },
                'models': {
                    'type': 'object',
                    'properties': {
                        'groundwater_model': {'type': 'object'}
                    }
                },
                'validation': {
                    'type': 'object',
                    'properties': {
                        'cross_validation_folds': {'type': 'integer', 'minimum': 2},
                        'test_size': {'type': 'number', 'minimum': 0, 'maximum': 1},
                        'min_r2_score': {'type': 'number', 'minimum': 0, 'maximum': 1}
                    }
                }
            },
            'required': ['data_sources', 'processing', 'models', 'validation']
        }

        # Validate configuration structure
        assert 'data_sources' in sample_config
        assert 'processing' in sample_config
        assert 'models' in sample_config
        assert 'validation' in sample_config

        # Validate processing configuration
        processing = sample_config['processing']
        assert isinstance(processing['chunk_size'], int)
        assert processing['chunk_size'] > 0
        assert isinstance(processing['parallel_workers'], int)
        assert processing['parallel_workers'] > 0

        # Validate model configuration
        models = sample_config['models']
        assert 'groundwater_model' in models
        model_config = models['groundwater_model']
        assert 'type' in model_config
        assert 'features' in model_config
        assert 'target' in model_config
        assert isinstance(model_config['features'], list)
        assert len(model_config['features']) > 0

    def test_error_response_schema(self):
        """Test error response schema validation."""
        # Mock error response
        error_response = {
            'status': 'error',
            'error': {
                'code': 'DATA_VALIDATION_ERROR',
                'message': 'Invalid data format provided',
                'details': {
                    'field': 'groundwater_level',
                    'expected_type': 'number',
                    'received_value': 'invalid'
                }
            },
            'timestamp': datetime.now().isoformat()
        }

        # Validate error response structure
        assert error_response['status'] == 'error'
        assert 'error' in error_response
        assert 'timestamp' in error_response

        # Validate error details
        error_info = error_response['error']
        assert 'code' in error_info
        assert 'message' in error_info
        assert isinstance(error_info['code'], str)
        assert isinstance(error_info['message'], str)

        # Validate error code format (should be uppercase with underscores)
        assert re.match(r'^[A-Z_]+$', error_info['code'])

    def test_data_integrity_constraints(self, sample_timeseries_data):
        """Test data integrity constraints and business rules."""
        # Test temporal ordering
        dates = pd.to_datetime(sample_timeseries_data['date'])
        assert dates.is_monotonic_increasing, "Dates should be in chronological order"

        # Test value range constraints
        assert sample_timeseries_data['groundwater_level'].min() > 0, "Groundwater levels must be positive"
        assert sample_timeseries_data['rainfall_mm'].min() >= 0, "Rainfall cannot be negative"
        assert sample_timeseries_data['temperature_c'].min() > -50, "Temperature too low"
        assert sample_timeseries_data['temperature_c'].max() < 100, "Temperature too high"

        # Test uniqueness constraints
        duplicate_check = sample_timeseries_data.duplicated(subset=['date', 'taluka_id'])
        assert not duplicate_check.any(), "Duplicate date-taluka combinations found"

        # Test referential integrity (if multiple related datasets)
        # This would test that taluka_ids in timeseries data exist in boundary data
        # assert all(sample_timeseries_data['taluka_id'].isin(sample_geodataframe['taluka_id']))

    def test_geospatial_data_constraints(self, sample_geodataframe):
        """Test geospatial data constraints and validation."""
        # Test geometry validity
        assert all(sample_geodataframe.geometry.is_valid), "All geometries must be valid"

        # Test coordinate system
        assert sample_geodataframe.crs is not None, "CRS must be defined"
        assert sample_geodataframe.crs.to_string() == 'EPSG:4326', "Must use WGS84 coordinate system"

        # Test area calculations
        areas = sample_geodataframe.geometry.area
        assert all(areas > 0), "All polygons must have positive area"
        assert all(areas < 1e-6), "Areas should be in square degrees (small values)"

        # Test boundary closure
        for geom in sample_geodataframe.geometry:
            if geom.geom_type == 'Polygon':
                coords = list(geom.exterior.coords)
                assert coords[0] == coords[-1], "Polygon must be closed"

    def test_temporal_data_constraints(self, sample_timeseries_data):
        """Test temporal data constraints and validation."""
        # Test date format consistency
        date_column = sample_timeseries_data['date']
        assert pd.api.types.is_datetime64_any_dtype(date_column), "Date column must be datetime type"

        # Test date range validity
        min_date = date_column.min()
        max_date = date_column.max()
        assert min_date >= pd.Timestamp('2000-01-01'), "Data too old"
        assert max_date <= pd.Timestamp.now() + pd.Timedelta(days=30), "Future dates not allowed"

        # Test temporal resolution
        date_diffs = date_column.diff().dropna()
        min_interval = date_diffs.min()
        max_interval = date_diffs.max()

        # Should have reasonable temporal intervals (not too frequent, not too sparse)
        assert min_interval >= pd.Timedelta(days=1), "Data points too frequent"
        assert max_interval <= pd.Timedelta(days=60), "Data points too sparse"

    def test_statistical_data_constraints(self, sample_timeseries_data):
        """Test statistical data constraints and outlier detection."""
        # Test for reasonable statistical properties
        gw_levels = sample_timeseries_data['groundwater_level']

        # Basic statistical tests
        mean_gw = gw_levels.mean()
        std_gw = gw_levels.std()
        cv_gw = std_gw / mean_gw if mean_gw > 0 else float('inf')

        # Coefficient of variation should be reasonable for groundwater data
        assert cv_gw < 1.0, "Groundwater data has too much variation"

        # Test for outliers using IQR method
        Q1 = gw_levels.quantile(0.25)
        Q3 = gw_levels.quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - 1.5 * IQR
        upper_bound = Q3 + 1.5 * IQR

        outliers = gw_levels[(gw_levels < lower_bound) | (gw_levels > upper_bound)]
        outlier_ratio = len(outliers) / len(gw_levels)

        # Outlier ratio should be reasonable
        assert outlier_ratio < 0.1, "Too many outliers in groundwater data"

    def test_cross_dataset_consistency(self, sample_timeseries_data, sample_geodataframe):
        """Test consistency across related datasets."""
        # Test that taluka IDs are consistent between datasets
        timeseries_talukas = set(sample_timeseries_data['taluka_id'].unique())
        boundary_talukas = set(sample_geodataframe['taluka_id'].unique())

        # Find intersection and differences
        common_talukas = timeseries_talukas.intersection(boundary_talukas)
        timeseries_only = timeseries_talukas - boundary_talukas
        boundary_only = boundary_talukas - timeseries_talukas

        # Should have reasonable overlap
        coverage_ratio = len(common_talukas) / len(timeseries_talukas)
        assert coverage_ratio >= 0.8, "Poor coverage between datasets"

        # Log mismatches for debugging (in real implementation)
        if timeseries_only:
            print(f"Talukas in timeseries but not in boundaries: {timeseries_only}")
        if boundary_only:
            print(f"Talukas in boundaries but not in timeseries: {boundary_only}")

    def test_data_format_compatibility(self, sample_timeseries_data):
        """Test data format compatibility across different systems."""
        # Test JSON serialization compatibility
        try:
            json_str = sample_timeseries_data.head(10).to_json(orient='records')
            parsed = json.loads(json_str)
            assert isinstance(parsed, list)
            assert len(parsed) == 10
        except (ValueError, TypeError) as e:
            pytest.fail(f"Data not JSON serializable: {e}")

        # Test CSV compatibility
        try:
            csv_str = sample_timeseries_data.head(10).to_csv(index=False)
            # Should be able to read it back
            read_back = pd.read_csv(pd.StringIO(csv_str))
            assert len(read_back) == 10
        except Exception as e:
            pytest.fail(f"Data not CSV compatible: {e}")

        # Test numeric precision preservation
        original_value = sample_timeseries_data['groundwater_level'].iloc[0]
        json_roundtrip = json.loads(json.dumps({'value': original_value}))
        assert abs(json_roundtrip['value'] - original_value) < 1e-10