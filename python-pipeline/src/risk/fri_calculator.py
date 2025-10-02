"""
FRI Calculator for Farmer Risk Index (FRI) computation.

This module provides the main FRI computation logic, orchestrating all components
including anomaly processing, weight management, temporal smoothing, and risk combination.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
from datetime import datetime, timedelta
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

from .anomaly_processor import AnomalyProcessor, NormalizationConfig, AnomalyResult
from .weight_manager import WeightManager, WeightConfig
from .temporal_smoother import TemporalSmoother, SmoothingConfig, SmoothingResult
from .fri_combiner import FRICombiner, CombinationConfig, CombinationResult

@dataclass
class FRICalculationConfig:
    """Configuration for FRI calculation."""
    # Default weights for risk factors
    default_weights: Dict[str, float] = None

    # Processing options
    normalization_method: str = 'z_score'
    smoothing_window: int = 3
    combination_method: str = 'weighted_average'

    # Data handling
    handle_missing_data: bool = True
    missing_data_threshold: float = 0.5

    # Output options
    include_components: bool = True
    include_uncertainty: bool = True
    include_metadata: bool = True

    # Performance options
    parallel_processing: bool = False
    cache_intermediate: bool = True

    def __post_init__(self):
        if self.default_weights is None:
            self.default_weights = {
                'groundwater': 0.4,
                'rainfall': 0.3,
                'ndvi': 0.2,
                'soil_moisture': 0.1
            }

@dataclass
class FRICalculationResult:
    """Result container for FRI calculation."""
    fri_scores: pd.DataFrame
    risk_categories: pd.DataFrame
    component_scores: Dict[str, pd.DataFrame]
    metadata: Dict
    computation_time: float
    warnings: List[str]

class FRICalculator:
    """
    Main calculator for Farmer Risk Index (FRI) computation.

    Orchestrates the complete FRI computation pipeline including data preprocessing,
    anomaly normalization, temporal smoothing, weight application, and risk combination.
    """

    def __init__(self, config: Optional[FRICalculationConfig] = None):
        """
        Initialize the FRI Calculator.

        Args:
            config: FRI calculation configuration
        """
        self.config = config or FRICalculationConfig()
        self.logger = logging.getLogger(__name__)

        # Initialize component processors
        self.anomaly_processor = AnomalyProcessor(
            NormalizationConfig(method=self.config.normalization_method)
        )
        self.weight_manager = WeightManager(
            WeightConfig(default_weights=self.config.default_weights)
        )
        self.temporal_smoother = TemporalSmoother(
            SmoothingConfig(rolling_window=self.config.smoothing_window)
        )
        self.fri_combiner = FRICombiner(
            CombinationConfig(method=self.config.combination_method)
        )

        # Cache for intermediate results
        self._cache = {}

    def calculate_fri(self, input_data: pd.DataFrame,
                     temporal_col: str = 'date',
                     spatial_col: str = 'taluka_id',
                     risk_factor_cols: Optional[List[str]] = None,
                     custom_weights: Optional[Dict[str, float]] = None) -> FRICalculationResult:
        """
        Calculate FRI scores for input data.

        Args:
            input_data: DataFrame with raw anomaly data
            temporal_col: Name of temporal column
            spatial_col: Name of spatial column
            risk_factor_cols: Columns containing risk factor data
            custom_weights: Custom weights (if None, use defaults)

        Returns:
            FRICalculationResult with complete FRI computation
        """
        start_time = datetime.now()
        self.logger.info("Starting FRI calculation")

        warnings_list = []

        try:
            # Step 1: Identify risk factor columns
            if risk_factor_cols is None:
                risk_factor_cols = [col for col in input_data.columns
                                  if col not in [temporal_col, spatial_col]]

            self.logger.info(f"Processing {len(risk_factor_cols)} risk factors: {risk_factor_cols}")

            # Step 2: Set weights
            if custom_weights:
                self.weight_manager.set_weights(custom_weights)
            weights = self.weight_manager.get_weights()

            # Step 3: Normalize anomalies
            cache_key = f"normalized_{hash(str(input_data.values.tobytes()))}"
            if self.config.cache_intermediate and cache_key in self._cache:
                normalized_result = self._cache[cache_key]
                self.logger.info("Using cached normalized data")
            else:
                normalized_result = self.anomaly_processor.normalize_anomalies(
                    input_data, temporal_col, spatial_col, risk_factor_cols
                )
                if self.config.cache_intermediate:
                    self._cache[cache_key] = normalized_result

            # Check for missing data warnings
            missing_info = normalized_result.missing_data_info
            for factor, missing_count in missing_info.items():
                if missing_count > 0:
                    warnings_list.append(f"Missing data in {factor}: {missing_count} values")

            # Step 4: Apply temporal smoothing
            smoothed_data = self.temporal_smoother.smooth_time_series(
                normalized_result.normalized_values,
                temporal_col, risk_factor_cols
            )

            # Step 5: Combine risk factors
            combination_result = self.fri_combiner.combine_risk_factors(
                smoothed_data.smoothed_data, weights, temporal_col, spatial_col
            )

            # Step 6: Generate component scores if requested
            component_scores = {}
            if self.config.include_components:
                component_scores = self._generate_component_scores(
                    normalized_result, smoothed_data, combination_result, risk_factor_cols
                )

            # Step 7: Calculate risk categories (placeholder for now)
            risk_categories = pd.DataFrame(index=combination_result.combined_scores.index)

            # Step 8: Generate metadata
            metadata = {}
            if self.config.include_metadata:
                metadata = self._generate_metadata(
                    input_data, weights, normalized_result,
                    smoothed_data, combination_result, warnings_list
                )

            computation_time = (datetime.now() - start_time).total_seconds()

            self.logger.info(f"FRI calculation completed in {computation_time:.2f} seconds")

            return FRICalculationResult(
                fri_scores=combination_result.combined_scores,
                risk_categories=risk_categories,
                component_scores=component_scores,
                metadata=metadata,
                computation_time=computation_time,
                warnings=warnings_list
            )

        except Exception as e:
            self.logger.error(f"Error in FRI calculation: {e}")
            raise

    def _generate_component_scores(self, normalized_result: AnomalyResult,
                                 smoothed_result: SmoothingResult,
                                 combination_result: CombinationResult,
                                 risk_factor_cols: List[str]) -> Dict[str, pd.DataFrame]:
        """Generate component scores for analysis."""
        component_scores = {
            'normalized_anomalies': normalized_result.normalized_values[risk_factor_cols].copy(),
            'smoothed_scores': smoothed_result.smoothed_data[risk_factor_cols].copy(),
            'factor_contributions': combination_result.factor_contributions.copy()
        }

        if combination_result.uncertainty_bounds is not None:
            component_scores['uncertainty_bounds'] = combination_result.uncertainty_bounds.copy()

        return component_scores

    def _generate_metadata(self, input_data: pd.DataFrame, weights: Dict[str, float],
                          normalized_result: AnomalyResult, smoothed_result: SmoothingResult,
                          combination_result: CombinationResult, warnings: List[str]) -> Dict:
        """Generate comprehensive metadata for the calculation."""
        metadata = {
            'calculation_timestamp': datetime.now().isoformat(),
            'input_data_shape': input_data.shape,
            'risk_factors_processed': list(weights.keys()),
            'weights_used': weights.copy(),
            'normalization_method': self.config.normalization_method,
            'smoothing_window': self.config.smoothing_window,
            'combination_method': self.config.combination_method,
            'normalization_stats': normalized_result.original_stats,
            'smoothing_summary': self.temporal_smoother.get_smoothing_summary(),
            'combination_summary': self.fri_combiner.get_combination_summary(),
            'warnings': warnings.copy(),
            'computation_config': {
                'handle_missing_data': self.config.handle_missing_data,
                'missing_data_threshold': self.config.missing_data_threshold,
                'include_components': self.config.include_components,
                'include_uncertainty': self.config.include_uncertainty
            }
        }

        return metadata

    def calculate_fri_batch(self, input_datasets: Dict[str, pd.DataFrame],
                          temporal_col: str = 'date',
                          spatial_col: str = 'taluka_id',
                          batch_weights: Optional[Dict[str, Dict[str, float]]] = None) -> Dict[str, FRICalculationResult]:
        """
        Calculate FRI for multiple datasets in batch.

        Args:
            input_datasets: Dictionary of dataset names to DataFrames
            temporal_col: Name of temporal column
            spatial_col: Name of spatial column
            batch_weights: Custom weights for each dataset

        Returns:
            Dictionary of dataset names to FRICalculationResult
        """
        results = {}

        for dataset_name, dataset in input_datasets.items():
            self.logger.info(f"Processing dataset: {dataset_name}")

            # Use custom weights if provided, otherwise use defaults
            weights = None
            if batch_weights and dataset_name in batch_weights:
                weights = batch_weights[dataset_name]

            try:
                result = self.calculate_fri(
                    dataset, temporal_col, spatial_col, None, weights
                )
                results[dataset_name] = result
            except Exception as e:
                self.logger.error(f"Error processing dataset {dataset_name}: {e}")
                # Create error result
                error_result = FRICalculationResult(
                    fri_scores=pd.DataFrame(),
                    risk_categories=pd.DataFrame(),
                    component_scores={},
                    metadata={'error': str(e)},
                    computation_time=0.0,
                    warnings=[f"Failed to process {dataset_name}: {e}"]
                )
                results[dataset_name] = error_result

        return results

    def optimize_weights(self, validation_data: pd.DataFrame,
                        target_variable: str,
                        optimization_method: str = 'correlation') -> Dict[str, float]:
        """
        Optimize weights using validation data.

        Args:
            validation_data: DataFrame with validation data
            target_variable: Name of target variable for optimization
            optimization_method: Method for weight optimization

        Returns:
            Optimized weights dictionary
        """
        self.logger.info(f"Optimizing weights using {optimization_method} method")

        if optimization_method == 'correlation':
            return self._optimize_weights_correlation(validation_data, target_variable)
        else:
            self.logger.warning(f"Unknown optimization method: {optimization_method}")
            return self.config.default_weights.copy()

    def _optimize_weights_correlation(self, validation_data: pd.DataFrame,
                                    target_variable: str) -> Dict[str, float]:
        """Optimize weights based on correlation with target variable."""
        # Simple correlation-based optimization
        optimized_weights = {}

        risk_factors = [col for col in validation_data.columns
                       if col != target_variable and col != 'date' and col != 'taluka_id']

        for factor in risk_factors:
            if factor in validation_data.columns and target_variable in validation_data.columns:
                # Calculate correlation between factor and target
                correlation = abs(validation_data[factor].corr(validation_data[target_variable]))
                optimized_weights[factor] = correlation

        # Normalize weights
        total = sum(optimized_weights.values())
        if total > 0:
            optimized_weights = {k: v/total for k, v in optimized_weights.items()}

        return optimized_weights

    def sensitivity_analysis(self, input_data: pd.DataFrame,
                           parameter_ranges: Dict[str, List[float]] = None) -> Dict[str, List[float]]:
        """
        Perform sensitivity analysis on FRI calculation parameters.

        Args:
            input_data: Input data for sensitivity analysis
            parameter_ranges: Ranges for parameters to test

        Returns:
            Dictionary of sensitivity results
        """
        if parameter_ranges is None:
            parameter_ranges = {
                'smoothing_window': [1, 3, 6, 12],
                'normalization_method': ['z_score', 'min_max', 'robust']
            }

        sensitivity_results = {}

        # Test different smoothing windows
        if 'smoothing_window' in parameter_ranges:
            smoothing_results = []
            for window in parameter_ranges['smoothing_window']:
                # Create calculator with different smoothing window
                config = FRICalculationConfig(smoothing_window=window)
                calculator = FRICalculator(config)

                result = calculator.calculate_fri(input_data)
                smoothing_results.append(result.fri_scores['fri_score'].std())

            sensitivity_results['smoothing_window'] = smoothing_results

        # Test different normalization methods
        if 'normalization_method' in parameter_ranges:
            normalization_results = []
            for method in parameter_ranges['normalization_method']:
                config = FRICalculationConfig(normalization_method=method)
                calculator = FRICalculator(config)

                result = calculator.calculate_fri(input_data)
                normalization_results.append(result.fri_scores['fri_score'].std())

            sensitivity_results['normalization_method'] = normalization_results

        return sensitivity_results

    def clear_cache(self) -> None:
        """Clear intermediate result cache."""
        self._cache.clear()
        self.logger.info("Cache cleared")

    def get_calculation_summary(self) -> Dict:
        """Get summary of calculator configuration and state."""
        return {
            'config': {
                'normalization_method': self.config.normalization_method,
                'smoothing_window': self.config.smoothing_window,
                'combination_method': self.config.combination_method,
                'default_weights': self.config.default_weights,
                'handle_missing_data': self.config.handle_missing_data
            },
            'component_status': {
                'anomaly_processor': 'ready',
                'weight_manager': 'ready',
                'temporal_smoother': 'ready',
                'fri_combiner': 'ready'
            },
            'cache_size': len(self._cache),
            'initialized': True
        }