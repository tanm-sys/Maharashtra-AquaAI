"""
FRI Combiner for Farmer Risk Index (FRI) computation.

This module combines multiple risk factors into composite scores using various
ensemble methods and handles missing data scenarios with fallback strategies.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
from scipy import stats
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

@dataclass
class CombinationConfig:
    """Configuration for FRI combination strategies."""
    method: str = 'weighted_average'  # 'weighted_average', 'geometric_mean', 'harmonic_mean', 'ensemble'
    fallback_method: str = 'drop'  # 'drop', 'zero', 'mean', 'interpolate'
    missing_data_threshold: float = 0.5  # Maximum fraction of missing data allowed
    ensemble_methods: List[str] = None  # Methods for ensemble combination
    robustness_iterations: int = 100  # Number of bootstrap iterations for robustness
    uncertainty_quantification: bool = True

@dataclass
class CombinationResult:
    """Result container for FRI combination operations."""
    combined_scores: pd.DataFrame
    factor_contributions: pd.DataFrame
    missing_data_handling: Dict[str, str]
    uncertainty_bounds: Optional[pd.DataFrame]
    ensemble_weights: Dict[str, float]

class FRICombiner:
    """
    Combiner for multiple risk factors in FRI computation.

    Combines normalized risk factors using various methods including weighted averages,
    ensemble techniques, and robust aggregation strategies for reliable risk assessment.
    """

    def __init__(self, config: Optional[CombinationConfig] = None):
        """
        Initialize the FRI Combiner.

        Args:
            config: Combination configuration parameters
        """
        self.config = config or CombinationConfig()
        if self.config.ensemble_methods is None:
            self.config.ensemble_methods = ['weighted_average', 'geometric_mean', 'harmonic_mean']

        self.logger = logging.getLogger(__name__)
        self._factor_history = []

    def combine_risk_factors(self, risk_data: pd.DataFrame,
                           weights: Dict[str, float],
                           temporal_col: str = 'date',
                           spatial_col: str = 'taluka_id',
                           method: Optional[str] = None) -> CombinationResult:
        """
        Combine multiple risk factors into composite FRI scores.

        Args:
            risk_data: DataFrame with normalized risk factor scores
            weights: Dictionary of weights for each risk factor
            temporal_col: Name of temporal column
            spatial_col: Name of spatial column
            method: Combination method (if None, use config default)

        Returns:
            CombinationResult with combined scores and metadata
        """
        self.logger.info(f"Combining risk factors using {method or self.config.method} method")

        # Validate input data
        if risk_data.empty:
            raise ValueError("Empty risk data provided")

        # Identify risk factor columns
        factor_cols = [col for col in risk_data.columns
                      if col not in [temporal_col, spatial_col]]

        if not factor_cols:
            raise ValueError("No risk factor columns identified")

        # Validate weights
        available_factors = [col for col in factor_cols if col in weights]
        if not available_factors:
            raise ValueError("No valid weights for available risk factors")

        # Handle missing data
        cleaned_data, missing_handling = self._handle_missing_risk_data(
            risk_data.copy(), factor_cols, available_factors)

        # Combine factors using specified method
        combination_method = method or self.config.method

        if combination_method == 'weighted_average':
            combined_scores = self._weighted_average_combine(cleaned_data, weights, available_factors)
        elif combination_method == 'geometric_mean':
            combined_scores = self._geometric_mean_combine(cleaned_data, weights, available_factors)
        elif combination_method == 'harmonic_mean':
            combined_scores = self._harmonic_mean_combine(cleaned_data, weights, available_factors)
        elif combination_method == 'ensemble':
            combined_scores = self._ensemble_combine(cleaned_data, weights, available_factors)
        else:
            raise ValueError(f"Unknown combination method: {combination_method}")

        # Calculate factor contributions
        factor_contributions = self._calculate_factor_contributions(
            cleaned_data, weights, available_factors)

        # Calculate uncertainty bounds if requested
        uncertainty_bounds = None
        if self.config.uncertainty_quantification:
            uncertainty_bounds = self._calculate_uncertainty_bounds(
                cleaned_data, weights, available_factors)

        # Store ensemble weights for ensemble method
        ensemble_weights = {}
        if combination_method == 'ensemble':
            ensemble_weights = self._calculate_ensemble_weights(
                cleaned_data, weights, available_factors)

        return CombinationResult(
            combined_scores=combined_scores,
            factor_contributions=factor_contributions,
            missing_data_handling=missing_handling,
            uncertainty_bounds=uncertainty_bounds,
            ensemble_weights=ensemble_weights
        )

    def _handle_missing_risk_data(self, data: pd.DataFrame, factor_cols: List[str],
                                available_factors: List[str]) -> Tuple[pd.DataFrame, Dict[str, str]]:
        """Handle missing data in risk factors."""
        cleaned_data = data.copy()
        missing_handling = {}

        for col in factor_cols:
            missing_count = data[col].isna().sum()
            total_count = len(data)

            if missing_count == 0:
                missing_handling[col] = 'complete'
                continue

            missing_fraction = missing_count / total_count

            if missing_fraction > self.config.missing_data_threshold:
                if col in available_factors:
                    self.logger.warning(f"High missing data fraction for {col}: {missing_fraction:.2%}")

            # Apply fallback method
            if self.config.fallback_method == 'drop':
                cleaned_data = cleaned_data.dropna(subset=[col])
                missing_handling[col] = 'dropped'
            elif self.config.fallback_method == 'zero':
                cleaned_data[col] = cleaned_data[col].fillna(0)
                missing_handling[col] = 'zero_filled'
            elif self.config.fallback_method == 'mean':
                cleaned_data[col] = cleaned_data[col].fillna(cleaned_data[col].mean())
                missing_handling[col] = 'mean_filled'
            elif self.config.fallback_method == 'interpolate':
                cleaned_data[col] = cleaned_data[col].interpolate(method='linear')
                missing_handling[col] = 'interpolated'
            else:
                missing_handling[col] = 'unhandled'

        return cleaned_data, missing_handling

    def _weighted_average_combine(self, data: pd.DataFrame, weights: Dict[str, float],
                                available_factors: List[str]) -> pd.DataFrame:
        """Combine risk factors using weighted average."""
        combined_data = data.copy()

        # Calculate weighted sum for each row
        combined_scores = pd.Series(0, index=data.index)

        for factor in available_factors:
            if factor in data.columns and factor in weights:
                weight = weights[factor]
                # Avoid division by zero in case of all missing values
                valid_mask = data[factor].notna()
                if valid_mask.any():
                    combined_scores += data.loc[valid_mask, factor] * weight

        combined_data['fri_score'] = combined_scores
        return combined_data

    def _geometric_mean_combine(self, data: pd.DataFrame, weights: Dict[str, float],
                              available_factors: List[str]) -> pd.DataFrame:
        """Combine risk factors using geometric mean."""
        combined_data = data.copy()

        # Calculate geometric mean for each row
        combined_scores = []

        for idx, row in data.iterrows():
            valid_factors = []
            valid_weights = []

            for factor in available_factors:
                if factor in data.columns and pd.notna(row[factor]) and factor in weights:
                    valid_factors.append(row[factor])
                    valid_weights.append(weights[factor])

            if valid_factors:
                # Weighted geometric mean
                if valid_weights:
                    weights_array = np.array(valid_weights)
                    factors_array = np.array(valid_factors)
                    # Normalize weights for geometric mean
                    weights_normalized = weights_array / weights_array.sum()
                    geometric_mean = np.prod(factors_array ** weights_normalized)
                else:
                    geometric_mean = stats.gmean(valid_factors)

                combined_scores.append(geometric_mean)
            else:
                combined_scores.append(np.nan)

        combined_data['fri_score'] = combined_scores
        return combined_data

    def _harmonic_mean_combine(self, data: pd.DataFrame, weights: Dict[str, float],
                             available_factors: List[str]) -> pd.DataFrame:
        """Combine risk factors using harmonic mean."""
        combined_data = data.copy()

        # Calculate harmonic mean for each row
        combined_scores = []

        for idx, row in data.iterrows():
            valid_factors = []

            for factor in available_factors:
                if factor in data.columns and pd.notna(row[factor]):
                    valid_factors.append(row[factor])

            if valid_factors:
                harmonic_mean = len(valid_factors) / np.sum(1.0 / np.array(valid_factors))
                combined_scores.append(harmonic_mean)
            else:
                combined_scores.append(np.nan)

        combined_data['fri_score'] = combined_scores
        return combined_data

    def _ensemble_combine(self, data: pd.DataFrame, weights: Dict[str, float],
                         available_factors: List[str]) -> pd.DataFrame:
        """Combine risk factors using ensemble methods."""
        combined_data = data.copy()

        # Calculate scores using multiple methods
        ensemble_scores = {}

        for method in self.config.ensemble_methods:
            if method == 'weighted_average':
                method_result = self._weighted_average_combine(data, weights, available_factors)
            elif method == 'geometric_mean':
                method_result = self._geometric_mean_combine(data, weights, available_factors)
            elif method == 'harmonic_mean':
                method_result = self._harmonic_mean_combine(data, weights, available_factors)
            else:
                continue

            ensemble_scores[method] = method_result['fri_score']

        # Combine ensemble results
        if ensemble_scores:
            ensemble_df = pd.DataFrame(ensemble_scores)
            # Use mean of ensemble methods
            combined_data['fri_score'] = ensemble_df.mean(axis=1)
        else:
            combined_data['fri_score'] = np.nan

        return combined_data

    def _calculate_factor_contributions(self, data: pd.DataFrame, weights: Dict[str, float],
                                      available_factors: List[str]) -> pd.DataFrame:
        """Calculate contribution of each factor to final FRI score."""
        contributions = pd.DataFrame(index=data.index)

        total_weight = sum(weights.values())

        for factor in available_factors:
            if factor in data.columns and factor in weights and total_weight > 0:
                weight = weights[factor]
                contribution = (data[factor] * weight) / total_weight
                contributions[f'{factor}_contribution'] = contribution

        return contributions

    def _calculate_uncertainty_bounds(self, data: pd.DataFrame, weights: Dict[str, float],
                                    available_factors: List[str]) -> pd.DataFrame:
        """Calculate uncertainty bounds using bootstrap resampling."""
        uncertainty_data = pd.DataFrame(index=data.index)

        # Bootstrap resampling for uncertainty quantification
        bootstrap_scores = []

        for _ in range(self.config.robustness_iterations):
            # Sample with replacement
            sample_indices = np.random.choice(data.index, size=len(data), replace=True)
            sample_data = data.loc[sample_indices]

            # Calculate FRI score for bootstrap sample
            if self.config.method == 'weighted_average':
                sample_result = self._weighted_average_combine(sample_data, weights, available_factors)
            else:
                sample_result = self._weighted_average_combine(sample_data, weights, available_factors)

            bootstrap_scores.append(sample_result['fri_score'])

        # Calculate confidence intervals
        if bootstrap_scores:
            bootstrap_df = pd.DataFrame(bootstrap_scores).T

            uncertainty_data['fri_lower_95'] = bootstrap_df.quantile(0.025, axis=1)
            uncertainty_data['fri_upper_95'] = bootstrap_df.quantile(0.975, axis=1)
            uncertainty_data['fri_std'] = bootstrap_df.std(axis=1)

        return uncertainty_data

    def _calculate_ensemble_weights(self, data: pd.DataFrame, weights: Dict[str, float],
                                   available_factors: List[str]) -> Dict[str, float]:
        """Calculate optimal weights for ensemble combination."""
        # Simple ensemble weighting based on factor reliability
        ensemble_weights = {}

        for factor in available_factors:
            if factor in data.columns:
                # Calculate reliability based on data completeness and variance
                completeness = data[factor].notna().mean()
                variance = data[factor].std() if data[factor].notna().any() else 0

                # Higher completeness and moderate variance = higher weight
                reliability = completeness * (1 - min(1, variance / 100))
                ensemble_weights[factor] = reliability

        # Normalize ensemble weights
        total_reliability = sum(ensemble_weights.values())
        if total_reliability > 0:
            ensemble_weights = {k: v / total_reliability for k, v in ensemble_weights.items()}

        return ensemble_weights

    def multi_temporal_aggregation(self, risk_data: pd.DataFrame,
                                 temporal_windows: List[int] = None,
                                 aggregation_methods: List[str] = None) -> Dict[str, pd.DataFrame]:
        """
        Perform multi-temporal aggregation of risk scores.

        Args:
            risk_data: DataFrame with temporal risk data
            temporal_windows: List of temporal windows for aggregation (in months)
            aggregation_methods: List of aggregation methods to use

        Returns:
            Dictionary of aggregated results by method and window
        """
        if temporal_windows is None:
            temporal_windows = [3, 6, 12]  # Default windows in months

        if aggregation_methods is None:
            aggregation_methods = ['mean', 'max', 'min', 'std']

        results = {}

        for window in temporal_windows:
            for method in aggregation_methods:
                window_key = f"{window}m_{method}"

                if method == 'mean':
                    results[window_key] = risk_data.rolling(window=window, on='date').mean()
                elif method == 'max':
                    results[window_key] = risk_data.rolling(window=window, on='date').max()
                elif method == 'min':
                    results[window_key] = risk_data.rolling(window=window, on='date').min()
                elif method == 'std':
                    results[window_key] = risk_data.rolling(window=window, on='date').std()
                else:
                    self.logger.warning(f"Unknown aggregation method: {method}")

        return results

    def robustness_analysis(self, risk_data: pd.DataFrame, weights: Dict[str, float],
                          perturbations: List[float] = None) -> Dict[str, float]:
        """
        Analyze robustness of FRI scores to weight perturbations.

        Args:
            risk_data: DataFrame with risk factor data
            weights: Base weights for analysis
            perturbations: List of perturbation magnitudes to test

        Returns:
            Dictionary of robustness metrics
        """
        if perturbations is None:
            perturbations = [0.1, 0.2, 0.3]

        base_combiner = FRICombiner()
        base_result = base_combiner.combine_risk_factors(risk_data, weights)

        base_scores = base_result.combined_scores['fri_score']
        robustness_metrics = {}

        for perturbation in perturbations:
            # Create perturbed weights
            perturbed_weights = {}
            for factor, weight in weights.items():
                # Add random perturbation
                perturbation_factor = np.random.uniform(-perturbation, perturbation)
                perturbed_weight = max(0, weight + perturbation_factor)
                perturbed_weights[factor] = perturbed_weight

            # Normalize perturbed weights
            total = sum(perturbed_weights.values())
            if total > 0:
                perturbed_weights = {k: v/total for k, v in perturbed_weights.items()}

            # Calculate scores with perturbed weights
            perturbed_result = base_combiner.combine_risk_factors(risk_data, perturbed_weights)
            perturbed_scores = perturbed_result.combined_scores['fri_score']

            # Calculate correlation between base and perturbed scores
            valid_mask = base_scores.notna() & perturbed_scores.notna()
            if valid_mask.any():
                correlation = base_scores[valid_mask].corr(perturbed_scores[valid_mask])
                robustness_metrics[f'perturbation_{perturbation}'] = correlation
            else:
                robustness_metrics[f'perturbation_{perturbation}'] = 0.0

        return robustness_metrics

    def get_combination_summary(self) -> Dict:
        """Get summary of combination configuration and statistics."""
        return {
            'method': self.config.method,
            'fallback_method': self.config.fallback_method,
            'missing_data_threshold': self.config.missing_data_threshold,
            'ensemble_methods': self.config.ensemble_methods,
            'robustness_iterations': self.config.robustness_iterations,
            'uncertainty_quantification': self.config.uncertainty_quantification,
            'factor_history_length': len(self._factor_history)
        }