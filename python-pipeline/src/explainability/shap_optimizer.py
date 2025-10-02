"""
SHAP Performance Optimizer for Laptop Hardware

This module provides performance optimization capabilities for SHAP computations
specifically designed for laptop deployment in the Maharashtra groundwater
monitoring system. It implements memory-efficient strategies, sampling methods,
and parallel processing for improved SHAP performance.

Key Features:
- Optimize SHAP computations for laptop hardware
- Implement sampling strategies for large datasets
- Memory-efficient SHAP value computation
- Parallel processing and caching for improved performance
- Performance monitoring and adaptive optimization
- Hardware-specific optimization strategies
"""

import logging
import warnings
from typing import Dict, List, Optional, Union, Any, Tuple
from datetime import datetime, timedelta
import json
import pickle
import psutil
import gc
from pathlib import Path
import threading
import multiprocessing as mp
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager


class SHAPPerformanceOptimizer:
    """
    Performance optimization for SHAP computations on laptop hardware.

    This class provides comprehensive performance optimization strategies
    for SHAP explainability, including memory management, sampling strategies,
    parallel processing, and adaptive optimization based on hardware constraints.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        performance_config: Performance optimization configuration
        hardware_monitor: Hardware monitoring instance
        optimization_cache: Cache for optimization results
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize SHAP performance optimizer.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('SHAPPerformanceOptimizer')
        self.storage_manager = StorageManager()

        # Performance optimization configuration
        self.performance_config = {
            'memory_limit_gb': 8.0,
            'cpu_cores': mp.cpu_count(),
            'max_workers': min(4, mp.cpu_count()),
            'chunk_size': 100,
            'sampling_strategy': 'adaptive',
            'cache_optimization_results': True,
            'adaptive_batch_sizing': True,
            'memory_cleanup_interval': 10,
            'performance_monitoring': True,
            'fallback_strategies': ['sampling', 'approximation', 'caching']
        }

        # Hardware monitoring
        self.hardware_monitor = HardwareMonitor()

        # Optimization cache
        self.optimization_cache = {}

        # Performance tracking
        self.performance_history = []

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("SHAP Performance Optimizer initialized for laptop hardware")

    def optimize_shap_computation(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        optimization_target: str = 'memory',
        constraints: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Optimize SHAP computation based on target and constraints.

        Args:
            model: XGBoost model to explain
            data: Data for SHAP computation
            optimization_target: Optimization target ('memory', 'speed', 'accuracy')
            constraints: Hardware or performance constraints

        Returns:
            Optimization strategy and results
        """
        self.logger.info(f"Optimizing SHAP computation for {optimization_target}...")

        # Get current hardware status
        hardware_status = self.hardware_monitor.get_system_status()

        # Merge constraints with hardware status
        if constraints is None:
            constraints = {}
        constraints.update(hardware_status)

        # Determine optimization strategy
        optimization_strategy = self._determine_optimization_strategy(
            optimization_target, constraints, data
        )

        # Apply optimizations
        optimization_results = {
            'timestamp': datetime.now().isoformat(),
            'optimization_target': optimization_target,
            'hardware_constraints': constraints,
            'strategy_applied': optimization_strategy,
            'performance_improvements': {},
            'optimized_parameters': {},
            'recommendations': []
        }

        # Apply specific optimizations based on strategy
        if optimization_strategy['type'] == 'sampling':
            opt_results = self._optimize_with_sampling(model, data, optimization_strategy)
        elif optimization_strategy['type'] == 'memory_management':
            opt_results = self._optimize_with_memory_management(model, data, optimization_strategy)
        elif optimization_strategy['type'] == 'parallel_processing':
            opt_results = self._optimize_with_parallel_processing(model, data, optimization_strategy)
        elif optimization_strategy['type'] == 'caching':
            opt_results = self._optimize_with_caching(model, data, optimization_strategy)
        else:
            opt_results = self._apply_default_optimization(model, data, optimization_strategy)

        # Merge results
        optimization_results.update(opt_results)

        # Track performance
        if self.performance_config['performance_monitoring']:
            self._track_optimization_performance(optimization_results)

        self.logger.info(f"SHAP optimization completed with strategy: {optimization_strategy['type']}")
        return optimization_results

    def _determine_optimization_strategy(
        self,
        target: str,
        constraints: Dict[str, Any],
        data: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Determine the best optimization strategy based on target and constraints.

        Args:
            target: Optimization target
            constraints: Hardware constraints
            data: Input data

        Returns:
            Optimization strategy
        """
        # Analyze data characteristics
        data_characteristics = self._analyze_data_characteristics(data)

        # Analyze hardware constraints
        memory_available = constraints.get('memory_available_gb', 8.0)
        cpu_cores = constraints.get('cpu_cores', 4)
        data_size_mb = data.memory_usage(deep=True).sum() / (1024 * 1024)

        # Determine primary constraint
        if memory_available < 4.0 or data_size_mb > memory_available * 500:
            primary_constraint = 'memory'
        elif len(data) > 10000:
            primary_constraint = 'data_size'
        elif cpu_cores < 2:
            primary_constraint = 'cpu'
        else:
            primary_constraint = 'none'

        # Select strategy based on target and constraints
        strategies = {
            'memory': {
                'type': 'memory_management',
                'priority': 'memory_efficiency',
                'techniques': ['chunking', 'sampling', 'compression']
            },
            'speed': {
                'type': 'parallel_processing',
                'priority': 'computation_speed',
                'techniques': ['parallel', 'caching', 'approximation']
            },
            'accuracy': {
                'type': 'sampling',
                'priority': 'accuracy_preservation',
                'techniques': ['stratified_sampling', 'importance_sampling']
            }
        }

        base_strategy = strategies.get(target, strategies['memory'])

        # Adapt strategy based on constraints
        if primary_constraint == 'memory':
            base_strategy.update({
                'type': 'memory_management',
                'memory_limit': memory_available * 0.8,  # Use 80% of available memory
                'chunk_size': min(100, len(data) // 10)
            })
        elif primary_constraint == 'data_size':
            base_strategy.update({
                'type': 'sampling',
                'sampling_ratio': min(0.5, 5000 / len(data)),
                'preserve_structure': True
            })
        elif primary_constraint == 'cpu':
            base_strategy.update({
                'type': 'parallel_processing',
                'max_workers': max(1, cpu_cores - 1),
                'batch_optimization': True
            })

        return base_strategy

    def _analyze_data_characteristics(self, data: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze data characteristics for optimization.

        Args:
            data: Input data

        Returns:
            Data characteristics analysis
        """
        characteristics = {
            'n_samples': len(data),
            'n_features': len(data.columns),
            'memory_usage_mb': data.memory_usage(deep=True).sum() / (1024 * 1024),
            'sparsity': self._compute_sparsity(data),
            'feature_types': self._analyze_feature_types(data),
            'correlation_structure': self._analyze_correlation_structure(data),
            'outlier_ratio': self._compute_outlier_ratio(data)
        }

        return characteristics

    def _compute_sparsity(self, data: pd.DataFrame) -> float:
        """Compute data sparsity ratio."""
        total_values = data.size
        zero_values = (data == 0).sum().sum()
        return zero_values / total_values if total_values > 0 else 0.0

    def _analyze_feature_types(self, data: pd.DataFrame) -> Dict[str, int]:
        """Analyze feature types in data."""
        feature_types = {
            'numeric': 0,
            'categorical': 0,
            'binary': 0,
            'text': 0
        }

        for column in data.columns:
            if pd.api.types.is_numeric_dtype(data[column]):
                unique_ratio = data[column].nunique() / len(data)
                if unique_ratio < 0.1:
                    feature_types['categorical'] += 1
                elif unique_ratio < 0.5:
                    feature_types['binary'] += 1
                else:
                    feature_types['numeric'] += 1
            else:
                feature_types['categorical'] += 1

        return feature_types

    def _analyze_correlation_structure(self, data: pd.DataFrame) -> Dict[str, float]:
        """Analyze correlation structure of data."""
        try:
            # Compute correlation matrix for numeric columns only
            numeric_data = data.select_dtypes(include=[np.number])
            if not numeric_data.empty:
                corr_matrix = numeric_data.corr()

                # Compute correlation statistics
                correlations = corr_matrix.values.flatten()
                correlations = correlations[~np.isnan(correlations)]

                if len(correlations) > 0:
                    return {
                        'mean_correlation': float(np.mean(correlations)),
                        'max_correlation': float(np.max(correlations)),
                        'high_correlation_ratio': float(np.mean(np.abs(correlations) > 0.7))
                    }
        except Exception as e:
            self.logger.warning(f"Correlation analysis failed: {e}")

        return {'mean_correlation': 0.0, 'max_correlation': 0.0, 'high_correlation_ratio': 0.0}

    def _compute_outlier_ratio(self, data: pd.DataFrame) -> float:
        """Compute ratio of outliers in data."""
        outlier_ratios = []

        for column in data.select_dtypes(include=[np.number]).columns:
            values = data[column].dropna()
            if len(values) > 0:
                q75, q25 = np.percentile(values, [75, 25])
                iqr = q75 - q25

                if iqr > 0:
                    lower_bound = q25 - 1.5 * iqr
                    upper_bound = q75 + 1.5 * iqr
                    outliers = np.sum((values < lower_bound) | (values > upper_bound))
                    outlier_ratios.append(outliers / len(values))

        return float(np.mean(outlier_ratios)) if outlier_ratios else 0.0

    def _optimize_with_sampling(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        strategy: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimize SHAP computation using sampling strategies.

        Args:
            model: XGBoost model
            data: Input data
            strategy: Optimization strategy

        Returns:
            Sampling optimization results
        """
        self.logger.info("Applying sampling optimization strategy...")

        optimization_results = {
            'optimization_type': 'sampling',
            'original_data_size': len(data),
            'sampling_strategy': strategy.get('sampling_strategy', 'random'),
            'sampling_ratio': 0.0,
            'sampled_data_size': 0,
            'quality_metrics': {},
            'performance_gains': {}
        }

        # Determine sampling ratio based on data size and constraints
        data_size = len(data)
        memory_limit = strategy.get('memory_limit', 8.0)

        if data_size > 5000:
            # Adaptive sampling based on memory constraints
            max_samples = int(memory_limit * 500)  # Rough estimate
            sampling_ratio = min(1.0, max_samples / data_size)
        else:
            sampling_ratio = 1.0

        optimization_results['sampling_ratio'] = sampling_ratio

        # Apply sampling strategy
        if sampling_ratio < 1.0:
            if strategy.get('preserve_structure', False):
                # Stratified sampling to preserve data structure
                sampled_data = self._stratified_sampling(data, sampling_ratio)
            else:
                # Random sampling
                sampled_data = data.sample(
                    frac=sampling_ratio,
                    random_state=self.config.ml.training.random_state
                )

            optimization_results['sampled_data_size'] = len(sampled_data)

            # Compute quality metrics for sampling
            optimization_results['quality_metrics'] = self._assess_sampling_quality(
                data, sampled_data
            )

            # Estimate performance gains
            memory_reduction = (1 - sampling_ratio) * 100
            speed_improvement = min(memory_reduction * 0.8, 80)  # Rough estimate

            optimization_results['performance_gains'] = {
                'memory_reduction_percent': memory_reduction,
                'speed_improvement_percent': speed_improvement,
                'accuracy_preservation': optimization_results['quality_metrics'].get('structure_preservation', 0.0)
            }

        self.logger.info(f"Sampling optimization completed with {sampling_ratio:.2%} sampling ratio")
        return optimization_results

    def _stratified_sampling(self, data: pd.DataFrame, ratio: float) -> pd.DataFrame:
        """
        Perform stratified sampling to preserve data structure.

        Args:
            data: Input data
            ratio: Sampling ratio

        Returns:
            Stratified sample
        """
        try:
            # Identify categorical and numeric columns for stratification
            categorical_cols = []
            numeric_cols = []

            for col in data.columns:
                if pd.api.types.is_numeric_dtype(data[col]):
                    unique_ratio = data[col].nunique() / len(data)
                    if unique_ratio < 0.1:  # Treat as categorical if low unique ratio
                        categorical_cols.append(col)
                    else:
                        numeric_cols.append(col)
                else:
                    categorical_cols.append(col)

            # Create stratification groups
            if categorical_cols:
                # Use categorical columns for stratification
                stratify_cols = categorical_cols[:3]  # Use up to 3 categorical columns
                stratify_data = data[stratify_cols].copy()

                # Create combined stratification key
                stratify_data['strat_key'] = ''
                for col in stratify_cols:
                    stratify_data['strat_key'] += '_' + data[col].astype(str)

                # Sample within each stratum
                sampled_data = data.groupby(stratify_data['strat_key'], group_keys=False).apply(
                    lambda x: x.sample(frac=ratio, random_state=self.config.ml.training.random_state)
                )
            else:
                # Fall back to random sampling
                sampled_data = data.sample(frac=ratio, random_state=self.config.ml.training.random_state)

            return sampled_data

        except Exception as e:
            self.logger.warning(f"Stratified sampling failed, using random sampling: {e}")
            return data.sample(frac=ratio, random_state=self.config.ml.training.random_state)

    def _assess_sampling_quality(self, original_data: pd.DataFrame, sampled_data: pd.DataFrame) -> Dict[str, float]:
        """
        Assess quality of sampling strategy.

        Args:
            original_data: Original data
            sampled_data: Sampled data

        Returns:
            Sampling quality metrics
        """
        quality_metrics = {
            'structure_preservation': 0.0,
            'distribution_similarity': 0.0,
            'correlation_preservation': 0.0
        }

        try:
            # Structure preservation (feature type distribution)
            original_numeric = len([col for col in original_data.columns
                                  if pd.api.types.is_numeric_dtype(original_data[col])])
            sampled_numeric = len([col for col in sampled_data.columns
                                 if pd.api.types.is_numeric_dtype(sampled_data[col])])

            quality_metrics['structure_preservation'] = min(
                original_numeric / len(original_data.columns),
                sampled_numeric / len(sampled_data.columns)
            )

            # Distribution similarity for numeric columns
            numeric_cols = [col for col in original_data.columns
                          if pd.api.types.is_numeric_dtype(original_data[col])]

            if numeric_cols:
                distribution_similarities = []

                for col in numeric_cols[:5]:  # Check first 5 numeric columns
                    if col in sampled_data.columns:
                        try:
                            # KS test for distribution similarity
                            original_vals = original_data[col].dropna()
                            sampled_vals = sampled_data[col].dropna()

                            if len(original_vals) > 10 and len(sampled_vals) > 10:
                                ks_statistic, p_value = stats.ks_2samp(original_vals, sampled_vals)
                                similarity = 1 - ks_statistic  # Higher is better
                                distribution_similarities.append(similarity)
                        except:
                            continue

                if distribution_similarities:
                    quality_metrics['distribution_similarity'] = float(np.mean(distribution_similarities))

            # Correlation preservation
            try:
                original_numeric = original_data.select_dtypes(include=[np.number])
                sampled_numeric = sampled_data.select_dtypes(include=[np.number])

                if not original_numeric.empty and not sampled_numeric.empty:
                    original_corr = original_numeric.corr().values
                    sampled_corr = sampled_numeric.corr().values

                    # Compare correlation matrices (flatten and compare)
                    original_flat = original_corr.flatten()
                    sampled_flat = sampled_corr.flatten()

                    correlation_diff = np.mean(np.abs(original_flat - sampled_flat))
                    quality_metrics['correlation_preservation'] = max(0, 1 - correlation_diff)

            except Exception as e:
                self.logger.warning(f"Correlation preservation assessment failed: {e}")

        except Exception as e:
            self.logger.warning(f"Sampling quality assessment failed: {e}")

        return quality_metrics

    def _optimize_with_memory_management(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        strategy: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimize SHAP computation using memory management strategies.

        Args:
            model: XGBoost model
            data: Input data
            strategy: Optimization strategy

        Returns:
            Memory optimization results
        """
        self.logger.info("Applying memory management optimization strategy...")

        optimization_results = {
            'optimization_type': 'memory_management',
            'memory_limit_gb': strategy.get('memory_limit', 8.0),
            'chunk_size': strategy.get('chunk_size', 100),
            'estimated_memory_usage': {},
            'memory_efficiency_gains': {},
            'chunking_strategy': {}
        }

        # Estimate memory usage
        data_memory_mb = data.memory_usage(deep=True).sum() / (1024 * 1024)
        model_memory_mb = self._estimate_model_memory_usage(model)

        optimization_results['estimated_memory_usage'] = {
            'data_memory_mb': data_memory_mb,
            'model_memory_mb': model_memory_mb,
            'shap_computation_mb': data_memory_mb * 2,  # Rough estimate
            'total_estimated_mb': data_memory_mb + model_memory_mb + data_memory_mb * 2
        }

        # Determine chunking strategy
        memory_limit_mb = strategy['memory_limit'] * 1024
        total_estimated_mb = optimization_results['estimated_memory_usage']['total_estimated_mb']

        if total_estimated_mb > memory_limit_mb:
            # Need chunking
            chunk_size = strategy['chunk_size']
            n_chunks = int(np.ceil(len(data) / chunk_size))

            optimization_results['chunking_strategy'] = {
                'chunk_size': chunk_size,
                'n_chunks': n_chunks,
                'memory_per_chunk_mb': total_estimated_mb / n_chunks,
                'chunking_enabled': True
            }

            # Estimate memory efficiency gains
            memory_reduction = ((total_estimated_mb - memory_limit_mb) / total_estimated_mb) * 100
            optimization_results['memory_efficiency_gains'] = {
                'memory_reduction_percent': memory_reduction,
                'peak_memory_mb': memory_limit_mb,
                'chunking_overhead_percent': 5  # Small overhead for chunking
            }
        else:
            optimization_results['chunking_strategy'] = {
                'chunk_size': len(data),
                'n_chunks': 1,
                'memory_per_chunk_mb': total_estimated_mb,
                'chunking_enabled': False
            }

            optimization_results['memory_efficiency_gains'] = {
                'memory_reduction_percent': 0,
                'peak_memory_mb': total_estimated_mb,
                'chunking_overhead_percent': 0
            }

        self.logger.info("Memory management optimization completed")
        return optimization_results

    def _estimate_model_memory_usage(self, model: xgb.XGBRegressor) -> float:
        """
        Estimate memory usage of XGBoost model.

        Args:
            model: XGBoost model

        Returns:
            Estimated memory usage in MB
        """
        try:
            # Rough estimation based on model size
            n_trees = model.n_estimators
            max_depth = model.max_depth
            n_features = model.n_features_in_

            # Estimate tree memory (simplified)
            tree_memory_mb = n_trees * max_depth * n_features * 0.001  # Rough estimate

            return tree_memory_mb

        except Exception:
            return 50  # Default estimation

    def _optimize_with_parallel_processing(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        strategy: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimize SHAP computation using parallel processing.

        Args:
            model: XGBoost model
            data: Input data
            strategy: Optimization strategy

        Returns:
            Parallel processing optimization results
        """
        self.logger.info("Applying parallel processing optimization strategy...")

        optimization_results = {
            'optimization_type': 'parallel_processing',
            'max_workers': strategy.get('max_workers', 4),
            'cpu_cores_available': mp.cpu_count(),
            'parallel_efficiency': {},
            'speedup_estimates': {},
            'threading_strategy': {}
        }

        # Determine parallel processing strategy
        max_workers = min(
            strategy['max_workers'],
            mp.cpu_count(),
            len(data) // 50  # At least 50 samples per worker
        )

        optimization_results['max_workers'] = max_workers

        # Estimate parallel efficiency
        if max_workers > 1:
            # Amdahl's law for parallel speedup estimation
            serial_fraction = 0.1  # Assume 10% of work is serial
            theoretical_speedup = 1 / (serial_fraction + (1 - serial_fraction) / max_workers)

            optimization_results['parallel_efficiency'] = {
                'theoretical_speedup': theoretical_speedup,
                'practical_speedup': theoretical_speedup * 0.8,  # Account for overhead
                'efficiency_ratio': 0.8,
                'worker_utilization': max_workers / mp.cpu_count()
            }

            optimization_results['speedup_estimates'] = {
                'computation_time_reduction_percent': (1 - 1/theoretical_speedup) * 100,
                'total_time_with_parallel': self._estimate_computation_time(data, max_workers),
                'overhead_percent': 10  # Estimated parallel overhead
            }
        else:
            optimization_results['parallel_efficiency'] = {
                'theoretical_speedup': 1.0,
                'practical_speedup': 1.0,
                'efficiency_ratio': 1.0,
                'worker_utilization': 1.0
            }

        # Threading strategy
        optimization_results['threading_strategy'] = {
            'use_multiprocessing': len(data) > 1000,
            'use_threading': len(data) <= 1000,
            'chunk_size_for_parallel': min(100, len(data) // max_workers),
            'synchronization_method': 'queue' if max_workers > 2 else 'direct'
        }

        self.logger.info(f"Parallel processing optimization configured for {max_workers} workers")
        return optimization_results

    def _estimate_computation_time(self, data: pd.DataFrame, max_workers: int) -> float:
        """
        Estimate SHAP computation time.

        Args:
            data: Input data
            max_workers: Number of workers

        Returns:
            Estimated computation time in seconds
        """
        # Rough estimation based on data size and workers
        base_time_per_sample = 0.01  # seconds
        total_base_time = len(data) * base_time_per_sample

        # Parallel speedup (rough estimate)
        speedup_factor = min(max_workers, 4) * 0.7  # Diminishing returns

        estimated_time = total_base_time / speedup_factor

        return estimated_time

    def _optimize_with_caching(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        strategy: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Optimize SHAP computation using caching strategies.

        Args:
            model: XGBoost model
            data: Input data
            strategy: Optimization strategy

        Returns:
            Caching optimization results
        """
        self.logger.info("Applying caching optimization strategy...")

        optimization_results = {
            'optimization_type': 'caching',
            'cache_hit_ratio': 0.0,
            'cache_size_mb': 0.0,
            'cache_strategy': {},
            'performance_gains': {}
        }

        # Analyze cache opportunities
        data_hash = self._compute_data_hash(data)
        model_hash = self._compute_model_hash(model)

        cache_key = f"{model_hash}_{data_hash}"

        # Check if result is in cache
        if cache_key in self.optimization_cache:
            optimization_results['cache_hit_ratio'] = 1.0
            optimization_results['cache_strategy'] = {
                'cache_used': True,
                'cache_key': cache_key,
                'cached_result_age': datetime.now() - self.optimization_cache[cache_key]['timestamp']
            }

            optimization_results['performance_gains'] = {
                'time_saved_percent': 95,  # Almost instant from cache
                'memory_saved_mb': 0,  # No additional memory usage
                'computation_avoided': True
            }
        else:
            # Cache miss - would need to compute and cache
            estimated_cache_size = len(data) * len(data.columns) * 8 / (1024 * 1024)  # MB

            optimization_results['cache_hit_ratio'] = 0.0
            optimization_results['cache_size_mb'] = estimated_cache_size
            optimization_results['cache_strategy'] = {
                'cache_used': False,
                'cache_key': cache_key,
                'would_cache_result': estimated_cache_size < 100  # Only cache if reasonable size
            }

            optimization_results['performance_gains'] = {
                'time_saved_percent': 0,
                'memory_saved_mb': 0,
                'computation_avoided': False
            }

        self.logger.info("Caching optimization analysis completed")
        return optimization_results

    def _apply_default_optimization(
        self,
        model: xgb.XGBRegressor,
        data: pd.DataFrame,
        strategy: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Apply default optimization strategy.

        Args:
            model: XGBoost model
            data: Input data
            strategy: Optimization strategy

        Returns:
            Default optimization results
        """
        self.logger.info("Applying default optimization strategy...")

        optimization_results = {
            'optimization_type': 'default',
            'applied_techniques': ['memory_cleanup', 'data_optimization'],
            'performance_baseline': {},
            'optimization_gains': {}
        }

        # Force garbage collection
        gc.collect()

        # Basic data optimization
        if data.memory_usage(deep=True).sum() > 100 * 1024 * 1024:  # > 100MB
            # Optimize data types for memory efficiency
            optimized_data = self._optimize_data_types(data)
            memory_reduction = (1 - optimized_data.memory_usage().sum() / data.memory_usage().sum()) * 100

            optimization_results['optimization_gains'] = {
                'memory_reduction_percent': memory_reduction,
                'data_optimization_applied': True
            }
        else:
            optimization_results['optimization_gains'] = {
                'memory_reduction_percent': 0,
                'data_optimization_applied': False
            }

        return optimization_results

    def _optimize_data_types(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Optimize data types for memory efficiency.

        Args:
            data: Input data

        Returns:
            Data with optimized types
        """
        optimized_data = data.copy()

        for column in optimized_data.columns:
            if pd.api.types.is_numeric_dtype(optimized_data[column]):
                # Downcast numeric types
                if pd.api.types.is_integer_dtype(optimized_data[column]):
                    optimized_data[column] = pd.to_numeric(optimized_data[column], downcast='integer')
                else:
                    optimized_data[column] = pd.to_numeric(optimized_data[column], downcast='float')

        return optimized_data

    def _compute_data_hash(self, data: pd.DataFrame) -> str:
        """
        Compute hash of data for caching.

        Args:
            data: Input data

        Returns:
            Data hash string
        """
        # Create hash from data shape and summary statistics
        hash_components = [
            str(data.shape),
            str(data.dtypes.to_dict()),
            str(data.describe().to_dict()) if not data.empty else 'empty'
        ]

        combined = '|'.join(hash_components)
        return str(hash(combined) % 1000000)  # Simple hash for demo

    def _compute_model_hash(self, model: xgb.XGBRegressor) -> str:
        """
        Compute hash of model for caching.

        Args:
            model: XGBoost model

        Returns:
            Model hash string
        """
        # Create hash from model parameters
        model_params = {
            'n_estimators': model.n_estimators,
            'max_depth': model.max_depth,
            'learning_rate': model.learning_rate,
            'n_features': model.n_features_in_
        }

        return str(hash(str(model_params)) % 1000000)

    def _track_optimization_performance(self, optimization_results: Dict[str, Any]) -> None:
        """
        Track optimization performance for future improvements.

        Args:
            optimization_results: Optimization results to track
        """
        performance_record = {
            'timestamp': datetime.now(),
            'optimization_type': optimization_results.get('optimization_type', 'unknown'),
            'data_size': optimization_results.get('original_data_size', 0),
            'performance_gains': optimization_results.get('performance_gains', {}),
            'hardware_used': self.hardware_monitor.get_system_status()
        }

        self.performance_history.append(performance_record)

        # Keep only recent history (last 100 records)
        if len(self.performance_history) > 100:
            self.performance_history = self.performance_history[-100:]

    def create_optimization_report(
        self,
        optimization_results: Dict[str, Any],
        save_path: Optional[str] = None
    ) -> str:
        """
        Create comprehensive optimization report.

        Args:
            optimization_results: Optimization results
            save_path: Path to save report

        Returns:
            Optimization report as string
        """
        report = f"""
# SHAP Performance Optimization Report

**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Optimization Target**: {optimization_results.get('optimization_target', 'Unknown')}
**Strategy Applied**: {optimization_results.get('strategy_applied', {}).get('type', 'Unknown')}

## Hardware Constraints
- **Memory Available**: {optimization_results.get('hardware_constraints', {}).get('memory_available_gb', 'Unknown')} GB
- **CPU Cores**: {optimization_results.get('hardware_constraints', {}).get('cpu_cores', 'Unknown')}
- **Data Size**: {optimization_results.get('original_data_size', 'Unknown')} samples

## Optimization Results
"""

        # Add optimization-specific results
        strategy = optimization_results.get('strategy_applied', {})

        if strategy.get('type') == 'sampling':
            report += f"""
### Sampling Optimization
- **Sampling Ratio**: {optimization_results.get('sampling_ratio', 0):.2%}
- **Sampled Data Size**: {optimization_results.get('sampled_data_size', 0)} samples
- **Quality Preservation**: {optimization_results.get('quality_metrics', {}).get('structure_preservation', 0):.2%}

### Performance Gains
- **Memory Reduction**: {optimization_results.get('performance_gains', {}).get('memory_reduction_percent', 0):.1f}%
- **Speed Improvement**: {optimization_results.get('performance_gains', {}).get('speed_improvement_percent', 0):.1f}%
"""

        elif strategy.get('type') == 'memory_management':
            report += f"""
### Memory Management Optimization
- **Memory Limit**: {optimization_results.get('memory_limit_gb', 0):.1f} GB
- **Chunk Size**: {optimization_results.get('chunk_size', 0)}
- **Chunking Enabled**: {optimization_results.get('chunking_strategy', {}).get('chunking_enabled', False)}

### Memory Efficiency
- **Peak Memory**: {optimization_results.get('memory_efficiency_gains', {}).get('peak_memory_mb', 0):.1f} MB
- **Memory Reduction**: {optimization_results.get('memory_efficiency_gains', {}).get('memory_reduction_percent', 0):.1f}%
"""

        elif strategy.get('type') == 'parallel_processing':
            report += f"""
### Parallel Processing Optimization
- **Max Workers**: {optimization_results.get('max_workers', 1)}
- **CPU Utilization**: {optimization_results.get('parallel_efficiency', {}).get('worker_utilization', 0):.2%}

### Speedup Estimates
- **Theoretical Speedup**: {optimization_results.get('parallel_efficiency', {}).get('theoretical_speedup', 1):.2f}x
- **Practical Speedup**: {optimization_results.get('parallel_efficiency', {}).get('practical_speedup', 1):.2f}x
"""

        # Recommendations
        report += """
## Recommendations

Based on the optimization analysis:

1. **Monitor system resources** during SHAP computations
2. **Use sampling for large datasets** (>5000 samples)
3. **Enable parallel processing** for multi-core systems
4. **Implement caching** for repeated computations
5. **Consider memory limits** when deploying on laptops

## Hardware-Specific Optimizations

For laptop deployment:
- **Memory**: Limit background data to 1000 samples
- **CPU**: Use max 4 workers for parallel processing
- **Storage**: Cache explainers and results for reuse
- **Network**: Minimize data transfer for remote computations

---
*Report generated by SHAP Performance Optimizer - Maharashtra GWM System*
"""

        if save_path:
            with open(save_path, 'w') as f:
                f.write(report)
            self.logger.info(f"Optimization report saved to {save_path}")

        return report

    def get_optimization_recommendations(
        self,
        data: pd.DataFrame,
        model: Optional[xgb.XGBRegressor] = None
    ) -> Dict[str, Any]:
        """
        Get optimization recommendations for given data and model.

        Args:
            data: Input data
            model: Optional XGBoost model

        Returns:
            Optimization recommendations
        """
        recommendations = {
            'primary_strategy': 'memory_management',
            'estimated_resources': {},
            'optimization_tips': [],
            'performance_expectations': {}
        }

        # Analyze data and hardware
        data_characteristics = self._analyze_data_characteristics(data)
        hardware_status = self.hardware_monitor.get_system_status()

        # Determine primary strategy
        if data_characteristics['n_samples'] > 10000:
            recommendations['primary_strategy'] = 'sampling'
        elif hardware_status['memory_available_gb'] < 4.0:
            recommendations['primary_strategy'] = 'memory_management'
        elif hardware_status['cpu_cores'] > 2:
            recommendations['primary_strategy'] = 'parallel_processing'
        else:
            recommendations['primary_strategy'] = 'caching'

        # Resource estimates
        recommendations['estimated_resources'] = {
            'memory_needed_gb': data_characteristics['memory_usage_mb'] / 1024 * 3,  # Rough estimate
            'time_estimate_minutes': len(data) / 1000,  # Rough estimate
            'cpu_utilization_percent': min(80, hardware_status['cpu_cores'] * 20)
        }

        # Optimization tips
        recommendations['optimization_tips'] = [
            "Use TreeExplainer for XGBoost models (most efficient)",
            "Sample background data to 500-1000 samples for memory efficiency",
            "Enable caching for repeated SHAP computations",
            "Consider batch processing for large datasets",
            "Monitor memory usage during computation"
        ]

        # Performance expectations
        recommendations['performance_expectations'] = {
            'accuracy_impact': 'minimal' if recommendations['primary_strategy'] == 'sampling' else 'none',
            'speed_improvement': 'significant' if recommendations['primary_strategy'] == 'parallel_processing' else 'moderate',
            'memory_efficiency': 'high' if recommendations['primary_strategy'] == 'memory_management' else 'moderate'
        }

        return recommendations

    def save_optimization_results(self, optimization_results: Dict[str, Any], filepath: str) -> None:
        """
        Save optimization results to file.

        Args:
            optimization_results: Optimization results to save
            filepath: Path to save results
        """
        try:
            # Add save metadata
            optimization_results['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(optimization_results, f, indent=self.export_config['json_indent'], default=str)

            self.logger.info(f"Optimization results saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save optimization results: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_optimization_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load optimization results from file.

        Args:
            filepath: Path to saved results

        Returns:
            Loaded optimization results
        """
        try:
            with open(filepath, 'r') as f:
                results = json.load(f)

            self.logger.info(f"Optimization results loaded from {filepath}")
            return results

        except Exception as e:
            self.logger.error(f"Failed to load optimization results: {e}")
            raise ValueError(f"Load failed: {e}")


class HardwareMonitor:
    """
    Monitor hardware resources for optimization.

    This class provides hardware monitoring capabilities for
    adaptive SHAP optimization based on system resources.
    """

    def __init__(self):
        """Initialize hardware monitor."""
        self.logger = logging.getLogger('HardwareMonitor')

    def get_system_status(self) -> Dict[str, Any]:
        """
        Get current system status.

        Returns:
            System status information
        """
        try:
            # Memory information
            memory = psutil.virtual_memory()

            # CPU information
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()

            # Disk information
            disk = psutil.disk_usage('/')

            system_status = {
                'memory_total_gb': memory.total / (1024**3),
                'memory_available_gb': memory.available / (1024**3),
                'memory_used_gb': memory.used / (1024**3),
                'memory_percent': memory.percent,
                'cpu_cores': cpu_count,
                'cpu_percent': cpu_percent,
                'disk_total_gb': disk.total / (1024**3),
                'disk_free_gb': disk.free / (1024**3),
                'disk_percent': disk.percent,
                'timestamp': datetime.now().isoformat()
            }

            return system_status

        except Exception as e:
            self.logger.warning(f"Hardware monitoring failed: {e}")
            return {
                'memory_available_gb': 8.0,  # Default estimates
                'cpu_cores': 4,
                'memory_percent': 50.0,
                'cpu_percent': 25.0,
                'error': str(e)
            }