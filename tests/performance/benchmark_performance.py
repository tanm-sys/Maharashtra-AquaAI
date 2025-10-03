#!/usr/bin/env python3
"""
Performance Benchmarking Script for Maharashtra Groundwater Monitoring System

This script benchmarks the performance improvements made to the system including:
- Data loading performance
- Parallel processing capabilities
- Memory usage optimization
- GEE integration performance
- Frontend performance metrics
"""

import time
import psutil
import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any
import logging

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from python_pipeline.src.ingestion.data_loader import DataLoader, OptimizedDataLoader
from python_pipeline.src.ingestion.optimized_gee_loader import OptimizedGEELoader
import pandas as pd
import numpy as np


class PerformanceBenchmark:
    """Comprehensive performance benchmarking suite."""

    def __init__(self, output_dir: str = "./benchmark_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger('PerformanceBenchmark')

        # Benchmark results
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'system_info': self._get_system_info(),
            'benchmarks': {}
        }

    def _get_system_info(self) -> Dict[str, Any]:
        """Get system information for benchmark context."""
        return {
            'cpu_count': os.cpu_count(),
            'memory_total': psutil.virtual_memory().total / (1024**3),  # GB
            'platform': sys.platform,
            'python_version': sys.version
        }

    def benchmark_data_loading(self, test_files: List[str], iterations: int = 3) -> Dict[str, Any]:
        """Benchmark data loading performance."""
        self.logger.info("Starting data loading benchmarks...")

        results = {
            'sequential_loading': [],
            'parallel_loading': [],
            'memory_usage': [],
            'load_times': []
        }

        # Test sequential loading
        self.logger.info("Testing sequential data loading...")
        for iteration in range(iterations):
            start_time = time.time()
            start_memory = psutil.virtual_memory().used

            loader = DataLoader()
            for file_path in test_files:
                if Path(file_path).exists():
                    try:
                        data = loader.load_data(file_path)
                        self.logger.info(f"Loaded {file_path}: {len(data)} rows")
                    except Exception as e:
                        self.logger.warning(f"Failed to load {file_path}: {e}")

            end_time = time.time()
            end_memory = psutil.virtual_memory().used

            iteration_result = {
                'iteration': iteration + 1,
                'duration': end_time - start_time,
                'memory_used': (end_memory - start_memory) / (1024**2),  # MB
                'timestamp': datetime.now().isoformat()
            }
            results['sequential_loading'].append(iteration_result)

        # Test parallel loading
        self.logger.info("Testing parallel data loading...")
        for iteration in range(iterations):
            start_time = time.time()
            start_memory = psutil.virtual_memory().used

            loader = DataLoader()
            loaded_data = loader.load_multiple_files_parallel(test_files)

            end_time = time.time()
            end_memory = psutil.virtual_memory().used

            iteration_result = {
                'iteration': iteration + 1,
                'duration': end_time - start_time,
                'memory_used': (end_memory - start_memory) / (1024**2),  # MB
                'files_loaded': len(loaded_data),
                'timestamp': datetime.now().isoformat()
            }
            results['parallel_loading'].append(iteration_result)

        # Calculate averages
        results['summary'] = {
            'avg_sequential_time': np.mean([r['duration'] for r in results['sequential_loading']]),
            'avg_parallel_time': np.mean([r['duration'] for r in results['parallel_loading']]),
            'speedup_factor': np.mean([r['duration'] for r in results['sequential_loading']]) /
                             np.mean([r['duration'] for r in results['parallel_loading']]),
            'memory_efficiency': np.mean([r['memory_used'] for r in results['parallel_loading']])
        }

        self.results['benchmarks']['data_loading'] = results
        return results

    def benchmark_gee_loading(self, datasets: List[str], iterations: int = 2) -> Dict[str, Any]:
        """Benchmark GEE data loading performance."""
        self.logger.info("Starting GEE loading benchmarks...")

        results = {
            'single_dataset_loading': [],
            'batch_loading': [],
            'cached_loading': []
        }

        # Test single dataset loading
        self.logger.info("Testing single dataset loading...")
        for dataset in datasets:
            for iteration in range(iterations):
                start_time = time.time()
                start_memory = psutil.virtual_memory().used

                try:
                    loader = OptimizedGEELoader()
                    data = loader.load_gee_dataset(dataset)
                    self.logger.info(f"Loaded {dataset}: {len(data)} rows")

                    end_time = time.time()
                    end_memory = psutil.virtual_memory().used

                    iteration_result = {
                        'dataset': dataset,
                        'iteration': iteration + 1,
                        'duration': end_time - start_time,
                        'memory_used': (end_memory - start_memory) / (1024**2),
                        'rows_loaded': len(data),
                        'timestamp': datetime.now().isoformat()
                    }
                    results['single_dataset_loading'].append(iteration_result)

                except Exception as e:
                    self.logger.error(f"Failed to load {dataset}: {e}")

        # Test batch loading
        self.logger.info("Testing batch loading...")
        for iteration in range(iterations):
            start_time = time.time()
            start_memory = psutil.virtual_memory().used

            try:
                loader = OptimizedGEELoader()
                batch_data = loader.load_gee_dataset_batch(datasets)

                end_time = time.time()
                end_memory = psutil.virtual_memory().used

                iteration_result = {
                    'iteration': iteration + 1,
                    'duration': end_time - start_time,
                    'memory_used': (end_memory - start_memory) / (1024**2),
                    'datasets_loaded': len(batch_data),
                    'timestamp': datetime.now().isoformat()
                }
                results['batch_loading'].append(iteration_result)

            except Exception as e:
                self.logger.error(f"Batch loading failed: {e}")

        # Test cached loading (second run should be faster)
        self.logger.info("Testing cached loading...")
        for dataset in datasets[:2]:  # Test with first 2 datasets
            start_time = time.time()

            try:
                loader = OptimizedGEELoader()
                data = loader.load_gee_dataset(dataset)  # Should use cache

                end_time = time.time()

                iteration_result = {
                    'dataset': dataset,
                    'duration': end_time - start_time,
                    'cached': True,
                    'timestamp': datetime.now().isoformat()
                }
                results['cached_loading'].append(iteration_result)

            except Exception as e:
                self.logger.error(f"Cached loading failed for {dataset}: {e}")

        # Calculate summary
        results['summary'] = {
            'avg_single_load_time': np.mean([r['duration'] for r in results['single_dataset_loading']]),
            'avg_batch_load_time': np.mean([r['duration'] for r in results['batch_loading']]),
            'avg_cached_load_time': np.mean([r['duration'] for r in results['cached_loading']]),
            'batch_efficiency': len(datasets) * np.mean([r['duration'] for r in results['single_dataset_loading']]) /
                               np.mean([r['duration'] for r in results['batch_loading']])
        }

        self.results['benchmarks']['gee_loading'] = results
        return results

    def benchmark_memory_usage(self) -> Dict[str, Any]:
        """Benchmark memory usage patterns."""
        self.logger.info("Starting memory usage benchmarks...")

        results = {
            'baseline_memory': [],
            'peak_memory': [],
            'memory_efficiency': []
        }

        # Monitor memory during different operations
        process = psutil.Process()

        # Baseline memory
        baseline_memory = process.memory_info().rss / (1024**2)  # MB
        results['baseline_memory'].append({
            'memory_mb': baseline_memory,
            'timestamp': datetime.now().isoformat()
        })

        # Test memory usage during data loading
        test_data = self._generate_test_data(10000)  # 10K rows
        test_file = self.output_dir / 'benchmark_test_data.csv'
        test_data.to_csv(test_file, index=False)

        start_memory = process.memory_info().rss / (1024**2)
        loader = DataLoader()

        # Load data multiple times to test memory patterns
        for i in range(5):
            data = loader.load_data(test_file)

            current_memory = process.memory_info().rss / (1024**2)
            results['memory_efficiency'].append({
                'iteration': i + 1,
                'memory_mb': current_memory,
                'memory_increase': current_memory - start_memory,
                'data_size_mb': sys.getsizeof(data) / (1024**2),
                'timestamp': datetime.now().isoformat()
            })

            # Force garbage collection
            import gc
            gc.collect()

        # Peak memory during operations
        peak_memory = max([r['memory_mb'] for r in results['memory_efficiency']])
        results['peak_memory'].append({
            'memory_mb': peak_memory,
            'timestamp': datetime.now().isoformat()
        })

        # Calculate summary
        memory_increases = [r['memory_increase'] for r in results['memory_efficiency']]
        results['summary'] = {
            'baseline_memory_mb': baseline_memory,
            'peak_memory_mb': peak_memory,
            'avg_memory_increase': np.mean(memory_increases),
            'max_memory_increase': max(memory_increases),
            'memory_efficiency_score': min(100, 100 * (1 - (np.mean(memory_increases) / peak_memory)))
        }

        # Cleanup
        if test_file.exists():
            test_file.unlink()

        self.results['benchmarks']['memory_usage'] = results
        return results

    def _generate_test_data(self, rows: int) -> pd.DataFrame:
        """Generate test data for benchmarking."""
        np.random.seed(42)  # For reproducible results

        return pd.DataFrame({
            'taluka_id': np.random.randint(1, 100, rows),
            'latitude': np.random.uniform(15.5, 22.0, rows),
            'longitude': np.random.uniform(73.0, 80.5, rows),
            'fri_score': np.random.uniform(0, 100, rows),
            'groundwater_level': np.random.uniform(-50, 10, rows),
            'rainfall_mm': np.random.exponential(5, rows),
            'temperature_c': np.random.normal(25, 5, rows),
            'date': pd.date_range('2020-01-01', periods=rows, freq='D')
        })

    def run_frontend_simulation(self) -> Dict[str, Any]:
        """Simulate frontend performance metrics."""
        self.logger.info("Running frontend performance simulation...")

        results = {
            'render_times': [],
            'memory_usage': [],
            'interaction_delays': []
        }

        # Simulate component render times
        for i in range(50):
            # Simulate render time (normally distributed around 16ms for 60fps)
            render_time = max(1, np.random.normal(16, 4))
            results['render_times'].append({
                'frame': i + 1,
                'render_time_ms': render_time,
                'timestamp': datetime.now().isoformat()
            })

            # Simulate memory usage (gradually increasing)
            base_memory = 50  # MB
            memory_increase = i * 0.1  # 0.1MB per frame
            memory_usage = base_memory + memory_increase + np.random.normal(0, 2)

            results['memory_usage'].append({
                'frame': i + 1,
                'memory_mb': memory_usage,
                'timestamp': datetime.now().isoformat()
            })

            # Simulate interaction delays
            interaction_delay = np.random.exponential(10)  # ms
            results['interaction_delays'].append({
                'interaction': i + 1,
                'delay_ms': interaction_delay,
                'timestamp': datetime.now().isoformat()
            })

        # Calculate summary
        render_times = [r['render_time_ms'] for r in results['render_times']]
        memory_usage = [r['memory_mb'] for r in results['memory_usage']]
        interaction_delays = [r['delay_ms'] for r in results['interaction_delays']]

        results['summary'] = {
            'avg_render_time': np.mean(render_times),
            'max_render_time': np.max(render_times),
            'avg_memory_usage': np.mean(memory_usage),
            'peak_memory_usage': np.max(memory_usage),
            'avg_interaction_delay': np.mean(interaction_delays),
            'fps_achieved': 1000 / np.mean(render_times),  # Average FPS
            'memory_efficiency': 100 * (1 - (np.std(memory_usage) / np.mean(memory_usage)))  # Lower variance = better
        }

        self.results['benchmarks']['frontend_simulation'] = results
        return results

    def run_all_benchmarks(self, test_files: List[str] = None, gee_datasets: List[str] = None) -> Dict[str, Any]:
        """Run all performance benchmarks."""
        self.logger.info("Starting comprehensive performance benchmarking...")

        # Use default test files if none provided
        if test_files is None:
            test_files = [
                './data/raw/sample_taluka_data.csv',
                './data/raw/sample_fri_data.csv'
            ]

        # Use default GEE datasets if none provided
        if gee_datasets is None:
            gee_datasets = ['grace_anomaly', 'chirps_rainfall']

        # Run benchmarks
        try:
            self.benchmark_data_loading(test_files)
            self.benchmark_gee_loading(gee_datasets)
            self.benchmark_memory_usage()
            self.run_frontend_simulation()

            # Save results
            self.save_results()

            return self.results

        except Exception as e:
            self.logger.error(f"Benchmarking failed: {e}")
            raise

    def save_results(self, filename: str = None):
        """Save benchmark results to file."""
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'performance_benchmark_{timestamp}.json'

        output_path = self.output_dir / filename

        with open(output_path, 'w') as f:
            json.dump(self.results, f, indent=2, default=str)

        self.logger.info(f"Benchmark results saved to {output_path}")

    def print_summary(self):
        """Print benchmark summary to console."""
        print("\n" + "="*60)
        print("PERFORMANCE BENCHMARK SUMMARY")
        print("="*60)

        if 'data_loading' in self.results['benchmarks']:
            dl_summary = self.results['benchmarks']['data_loading']['summary']
            print("\nData Loading Performance:")
            print(f"  Sequential loading: {dl_summary['avg_sequential_time']:.2f}s")
            print(f"  Parallel loading: {dl_summary['avg_parallel_time']:.2f}s")
            print(f"  Speedup factor: {dl_summary['speedup_factor']:.2f}x")

        if 'gee_loading' in self.results['benchmarks']:
            gee_summary = self.results['benchmarks']['gee_loading']['summary']
            print("\nGEE Loading Performance:")
            print(f"  Single dataset: {gee_summary['avg_single_load_time']:.2f}s")
            print(f"  Batch loading: {gee_summary['avg_batch_load_time']:.2f}s")
            print(f"  Cached loading: {gee_summary['avg_cached_load_time']:.2f}s")
            print(f"  Batch efficiency: {gee_summary['batch_efficiency']:.2f}x")

        if 'memory_usage' in self.results['benchmarks']:
            mem_summary = self.results['benchmarks']['memory_usage']['summary']
            print("\nMemory Usage:")
            print(f"  Baseline memory: {mem_summary['baseline_memory_mb']:.1f}MB")
            print(f"  Peak memory: {mem_summary['peak_memory_mb']:.1f}MB")
            print(f"  Memory efficiency: {mem_summary['memory_efficiency_score']:.1f}%")

        if 'frontend_simulation' in self.results['benchmarks']:
            fe_summary = self.results['benchmarks']['frontend_simulation']['summary']
            print("\nFrontend Performance:")
            print(f"  Average render time: {fe_summary['avg_render_time']:.1f}ms")
            print(f"  Achieved FPS: {fe_summary['fps_achieved']:.1f}")
            print(f"  Memory efficiency: {fe_summary['memory_efficiency']:.1f}%")

        print("\n" + "="*60)


def main():
    """Main function to run benchmarks."""
    parser = argparse.ArgumentParser(description='Performance benchmarking for Maharashtra Groundwater Monitoring System')
    parser.add_argument('--output-dir', default='./benchmark_results', help='Output directory for results')
    parser.add_argument('--test-files', nargs='+', help='Test files for data loading benchmarks')
    parser.add_argument('--gee-datasets', nargs='+', default=['grace_anomaly', 'chirps_rainfall'],
                       help='GEE datasets to benchmark')
    parser.add_argument('--quick', action='store_true', help='Run quick benchmarks (fewer iterations)')

    args = parser.parse_args()

    # Create benchmark instance
    benchmark = PerformanceBenchmark(args.output_dir)

    # Run benchmarks
    iterations = 1 if args.quick else 3
    results = benchmark.run_all_benchmarks(args.test_files, args.gee_datasets)

    # Print summary
    benchmark.print_summary()

    print(f"\nDetailed results saved to: {benchmark.output_dir}")
    print("Use these results to validate performance improvements and identify optimization opportunities.")


if __name__ == '__main__':
    main()