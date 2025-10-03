import pytest
import numpy as np
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import tempfile
import shutil
import json

# Add the project root to Python path
project_root = Path(__file__).parent.parent.parent.parent
import sys
sys.path.insert(0, str(project_root))

from python_pipeline.src.ingestion.optimized_gee_loader import (
    OptimizedGEELoader, BatchGEELoader, ConnectionPool, RetryConfig
)


class TestOptimizedGEELoader:
    """Comprehensive tests for optimized GEE loader functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for test data."""
        temp_path = tempfile.mkdtemp()
        yield temp_path
        shutil.rmtree(temp_path)

    @pytest.fixture
    def sample_gee_config(self):
        """Sample GEE configuration for testing."""
        return {
            'service_account': 'test@test-project.iam.gserviceaccount.com',
            'key_file': '/path/to/test/key.json',
            'project': 'test-project',
            'connection_pool_size': 5,
            'retry_attempts': 3,
            'retry_backoff': 1.0,
            'batch_size': 10,
            'cache_ttl': 3600
        }

    @pytest.fixture
    def mock_gee_image(self):
        """Mock GEE Image object."""
        mock_image = Mock()
        mock_image.getInfo.return_value = {
            'type': 'Image',
            'bands': [
                {'id': 'precipitation', 'data_type': {'type': 'PixelType', 'precision': 'double'}},
                {'id': 'temperature', 'data_type': {'type': 'PixelType', 'precision': 'double'}}
            ],
            'properties': {
                'system:time_start': 1672531200000,  # 2023-01-01
                'system:time_end': 1675209600000,    # 2023-02-01
            }
        }
        mock_image.bandNames.return_value = Mock(getInfo=Mock(return_value=['precipitation', 'temperature']))
        mock_image.getDownloadURL.return_value = Mock()
        return mock_image

    @pytest.fixture
    def mock_gee_image_collection(self):
        """Mock GEE ImageCollection object."""
        mock_collection = Mock()
        mock_collection.size.return_value = Mock(getInfo=Mock(return_value=12))
        mock_collection.filterDate.return_value = mock_collection
        mock_collection.filterBounds.return_value = mock_collection
        mock_collection.select.return_value = mock_collection
        mock_collection.getInfo.return_value = {
            'type': 'ImageCollection',
            'features': [
                {
                    'type': 'Image',
                    'id': f'img_{i}',
                    'bands': [{'id': 'test_band'}],
                    'properties': {'system:time_start': 1672531200000 + i * 86400000}
                } for i in range(12)
            ]
        }
        return mock_collection

    def test_connection_pool_management(self, sample_gee_config):
        """Test connection pool creation and management."""
        with patch('ee.Initialize') as mock_initialize:
            loader = OptimizedGEELoader(sample_gee_config)

            # Test connection pool initialization
            assert loader.connection_pool is not None
            assert loader.connection_pool.size == sample_gee_config['connection_pool_size']

            # Test connection acquisition and release
            connection = loader.connection_pool.acquire()
            assert connection is not None

            loader.connection_pool.release(connection)
            assert loader.connection_pool.available_connections > 0

    def test_batch_gee_requests(self, sample_gee_config, mock_gee_image_collection):
        """Test batch processing of GEE requests."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Create batch requests
            batch_requests = []
            for i in range(5):
                request = {
                    'collection': 'CHIRPS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                    'scale': 5000,
                    'bands': ['precipitation']
                }
                batch_requests.append(request)

            # Process batch
            results = loader.process_batch_requests(batch_requests)

            # Should process all requests efficiently
            assert len(results) == 5

            # Verify each result has expected structure
            for result in results:
                assert 'data' in result
                assert 'metadata' in result
                assert 'processing_time' in result

    def test_retry_logic_implementation(self, sample_gee_config, mock_gee_image):
        """Test retry logic for transient failures."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock transient failures followed by success
            call_count = 0
            def mock_get_download_url(params):
                nonlocal call_count
                call_count += 1
                if call_count <= 2:
                    raise Exception('Connection timeout')
                return {'url': f'https://example.com/download/{call_count}'}

            mock_gee_image.getDownloadURL.side_effect = mock_get_download_url

            # Make request that should succeed after retries
            result = loader.download_image_data(
                mock_gee_image,
                {'scale': 5000, 'format': 'geotiff'},
                max_retries=3
            )

            # Should succeed after retries
            assert result is not None
            assert call_count == 3  # Initial + 2 retries

    def test_local_export_caching(self, sample_gee_config, mock_gee_image, temp_dir):
        """Test local caching of GEE exports."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock download URL response
            mock_gee_image.getDownloadURL.return_value = {
                'url': 'https://example.com/test_image.tif'
            }

            # Mock successful download
            def mock_download(url, filepath):
                with open(filepath, 'w') as f:
                    f.write('test geotiff data')
                return filepath

            # First request - should download
            cache_path = loader.get_cached_export('test_image', '2023-01-01')
            if not cache_path:
                cache_path = loader.cache_export('test_image', '2023-01-01', mock_download)

            assert cache_path is not None
            assert loader.is_export_cached('test_image', '2023-01-01')

            # Second request - should use cache
            cached_path = loader.get_cached_export('test_image', '2023-01-01')
            assert cached_path == cache_path

    def test_memory_aware_processing(self, sample_gee_config, mock_gee_image_collection):
        """Test memory-aware processing for large datasets."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock large dataset processing
            large_requests = []
            for i in range(50):  # Large batch
                large_requests.append({
                    'collection': 'MODIS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0 + i*0.1, 18.0], [74.0 + i*0.1, 18.0], [74.0 + i*0.1, 19.0], [73.0 + i*0.1, 19.0], [73.0 + i*0.1, 18.0]]]},
                    'scale': 1000,
                    'bands': ['NDVI', 'EVI']
                })

            # Process with memory monitoring
            results = loader.process_large_dataset(large_requests, chunk_size=10)

            # Should process all chunks without memory issues
            assert len(results) == 50

            # Verify memory usage stayed within limits
            memory_usage = loader.get_memory_usage()
            assert memory_usage['peak_mb'] < 1000  # Less than 1GB peak

    def test_parallel_processing_performance(self, sample_gee_config, mock_gee_image_collection):
        """Test parallel processing performance improvements."""
        import time
        from concurrent.futures import ThreadPoolExecutor

        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Create test requests
            test_requests = []
            for i in range(20):
                test_requests.append({
                    'collection': 'CHIRPS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0 + i*0.1, 18.0], [74.0 + i*0.1, 18.0], [74.0 + i*0.1, 19.0], [73.0 + i*0.1, 19.0], [73.0 + i*0.1, 18.0]]]},
                    'scale': 5000,
                    'bands': ['precipitation']
                })

            # Test sequential processing
            start_time = time.time()
            sequential_results = []
            for request in test_requests:
                result = loader.process_gee_request(request)
                sequential_results.append(result)
            sequential_time = time.time() - start_time

            # Test parallel processing
            start_time = time.time()
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = [executor.submit(loader.process_gee_request, request) for request in test_requests]
                parallel_results = [future.result() for future in futures]
            parallel_time = time.time() - start_time

            # Parallel should be significantly faster
            assert parallel_time < sequential_time * 0.8

            # Results should be identical
            assert len(parallel_results) == len(sequential_results)

    def test_error_isolation_in_batch_processing(self, sample_gee_config, mock_gee_image_collection):
        """Test that errors in batch processing don't affect other requests."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Create batch with some failing requests
            batch_requests = []
            for i in range(10):
                request = {
                    'collection': 'CHIRPS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                    'scale': 5000,
                    'bands': ['precipitation']
                }

                # Make some requests fail
                if i % 3 == 0:
                    request['invalid_param'] = 'should_cause_error'

                batch_requests.append(request)

            # Process batch
            results = loader.process_batch_requests(batch_requests)

            # Should have results for all requests (some may be errors)
            assert len(results) == 10

            # Count successful vs failed requests
            successful = sum(1 for r in results if r.get('success', False))
            failed = sum(1 for r in results if not r.get('success', False))

            # Should have both successful and failed results
            assert successful > 0
            assert failed > 0
            assert successful + failed == 10

    def test_api_rate_limit_handling(self, sample_gee_config, mock_gee_image):
        """Test handling of GEE API rate limits."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock rate limit responses
            call_count = 0
            def mock_rate_limited_call(params):
                nonlocal call_count
                call_count += 1
                if call_count <= 3:
                    raise Exception('Rate limit exceeded')
                return {'url': f'https://example.com/download/{call_count}'}

            mock_gee_image.getDownloadURL.side_effect = mock_rate_limited_call

            # Make request with rate limit handling
            result = loader.download_image_data(
                mock_gee_image,
                {'scale': 5000, 'format': 'geotiff'},
                rate_limit_delay=0.1  # Short delay for testing
            )

            # Should eventually succeed
            assert result is not None
            assert call_count > 3  # Should retry after rate limits

    def test_data_compression_and_optimization(self, sample_gee_config, mock_gee_image_collection):
        """Test data compression for efficient storage."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock large dataset
            large_data = np.random.rand(1000, 1000).astype(np.float32)
            mock_gee_image_collection.getDownloadURL.return_value = {
                'url': 'https://example.com/large_dataset.tif'
            }

            # Process with compression
            result = loader.process_and_compress_data(
                mock_gee_image_collection,
                compression_level=6,
                chunk_size=500
            )

            # Should compress data efficiently
            assert result is not None
            assert 'compressed_size' in result
            assert 'original_size' in result
            assert 'compression_ratio' in result

            # Compression ratio should be reasonable
            compression_ratio = result['compression_ratio']
            assert 0.1 < compression_ratio < 1.0  # Should achieve some compression

    def test_geospatial_data_validation(self, sample_gee_config, mock_gee_image):
        """Test geospatial data validation and integrity checks."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock valid geospatial data
            valid_data = {
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'geometry': {
                            'type': 'Polygon',
                            'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]
                        },
                        'properties': {
                            'groundwater_level': 15.5,
                            'timestamp': '2023-01-01T00:00:00Z'
                        }
                    }
                ]
            }

            # Validate data
            is_valid, errors = loader.validate_geospatial_data(valid_data)

            assert is_valid
            assert len(errors) == 0

            # Test invalid data
            invalid_data = {
                'type': 'FeatureCollection',
                'features': [
                    {
                        'type': 'Feature',
                        'geometry': {
                            'type': 'InvalidGeometry',
                            'coordinates': 'invalid'
                        },
                        'properties': {}
                    }
                ]
            }

            is_valid, errors = loader.validate_geospatial_data(invalid_data)
            assert not is_valid
            assert len(errors) > 0

    def test_performance_monitoring_integration(self, sample_gee_config, mock_gee_image_collection):
        """Test integration with performance monitoring."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Process requests with performance tracking
            requests = [
                {
                    'collection': 'CHIRPS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                    'scale': 5000,
                    'bands': ['precipitation']
                }
            ]

            results = loader.process_batch_requests(requests)

            # Check performance metrics
            performance_metrics = loader.get_performance_metrics()

            assert 'total_requests' in performance_metrics
            assert 'average_processing_time' in performance_metrics
            assert 'cache_hit_rate' in performance_metrics
            assert 'error_rate' in performance_metrics

            assert performance_metrics['total_requests'] == 1
            assert performance_metrics['average_processing_time'] > 0

    def test_connection_pool_efficiency(self, sample_gee_config):
        """Test connection pool efficiency and resource management."""
        with patch('ee.Initialize') as mock_initialize:
            loader = OptimizedGEELoader(sample_gee_config)

            # Test connection reuse
            connections = []
            for i in range(5):
                conn = loader.connection_pool.acquire()
                connections.append(conn)

            # Should reuse connections from pool
            assert len(connections) == 5

            # Release connections
            for conn in connections:
                loader.connection_pool.release(conn)

            # Pool should have all connections available
            assert loader.connection_pool.available_connections == 5

            # Test pool exhaustion handling
            all_connections = []
            for i in range(7):  # More than pool size
                conn = loader.connection_pool.acquire()
                if conn:
                    all_connections.append(conn)

            # Should not exceed pool size
            assert len(all_connections) <= 5

    def test_cache_invalidation_strategies(self, sample_gee_config, temp_dir):
        """Test cache invalidation strategies."""
        with patch('ee.Initialize'):
            loader = OptimizedGEELoader(sample_gee_config)

            # Set up test cache
            cache_key = 'test_dataset_2023'
            cache_data = {'data': 'test', 'timestamp': datetime.now()}

            # Cache data
            loader.cache_data(cache_key, cache_data)

            # Verify data is cached
            assert loader.is_data_cached(cache_key)

            # Test time-based invalidation
            loader.invalidate_cache_older_than(hours=24)
            assert loader.is_data_cached(cache_key)  # Should still be cached

            # Test manual invalidation
            loader.invalidate_cache(cache_key)
            assert not loader.is_data_cached(cache_key)  # Should be invalidated

    def test_error_recovery_mechanisms(self, sample_gee_config, mock_gee_image):
        """Test error recovery mechanisms."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock intermittent failures
            failure_count = 0
            def mock_unreliable_operation(params):
                nonlocal failure_count
                failure_count += 1
                if failure_count % 3 == 0:
                    raise Exception('Intermittent failure')
                return {'status': 'success'}

            mock_gee_image.getDownloadURL.side_effect = mock_unreliable_operation

            # Should recover from intermittent failures
            results = []
            for i in range(9):  # 9 attempts, 3 should fail, 6 should succeed
                try:
                    result = loader.download_image_data(mock_gee_image, {'scale': 5000})
                    results.append(result)
                except Exception:
                    results.append(None)

            successful_requests = sum(1 for r in results if r is not None)
            assert successful_requests >= 6  # Should recover from most failures

    def test_memory_leak_prevention(self, sample_gee_config, mock_gee_image_collection):
        """Test memory leak prevention in long-running processes."""
        import gc
        import psutil

        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Get initial memory usage
            process = psutil.Process()
            initial_memory = process.memory_info().rss

            # Process many requests
            for i in range(100):
                requests = [{
                    'collection': 'CHIRPS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                    'scale': 5000,
                    'bands': ['precipitation']
                }]

                loader.process_batch_requests(requests)

                # Force garbage collection periodically
                if i % 20 == 0:
                    gc.collect()

            # Check final memory usage
            final_memory = process.memory_info().rss
            memory_increase = final_memory - initial_memory

            # Memory increase should be reasonable (less than 100MB)
            memory_increase_mb = memory_increase / 1024 / 1024
            assert memory_increase_mb < 100, f"Memory leak detected: {memory_increase_mb}MB increase"

    def test_concurrent_request_handling(self, sample_gee_config, mock_gee_image_collection):
        """Test handling of concurrent requests."""
        import threading
        import time

        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            results = []
            errors = []

            def make_concurrent_requests(request_count):
                try:
                    for i in range(request_count):
                        request = {
                            'collection': 'CHIRPS',
                            'start_date': '2023-01-01',
                            'end_date': '2023-12-31',
                            'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                            'scale': 5000,
                            'bands': ['precipitation']
                        }

                        result = loader.process_gee_request(request)
                        results.append(result)
                except Exception as e:
                    errors.append(str(e))

            # Create multiple threads
            threads = []
            for i in range(5):
                thread = threading.Thread(target=make_concurrent_requests, args=(10,))
                threads.append(thread)

            # Start all threads
            start_time = time.time()
            for thread in threads:
                thread.start()

            # Wait for completion
            for thread in threads:
                thread.join()
            end_time = time.time()

            # Verify no errors
            assert len(errors) == 0, f"Concurrent processing errors: {errors}"

            # Verify all requests completed
            assert len(results) == 50  # 5 threads * 10 requests each

            # Verify reasonable performance
            total_time = end_time - start_time
            assert total_time < 30  # Should complete within 30 seconds

    def test_data_quality_assurance(self, sample_gee_config, mock_gee_image):
        """Test data quality assurance mechanisms."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Mock data with quality issues
            quality_issues = {
                'missing_values': np.full((100, 100), np.nan),
                'outliers': np.random.normal(0, 100, (100, 100)),  # Extreme values
                'invalid_range': np.full((100, 100), -9999),  # Invalid fill values
            }

            for issue_name, data in quality_issues.items():
                quality_report = loader.assess_data_quality(data)

                assert 'overall_score' in quality_report
                assert 'issues' in quality_report
                assert 'recommendations' in quality_report

                # Should detect quality issues
                assert quality_report['overall_score'] < 0.8  # Less than 80% quality
                assert len(quality_report['issues']) > 0

    def test_gee_api_efficiency_metrics(self, sample_gee_config, mock_gee_image_collection):
        """Test GEE API efficiency and cost optimization."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Process requests and track API usage
            requests = []
            for i in range(10):
                requests.append({
                    'collection': 'MODIS',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                    'scale': 1000,
                    'bands': ['NDVI']
                })

            results = loader.process_batch_requests(requests)

            # Check efficiency metrics
            efficiency_metrics = loader.get_efficiency_metrics()

            assert 'api_calls_saved' in efficiency_metrics
            assert 'compression_ratio' in efficiency_metrics
            assert 'cache_efficiency' in efficiency_metrics
            assert 'processing_efficiency' in efficiency_metrics

            # Should achieve some API call savings through batching
            assert efficiency_metrics['api_calls_saved'] >= 0

    def test_robustness_under_network_issues(self, sample_gee_config, mock_gee_image):
        """Test robustness under various network conditions."""
        with patch('ee.Initialize'), \
             patch('ee.Image', return_value=mock_gee_image):

            loader = OptimizedGEELoader(sample_gee_config)

            # Test different network failure scenarios
            network_scenarios = [
                'Connection timeout',
                'DNS resolution failure',
                'SSL certificate error',
                'HTTP 429 - Too Many Requests',
                'HTTP 500 - Internal Server Error',
                'Network unreachable'
            ]

            for scenario in network_scenarios:
                # Mock network failure
                mock_gee_image.getDownloadURL.side_effect = Exception(scenario)

                # Should handle gracefully
                try:
                    result = loader.download_image_data(
                        mock_gee_image,
                        {'scale': 5000},
                        max_retries=2
                    )
                    # May return None for unrecoverable errors
                    assert result is None or isinstance(result, dict)
                except Exception as e:
                    # Should not crash, may raise specific exceptions
                    assert 'unrecoverable' in str(e).lower() or 'max retries' in str(e).lower()

    def test_scalability_with_large_requests(self, sample_gee_config, mock_gee_image_collection):
        """Test scalability with large and complex requests."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Create large, complex requests
            large_requests = []
            for i in range(20):
                # Create complex geometries
                coords = []
                for j in range(10):
                    coords.extend([
                        [73.0 + j * 0.1 + i * 0.01, 18.0 + j * 0.05],
                        [73.1 + j * 0.1 + i * 0.01, 18.0 + j * 0.05],
                        [73.1 + j * 0.1 + i * 0.01, 18.1 + j * 0.05],
                        [73.0 + j * 0.1 + i * 0.01, 18.1 + j * 0.05],
                        [73.0 + j * 0.1 + i * 0.01, 18.0 + j * 0.05]
                    ])

                large_requests.append({
                    'collection': 'LANDSAT',
                    'start_date': '2023-01-01',
                    'end_date': '2023-12-31',
                    'geometry': {
                        'type': 'MultiPolygon',
                        'coordinates': [coords]
                    },
                    'scale': 30,  # High resolution
                    'bands': ['SR_B1', 'SR_B2', 'SR_B3', 'SR_B4', 'SR_B5', 'SR_B6', 'SR_B7']
                })

            # Should handle large requests efficiently
            results = loader.process_batch_requests(large_requests)

            assert len(results) == 20

            # Verify processing completed within reasonable time
            for result in results:
                assert 'processing_time' in result
                assert result['processing_time'] < 60  # Less than 60 seconds per request

    def test_resource_cleanup_and_optimization(self, sample_gee_config, mock_gee_image_collection):
        """Test resource cleanup and optimization mechanisms."""
        with patch('ee.Initialize'), \
             patch('ee.ImageCollection', return_value=mock_gee_image_collection):

            loader = OptimizedGEELoader(sample_gee_config)

            # Process requests and check resource usage
            requests = [{
                'collection': 'CHIRPS',
                'start_date': '2023-01-01',
                'end_date': '2023-12-31',
                'geometry': {'type': 'Polygon', 'coordinates': [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]},
                'scale': 5000,
                'bands': ['precipitation']
            }]

            # Process multiple times to test cleanup
            for i in range(10):
                results = loader.process_batch_requests(requests)

                # Check that resources are cleaned up
                resource_usage = loader.get_resource_usage()

                assert 'active_connections' in resource_usage
                assert 'memory_usage_mb' in resource_usage
                assert 'cached_items' in resource_usage

                # Resource usage should remain bounded
                assert resource_usage['active_connections'] <= sample_gee_config['connection_pool_size']
                assert resource_usage['memory_usage_mb'] < 500  # Less than 500MB

            # Explicit cleanup
            loader.cleanup_resources()

            # All resources should be cleaned up
            final_usage = loader.get_resource_usage()
            assert final_usage['active_connections'] == 0
            assert final_usage['cached_items'] == 0