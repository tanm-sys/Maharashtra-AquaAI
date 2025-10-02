"""
Performance and load testing for the groundwater monitoring system.
"""
import pytest
import pandas as pd
import numpy as np
import time
import psutil
import os
import gc
from memory_profiler import profile
import tracemalloc
from concurrent.futures import ThreadPoolExecutor, as_completed
import multiprocessing


class TestLoadPerformance:
    """Test cases for system performance under load."""

    def generate_large_dataset(self, n_samples=100000, n_talukas=100):
        """Generate large dataset for performance testing."""
        np.random.seed(42)

        data = {
            'taluka_id': np.random.choice([f'TLK{i:03d}' for i in range(1, n_talukas + 1)], n_samples),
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

    def test_large_dataset_processing_time(self):
        """Test processing time for large datasets."""
        # Generate large dataset
        large_data = self.generate_large_dataset(n_samples=50000)

        # Test basic processing operations
        start_time = time.time()

        # Data aggregation
        monthly_data = large_data.set_index('date').resample('M').mean()

        # Feature engineering
        large_data['gw_anomaly'] = large_data.groupby('taluka_id')['groundwater_level'].transform(
            lambda x: (x - x.mean()) / x.std()
        )

        # Filtering
        filtered_data = large_data[
            (large_data['groundwater_level'] > 5) &
            (large_data['rainfall_mm'] > 0)
        ]

        end_time = time.time()
        processing_time = end_time - start_time

        # Performance assertions
        assert processing_time < 30, f"Processing took {processing_time:.2f}s, should be < 30s"
        assert len(monthly_data) > 0, "Monthly aggregation failed"
        assert len(filtered_data) < len(large_data), "Filtering didn't reduce data"
        assert 'gw_anomaly' in large_data.columns, "Feature engineering failed"

    def test_memory_usage_under_load(self):
        """Test memory usage with large datasets."""
        # Monitor memory before
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Generate and process large dataset
        large_data = self.generate_large_dataset(n_samples=100000)

        # Perform memory-intensive operations
        result = large_data.groupby(['taluka_id', 'land_use_category']).agg({
            'groundwater_level': ['mean', 'std', 'min', 'max'],
            'rainfall_mm': 'sum',
            'temperature_c': 'mean'
        })

        # Force garbage collection
        gc.collect()

        # Monitor memory after
        final_memory = process.memory_info().rss / 1024 / 1024  # MB
        memory_increase = final_memory - initial_memory

        # Memory assertions
        assert memory_increase < 500, f"Memory increase {memory_increase:.1f}MB too high (< 500MB allowed)"
        assert len(result) > 0, "Groupby operation failed"

        # Clean up
        del large_data, result
        gc.collect()

    def test_concurrent_processing_performance(self):
        """Test performance with concurrent processing."""
        # Generate multiple datasets
        datasets = [self.generate_large_dataset(n_samples=10000) for _ in range(5)]

        def process_dataset(dataset_id, data):
            """Simulate processing a dataset."""
            start_time = time.time()

            # Simulate processing work
            result = data.groupby('taluka_id').agg({
                'groundwater_level': 'mean',
                'rainfall_mm': 'sum',
                'temperature_c': 'mean'
            })

            processing_time = time.time() - start_time
            return dataset_id, len(result), processing_time

        # Process datasets concurrently
        start_time = time.time()

        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(process_dataset, i, data)
                for i, data in enumerate(datasets)
            ]

            results = []
            for future in as_completed(futures):
                results.append(future.result())

        total_time = time.time() - start_time

        # Performance assertions
        assert len(results) == 5, "Not all datasets processed"
        assert total_time < 20, f"Concurrent processing took {total_time:.2f}s, should be < 20s"

        # Check individual processing times
        individual_times = [result[2] for result in results]
        avg_individual_time = sum(individual_times) / len(individual_times)
        assert avg_individual_time < 10, f"Average individual time {avg_individual_time:.2f}s too high"

    def test_database_operation_performance(self):
        """Test database operation performance."""
        # This would test actual database operations when implemented
        # For now, simulate with pandas operations

        large_data = self.generate_large_dataset(n_samples=25000)

        # Simulate database-like operations
        start_time = time.time()

        # Index-based selection (simulating WHERE clause)
        subset1 = large_data[large_data['taluka_id'] == 'TLK001']

        # Join simulation (simulating table joins)
        taluka_stats = large_data.groupby('taluka_id')['groundwater_level'].agg(['mean', 'std', 'count'])
        joined_data = large_data.merge(taluka_stats, left_on='taluka_id', right_index=True)

        # Aggregation (simulating GROUP BY)
        monthly_agg = large_data.set_index('date').groupby('taluka_id').resample('M').agg({
            'groundwater_level': 'mean',
            'rainfall_mm': 'sum'
        })

        end_time = time.time()
        db_time = end_time - start_time

        # Performance assertions
        assert db_time < 15, f"Database operations took {db_time:.2f}s, should be < 15s"
        assert len(subset1) > 0, "Index selection failed"
        assert len(joined_data) == len(large_data), "Join operation failed"
        assert len(monthly_agg) > 0, "Aggregation failed"

    def test_gee_processing_simulation(self):
        """Test GEE-like processing performance."""
        # Simulate GEE processing with large geospatial dataset
        n_points = 50000

        # Generate mock geospatial data
        lons = np.random.uniform(72.5, 76.5, n_points)  # Maharashtra longitude range
        lats = np.random.uniform(15.5, 20.5, n_points)  # Maharashtra latitude range

        gee_data = pd.DataFrame({
            'longitude': lons,
            'latitude': lats,
            'ndvi': np.random.normal(0.6, 0.1, n_points),
            'temperature': np.random.normal(25, 5, n_points),
            'precipitation': np.random.exponential(50, n_points)
        })

        start_time = time.time()

        # Simulate GEE processing steps
        # 1. Spatial filtering
        filtered = gee_data[
            (gee_data['longitude'] >= 73.0) &
            (gee_data['longitude'] <= 75.0) &
            (gee_data['latitude'] >= 17.0) &
            (gee_data['latitude'] <= 19.0)
        ]

        # 2. Zonal statistics (group by spatial regions)
        # Create artificial grid cells
        filtered['grid_cell'] = (
            (filtered['longitude'] * 10).astype(int) * 1000 +
            (filtered['latitude'] * 10).astype(int)
        )

        zonal_stats = filtered.groupby('grid_cell').agg({
            'ndvi': ['mean', 'std', 'count'],
            'temperature': 'mean',
            'precipitation': 'sum'
        })

        # 3. Temporal compositing (simulate monthly composites)
        filtered['month'] = pd.date_range('2023-01-01', periods=len(filtered), freq='D').month
        monthly_composite = filtered.groupby(['grid_cell', 'month']).agg({
            'ndvi': 'mean',
            'temperature': 'mean'
        })

        end_time = time.time()
        gee_processing_time = end_time - start_time

        # Performance assertions
        assert gee_processing_time < 25, f"GEE processing took {gee_processing_time:.2f}s, should be < 25s"
        assert len(filtered) < len(gee_data), "Spatial filtering didn't reduce data"
        assert len(zonal_stats) > 0, "Zonal statistics failed"
        assert len(monthly_composite) > 0, "Monthly compositing failed"

    def test_ml_model_training_performance(self):
        """Test ML model training performance with large dataset."""
        # Generate training data
        train_data = self.generate_large_dataset(n_samples=20000)

        # Prepare features and target
        feature_columns = ['rainfall_mm', 'temperature_c', 'humidity_percent',
                          'ndvi', 'soil_moisture', 'elevation_m', 'slope_degrees']

        # One-hot encode categorical variables
        train_data = pd.get_dummies(train_data, columns=['land_use_category'], prefix='land_use')

        # Update feature columns to include encoded ones
        available_features = [col for col in feature_columns if col in train_data.columns]
        land_use_features = [col for col in train_data.columns if col.startswith('land_use_')]
        all_features = available_features + land_use_features

        X = train_data[all_features]
        y = train_data['groundwater_level']

        start_time = time.time()

        # Train model
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.model_selection import cross_val_score

        model = RandomForestRegressor(
            n_estimators=50,
            max_depth=10,
            random_state=42,
            n_jobs=2  # Use 2 cores
        )

        # Cross-validation
        cv_scores = cross_val_score(model, X, y, cv=3, scoring='r2', n_jobs=2)

        # Fit on full training data
        model.fit(X, y)

        # Make predictions
        predictions = model.predict(X)

        end_time = time.time()
        training_time = end_time - start_time

        # Performance assertions
        assert training_time < 60, f"Model training took {training_time:.2f}s, should be < 60s"
        assert len(cv_scores) == 3, "Cross-validation failed"
        assert all(score > 0 for score in cv_scores), "Model performance too poor"
        assert len(predictions) == len(X), "Prediction length mismatch"

        # Test model performance
        from sklearn.metrics import mean_squared_error, r2_score
        mse = mean_squared_error(y, predictions)
        r2 = r2_score(y, predictions)

        assert r2 > 0.3, f"Model R² {r2:.3f} too low"
        assert mse < 10, f"MSE {mse:.3f} too high"

    def test_data_export_performance(self):
        """Test data export performance."""
        # Generate large dataset for export
        export_data = self.generate_large_dataset(n_samples=30000)

        # Test CSV export performance
        start_time = time.time()

        csv_string = export_data.to_csv(index=False)

        csv_time = time.time() - start_time

        # Test JSON export performance
        start_time = time.time()

        json_string = export_data.to_json(orient='records')

        json_time = time.time() - start_time

        # Performance assertions
        assert csv_time < 10, f"CSV export took {csv_time:.2f}s, should be < 10s"
        assert json_time < 5, f"JSON export took {json_time:.2f}s, should be < 5s"

        # Validate export integrity
        assert len(csv_string) > 0, "CSV export empty"
        assert len(json_string) > 0, "JSON export empty"

        # Test that exports can be read back
        csv_readback = pd.read_csv(pd.StringIO(csv_string))
        json_readback = pd.read_json(pd.StringIO(json_string))

        assert len(csv_readback) == len(export_data), "CSV readback failed"
        assert len(json_readback) == len(export_data), "JSON readback failed"

    def test_api_response_performance(self):
        """Test API response performance under load."""
        # Generate test data
        api_data = self.generate_large_dataset(n_samples=10000)

        def simulate_api_request(data_subset):
            """Simulate API request processing."""
            # Simulate processing time
            time.sleep(0.01)

            # Simulate data filtering and aggregation
            result = data_subset.groupby('taluka_id')['groundwater_level'].mean()

            return len(result)

        # Test concurrent API requests
        start_time = time.time()

        with ThreadPoolExecutor(max_workers=10) as executor:
            # Split data into chunks for different "requests"
            chunk_size = len(api_data) // 20
            futures = []

            for i in range(20):
                start_idx = i * chunk_size
                end_idx = (i + 1) * chunk_size if i < 19 else len(api_data)
                data_chunk = api_data.iloc[start_idx:end_idx]

                future = executor.submit(simulate_api_request, data_chunk)
                futures.append(future)

            # Collect results
            results = []
            for future in as_completed(futures):
                results.append(future.result())

        total_time = time.time() - start_time

        # Performance assertions
        assert len(results) == 20, "Not all API requests completed"
        assert total_time < 15, f"API load test took {total_time:.2f}s, should be < 15s"
        assert all(result > 0 for result in results), "API requests returned empty results"

    def test_system_resource_monitoring(self):
        """Test system resource monitoring during processing."""
        # Monitor system resources
        process = psutil.Process(os.getpid())

        # Track resource usage during processing
        resource_usage = {
            'cpu_percent': [],
            'memory_mb': [],
            'timestamps': []
        }

        large_data = self.generate_large_dataset(n_samples=15000)

        # Monitor resources during processing
        start_time = time.time()

        for i in range(10):
            # Perform some processing
            subset = large_data.iloc[i*1500:(i+1)*1500]
            result = subset.groupby('taluka_id')['groundwater_level'].mean()

            # Record resource usage
            resource_usage['cpu_percent'].append(process.cpu_percent())
            resource_usage['memory_mb'].append(process.memory_info().rss / 1024 / 1024)
            resource_usage['timestamps'].append(time.time() - start_time)

            # Small delay to avoid overwhelming the system
            time.sleep(0.1)

        # Resource usage assertions
        avg_cpu = sum(resource_usage['cpu_percent']) / len(resource_usage['cpu_percent'])
        max_memory = max(resource_usage['memory_mb'])
        avg_memory = sum(resource_usage['memory_mb']) / len(resource_usage['memory_mb'])

        assert avg_cpu < 80, f"Average CPU usage {avg_cpu:.1f}% too high (< 80% allowed)"
        assert max_memory < 1000, f"Max memory usage {max_memory:.1f}MB too high (< 1000MB allowed)"
        assert avg_memory < 500, f"Average memory usage {avg_memory:.1f}MB too high (< 500MB allowed)"

    def test_scalability_testing(self):
        """Test system scalability with increasing data sizes."""
        data_sizes = [1000, 5000, 10000, 25000, 50000]

        processing_times = []

        for size in data_sizes:
            # Generate dataset of specific size
            test_data = self.generate_large_dataset(n_samples=size)

            # Measure processing time
            start_time = time.time()

            # Perform standard processing operations
            result = test_data.groupby('taluka_id').agg({
                'groundwater_level': ['mean', 'std'],
                'rainfall_mm': 'sum',
                'temperature_c': 'mean'
            })

            end_time = time.time()
            processing_time = end_time - start_time

            processing_times.append(processing_time)

            # Clean up
            del test_data, result
            gc.collect()

        # Scalability assertions
        # Processing time should scale roughly linearly with data size
        for i in range(1, len(data_sizes)):
            size_ratio = data_sizes[i] / data_sizes[i-1]
            time_ratio = processing_times[i] / processing_times[i-1]

            # Time should not scale worse than quadratically
            assert time_ratio < size_ratio ** 1.5, \
                f"Processing doesn't scale well: {time_ratio:.2f}x time for {size_ratio:.1f}x data"

        # Test memory scalability
        memory_per_record = []
        for size in data_sizes[:3]:  # Test first few sizes for memory
            test_data = self.generate_large_dataset(n_samples=size)
            process = psutil.Process(os.getpid())
            memory_mb = process.memory_info().rss / 1024 / 1024
            memory_per_record.append(memory_mb / size)

            del test_data
            gc.collect()

        # Memory per record should be roughly constant
        if len(memory_per_record) > 1:
            memory_variation = max(memory_per_record) / min(memory_per_record)
            assert memory_variation < 2.0, f"Memory usage not consistent: {memory_variation:.2f}x variation"

    def test_error_recovery_performance(self):
        """Test performance impact of error recovery mechanisms."""
        # Generate data with some errors
        data_with_errors = self.generate_large_dataset(n_samples=10000)

        # Introduce some data quality issues
        error_indices = np.random.choice(len(data_with_errors), size=100, replace=False)
        data_with_errors.loc[error_indices, 'groundwater_level'] = -999  # Invalid values
        data_with_errors.loc[error_indices[:50], 'rainfall_mm'] = 'invalid'  # Wrong type

        start_time = time.time()

        # Test error recovery
        try:
            # Attempt to process data (should handle errors gracefully)
            numeric_data = data_with_errors.select_dtypes(include=[np.number])

            # Fill invalid values
            cleaned_data = data_with_errors.copy()
            cleaned_data['groundwater_level'] = pd.to_numeric(
                cleaned_data['groundwater_level'], errors='coerce'
            ).fillna(cleaned_data['groundwater_level'].mean())

            # Convert string columns to numeric where appropriate
            for col in ['rainfall_mm']:
                if col in cleaned_data.columns:
                    cleaned_data[col] = pd.to_numeric(cleaned_data[col], errors='coerce')

            # Remove rows with too many missing values
            cleaned_data = cleaned_data.dropna(thresh=len(cleaned_data.columns) * 0.8)

            # Perform aggregation
            result = cleaned_data.groupby('taluka_id')['groundwater_level'].mean()

        except Exception as e:
            pytest.fail(f"Error recovery failed: {e}")

        recovery_time = time.time() - start_time

        # Performance assertions
        assert recovery_time < 20, f"Error recovery took {recovery_time:.2f}s, should be < 20s"
        assert len(result) > 0, "Error recovery resulted in empty data"
        assert not result.isna().any(), "Error recovery left NaN values"

    def test_caching_performance_impact(self):
        """Test performance impact of caching mechanisms."""
        large_data = self.generate_large_dataset(n_samples=20000)

        # Test without caching (first run)
        start_time = time.time()

        result1 = large_data.groupby(['taluka_id', 'land_use_category']).agg({
            'groundwater_level': 'mean',
            'rainfall_mm': 'sum'
        })

        first_run_time = time.time() - start_time

        # Test with "caching" (second run with same data)
        start_time = time.time()

        result2 = large_data.groupby(['taluka_id', 'land_use_category']).agg({
            'groundwater_level': 'mean',
            'rainfall_mm': 'sum'
        })

        second_run_time = time.time() - start_time

        # Performance assertions
        assert first_run_time < 15, f"First run took {first_run_time:.2f}s, should be < 15s"
        assert second_run_time < 15, f"Second run took {second_run_time:.2f}s, should be < 15s"

        # Results should be identical
        pd.testing.assert_frame_equal(result1, result2)

        # Second run should be similar or faster (due to pandas internal caching)
        assert second_run_time <= first_run_time * 1.5, "Second run significantly slower"

    def test_parallel_processing_efficiency(self):
        """Test efficiency of parallel processing."""
        large_data = self.generate_large_dataset(n_samples=30000)

        def process_taluka_group(taluka_data):
            """Process a single taluka's data."""
            return taluka_data['groundwater_level'].mean()

        # Sequential processing
        start_time = time.time()

        sequential_results = {}
        for taluka_id in large_data['taluka_id'].unique()[:20]:  # Test first 20 talukas
            taluka_data = large_data[large_data['taluka_id'] == taluka_id]
            sequential_results[taluka_id] = process_taluka_group(taluka_data)

        sequential_time = time.time() - start_time

        # Parallel processing
        start_time = time.time()

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {}
            for taluka_id in list(large_data['taluka_id'].unique())[:20]:
                taluka_data = large_data[large_data['taluka_id'] == taluka_id]
                future = executor.submit(process_taluka_group, taluka_data)
                futures[future] = taluka_id

            parallel_results = {}
            for future in as_completed(futures):
                taluka_id = futures[future]
                parallel_results[taluka_id] = future.result()

        parallel_time = time.time() - start_time

        # Efficiency assertions
        assert parallel_time < sequential_time, "Parallel processing should be faster"
        assert len(parallel_results) == len(sequential_results), "Result count mismatch"

        # Results should be identical
        for taluka_id in sequential_results:
            assert abs(sequential_results[taluka_id] - parallel_results[taluka_id]) < 1e-10

        # Parallel efficiency (should be significantly faster)
        speedup = sequential_time / parallel_time
        assert speedup > 1.5, f"Parallel speedup {speedup:.2f}x too low (> 1.5x expected)"

    def test_memory_cleanup_effectiveness(self):
        """Test effectiveness of memory cleanup procedures."""
        process = psutil.Process(os.getpid())

        # Record initial memory
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create multiple large datasets
        datasets = []
        for i in range(5):
            datasets.append(self.generate_large_dataset(n_samples=10000))

        # Record memory after creating datasets
        after_creation_memory = process.memory_info().rss / 1024 / 1024  # MB
        creation_increase = after_creation_memory - initial_memory

        # Process datasets (memory-intensive operations)
        for i, data in enumerate(datasets):
            result = data.groupby('taluka_id').agg({
                'groundwater_level': ['mean', 'std', 'min', 'max'],
                'rainfall_mm': 'sum'
            })
            datasets[i] = result  # Replace with processed data

        # Record memory after processing
        after_processing_memory = process.memory_info().rss / 1024 / 1024  # MB
        processing_increase = after_processing_memory - after_creation_memory

        # Clean up datasets
        for i in range(len(datasets)):
            del datasets[i]
        datasets.clear()

        # Force garbage collection
        gc.collect()

        # Record memory after cleanup
        after_cleanup_memory = process.memory_info().rss / 1024 / 1024  # MB
        cleanup_effectiveness = after_processing_memory - after_cleanup_memory

        # Cleanup effectiveness assertions
        assert creation_increase > 0, "Memory should increase during data creation"
        assert processing_increase >= 0, "Memory should not decrease during processing"

        # Cleanup should recover most memory
        cleanup_ratio = cleanup_effectiveness / processing_increase if processing_increase > 0 else 1.0
        assert cleanup_ratio > 0.7, f"Memory cleanup only recovered {cleanup_ratio:.1%} of processing memory"

        # Final memory should be close to initial
        final_increase = after_cleanup_memory - initial_memory
        assert final_increase < 100, f"Final memory increase {final_increase:.1f}MB too high (< 100MB allowed)"