"""
SHAP Explainer Manager for XGBoost Groundwater Models

This module provides a comprehensive SHAP explainer management system optimized
for XGBoost models in the Maharashtra groundwater monitoring system. It supports
multiple explainer types with memory-efficient configurations for laptop deployment.

Key Features:
- TreeExplainer for XGBoost models (optimized for laptop hardware)
- LinearExplainer for linear models
- DeepExplainer for neural networks
- Memory-efficient explainer configuration
- Explainer persistence and caching
- Background data management for SHAP computations
"""

import logging
import warnings
from typing import Dict, List, Optional, Union, Any, Tuple
from datetime import datetime, timedelta
import json
import pickle
import gc
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
import joblib

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager


class SHAPExplainerManager:
    """
    Comprehensive SHAP explainer management for XGBoost groundwater models.

    This class provides optimized SHAP explainer initialization, caching, and
    memory management specifically designed for laptop deployment in the
    Maharashtra groundwater monitoring system.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching explainers
        logger: Logger instance
        explainer_cache: Cache for loaded explainers
        background_data_cache: Cache for background datasets
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize SHAP explainer manager.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('SHAPExplainerManager')
        self.storage_manager = StorageManager()

        # Initialize caches
        self.explainer_cache = {}
        self.background_data_cache = {}

        # SHAP configuration for laptop optimization
        self.shap_config = {
            'memory_limit': '8GB',
            'max_background_samples': 1000,
            'cache_explainers': True,
            'optimize_for_xgboost': True,
            'tree_path_dependent': True,
            'approximate': False
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("SHAP Explainer Manager initialized with laptop-optimized configuration")

    def create_explainer(
        self,
        model: Any,
        model_type: str = 'xgboost',
        background_data: Optional[pd.DataFrame] = None,
        explainer_config: Optional[Dict] = None
    ) -> shap.Explainer:
        """
        Create SHAP explainer for the given model with optimized configuration.

        Args:
            model: Trained model to explain
            model_type: Type of model ('xgboost', 'linear', 'random_forest', 'neural_network')
            background_data: Background dataset for SHAP (uses subset of training data if None)
            explainer_config: Custom explainer configuration

        Returns:
            Configured SHAP explainer instance

        Raises:
            ValueError: If model type is not supported or model is invalid
        """
        self.logger.info(f"Creating {model_type} SHAP explainer...")

        # Merge configurations
        config = {**self.shap_config, **(explainer_config or {})}

        # Validate model
        if model is None:
            raise ValueError("Model cannot be None")

        # Prepare background data
        if background_data is None:
            background_data = self._prepare_background_data(model_type)
        elif len(background_data) > config['max_background_samples']:
            # Sample background data for memory efficiency
            background_data = background_data.sample(
                n=config['max_background_samples'],
                random_state=self.config.ml.training.random_state
            )

        # Create explainer based on model type
        if model_type.lower() == 'xgboost':
            explainer = self._create_xgboost_explainer(model, background_data, config)
        elif model_type.lower() == 'linear':
            explainer = self._create_linear_explainer(model, background_data, config)
        elif model_type.lower() == 'random_forest':
            explainer = self._create_forest_explainer(model, background_data, config)
        elif model_type.lower() == 'neural_network':
            explainer = self._create_deep_explainer(model, background_data, config)
        else:
            raise ValueError(f"Unsupported model type: {model_type}")

        # Cache explainer if enabled
        if config['cache_explainers']:
            self._cache_explainer(explainer, model_type, background_data)

        self.logger.info(f"SHAP explainer created successfully for {model_type}")
        return explainer

    def _create_xgboost_explainer(
        self,
        model: xgb.XGBRegressor,
        background_data: pd.DataFrame,
        config: Dict
    ) -> shap.TreeExplainer:
        """
        Create optimized TreeExplainer for XGBoost models.

        Args:
            model: XGBoost model
            background_data: Background dataset
            config: Explainer configuration

        Returns:
            Configured TreeExplainer
        """
        try:
            # Force garbage collection before creating explainer
            gc.collect()

            # Create TreeExplainer with memory optimization
            explainer = shap.TreeExplainer(
                model,
                background_data.values,
                feature_dependence='tree_path_dependent' if config['tree_path_dependent'] else 'independent',
                model_output='raw'
            )

            # Set memory limit if possible
            if hasattr(explainer, 'max_evals'):
                explainer.max_evals = len(background_data)

            self.logger.info("XGBoost TreeExplainer created with tree path dependence")
            return explainer

        except Exception as e:
            self.logger.error(f"Failed to create XGBoost explainer: {e}")
            # Fallback to independent tree path
            self.logger.info("Falling back to independent tree path...")
            explainer = shap.TreeExplainer(
                model,
                background_data.values,
                feature_dependence='independent',
                model_output='raw'
            )
            return explainer

    def _create_linear_explainer(
        self,
        model: Any,
        background_data: pd.DataFrame,
        config: Dict
    ) -> shap.LinearExplainer:
        """
        Create LinearExplainer for linear models.

        Args:
            model: Linear model
            background_data: Background dataset
            config: Explainer configuration

        Returns:
            Configured LinearExplainer
        """
        try:
            explainer = shap.LinearExplainer(
                model,
                background_data.values,
                feature_dependence='independent'
            )

            self.logger.info("LinearExplainer created successfully")
            return explainer

        except Exception as e:
            self.logger.error(f"Failed to create LinearExplainer: {e}")
            raise ValueError(f"Linear explainer creation failed: {e}")

    def _create_forest_explainer(
        self,
        model: RandomForestRegressor,
        background_data: pd.DataFrame,
        config: Dict
    ) -> shap.TreeExplainer:
        """
        Create TreeExplainer for Random Forest models.

        Args:
            model: Random Forest model
            background_data: Background dataset
            config: Explainer configuration

        Returns:
            Configured TreeExplainer
        """
        try:
            explainer = shap.TreeExplainer(
                model,
                background_data.values,
                feature_dependence='tree_path_dependent',
                model_output='raw'
            )

            self.logger.info("Random Forest TreeExplainer created")
            return explainer

        except Exception as e:
            self.logger.error(f"Failed to create Random Forest explainer: {e}")
            raise ValueError(f"Random Forest explainer creation failed: {e}")

    def _create_deep_explainer(
        self,
        model: Any,
        background_data: pd.DataFrame,
        config: Dict
    ) -> shap.Explainer:
        """
        Create DeepExplainer for neural networks.

        Args:
            model: Neural network model
            background_data: Background dataset
            config: Explainer configuration

        Returns:
            Configured DeepExplainer
        """
        try:
            # Sample smaller background for deep models
            sample_size = min(100, len(background_data))
            background_sample = background_data.sample(
                n=sample_size,
                random_state=self.config.ml.training.random_state
            )

            explainer = shap.DeepExplainer(
                model,
                background_sample.values
            )

            self.logger.info("DeepExplainer created with sampled background data")
            return explainer

        except Exception as e:
            self.logger.error(f"Failed to create DeepExplainer: {e}")
            raise ValueError(f"Deep explainer creation failed: {e}")

    def _prepare_background_data(self, model_type: str) -> pd.DataFrame:
        """
        Prepare background data for SHAP explanations.

        Args:
            model_type: Type of model being explained

        Returns:
            Background dataset for SHAP
        """
        # Try to load from cache first
        cache_key = f"background_data_{model_type}"
        if cache_key in self.background_data_cache:
            self.logger.info("Using cached background data")
            return self.background_data_cache[cache_key]

        # For now, create synthetic background data
        # In production, this would come from actual training data
        self.logger.warning("Using synthetic background data - consider providing real training data")

        # Create synthetic background data based on typical groundwater features
        n_samples = self.shap_config['max_background_samples']
        n_features = 50  # Typical number of features in groundwater models

        # Generate realistic feature ranges for groundwater data
        background_data = pd.DataFrame({
            'precipitation': np.random.uniform(0, 500, n_samples),  # mm
            'temperature': np.random.uniform(15, 40, n_samples),    # Celsius
            'humidity': np.random.uniform(30, 90, n_samples),       # %
            'soil_moisture': np.random.uniform(0.1, 0.8, n_samples), # m3/m3
            'evapotranspiration': np.random.uniform(0, 10, n_samples), # mm/day
            'ndvi': np.random.uniform(0.1, 0.9, n_samples),         # vegetation index
            'elevation': np.random.uniform(400, 800, n_samples),    # meters
            'slope': np.random.uniform(0, 15, n_samples),           # degrees
            'groundwater_depth': np.random.uniform(1, 50, n_samples), # meters
            'well_density': np.random.uniform(0.1, 5, n_samples),   # wells/km2
        })

        # Add additional synthetic features to reach typical count
        for i in range(10, n_features):
            background_data[f'feature_{i}'] = np.random.normal(0, 1, n_samples)

        # Cache the background data
        self.background_data_cache[cache_key] = background_data

        self.logger.info(f"Generated synthetic background data: {background_data.shape}")
        return background_data

    def _cache_explainer(
        self,
        explainer: shap.Explainer,
        model_type: str,
        background_data: pd.DataFrame
    ) -> None:
        """
        Cache explainer for reuse.

        Args:
            explainer: SHAP explainer to cache
            model_type: Type of model
            background_data: Background data used for explainer
        """
        try:
            # Create cache key based on model type and background data shape
            cache_key = f"{model_type}_{background_data.shape}_{len(background_data.columns)}"

            # Store in memory cache
            self.explainer_cache[cache_key] = {
                'explainer': explainer,
                'model_type': model_type,
                'background_shape': background_data.shape,
                'created_at': datetime.now(),
                'memory_usage': self._estimate_explainer_memory(explainer)
            }

            self.logger.info(f"Explainer cached with key: {cache_key}")

        except Exception as e:
            self.logger.warning(f"Failed to cache explainer: {e}")

    def _estimate_explainer_memory(self, explainer: shap.Explainer) -> float:
        """
        Estimate memory usage of explainer in MB.

        Args:
            explainer: SHAP explainer

        Returns:
            Estimated memory usage in MB
        """
        try:
            # This is a rough estimation - actual memory usage may vary
            if hasattr(explainer, 'model'):
                # For tree-based explainers
                memory_mb = 50  # Base memory for tree structures
            else:
                # For other explainers
                memory_mb = 100

            return memory_mb

        except Exception:
            return 100  # Default estimation

    def get_cached_explainer(
        self,
        model_type: str,
        background_shape: Tuple[int, int]
    ) -> Optional[shap.Explainer]:
        """
        Retrieve cached explainer if available.

        Args:
            model_type: Type of model
            background_shape: Shape of background data (n_samples, n_features)

        Returns:
            Cached explainer or None if not found
        """
        cache_key = f"{model_type}_{background_shape[0]}_{background_shape[1]}"

        if cache_key in self.explainer_cache:
            cached_item = self.explainer_cache[cache_key]

            # Check if cache is still valid (not too old)
            cache_age = datetime.now() - cached_item['created_at']
            if cache_age < timedelta(hours=24):  # Cache valid for 24 hours
                self.logger.info(f"Using cached explainer: {cache_key}")
                return cached_item['explainer']

        return None

    def compute_shap_values(
        self,
        explainer: shap.Explainer,
        data: pd.DataFrame,
        max_evals: Optional[int] = None,
        batch_size: Optional[int] = None
    ) -> np.ndarray:
        """
        Compute SHAP values with memory optimization.

        Args:
            explainer: SHAP explainer
            data: Data to explain
            max_evals: Maximum number of evaluations (uses config default if None)
            batch_size: Batch size for computation (uses all data if None)

        Returns:
            SHAP values array
        """
        self.logger.info(f"Computing SHAP values for {len(data)} samples...")

        # Set memory-efficient parameters
        if max_evals is None:
            max_evals = min(1000, len(data))

        # Limit data size for memory efficiency
        if len(data) > max_evals:
            data_sample = data.sample(
                n=max_evals,
                random_state=self.config.ml.training.random_state
            )
            self.logger.info(f"Sampled {len(data_sample)} instances for SHAP computation")
        else:
            data_sample = data

        try:
            # Force garbage collection before computation
            gc.collect()

            # Compute SHAP values
            if batch_size is not None:
                # Batch computation for large datasets
                shap_values = self._compute_shap_batch(
                    explainer, data_sample, batch_size
                )
            else:
                # Single computation
                shap_values = explainer.shap_values(data_sample.values)

            self.logger.info(f"SHAP values computed successfully: {shap_values.shape}")
            return shap_values

        except Exception as e:
            self.logger.error(f"SHAP computation failed: {e}")
            raise ValueError(f"SHAP computation failed: {e}")

    def _compute_shap_batch(
        self,
        explainer: shap.Explainer,
        data: pd.DataFrame,
        batch_size: int
    ) -> np.ndarray:
        """
        Compute SHAP values in batches for memory efficiency.

        Args:
            explainer: SHAP explainer
            data: Data to explain
            batch_size: Size of each batch

        Returns:
            Concatenated SHAP values
        """
        all_shap_values = []

        for i in range(0, len(data), batch_size):
            batch_data = data.iloc[i:i+batch_size]

            try:
                batch_shap = explainer.shap_values(batch_data.values)
                all_shap_values.append(batch_shap)

                # Periodic garbage collection
                if (i // batch_size) % 10 == 0:
                    gc.collect()

            except Exception as e:
                self.logger.warning(f"Batch {i//batch_size} failed: {e}")
                continue

        if not all_shap_values:
            raise ValueError("All SHAP batches failed")

        # Concatenate results
        shap_values = np.concatenate(all_shap_values, axis=0)
        return shap_values

    def save_explainer(
        self,
        explainer: shap.Explainer,
        filepath: str,
        model_type: str
    ) -> None:
        """
        Save explainer to disk for persistence.

        Args:
            explainer: SHAP explainer to save
            filepath: Path to save explainer
            model_type: Type of model for metadata
        """
        try:
            # Create save directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save explainer with metadata
            explainer_data = {
                'explainer': explainer,
                'model_type': model_type,
                'created_at': datetime.now(),
                'shap_version': shap.__version__,
                'config': self.shap_config
            }

            joblib.dump(explainer_data, filepath)
            self.logger.info(f"Explainer saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save explainer: {e}")
            raise ValueError(f"Explainer save failed: {e}")

    def load_explainer(self, filepath: str) -> Tuple[shap.Explainer, str]:
        """
        Load explainer from disk.

        Args:
            filepath: Path to saved explainer

        Returns:
            Tuple of (explainer, model_type)
        """
        try:
            explainer_data = joblib.load(filepath)

            explainer = explainer_data['explainer']
            model_type = explainer_data['model_type']

            self.logger.info(f"Explainer loaded from {filepath}")
            return explainer, model_type

        except Exception as e:
            self.logger.error(f"Failed to load explainer: {e}")
            raise ValueError(f"Explainer load failed: {e}")

    def clear_cache(self) -> None:
        """Clear explainer and background data caches."""
        self.explainer_cache.clear()
        self.background_data_cache.clear()
        gc.collect()

        self.logger.info("Explainer caches cleared")

    def get_cache_info(self) -> Dict[str, Any]:
        """
        Get information about cached explainers.

        Returns:
            Dictionary containing cache statistics
        """
        cache_info = {
            'n_explainers_cached': len(self.explainer_cache),
            'n_background_datasets': len(self.background_data_cache),
            'cache_memory_usage': sum(
                item['memory_usage'] for item in self.explainer_cache.values()
            ),
            'explainer_types': list(set(
                item['model_type'] for item in self.explainer_cache.values()
            ))
        }

        return cache_info

    def optimize_for_laptop(self, memory_limit_gb: float = 8.0) -> None:
        """
        Optimize SHAP configuration for laptop deployment.

        Args:
            memory_limit_gb: Memory limit in GB
        """
        self.shap_config.update({
            'memory_limit': f'{memory_limit_gb}GB',
            'max_background_samples': min(500, int(memory_limit_gb * 100)),
            'cache_explainers': True,
            'optimize_for_xgboost': True
        })

        self.logger.info(f"SHAP configuration optimized for {memory_limit_gb}GB laptop")

    def validate_explainer(
        self,
        explainer: shap.Explainer,
        test_data: pd.DataFrame,
        n_samples: int = 10
    ) -> Dict[str, Any]:
        """
        Validate explainer functionality with test data.

        Args:
            explainer: SHAP explainer to validate
            test_data: Test data for validation
            n_samples: Number of samples to test

        Returns:
            Validation results
        """
        try:
            # Sample test data
            if len(test_data) > n_samples:
                sample_data = test_data.sample(
                    n=n_samples,
                    random_state=self.config.ml.training.random_state
                )
            else:
                sample_data = test_data

            # Test SHAP computation
            shap_values = explainer.shap_values(sample_data.values)

            # Basic validation checks
            validation_results = {
                'shap_values_shape': shap_values.shape,
                'data_shape': sample_data.shape,
                'shape_consistency': shap_values.shape[0] == sample_data.shape[0],
                'finite_values': np.all(np.isfinite(shap_values)),
                'expected_value_available': hasattr(explainer, 'expected_value'),
                'explainer_type': type(explainer).__name__
            }

            # Check expected value if available
            if hasattr(explainer, 'expected_value'):
                validation_results['expected_value'] = float(explainer.expected_value)

            self.logger.info("Explainer validation completed successfully")
            return validation_results

        except Exception as e:
            self.logger.error(f"Explainer validation failed: {e}")
            return {
                'error': str(e),
                'validation_failed': True
            }