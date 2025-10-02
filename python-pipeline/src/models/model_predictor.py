"""
Model Predictor for Groundwater Downscaling

This module provides prediction capabilities using trained XGBoost models,
including batch prediction, real-time prediction, and uncertainty quantification.
"""

import logging
import warnings
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
from datetime import datetime, timedelta
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, mean_absolute_error
import xgboost as xgb
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from ..utils.geospatial_utils import GeospatialUtils


class ModelPredictor:
    """
    Model predictor for groundwater downscaling.

    Features:
    - Batch prediction for multiple talukas and time periods
    - Real-time prediction capabilities
    - Prediction interval generation for uncertainty
    - Spatial prediction aggregation
    - Performance monitoring and caching
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model predictor.

        Args:
            config: Prediction configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelPredictor')
        self.storage_manager = StorageManager()
        self.geospatial_utils = GeospatialUtils()

        # Model cache for performance
        self.model_cache = {}
        self.cache_size = 10

        # Prediction history for monitoring
        self.prediction_history = []

        # Performance tracking
        self.performance_metrics = {
            'total_predictions': 0,
            'cache_hits': 0,
            'avg_prediction_time': 0.0
        }

        self.logger.info("ModelPredictor initialized with configuration")

    def predict_batch(
        self,
        model_path: str,
        features: pd.DataFrame,
        taluka_ids: Optional[List[str]] = None,
        prediction_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Generate batch predictions for multiple talukas.

        Args:
            model_path: Path to trained model
            features: Feature dataframe for prediction
            taluka_ids: List of taluka IDs for spatial reference
            prediction_config: Prediction configuration options

        Returns:
            Dictionary containing predictions and metadata
        """
        self.logger.info(f"Generating batch predictions for {len(features)} samples...")

        start_time = datetime.now()

        # Default prediction config
        if prediction_config is None:
            prediction_config = {
                'include_intervals': True,
                'confidence_level': 0.95,
                'spatial_aggregation': True,
                'cache_predictions': True,
                'monitor_performance': True
            }

        # Load model
        model_artifact = self._load_model_cached(model_path)

        # Prepare features
        X_pred = self._prepare_prediction_features(features, model_artifact)

        # Generate predictions
        predictions = model_artifact['model'].predict(X_pred)

        # Generate prediction intervals if requested
        prediction_intervals = None
        if prediction_config['include_intervals']:
            prediction_intervals = self._generate_prediction_intervals(
                model_artifact, X_pred, prediction_config['confidence_level']
            )

        # Spatial aggregation if taluka information provided
        spatial_results = None
        if prediction_config['spatial_aggregation'] and taluka_ids:
            spatial_results = self._aggregate_spatial_predictions(
                predictions, taluka_ids, features
            )

        # Create prediction results
        prediction_results = {
            'predictions': predictions,
            'prediction_intervals': prediction_intervals,
            'spatial_aggregation': spatial_results,
            'metadata': {
                'model_path': model_path,
                'model_version': model_artifact['training_metadata'].get('version', 'unknown'),
                'n_samples': len(features),
                'n_features': X_pred.shape[1],
                'feature_names': X_pred.columns.tolist(),
                'prediction_timestamp': datetime.now().isoformat(),
                'confidence_level': prediction_config['confidence_level']
            }
        }

        # Update performance metrics
        if prediction_config['monitor_performance']:
            self._update_performance_metrics(start_time, len(features))

        # Cache predictions if requested
        if prediction_config['cache_predictions']:
            self._cache_predictions(prediction_results)

        self.logger.info(f"Batch prediction completed in {(datetime.now() - start_time).total_seconds():.3f}s")

        return prediction_results

    def predict_realtime(
        self,
        model_path: str,
        features: pd.DataFrame,
        taluka_id: Optional[str] = None,
        prediction_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Generate real-time predictions for single taluka or sample.

        Args:
            model_path: Path to trained model
            features: Single sample features for prediction
            taluka_id: Taluka ID for spatial reference
            prediction_config: Real-time prediction configuration

        Returns:
            Dictionary containing real-time prediction results
        """
        self.logger.info("Generating real-time prediction...")

        start_time = datetime.now()

        # Default real-time config
        if prediction_config is None:
            prediction_config = {
                'include_intervals': True,
                'confidence_level': 0.95,
                'response_time_target': 1.0,  # seconds
                'cache_prediction': True,
                'quality_checks': True
            }

        # Load model
        model_artifact = self._load_model_cached(model_path)

        # Prepare single sample features
        if len(features.shape) == 1:
            features = features.reshape(1, -1)
        X_pred = self._prepare_prediction_features(features, model_artifact)

        # Quality checks
        if prediction_config['quality_checks']:
            quality_status = self._check_prediction_quality(X_pred, model_artifact)
            if not quality_status['passed']:
                warnings.warn(f"Prediction quality check failed: {quality_status['warnings']}")

        # Generate prediction
        prediction = model_artifact['model'].predict(X_pred)[0]

        # Generate prediction intervals
        prediction_intervals = None
        if prediction_config['include_intervals']:
            intervals = self._generate_prediction_intervals(
                model_artifact, X_pred, prediction_config['confidence_level']
            )
            prediction_intervals = {
                'lower': intervals['lower'][0],
                'upper': intervals['upper'][0],
                'confidence_level': prediction_config['confidence_level']
            }

        # Create real-time response
        realtime_results = {
            'prediction': float(prediction),
            'prediction_intervals': prediction_intervals,
            'taluka_id': taluka_id,
            'metadata': {
                'model_path': model_path,
                'model_version': model_artifact['training_metadata'].get('version', 'unknown'),
                'prediction_timestamp': datetime.now().isoformat(),
                'response_time': (datetime.now() - start_time).total_seconds(),
                'quality_status': quality_status if prediction_config['quality_checks'] else None,
                'meets_response_target': (datetime.now() - start_time).total_seconds() < prediction_config['response_time_target']
            }
        }

        # Update performance metrics
        self._update_performance_metrics(start_time, 1)

        # Cache single prediction if requested
        if prediction_config['cache_prediction']:
            self._cache_predictions(realtime_results)

        self.logger.info(f"Real-time prediction completed in {(datetime.now() - start_time).total_seconds():.3f}s")

        return realtime_results

    def predict_temporal_range(
        self,
        model_path: str,
        features_df: pd.DataFrame,
        start_date: str,
        end_date: str,
        taluka_ids: Optional[List[str]] = None,
        prediction_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Generate predictions for a temporal range.

        Args:
            model_path: Path to trained model
            features_df: Features dataframe with temporal information
            start_date: Start date for prediction range
            end_date: End date for prediction range
            taluka_ids: List of taluka IDs
            prediction_config: Temporal prediction configuration

        Returns:
            Dictionary containing temporal prediction results
        """
        self.logger.info(f"Generating temporal predictions from {start_date} to {end_date}...")

        # Default temporal config
        if prediction_config is None:
            prediction_config = {
                'include_intervals': True,
                'confidence_level': 0.95,
                'temporal_aggregation': 'monthly',
                'output_format': 'long',
                'cache_results': True
            }

        # Filter features by date range
        features_filtered = self._filter_temporal_features(
            features_df, start_date, end_date
        )

        if features_filtered.empty:
            raise ValueError(f"No features found for date range {start_date} to {end_date}")

        # Generate batch predictions
        batch_results = self.predict_batch(
            model_path, features_filtered, taluka_ids, prediction_config
        )

        # Apply temporal aggregation if requested
        temporal_results = None
        if prediction_config['temporal_aggregation'] != 'none':
            temporal_results = self._aggregate_temporal_predictions(
                batch_results, features_filtered, prediction_config['temporal_aggregation']
            )

        # Format output
        if prediction_config['output_format'] == 'wide':
            formatted_results = self._format_wide_output(batch_results, features_filtered)
        else:
            formatted_results = self._format_long_output(batch_results, features_filtered)

        results = {
            'temporal_predictions': formatted_results,
            'temporal_aggregation': temporal_results,
            'date_range': {
                'start_date': start_date,
                'end_date': end_date,
                'n_periods': len(features_filtered)
            },
            'metadata': batch_results['metadata']
        }

        return results

    def predict_spatial_ensemble(
        self,
        model_paths: List[str],
        features: pd.DataFrame,
        weights: Optional[List[float]] = None,
        taluka_ids: Optional[List[str]] = None,
        prediction_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Generate ensemble predictions using multiple models.

        Args:
            model_paths: List of model paths for ensemble
            features: Feature dataframe for prediction
            weights: Model weights for ensemble (equal weights if None)
            taluka_ids: List of taluka IDs
            prediction_config: Ensemble prediction configuration

        Returns:
            Dictionary containing ensemble prediction results
        """
        self.logger.info(f"Generating ensemble predictions using {len(model_paths)} models...")

        # Default ensemble config
        if prediction_config is None:
            prediction_config = {
                'include_intervals': True,
                'confidence_level': 0.95,
                'combination_method': 'weighted_average',
                'uncertainty_aggregation': 'model_variance'
            }

        # Set default weights
        if weights is None:
            weights = [1.0 / len(model_paths)] * len(model_paths)
        elif len(weights) != len(model_paths):
            raise ValueError("Number of weights must match number of models")

        # Normalize weights
        weights = np.array(weights) / np.sum(weights)

        # Generate predictions from each model
        model_predictions = []
        model_intervals = []

        for model_path in model_paths:
            # Load model
            model_artifact = self._load_model_cached(model_path)

            # Prepare features
            X_pred = self._prepare_prediction_features(features, model_artifact)

            # Generate prediction
            pred = model_artifact['model'].predict(X_pred)
            model_predictions.append(pred)

            # Generate prediction intervals if requested
            if prediction_config['include_intervals']:
                intervals = self._generate_prediction_intervals(
                    model_artifact, X_pred, prediction_config['confidence_level']
                )
                model_intervals.append(intervals)

        # Combine predictions
        if prediction_config['combination_method'] == 'weighted_average':
            ensemble_predictions = np.average(model_predictions, axis=0, weights=weights)
        elif prediction_config['combination_method'] == 'median':
            ensemble_predictions = np.median(model_predictions, axis=0)
        elif prediction_config['combination_method'] == 'robust_average':
            # Remove outliers and average
            pred_array = np.array(model_predictions)
            median_pred = np.median(pred_array, axis=0)
            mad_pred = np.median(np.abs(pred_array - median_pred), axis=0)
            # Keep predictions within 2 MAD of median
            valid_mask = np.abs(pred_array - median_pred) <= 2 * mad_pred
            ensemble_predictions = np.mean(np.where(valid_mask, pred_array, median_pred), axis=0)
        else:
            raise ValueError(f"Unknown combination method: {prediction_config['combination_method']}")

        # Combine prediction intervals
        ensemble_intervals = None
        if prediction_config['include_intervals']:
            ensemble_intervals = self._combine_prediction_intervals(
                model_intervals, weights, prediction_config['uncertainty_aggregation']
            )

        # Calculate ensemble uncertainty
        pred_array = np.array(model_predictions)
        ensemble_uncertainty = np.var(pred_array, axis=0)

        results = {
            'ensemble_predictions': ensemble_predictions,
            'ensemble_intervals': ensemble_intervals,
            'model_predictions': model_predictions,
            'model_weights': weights,
            'ensemble_uncertainty': ensemble_uncertainty,
            'metadata': {
                'n_models': len(model_paths),
                'combination_method': prediction_config['combination_method'],
                'model_paths': model_paths,
                'prediction_timestamp': datetime.now().isoformat()
            }
        }

        return results

    def _load_model_cached(self, model_path: str) -> Dict[str, Any]:
        """Load model with caching for performance."""
        if model_path in self.model_cache:
            self.performance_metrics['cache_hits'] += 1
            self.logger.debug(f"Model cache hit for {model_path}")
            return self.model_cache[model_path]

        # Load model from disk
        try:
            with open(model_path, 'rb') as f:
                model_artifact = pickle.load(f)

            # Add to cache
            if len(self.model_cache) >= self.cache_size:
                # Remove oldest entry (simple FIFO)
                oldest_key = next(iter(self.model_cache))
                del self.model_cache[oldest_key]

            self.model_cache[model_path] = model_artifact
            self.logger.debug(f"Model loaded and cached: {model_path}")

            return model_artifact

        except Exception as e:
            raise ValueError(f"Failed to load model from {model_path}: {e}")

    def _prepare_prediction_features(self, features: pd.DataFrame, model_artifact: Dict[str, Any]) -> pd.DataFrame:
        """Prepare features for prediction using model scaler."""
        # Get scaler from model artifact
        scaler = model_artifact.get('scaler')
        if scaler is None:
            self.logger.warning("No scaler found in model artifact, using raw features")
            return features

        # Get expected feature names
        expected_features = model_artifact.get('feature_names', features.columns.tolist())

        # Align features with expected columns
        X_pred = features.reindex(columns=expected_features, fill_value=0)

        # Handle missing values
        X_pred = X_pred.fillna(X_pred.mean())

        # Scale features
        try:
            X_pred_scaled = pd.DataFrame(
                scaler.transform(X_pred),
                columns=X_pred.columns,
                index=X_pred.index
            )
            return X_pred_scaled
        except Exception as e:
            self.logger.warning(f"Feature scaling failed: {e}, using unscaled features")
            return X_pred

    def _generate_prediction_intervals(
        self,
        model_artifact: Dict[str, Any],
        X_pred: pd.DataFrame,
        confidence_level: float = 0.95
    ) -> Dict[str, np.ndarray]:
        """Generate prediction intervals for predictions."""
        model = model_artifact['model']

        # Get predictions
        predictions = model.predict(X_pred)

        # Calculate residuals from training (if available)
        training_metadata = model_artifact.get('training_metadata', {})
        residual_std = training_metadata.get('residual_std')

        if residual_std is None:
            # Estimate from model predictions (simplified)
            # In practice, this would use proper calibration data
            residual_std = 0.1 * np.std(predictions)  # Rough estimate

        # Calculate z-score for confidence level
        from scipy.stats import norm
        z_score = norm.ppf((1 + confidence_level) / 2)

        # Prediction intervals
        margin = z_score * residual_std
        lower = predictions - margin
        upper = predictions + margin

        return {
            'lower': lower,
            'upper': upper,
            'margin': margin,
            'confidence_level': confidence_level,
            'method': 'residual_based'
        }

    def _aggregate_spatial_predictions(
        self,
        predictions: np.ndarray,
        taluka_ids: List[str],
        features: pd.DataFrame
    ) -> Dict[str, Any]:
        """Aggregate predictions spatially by taluka."""
        # Create results dataframe
        results_df = pd.DataFrame({
            'taluka_id': taluka_ids,
            'prediction': predictions
        })

        # Group by taluka and calculate statistics
        spatial_stats = results_df.groupby('taluka_id').agg({
            'prediction': ['mean', 'std', 'min', 'max', 'count']
        }).round(4)

        # Flatten column names
        spatial_stats.columns = ['_'.join(col).strip() for col in spatial_stats.columns.values]

        return {
            'taluka_statistics': spatial_stats.to_dict(),
            'overall_statistics': {
                'mean_prediction': float(np.mean(predictions)),
                'std_prediction': float(np.std(predictions)),
                'min_prediction': float(np.min(predictions)),
                'max_prediction': float(np.max(predictions)),
                'n_talukas': len(taluka_ids)
            }
        }

    def _aggregate_temporal_predictions(
        self,
        batch_results: Dict[str, Any],
        features: pd.DataFrame,
        aggregation_method: str = 'monthly'
    ) -> Dict[str, Any]:
        """Aggregate predictions temporally."""
        predictions = batch_results['predictions']

        # Add predictions to features for grouping
        features_with_pred = features.copy()
        features_with_pred['prediction'] = predictions

        # Extract temporal information
        if 'date' in features_with_pred.columns:
            date_col = 'date'
        elif hasattr(features_with_pred.index, 'name') and 'date' in str(features_with_pred.index.name).lower():
            date_col = features_with_pred.index.name
        else:
            # Assume index is datetime
            features_with_pred['date'] = features_with_pred.index
            date_col = 'date'

        # Ensure date column is datetime
        if not pd.api.types.is_datetime64_any_dtype(features_with_pred[date_col]):
            features_with_pred[date_col] = pd.to_datetime(features_with_pred[date_col])

        # Temporal aggregation
        if aggregation_method == 'monthly':
            features_with_pred['month'] = features_with_pred[date_col].dt.to_period('M')
            groupby_col = 'month'
        elif aggregation_method == 'quarterly':
            features_with_pred['quarter'] = features_with_pred[date_col].dt.to_period('Q')
            groupby_col = 'quarter'
        elif aggregation_method == 'yearly':
            features_with_pred['year'] = features_with_pred[date_col].dt.to_period('Y')
            groupby_col = 'year'
        else:
            raise ValueError(f"Unknown aggregation method: {aggregation_method}")

        # Calculate temporal statistics
        temporal_stats = features_with_pred.groupby(groupby_col).agg({
            'prediction': ['mean', 'std', 'min', 'max', 'count']
        }).round(4)

        # Flatten column names
        temporal_stats.columns = ['_'.join(col).strip() for col in temporal_stats.columns.values]

        return {
            'temporal_statistics': temporal_stats.to_dict(),
            'aggregation_method': aggregation_method,
            'n_periods': len(temporal_stats)
        }

    def _filter_temporal_features(
        self,
        features_df: pd.DataFrame,
        start_date: str,
        end_date: str
    ) -> pd.DataFrame:
        """Filter features by temporal range."""
        # Identify date column
        date_columns = ['date', 'timestamp', 'time', 'period']
        date_col = None

        for col in date_columns:
            if col in features_df.columns:
                date_col = col
                break

        if date_col is None:
            # Check if index is datetime
            if isinstance(features_df.index, pd.DatetimeIndex):
                features_filtered = features_df[
                    (features_df.index >= start_date) &
                    (features_df.index <= end_date)
                ]
                return features_filtered
            else:
                raise ValueError("No date column found for temporal filtering")

        # Ensure date column is datetime
        if not pd.api.types.is_datetime64_any_dtype(features_df[date_col]):
            features_df[date_col] = pd.to_datetime(features_df[date_col])

        # Filter by date range
        mask = (features_df[date_col] >= start_date) & (features_df[date_col] <= end_date)
        features_filtered = features_df[mask].copy()

        return features_filtered

    def _check_prediction_quality(self, features: pd.DataFrame, model_artifact: Dict[str, Any]) -> Dict[str, Any]:
        """Check quality of prediction features."""
        quality_checks = {
            'passed': True,
            'warnings': [],
            'feature_range_check': True,
            'missing_value_check': True,
            'outlier_check': True
        }

        # Check for missing values
        missing_count = features.isnull().sum().sum()
        if missing_count > 0:
            quality_checks['passed'] = False
            quality_checks['warnings'].append(f"Features contain {missing_count} missing values")
            quality_checks['missing_value_check'] = False

        # Check for infinite values
        inf_count = np.isinf(features.values).sum()
        if inf_count > 0:
            quality_checks['passed'] = False
            quality_checks['warnings'].append(f"Features contain {inf_count} infinite values")

        # Check feature ranges (simplified)
        feature_ranges = {}
        for col in features.columns:
            col_range = features[col].max() - features[col].min()
            if col_range == 0:
                quality_checks['warnings'].append(f"Feature {col} has zero variance")
                quality_checks['feature_range_check'] = False

        return quality_checks

    def _combine_prediction_intervals(
        self,
        model_intervals: List[Dict[str, np.ndarray]],
        weights: np.ndarray,
        uncertainty_method: str = 'model_variance'
    ) -> Dict[str, np.ndarray]:
        """Combine prediction intervals from multiple models."""
        # Extract interval bounds
        lower_bounds = np.array([interval['lower'] for interval in model_intervals])
        upper_bounds = np.array([interval['upper'] for interval in model_intervals])

        if uncertainty_method == 'model_variance':
            # Weighted combination considering model uncertainty
            ensemble_lower = np.average(lower_bounds, axis=0, weights=weights)
            ensemble_upper = np.average(upper_bounds, axis=0, weights=weights)

        elif uncertainty_method == 'conservative':
            # Conservative approach: widest intervals
            ensemble_lower = np.min(lower_bounds, axis=0)
            ensemble_upper = np.max(upper_bounds, axis=0)

        elif uncertainty_method == 'robust':
            # Robust approach: median with MAD
            lower_median = np.median(lower_bounds, axis=0)
            upper_median = np.median(upper_bounds, axis=0)

            lower_mad = np.median(np.abs(lower_bounds - lower_median), axis=0)
            upper_mad = np.median(np.abs(upper_bounds - upper_median), axis=0)

            # Use 2 MAD as bounds
            ensemble_lower = lower_median - 2 * lower_mad
            ensemble_upper = upper_median + 2 * upper_mad

        else:
            raise ValueError(f"Unknown uncertainty aggregation method: {uncertainty_method}")

        return {
            'lower': ensemble_lower,
            'upper': ensemble_upper,
            'method': uncertainty_method
        }

    def _format_wide_output(self, batch_results: Dict[str, Any], features: pd.DataFrame) -> pd.DataFrame:
        """Format predictions in wide format."""
        # Create output dataframe
        output_df = features.copy()
        output_df['prediction'] = batch_results['predictions']

        if batch_results['prediction_intervals']:
            output_df['prediction_lower'] = batch_results['prediction_intervals']['lower']
            output_df['prediction_upper'] = batch_results['prediction_intervals']['upper']

        return output_df

    def _format_long_output(self, batch_results: Dict[str, Any], features: pd.DataFrame) -> pd.DataFrame:
        """Format predictions in long format."""
        # Create long format dataframe
        records = []

        for i, (_, row) in enumerate(features.iterrows()):
            record = row.to_dict()
            record['prediction'] = batch_results['predictions'][i]

            if batch_results['prediction_intervals']:
                record['prediction_lower'] = batch_results['prediction_intervals']['lower'][i]
                record['prediction_upper'] = batch_results['prediction_intervals']['upper'][i]

            records.append(record)

        return pd.DataFrame(records)

    def _update_performance_metrics(self, start_time: datetime, n_samples: int) -> None:
        """Update prediction performance metrics."""
        prediction_time = (datetime.now() - start_time).total_seconds()

        self.performance_metrics['total_predictions'] += n_samples

        # Update average prediction time (exponential moving average)
        alpha = 0.1  # Smoothing factor
        self.performance_metrics['avg_prediction_time'] = (
            alpha * prediction_time +
            (1 - alpha) * self.performance_metrics['avg_prediction_time']
        )

    def _cache_predictions(self, predictions: Dict[str, Any]) -> None:
        """Cache prediction results for potential reuse."""
        # Simple cache implementation (in production, use Redis or similar)
        cache_key = f"pred_{hash(str(predictions))}"

        # Keep only recent predictions (simple LRU)
        if len(self.prediction_history) >= 100:
            self.prediction_history = self.prediction_history[-50:]

        self.prediction_history.append({
            'timestamp': datetime.now().isoformat(),
            'predictions': predictions,
            'cache_key': cache_key
        })

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics."""
        return self.performance_metrics.copy()

    def clear_cache(self) -> None:
        """Clear model and prediction caches."""
        self.model_cache.clear()
        self.prediction_history.clear()
        self.logger.info("Caches cleared")

    def save_prediction_results(self, results: Dict[str, Any], filepath: str) -> None:
        """Save prediction results to file."""
        # Add metadata
        results['saved_timestamp'] = datetime.now().isoformat()
        results['performance_metrics'] = self.get_performance_metrics()

        # Save to file
        with open(filepath, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        self.logger.info(f"Prediction results saved to {filepath}")

    def load_prediction_results(self, filepath: str) -> Dict[str, Any]:
        """Load prediction results from file."""
        with open(filepath, 'r') as f:
            results = json.load(f)

        self.logger.info(f"Prediction results loaded from {filepath}")
        return results