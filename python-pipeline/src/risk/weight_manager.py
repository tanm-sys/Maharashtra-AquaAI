"""
Weight Manager for Farmer Risk Index (FRI) computation.

This module handles configurable weight management for different risk factors,
ensuring proper normalization and validation of weights used in FRI calculations.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field
import logging
from copy import deepcopy
import json

@dataclass
class WeightConfig:
    """Configuration for weight management."""
    default_weights: Dict[str, float] = field(default_factory=lambda: {
        'groundwater': 0.4,
        'rainfall': 0.3,
        'ndvi': 0.2,
        'soil_moisture': 0.1
    })
    allow_dynamic_weights: bool = True
    min_weight_threshold: float = 0.05
    max_weight_threshold: float = 0.8
    auto_normalize: bool = True
    preserve_ratios: bool = True

@dataclass
class WeightSensitivityResult:
    """Result container for weight sensitivity analysis."""
    base_fri_score: float
    sensitivity_scores: Dict[str, float]
    elasticity_values: Dict[str, float]
    recommended_weights: Dict[str, float]
    confidence_intervals: Dict[str, Tuple[float, float]]

class WeightManager:
    """
    Manager for configurable weights used in FRI computation.

    Handles weight validation, normalization, dynamic adjustment based on
    data availability, and sensitivity analysis for optimal weight selection.
    """

    def __init__(self, config: Optional[WeightConfig] = None):
        """
        Initialize the Weight Manager.

        Args:
            config: Weight configuration parameters
        """
        self.config = config or WeightConfig()
        self.logger = logging.getLogger(__name__)
        self._current_weights = self.config.default_weights.copy()
        self._weight_history = []

    def set_weights(self, weights: Dict[str, float], validate: bool = True) -> bool:
        """
        Set new weights for risk factors.

        Args:
            weights: Dictionary of risk factor weights
            validate: Whether to validate weights before setting

        Returns:
            True if weights were set successfully, False otherwise
        """
        if validate:
            if not self.validate_weights(weights):
                self.logger.error("Invalid weights provided")
                return False

        old_weights = self._current_weights.copy()
        self._current_weights = weights.copy()
        self._weight_history.append({
            'timestamp': pd.Timestamp.now(),
            'old_weights': old_weights,
            'new_weights': weights.copy()
        })

        self.logger.info(f"Weights updated: {weights}")
        return True

    def get_weights(self) -> Dict[str, float]:
        """Get current weights."""
        return self._current_weights.copy()

    def validate_weights(self, weights: Dict[str, float]) -> bool:
        """
        Validate weight configuration.

        Args:
            weights: Dictionary of weights to validate

        Returns:
            True if weights are valid, False otherwise
        """
        if not weights:
            self.logger.error("Empty weights dictionary")
            return False

        # Check for negative weights
        for factor, weight in weights.items():
            if weight < 0:
                self.logger.error(f"Negative weight found for {factor}: {weight}")
                return False

            if weight < self.config.min_weight_threshold:
                self.logger.warning(f"Weight for {factor} below threshold: {weight}")

            if weight > self.config.max_weight_threshold:
                self.logger.warning(f"Weight for {factor} above threshold: {weight}")

        # Check if weights sum to reasonable range (allowing for some tolerance)
        total_weight = sum(weights.values())
        if abs(total_weight - 1.0) > 0.01:  # 1% tolerance
            self.logger.warning(f"Weights sum to {total_weight}, not 1.0")

        return True

    def normalize_weights(self, weights: Dict[str, float],
                         preserve_ratios: Optional[bool] = None) -> Dict[str, float]:
        """
        Normalize weights to sum to 1.0.

        Args:
            weights: Dictionary of weights to normalize
            preserve_ratios: Whether to preserve relative ratios (overrides config)

        Returns:
            Normalized weights dictionary
        """
        if not weights:
            return weights

        preserve = preserve_ratios if preserve_ratios is not None else self.config.preserve_ratios

        total = sum(weights.values())
        if total == 0:
            self.logger.error("Cannot normalize weights with zero sum")
            return weights

        if preserve:
            # Preserve relative ratios
            normalized = {k: v / total for k, v in weights.items()}
        else:
            # Equal distribution
            equal_weight = 1.0 / len(weights)
            normalized = {k: equal_weight for k in weights.keys()}

        return normalized

    def compute_dynamic_weights(self, data_availability: Dict[str, float],
                              data_quality: Dict[str, float],
                              method: str = 'availability') -> Dict[str, float]:
        """
        Compute dynamic weights based on data availability and quality.

        Args:
            data_availability: Dictionary of data availability scores (0-1)
            data_quality: Dictionary of data quality scores (0-1)
            method: Weight computation method ('availability', 'quality', 'combined')

        Returns:
            Dictionary of computed dynamic weights
        """
        if not self.config.allow_dynamic_weights:
            self.logger.info("Dynamic weights disabled, returning current weights")
            return self._current_weights.copy()

        factors = set(list(data_availability.keys()) + list(data_quality.keys()) +
                     list(self._current_weights.keys()))

        dynamic_weights = {}

        for factor in factors:
            avail_score = data_availability.get(factor, 0.0)
            quality_score = data_quality.get(factor, 1.0)

            if method == 'availability':
                weight = avail_score
            elif method == 'quality':
                weight = quality_score
            elif method == 'combined':
                # Combine availability and quality with quality having higher importance
                weight = (0.3 * avail_score) + (0.7 * quality_score)
            else:
                raise ValueError(f"Unknown dynamic weight method: {method}")

            dynamic_weights[factor] = max(0.0, min(1.0, weight))

        # Normalize dynamic weights
        return self.normalize_weights(dynamic_weights)

    def adjust_weights_for_missing_data(self, available_factors: List[str],
                                      missing_factors: List[str]) -> Dict[str, float]:
        """
        Adjust weights when some factors have missing data.

        Args:
            available_factors: List of factors with available data
            missing_factors: List of factors with missing data

        Returns:
            Adjusted weights dictionary
        """
        if not missing_factors:
            return self._current_weights.copy()

        # Start with current weights
        adjusted_weights = self._current_weights.copy()

        # Zero out missing factors
        for factor in missing_factors:
            adjusted_weights[factor] = 0.0

        # Redistribute weights from missing factors to available ones
        missing_weight_total = sum(self._current_weights.get(factor, 0.0) for factor in missing_factors)

        if missing_weight_total > 0 and available_factors:
            # Calculate redistribution factor
            available_weight_total = sum(adjusted_weights.get(factor, 0.0) for factor in available_factors)
            redistribution_factor = (available_weight_total + missing_weight_total) / available_weight_total

            # Redistribute to available factors proportionally
            for factor in available_factors:
                if factor in adjusted_weights:
                    original_weight = self._current_weights.get(factor, 0.0)
                    adjusted_weights[factor] = original_weight * redistribution_factor

        # Final normalization
        return self.normalize_weights(adjusted_weights)

    def sensitivity_analysis(self, base_scores: Dict[str, float],
                           weight_perturbations: float = 0.1,
                           num_samples: int = 100) -> WeightSensitivityResult:
        """
        Perform sensitivity analysis on weight parameters.

        Args:
            base_scores: Base normalized scores for each risk factor
            weight_perturbations: Magnitude of weight perturbations for analysis
            num_samples: Number of Monte Carlo samples for analysis

        Returns:
            WeightSensitivityResult with sensitivity analysis results
        """
        if not base_scores:
            raise ValueError("Base scores required for sensitivity analysis")

        factors = list(self._current_weights.keys())
        base_weights = np.array([self._current_weights[f] for f in factors])

        # Calculate base FRI score
        base_fri_score = sum(base_scores.get(f, 0) * self._current_weights.get(f, 0)
                            for f in factors)

        sensitivity_scores = {}
        elasticity_values = {}

        # Analyze sensitivity for each factor
        for i, factor in enumerate(factors):
            if factor not in base_scores:
                continue

            # Create weight perturbation
            perturbed_weights = base_weights.copy()
            perturbation = np.random.normal(0, weight_perturbations, num_samples)
            perturbation = np.clip(perturbation, -base_weights[i], 1 - base_weights[i])

            scores = []
            for pert in perturbation:
                perturbed_weights[i] = base_weights[i] + pert
                # Renormalize weights
                perturbed_weights = perturbed_weights / perturbed_weights.sum()

                # Calculate FRI score with perturbed weights
                fri_score = sum(base_scores.get(f, 0) * perturbed_weights[j]
                              for j, f in enumerate(factors))
                scores.append(fri_score)

            sensitivity_scores[factor] = np.mean(scores)
            elasticity_values[factor] = np.std(scores) / abs(base_fri_score) if base_fri_score != 0 else 0

        # Generate recommended weights based on sensitivity
        recommended_weights = self._generate_optimal_weights(sensitivity_scores, elasticity_values)

        # Calculate confidence intervals
        confidence_intervals = {}
        for factor in factors:
            if factor in sensitivity_scores:
                scores = [sensitivity_scores[factor]]  # Simplified for this implementation
                confidence_intervals[factor] = (np.mean(scores) - np.std(scores),
                                              np.mean(scores) + np.std(scores))

        return WeightSensitivityResult(
            base_fri_score=base_fri_score,
            sensitivity_scores=sensitivity_scores,
            elasticity_values=elasticity_values,
            recommended_weights=recommended_weights,
            confidence_intervals=confidence_intervals
        )

    def _generate_optimal_weights(self, sensitivity_scores: Dict[str, float],
                                 elasticity_values: Dict[str, float]) -> Dict[str, float]:
        """Generate optimal weights based on sensitivity analysis."""
        factors = list(self._current_weights.keys())

        # Simple optimization: reduce weights for high-elasticity factors
        # and increase weights for low-elasticity factors
        optimal_weights = {}

        for factor in factors:
            base_weight = self._current_weights.get(factor, 0)
            elasticity = elasticity_values.get(factor, 0)

            # Adjust weight inversely to elasticity (high elasticity = reduce weight)
            adjustment_factor = 1.0 - (elasticity * 0.5)  # Scale down high elasticity factors
            adjustment_factor = max(0.1, min(2.0, adjustment_factor))  # Bound the adjustment

            optimal_weights[factor] = base_weight * adjustment_factor

        # Normalize the optimal weights
        return self.normalize_weights(optimal_weights)

    def get_weight_statistics(self) -> Dict:
        """Get comprehensive statistics about current weights."""
        weights = self._current_weights
        values = list(weights.values())

        return {
            'current_weights': weights.copy(),
            'count': len(weights),
            'sum': sum(values),
            'mean': np.mean(values),
            'std': np.std(values),
            'min': min(values) if values else 0,
            'max': max(values) if values else 0,
            'entropy': self._calculate_weight_entropy(weights),
            'gini_coefficient': self._calculate_gini_coefficient(values),
            'history_length': len(self._weight_history)
        }

    def _calculate_weight_entropy(self, weights: Dict[str, float]) -> float:
        """Calculate entropy of weight distribution."""
        values = np.array(list(weights.values()))
        values = values[values > 0]  # Only consider non-zero weights

        if len(values) == 0:
            return 0.0

        # Normalize to probability distribution
        probs = values / values.sum()

        # Calculate entropy
        entropy = -np.sum(probs * np.log2(probs))
        return entropy

    def _calculate_gini_coefficient(self, values: List[float]) -> float:
        """Calculate Gini coefficient for weight distribution."""
        if not values:
            return 0.0

        values = sorted(values)
        n = len(values)
        cumsum = np.cumsum(values)

        # Gini coefficient formula
        numerator = 2 * np.sum(i * values[i] for i in range(n))
        denominator = n * np.sum(values)

        if denominator == 0:
            return 0.0

        gini = (numerator / denominator) - (n + 1) / n
        return gini

    def export_weights(self, filepath: str, format: str = 'json') -> None:
        """
        Export current weights to file.

        Args:
            filepath: Path to export file
            format: Export format ('json', 'csv')
        """
        if format == 'json':
            export_data = {
                'weights': self._current_weights,
                'config': {
                    'allow_dynamic_weights': self.config.allow_dynamic_weights,
                    'min_weight_threshold': self.config.min_weight_threshold,
                    'max_weight_threshold': self.config.max_weight_threshold,
                    'auto_normalize': self.config.auto_normalize
                },
                'statistics': self.get_weight_statistics(),
                'export_timestamp': pd.Timestamp.now().isoformat()
            }

            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2)

        elif format == 'csv':
            df = pd.DataFrame([
                {'factor': factor, 'weight': weight}
                for factor, weight in self._current_weights.items()
            ])
            df.to_csv(filepath, index=False)

        else:
            raise ValueError(f"Unsupported export format: {format}")

        self.logger.info(f"Weights exported to {filepath}")

    def import_weights(self, filepath: str, format: str = 'json') -> bool:
        """
        Import weights from file.

        Args:
            filepath: Path to import file
            format: Import format ('json', 'csv')

        Returns:
            True if import successful, False otherwise
        """
        try:
            if format == 'json':
                with open(filepath, 'r') as f:
                    data = json.load(f)

                if 'weights' in data:
                    return self.set_weights(data['weights'])

            elif format == 'csv':
                df = pd.read_csv(filepath)
                if 'factor' in df.columns and 'weight' in df.columns:
                    weights = dict(zip(df['factor'], df['weight']))
                    return self.set_weights(weights)

            self.logger.error(f"Could not import weights from {filepath}")
            return False

        except Exception as e:
            self.logger.error(f"Error importing weights: {e}")
            return False