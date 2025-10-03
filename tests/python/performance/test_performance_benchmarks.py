import pytest
import time
import psutil
import numpy as np
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import tempfile
import shutil
import gc

# Add the project root to Python path
project_root = Path(__file__).parent.parent.parent.parent
import sys
sys.path.insert(0, str(project_root))

from tests.performance.benchmark_performance import (
    PerformanceBenchmark, BenchmarkResult, BenchmarkSuite
)


class TestPerformanceBenchmarks:
    """Comprehensive tests for performance benchmarking functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for benchmark data."""
        temp_path = tempfile.mkdtemp()
        yield temp_path
        shutil.rmtree(temp_path)

    @pytest.fixture
    def sample_data(self):
        """Create sample data for benchmarking."""
        return {
            'groundwater_data': pd.DataFrame({
                'taluka_id': [f'TLK{i:03d}' for i in range(1000)],
                'groundwater_level': np.random.normal(15, 3, 1000),
                'fri_score': np.random.normal(-0.2, 0.5, 1000),
                'timestamp': pd.date_range('2023-01-01', periods=1000, freq='D')
            }),
            'large_dataset': pd.DataFrame({
                'col1': np.random.rand(10000),
                'col2': np.random.rand(10000),
                'col3': np.random.rand(10000),
                'col4': np.random.rand(10000),
                'col5': np.random.rand(10000),
            })
        }

    @pytest.fixture
    def benchmark_config(self):
        """Benchmark configuration for testing."""
        return {
            'warmup_iterations': 3,
            'benchmark_iterations': 10,
            'memory_threshold_mb': 1000,
            'time_threshold_seconds': 30,
            'enable_memory_profiling': True,
            'enable_cpu_profiling': True,
            'output_dir': '/tmp/benchmarks'
        }

    def test_benchmark_result_creation(self):
        """Test benchmark result creation and validation."""
        result = BenchmarkResult(
            name='test_benchmark',
            iterations=10,
            total_time=5.5,
            average_time=0.55,
            min_time=0.45,
            max_time=0.65,
            std_deviation=0.08,
            memory_peak_mb=150.5,
            memory_average_mb=120.3,
            cpu_usage_percent=45.2,
            success_rate=1.0,
            error_messages=[]
        )

        assert result.name == 'test_benchmark'
        assert result.iterations == 10
        assert result.total_time == 5.5
        assert result.average_time == 0.55
        assert result.memory_peak_mb == 150.5
        assert result.success_rate == 1.0

        # Test result validation
        assert result.is_successful()
        assert result.get_performance_score() > 0

    def test_performance_benchmark_execution(self, sample_data, benchmark_config):
        """Test performance benchmark execution."""
        benchmark = PerformanceBenchmark('data_processing_test', benchmark_config)

        def sample_operation():
            """Sample operation to benchmark."""
            time.sleep(0.1)  # Simulate 100ms operation
            return sum(sample_data['groundwater_data']['groundwater_level'].head(100))

        # Run benchmark
        result = benchmark.run(sample_operation)

        assert result is not None
        assert result.name == 'data_processing_test'
        assert result.iterations == benchmark_config['benchmark_iterations']
        assert result.average_time >= 0.1  # Should be at least 100ms
        assert result.success_rate == 1.0

    def test_memory_usage_tracking(self, benchmark_config):
        """Test memory usage tracking during benchmarks."""
        benchmark = PerformanceBenchmark('memory_test', benchmark_config)

        def memory_intensive_operation():
            """Operation that uses significant memory."""
            large_array = np.ones((1000, 1000), dtype=np.float64)  # ~8MB
            time.sleep(0.05)
            result = np.sum(large_array)
            del large_array
            gc.collect()
            return result

        result = benchmark.run(memory_intensive_operation)

        assert result.memory_peak_mb > 0
        assert result.memory_average_mb > 0
        assert result.memory_peak_mb < benchmark_config['memory_threshold_mb']

    def test_cpu_usage_monitoring(self, benchmark_config):
        """Test CPU usage monitoring during benchmarks."""
        benchmark = PerformanceBenchmark('cpu_test', benchmark_config)

        def cpu_intensive_operation():
            """CPU intensive operation."""
            result = 0
            for i in range(100000):
                result += i * i
            time.sleep(0.05)
            return result

        result = benchmark.run(cpu_intensive_operation)

        assert result.cpu_usage_percent >= 0
        assert result.cpu_usage_percent <= 100

    def test_benchmark_comparison_functionality(self, sample_data, benchmark_config):
        """Test benchmark comparison between different implementations."""
        # Fast implementation
        def fast_operation():
            time.sleep(0.05)
            return len(sample_data['groundwater_data'])

        # Slow implementation
        def slow_operation():
            time.sleep(0.15)
            result = 0
            for _, row in sample_data['groundwater_data'].iterrows():
                result += row['groundwater_level']
            return result

        fast_benchmark = PerformanceBenchmark('fast_implementation', benchmark_config)
        slow_benchmark = PerformanceBenchmark('slow_implementation', benchmark_config)

        fast_result = fast_benchmark.run(fast_operation)
        slow_result = slow_benchmark.run(slow_operation)

        # Fast should be significantly faster
        assert fast_result.average_time < slow_result.average_time * 0.7

        # Compare results
        comparison = fast_result.compare_with(slow_result)
        assert 'performance_improvement' in comparison
        assert 'speedup_factor' in comparison
        assert comparison['speedup_factor'] > 1.0

    def test_benchmark_suite_management(self, benchmark_config):
        """Test benchmark suite creation and management."""
        suite = BenchmarkSuite('comprehensive_suite', benchmark_config)

        # Add benchmarks
        suite.add_benchmark('data_loading', lambda: time.sleep(0.1))
        suite.add_benchmark('data_processing', lambda: time.sleep(0.05))
        suite.add_benchmark('data_export', lambda: time.sleep(0.08))

        assert len(suite.benchmarks) == 3
        assert 'data_loading' in suite.benchmarks
        assert 'data_processing' in suite.benchmarks
        assert 'data_export' in suite.benchmarks

    def test_benchmark_suite_execution(self, benchmark_config):
        """Test complete benchmark suite execution."""
        suite = BenchmarkSuite('full_suite', benchmark_config)

        # Add various benchmarks
        suite.add_benchmark('light_operation', lambda: time.sleep(0.01))
        suite.add_benchmark('medium_operation', lambda: time.sleep(0.05))
        suite.add_benchmark('heavy_operation', lambda: time.sleep(0.1))

        # Run suite
        results = suite.run_all()

        assert len(results) == 3
        assert all(result.is_successful() for result in results)

        # Check execution time
        suite_time = suite.get_total_execution_time()
        assert suite_time > 0.15  # At least 150ms total

    def test_performance_regression_detection(self, benchmark_config):
        """Test detection of performance regressions."""
        benchmark = PerformanceBenchmark('regression_test', benchmark_config)

        # Establish baseline
        def baseline_operation():
            time.sleep(0.05)  # 50ms baseline
            return 42

        baseline_result = benchmark.run(baseline_operation)

        # Simulate regression (slower performance)
        def regressed_operation():
            time.sleep(0.15)  # 150ms - 3x slower
            return 42

        regressed_result = benchmark.run(regressed_operation)

        # Detect regression
        regression_detected = regressed_result.detect_regression(baseline_result, threshold_factor=2.0)

        assert regression_detected
        assert regressed_result.average_time > baseline_result.average_time * 2.0

    def test_memory_leak_detection(self, benchmark_config):
        """Test memory leak detection in benchmarks."""
        benchmark = PerformanceBenchmark('memory_leak_test', benchmark_config)

        def potentially_leaky_operation():
            """Operation that might leak memory."""
            large_data = []
            for i in range(100):
                large_data.append(np.ones((100, 100), dtype=np.float64))  # ~8MB each
            time.sleep(0.01)
            result = len(large_data)
            # Don't clean up - simulate memory leak
            return result

        result = benchmark.run(potentially_leaky_operation)

        # Check for memory leaks
        memory_trend = result.analyze_memory_trend()

        assert 'leak_detected' in memory_trend
        assert 'memory_growth_rate' in memory_trend
        assert 'recommendations' in memory_trend

    def test_concurrent_benchmark_execution(self, benchmark_config):
        """Test concurrent execution of benchmarks."""
        import threading

        suite = BenchmarkSuite('concurrent_suite', benchmark_config)

        results = []
        errors = []

        def run_concurrent_benchmark(name, operation):
            try:
                benchmark = PerformanceBenchmark(name, benchmark_config)
                result = benchmark.run(operation)
                results.append(result)
            except Exception as e:
                errors.append(str(e))

        # Create concurrent benchmarks
        operations = [
            ('concurrent_1', lambda: time.sleep(0.05)),
            ('concurrent_2', lambda: time.sleep(0.08)),
            ('concurrent_3', lambda: time.sleep(0.03)),
        ]

        threads = []
        for name, operation in operations:
            thread = threading.Thread(target=run_concurrent_benchmark, args=(name, operation))
            threads.append(thread)

        # Run concurrently
        start_time = time.time()
        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()
        end_time = time.time()

        # Verify no errors
        assert len(errors) == 0

        # Verify all benchmarks completed
        assert len(results) == 3

        # Verify reasonable performance
        total_time = end_time - start_time
        assert total_time < 0.5  # Should complete in parallel quickly

    def test_benchmark_data_export(self, benchmark_config, temp_dir):
        """Test benchmark data export functionality."""
        benchmark = PerformanceBenchmark('export_test', benchmark_config)

        def sample_operation():
            time.sleep(0.05)
            return {'result': 42, 'data': [1, 2, 3, 4, 5]}

        result = benchmark.run(sample_operation)

        # Test JSON export
        json_path = result.export_json(temp_dir)
        assert json_path.endswith('.json')

        # Verify JSON file exists and is valid
        import json
        with open(json_path, 'r') as f:
            exported_data = json.load(f)

        assert exported_data['name'] == 'export_test'
        assert 'results' in exported_data
        assert 'summary' in exported_data

        # Test CSV export
        csv_path = result.export_csv(temp_dir)
        assert csv_path.endswith('.csv')

        # Verify CSV file exists
        with open(csv_path, 'r') as f:
            csv_content = f.read()
            assert 'name,iterations,total_time' in csv_content
            assert 'export_test' in csv_content

    def test_benchmark_historical_comparison(self, benchmark_config, temp_dir):
        """Test historical benchmark comparison."""
        # Create historical benchmark data
        historical_data = {
            'benchmark_name': 'historical_test',
            'timestamp': time.time() - 86400,  # 1 day ago
            'average_time': 0.1,
            'memory_peak_mb': 100,
            'cpu_usage_percent': 30,
            'results': []
        }

        import json
        historical_path = Path(temp_dir) / 'historical_benchmark.json'
        with open(historical_path, 'w') as f:
            json.dump(historical_data, f)

        # Run current benchmark
        benchmark = PerformanceBenchmark('historical_test', benchmark_config)

        def current_operation():
            time.sleep(0.08)  # Slightly faster than historical
            return 42

        current_result = benchmark.run(current_operation)

        # Compare with historical data
        comparison = current_result.compare_with_historical(historical_path)

        assert 'historical_average_time' in comparison
        assert 'current_average_time' in comparison
        assert 'improvement_percentage' in comparison
        assert comparison['improvement_percentage'] > 0  # Should show improvement

    def test_system_resource_monitoring(self, benchmark_config):
        """Test system resource monitoring during benchmarks."""
        benchmark = PerformanceBenchmark('resource_test', benchmark_config)

        def resource_intensive_operation():
            """Operation that uses various system resources."""
            # CPU intensive
            result = sum(i * i for i in range(10000))

            # Memory intensive
            large_array = np.ones((500, 500), dtype=np.float64)

            time.sleep(0.05)

            del large_array
            gc.collect()

            return result

        result = benchmark.run(resource_intensive_operation)

        # Check resource monitoring
        resource_metrics = result.get_resource_metrics()

        assert 'cpu_percent' in resource_metrics
        assert 'memory_mb' in resource_metrics
        assert 'disk_io' in resource_metrics
        assert 'network_io' in resource_metrics

        # Resource usage should be reasonable
        assert resource_metrics['memory_mb'] < 500  # Less than 500MB
        assert resource_metrics['cpu_percent'] >= 0
        assert resource_metrics['cpu_percent'] <= 100

    def test_benchmark_error_handling(self, benchmark_config):
        """Test error handling in benchmark execution."""
        benchmark = PerformanceBenchmark('error_test', benchmark_config)

        def failing_operation():
            """Operation that fails intermittently."""
            if np.random.random() < 0.3:  # 30% failure rate
                raise Exception('Random failure')
            time.sleep(0.05)
            return 42

        def always_failing_operation():
            """Operation that always fails."""
            raise ValueError('Always fails')

        # Test intermittent failures
        intermittent_result = benchmark.run(failing_operation)

        assert intermittent_result.success_rate < 1.0
        assert intermittent_result.success_rate > 0.0
        assert len(intermittent_result.error_messages) > 0

        # Test complete failures
        always_fail_benchmark = PerformanceBenchmark('always_fail_test', benchmark_config)
        always_fail_result = always_fail_benchmark.run(always_failing_operation)

        assert always_fail_result.success_rate == 0.0
        assert len(always_fail_result.error_messages) == benchmark_config['benchmark_iterations']

    def test_benchmark_warmup_functionality(self, benchmark_config):
        """Test benchmark warmup functionality."""
        benchmark = PerformanceBenchmark('warmup_test', benchmark_config)

        execution_times = []

        def operation_with_warmup():
            """Operation that improves with warmup."""
            # Simulate performance improvement over time
            base_time = 0.1
            warmup_improvement = min(0.05, len(execution_times) * 0.01)
            sleep_time = base_time - warmup_improvement

            time.sleep(sleep_time)
            execution_times.append(sleep_time)
            return len(execution_times)

        result = benchmark.run(operation_with_warmup)

        # Should detect warmup effect
        warmup_analysis = result.analyze_warmup_effect()

        assert 'warmup_detected' in warmup_analysis
        assert 'performance_improvement' in warmup_analysis
        assert 'steady_state_achieved' in warmup_analysis

        # Should show performance improvement over iterations
        if warmup_analysis['warmup_detected']:
            assert warmup_analysis['performance_improvement'] > 0

    def test_benchmark_statistical_analysis(self, benchmark_config):
        """Test statistical analysis of benchmark results."""
        benchmark = PerformanceBenchmark('statistical_test', benchmark_config)

        def operation_with_variation():
            """Operation with performance variation."""
            # Add some random variation
            variation = np.random.normal(0, 0.02)  # ±20ms variation
            sleep_time = max(0.05, 0.1 + variation)
            time.sleep(sleep_time)
            return sleep_time

        result = benchmark.run(operation_with_variation)

        # Test statistical analysis
        stats = result.get_statistical_analysis()

        assert 'mean' in stats
        assert 'median' in stats
        assert 'standard_deviation' in stats
        assert 'confidence_interval' in stats
        assert 'outliers' in stats

        # Statistical properties
        assert stats['standard_deviation'] >= 0
        assert len(stats['confidence_interval']) == 2
        assert stats['confidence_interval'][0] < stats['confidence_interval'][1]

    def test_benchmark_performance_scoring(self, benchmark_config):
        """Test performance scoring system."""
        # Fast, efficient benchmark
        fast_benchmark = PerformanceBenchmark('fast_test', benchmark_config)

        def fast_operation():
            time.sleep(0.01)  # Very fast
            return 42

        fast_result = fast_benchmark.run(fast_operation)

        # Slow, memory-intensive benchmark
        slow_benchmark = PerformanceBenchmark('slow_test', benchmark_config)

        def slow_operation():
            large_array = np.ones((1000, 1000), dtype=np.float64)  # Memory intensive
            time.sleep(0.2)  # Slow
            result = np.sum(large_array)
            del large_array
            return result

        slow_result = slow_benchmark.run(slow_operation)

        # Calculate performance scores
        fast_score = fast_result.get_performance_score()
        slow_score = slow_result.get_performance_score()

        # Fast operation should have higher score
        assert fast_score > slow_score

        # Scores should be normalized (0-100)
        assert 0 <= fast_score <= 100
        assert 0 <= slow_score <= 100

    def test_benchmark_report_generation(self, benchmark_config, temp_dir):
        """Test comprehensive benchmark report generation."""
        suite = BenchmarkSuite('report_suite', benchmark_config)

        # Add diverse benchmarks
        suite.add_benchmark('io_bound', lambda: time.sleep(0.1))
        suite.add_benchmark('cpu_bound', lambda: sum(i * i for i in range(100000)))
        suite.add_benchmark('memory_bound', lambda: np.ones((1000, 1000)).sum())

        # Run suite
        results = suite.run_all()

        # Generate comprehensive report
        report = suite.generate_report(temp_dir)

        assert 'summary' in report
        assert 'detailed_results' in report
        assert 'recommendations' in report
        assert 'timestamp' in report

        # Verify report structure
        assert len(report['detailed_results']) == 3
        assert 'execution_time' in report['summary']
        assert 'memory_usage' in report['summary']
        assert len(report['recommendations']) > 0

        # Test report export
        report_path = suite.export_report(temp_dir, 'json')
        assert report_path.endswith('.json')

        # Verify exported report
        import json
        with open(report_path, 'r') as f:
            exported_report = json.load(f)

        assert exported_report['suite_name'] == 'report_suite'
        assert 'summary' in exported_report

    def test_benchmark_threshold_validation(self, benchmark_config):
        """Test benchmark threshold validation."""
        benchmark = PerformanceBenchmark('threshold_test', benchmark_config)

        def operation_exceeding_thresholds():
            """Operation that exceeds performance thresholds."""
            # Use excessive memory
            large_arrays = []
            for i in range(10):
                large_arrays.append(np.ones((1000, 1000), dtype=np.float64))

            time.sleep(0.5)  # Exceed time threshold

            result = sum(arr.sum() for arr in large_arrays)
            del large_arrays
            return result

        result = benchmark.run(operation_exceeding_thresholds)

        # Check threshold violations
        threshold_violations = result.check_thresholds({
            'max_time': 0.1,
            'max_memory_mb': 100,
            'max_cpu_percent': 50
        })

        assert 'time_threshold_exceeded' in threshold_violations
        assert 'memory_threshold_exceeded' in threshold_violations
        assert threshold_violations['time_threshold_exceeded']
        assert threshold_violations['memory_threshold_exceeded']

    def test_benchmark_profiling_integration(self, benchmark_config):
        """Test integration with Python profiling tools."""
        benchmark = PerformanceBenchmark('profiling_test', benchmark_config)

        def complex_operation():
            """Complex operation for profiling."""
            # Simulate complex nested operations
            def inner_operation_1():
                time.sleep(0.02)
                return [i**2 for i in range(100)]

            def inner_operation_2():
                time.sleep(0.03)
                return sum(i**3 for i in range(100))

            result1 = inner_operation_1()
            result2 = inner_operation_2()

            return len(result1) + result2

        # Run with profiling
        result = benchmark.run_with_profiling(complex_operation)

        # Check profiling data
        profiling_data = result.get_profiling_data()

        assert 'function_calls' in profiling_data
        assert 'time_per_function' in profiling_data
        assert 'memory_per_function' in profiling_data
        assert 'call_graph' in profiling_data

        # Should identify performance bottlenecks
        bottlenecks = result.identify_bottlenecks()
        assert isinstance(bottlenecks, list)
        assert len(bottlenecks) > 0

    def test_benchmark_stress_testing(self, benchmark_config):
        """Test stress testing capabilities."""
        benchmark = PerformanceBenchmark('stress_test', benchmark_config)

        def stress_operation():
            """Operation for stress testing."""
            # Simulate variable load
            load_factor = np.random.random()
            sleep_time = 0.01 + load_factor * 0.1  # 10-110ms

            # Memory stress
            if load_factor > 0.7:
                large_array = np.ones((500, 500), dtype=np.float64)

            time.sleep(sleep_time)

            if load_factor > 0.7:
                del large_array

            return sleep_time

        # Run stress test
        stress_results = []
        for i in range(50):  # Multiple stress iterations
            result = benchmark.run(stress_operation)
            stress_results.append(result)

        # Analyze stress test results
        stress_analysis = benchmark.analyze_stress_results(stress_results)

        assert 'average_performance' in stress_analysis
        assert 'performance_under_stress' in stress_analysis
        assert 'stability_score' in stress_analysis
        assert 'stress_thresholds' in stress_analysis

        # Should maintain reasonable performance under stress
        assert stress_analysis['stability_score'] > 0.5  # At least 50% stability

    def test_benchmark_automation_features(self, benchmark_config, temp_dir):
        """Test benchmark automation and scheduling features."""
        suite = BenchmarkSuite('automation_suite', benchmark_config)

        # Add automated benchmarks
        suite.add_benchmark('automated_1', lambda: time.sleep(0.05))
        suite.add_benchmark('automated_2', lambda: time.sleep(0.08))

        # Schedule automated runs
        schedule = {
            'frequency': 'daily',
            'time': '02:00',
            'output_dir': temp_dir,
            'retention_days': 30
        }

        suite.schedule_automated_runs(schedule)

        # Run automated suite
        automated_results = suite.run_automated()

        assert len(automated_results) == 2
        assert all(result.is_successful() for result in automated_results)

        # Check automation metadata
        for result in automated_results:
            assert 'automation_run' in result.metadata
            assert result.metadata['automation_run'] is True

    def test_benchmark_visualization_data(self, benchmark_config):
        """Test benchmark visualization data generation."""
        benchmark = PerformanceBenchmark('visualization_test', benchmark_config)

        def visualization_operation():
            """Operation with varying performance characteristics."""
            iteration = len([r for r in benchmark.results if hasattr(r, 'execution_time')])

            # Vary performance based on iteration
            if iteration < 3:
                time.sleep(0.1)  # Slow initial iterations
            elif iteration < 7:
                time.sleep(0.05)  # Medium iterations
            else:
                time.sleep(0.02)  # Fast later iterations

            return iteration

        # Run multiple iterations
        for i in range(10):
            result = benchmark.run(visualization_operation)

        # Generate visualization data
        viz_data = benchmark.generate_visualization_data()

        assert 'time_series' in viz_data
        assert 'memory_trend' in viz_data
        assert 'performance_distribution' in viz_data
        assert 'trend_analysis' in viz_data

        # Verify time series data
        time_series = viz_data['time_series']
        assert len(time_series) == 10
        assert all('timestamp' in point for point in time_series)
        assert all('execution_time' in point for point in time_series)

        # Verify trend analysis
        trend = viz_data['trend_analysis']
        assert 'slope' in trend
        assert 'r_squared' in trend
        assert 'trend_direction' in trend

    def test_benchmark_resource_optimization(self, benchmark_config):
        """Test resource optimization recommendations."""
        benchmark = PerformanceBenchmark('optimization_test', benchmark_config)

        def unoptimized_operation():
            """Unoptimized operation with clear issues."""
            # Memory inefficient
            arrays = []
            for i in range(20):
                arrays.append(np.ones((1000, 1000), dtype=np.float64))

            # CPU inefficient
            result = 0
            for array in arrays:
                for i in range(100):
                    for j in range(100):
                        result += array[i, j]

            time.sleep(0.1)

            # Don't clean up memory
            return result

        result = benchmark.run(unoptimized_operation)

        # Generate optimization recommendations
        recommendations = result.generate_optimization_recommendations()

        assert 'memory_optimizations' in recommendations
        assert 'cpu_optimizations' in recommendations
        assert 'overall_suggestions' in recommendations

        # Should identify specific optimization opportunities
        memory_opts = recommendations['memory_optimizations']
        cpu_opts = recommendations['cpu_optimizations']

        assert len(memory_opts) > 0
        assert len(cpu_opts) > 0

        # Check for specific recommendations
        memory_recommendations = [opt.lower() for opt in memory_opts]
        cpu_recommendations = [opt.lower() for opt in cpu_opts]

        assert any('cleanup' in rec or 'garbage' in rec for rec in memory_recommendations)
        assert any('vectorize' in rec or 'algorithm' in rec for rec in cpu_recommendations)

    def test_benchmark_compatibility_testing(self, benchmark_config):
        """Test compatibility across different environments."""
        benchmark = PerformanceBenchmark('compatibility_test', benchmark_config)

        def cross_platform_operation():
            """Operation that should work across platforms."""
            # Platform-independent operations
            data = list(range(1000))
            result = sum(data)

            time.sleep(0.05)

            return result

        # Test on current platform
        current_result = benchmark.run(cross_platform_operation)

        # Simulate different platform results
        simulated_results = {
            'linux': {'average_time': 0.04, 'memory_mb': 50},
            'windows': {'average_time': 0.06, 'memory_mb': 60},
            'macos': {'average_time': 0.05, 'memory_mb': 55},
        }

        # Check compatibility
        compatibility = current_result.check_compatibility(simulated_results)

        assert 'compatibility_score' in compatibility
        assert 'platform_differences' in compatibility
        assert 'recommendations' in compatibility

        # Should be reasonably compatible
        assert compatibility['compatibility_score'] > 0.7

    def test_benchmark_long_running_monitoring(self, benchmark_config):
        """Test monitoring of long-running benchmarks."""
        benchmark = PerformanceBenchmark('long_running_test', benchmark_config)

        def long_running_operation():
            """Long-running operation with progress monitoring."""
            total_iterations = 100
            for i in range(total_iterations):
                # Simulate work
                time.sleep(0.01)

                # Report progress
                if i % 20 == 0:
                    progress = (i / total_iterations) * 100
                    benchmark.report_progress(progress, f"Completed {i}/{total_iterations} iterations")

            return total_iterations

        # Run with progress monitoring
        result = benchmark.run_with_progress_monitoring(long_running_operation)

        # Check progress tracking
        progress_updates = result.get_progress_updates()

        assert len(progress_updates) > 0
        assert progress_updates[0]['progress'] == 0
        assert progress_updates[-1]['progress'] == 100

        # Verify completion
        assert result.average_time > 1.0  # Should take more than 1 second
        assert result.iterations == benchmark_config['benchmark_iterations']

    def test_benchmark_result_persistence(self, benchmark_config, temp_dir):
        """Test benchmark result persistence and retrieval."""
        benchmark = PerformanceBenchmark('persistence_test', benchmark_config)

        def persistence_operation():
            time.sleep(0.05)
            return {'test': 'data', 'number': 42}

        # Run benchmark
        result = benchmark.run(persistence_operation)

        # Save result
        save_path = result.save(temp_dir)
        assert save_path.endswith('.pkl')

        # Load result
        loaded_result = BenchmarkResult.load(save_path)

        # Verify loaded result matches original
        assert loaded_result.name == result.name
        assert loaded_result.average_time == result.average_time
        assert loaded_result.memory_peak_mb == result.memory_peak_mb
        assert loaded_result.success_rate == result.success_rate

    def test_benchmark_alerting_system(self, benchmark_config):
        """Test benchmark alerting for performance issues."""
        benchmark = PerformanceBenchmark('alerting_test', benchmark_config)

        def problematic_operation():
            """Operation that triggers alerts."""
            # Simulate memory leak
            large_data = np.ones((2000, 2000), dtype=np.float64)  # ~32MB

            time.sleep(0.2)  # Slow operation

            # Don't clean up - memory leak
            return large_data.sum()

        result = benchmark.run(problematic_operation)

        # Set up alerting
        alerts = []

        def alert_handler(alert):
            alerts.append(alert)

        benchmark.on_alert(alert_handler)

        # Check for alerts
        benchmark.check_alerts(result)

        # Should generate alerts for performance issues
        assert len(alerts) > 0

        # Check alert types
        alert_types = [alert['type'] for alert in alerts]
        assert 'memory_usage' in alert_types or 'execution_time' in alert_types

    def test_benchmark_comprehensive_validation(self, benchmark_config):
        """Test comprehensive validation of benchmark results."""
        benchmark = PerformanceBenchmark('validation_test', benchmark_config)

        def validation_operation():
            """Operation for comprehensive validation."""
            # Normal operation
            data = np.random.rand(100, 100)
            result = np.mean(data)

            time.sleep(0.05)

            return result

        result = benchmark.run(validation_operation)

        # Comprehensive validation
        validation_report = result.validate_comprehensive()

        assert 'timing_validation' in validation_report
        assert 'memory_validation' in validation_report
        assert 'statistical_validation' in validation_report
        assert 'overall_valid' in validation_report

        # Should pass all validations for normal operation
        assert validation_report['timing_validation']['valid']
        assert validation_report['memory_validation']['valid']
        assert validation_report['statistical_validation']['valid']
        assert validation_report['overall_valid']

        # Check validation details
        timing_validation = validation_report['timing_validation']
        assert 'mean_time' in timing_validation
        assert 'std_deviation' in timing_validation
        assert 'outlier_percentage' in timing_validation

    def test_benchmark_edge_case_handling(self, benchmark_config):
        """Test handling of edge cases in benchmarking."""
        benchmark = PerformanceBenchmark('edge_case_test', benchmark_config)

        # Test with very fast operation
        def very_fast_operation():
            return 42  # No sleep, just return

        fast_result = benchmark.run(very_fast_operation)

        # Should handle very fast operations
        assert fast_result.average_time < 0.01  # Less than 10ms
        assert fast_result.success_rate == 1.0

        # Test with operation that takes exactly at threshold
        def threshold_operation():
            time.sleep(benchmark_config['time_threshold_seconds'] * 0.9)  # Just under threshold
            return 42

        threshold_result = benchmark.run(threshold_operation)

        # Should handle threshold boundary conditions
        assert threshold_result.average_time < benchmark_config['time_threshold_seconds']
        assert not threshold_result.check_thresholds({'max_time': benchmark_config['time_threshold_seconds'] * 0.5})['time_threshold_exceeded']

    def test_benchmark_data_integrity_checks(self, benchmark_config):
        """Test data integrity checks during benchmarking."""
        benchmark = PerformanceBenchmark('integrity_test', benchmark_config)

        def operation_with_data():
            """Operation that returns structured data."""
            data = {
                'numbers': list(range(100)),
                'squares': [i**2 for i in range(100)],
                'metadata': {'version': '1.0', 'timestamp': time.time()}
            }

            time.sleep(0.05)

            return data

        result = benchmark.run(operation_with_data)

        # Check data integrity
        integrity_check = result.verify_data_integrity()

        assert 'data_consistency' in integrity_check
        assert 'result_validation' in integrity_check
        assert 'metadata_preservation' in integrity_check

        # Should maintain data integrity
        assert integrity_check['data_consistency']
        assert integrity_check['result_validation']
        assert integrity_check['metadata_preservation']

    def test_benchmark_performance_prediction(self, benchmark_config):
        """Test performance prediction capabilities."""
        benchmark = PerformanceBenchmark('prediction_test', benchmark_config)

        # Run benchmarks with clear performance pattern
        for i in range(20):
            def pattern_operation():
                # Performance degrades over time (simulating resource exhaustion)
                degradation_factor = i * 0.01
                sleep_time = 0.05 + degradation_factor
                time.sleep(sleep_time)
                return i

            result = benchmark.run(pattern_operation)

        # Generate performance prediction
        prediction = benchmark.predict_future_performance(horizon=10)

        assert 'predicted_performance' in prediction
        assert 'confidence_intervals' in prediction
        assert 'trend_analysis' in prediction
        assert 'future_iterations' in prediction

        # Should predict performance degradation
        predicted_values = prediction['predicted_performance']
        assert len(predicted_values) == 10

        # Predictions should show increasing trend (degradation)
        if len(predicted_values) > 1:
            trend = predicted_values[-1] > predicted_values[0]
            assert trend  # Should show increasing execution time

    def test_benchmark_system_load_simulation(self, benchmark_config):
        """Test simulation of different system load conditions."""
        benchmark = PerformanceBenchmark('load_test', benchmark_config)

        def load_sensitive_operation():
            """Operation sensitive to system load."""
            # Check current system load
            cpu_percent = psutil.cpu_percent(interval=0.1)

            # Adjust operation based on system load
            if cpu_percent > 50:
                time.sleep(0.1)  # Slower under high load
            else:
                time.sleep(0.05)  # Normal speed

            return cpu_percent

        # Test under normal load
        normal_result = benchmark.run(load_sensitive_operation)

        # Test under simulated high load (if possible)
        # Note: In real testing, you might want to simulate high load

        # Verify load sensitivity
        load_analysis = normal_result.analyze_load_sensitivity()

        assert 'load_correlation' in load_analysis
        assert 'performance_impact' in load_analysis
        assert 'load_thresholds' in load_analysis

        # Should detect load sensitivity
        assert load_analysis['load_correlation'] >= 0
        assert load_analysis['load_correlation'] <= 1

    def test_benchmark_result_aggregation(self, benchmark_config):
        """Test aggregation of multiple benchmark results."""
        suite = BenchmarkSuite('aggregation_suite', benchmark_config)

        # Add benchmarks with different characteristics
        suite.add_benchmark('fast_benchmark', lambda: time.sleep(0.01))
        suite.add_benchmark('medium_benchmark', lambda: time.sleep(0.05))
        suite.add_benchmark('slow_benchmark', lambda: time.sleep(0.1))

        # Run multiple times for aggregation
        all_results = []
        for i in range(5):
            results = suite.run_all()
            all_results.extend(results)

        # Aggregate results
        aggregated = suite.aggregate_results(all_results)

        assert 'overall_performance' in aggregated
        assert 'benchmark_averages' in aggregated
        assert 'performance_distribution' in aggregated
        assert 'trends_over_time' in aggregated

        # Check aggregation quality
        overall = aggregated['overall_performance']
        assert 'average_execution_time' in overall
        assert 'total_memory_usage' in overall
        assert 'success_rate' in overall

        # Should show reasonable aggregated performance
        assert overall['success_rate'] == 1.0
        assert overall['average_execution_time'] > 0

    def test_benchmark_failure_analysis(self, benchmark_config):
        """Test analysis of benchmark failures."""
        benchmark = PerformanceBenchmark('failure_test', benchmark_config)

        def occasionally_failing_operation():
            """Operation that fails occasionally."""
            if np.random.random() < 0.3:  # 30% failure rate
                raise Exception(f'Random failure at iteration {len(benchmark.results)}')
            time.sleep(0.05)
            return 42

        result = benchmark.run(occasionally_failing_operation)

        # Analyze failures
        failure_analysis = result.analyze_failures()

        assert 'failure_rate' in failure_analysis
        assert 'failure_patterns' in failure_analysis
        assert 'failure_correlations' in failure_analysis
        assert 'recommendations' in failure_analysis

        # Should detect and analyze failures
        assert failure_analysis['failure_rate'] > 0
        assert failure_analysis['failure_rate'] < 1
        assert len(failure_analysis['failure_patterns']) > 0

        # Check failure pattern analysis
        patterns = failure_analysis['failure_patterns']
        for pattern in patterns:
            assert 'pattern_type' in pattern
            assert 'frequency' in pattern
            assert 'description' in pattern

    def test_benchmark_resource_contention_detection(self, benchmark_config):
        """Test detection of resource contention during benchmarks."""
        benchmark = PerformanceBenchmark('contention_test', benchmark_config)

        def contention_sensitive_operation():
            """Operation sensitive to resource contention."""
            # Monitor resource usage
            cpu_before = psutil.cpu_percent(interval=None)

            # Simulate work that could be affected by contention
            result = 0
            for i in range(10000):
                result += i * i

            cpu_after = psutil.cpu_percent(interval=None)
            time.sleep(0.05)

            return {'result': result, 'cpu_before': cpu_before, 'cpu_after': cpu_after}

        result = benchmark.run(contention_sensitive_operation)

        # Analyze resource contention
        contention_analysis = result.detect_resource_contention()

        assert 'contention_detected' in contention_analysis
        assert 'contended_resources' in contention_analysis
        assert 'contention_impact' in contention_analysis
        assert 'recommendations' in contention_analysis

        # Should provide meaningful contention analysis
        if contention_analysis['contention_detected']:
            assert len(contention_analysis['contended_resources']) > 0
            assert contention_analysis['contention_impact'] >= 0

    def test_benchmark_calibration_routines(self, benchmark_config):
        """Test benchmark calibration and accuracy verification."""
        benchmark = PerformanceBenchmark('calibration_test', benchmark_config)

        def calibration_operation():
            """Operation for calibration testing."""
            # Precise timing for calibration
            start_time = time.perf_counter()
            time.sleep(0.05)  # Exactly 50ms
            end_time = time.perf_counter()

            measured_time = end_time - start_time
            return measured_time

        # Run calibration
        result = benchmark.run(calibration_operation)

        # Check calibration accuracy
        calibration_report = result.check_calibration_accuracy()

        assert 'timing_accuracy' in calibration_report
        assert 'measurement_precision' in calibration_report
        assert 'system_clock_drift' in calibration_report
        assert 'calibration_status' in calibration_report

        # Should achieve good calibration accuracy
        timing_accuracy = calibration_report['timing_accuracy']
        assert timing_accuracy > 0.9  # At least 90% accuracy

        # Check measurement precision
        precision = calibration_report['measurement_precision']
        assert precision >= 0
        assert precision <= 1

    def test_benchmark_comprehensive_reporting(self, benchmark_config, temp_dir):
        """Test comprehensive benchmark reporting capabilities."""
        suite = BenchmarkSuite('comprehensive_suite', benchmark_config)

        # Add comprehensive set of benchmarks
        benchmarks = {
            'micro_benchmark': lambda: time.sleep(0.001),
            'small_benchmark': lambda: time.sleep(0.01),
            'medium_benchmark': lambda: time.sleep(0.05),
            'large_benchmark': lambda: time.sleep(0.1),
            'memory_benchmark': lambda: np.ones((1000, 1000)).sum(),
            'cpu_benchmark': lambda: sum(i * i for i in range(100000)),
        }

        for name, operation in benchmarks.items():
            suite.add_benchmark(name, operation)

        # Run comprehensive suite
        results = suite.run_all()

        # Generate comprehensive report
        report = suite.generate_comprehensive_report(temp_dir)

        assert 'executive_summary' in report
        assert 'detailed_analysis' in report
        assert 'performance_insights' in report
        assert 'optimization_opportunities' in report
        assert 'trend_analysis' in report
        assert 'comparative_analysis' in report

        # Check executive summary
        executive = report['executive_summary']
        assert 'total_benchmarks' in executive
        assert 'overall_performance_score' in executive
        assert 'key_findings' in executive
        assert 'critical_issues' in executive

        # Check detailed analysis
        detailed = report['detailed_analysis']
        assert 'benchmark_details' in detailed
        assert 'resource_utilization' in detailed
        assert 'error_analysis' in detailed

        # Verify all benchmarks are included
        assert len(detailed['benchmark_details']) == len(benchmarks)

        # Test report export in multiple formats
        json_report = suite.export_report(temp_dir, 'json')
        html_report = suite.export_report(temp_dir, 'html')

        assert json_report.endswith('.json')
        assert html_report.endswith('.html')

        # Verify JSON report structure
        import json
        with open(json_report, 'r') as f:
            json_data = json.load(f)

        assert 'comprehensive_suite' in json_data.get('suite_name', '')
        assert 'executive_summary' in json_data
        assert 'detailed_analysis' in json_data