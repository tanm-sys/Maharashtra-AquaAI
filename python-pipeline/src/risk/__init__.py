"""
Farmer Risk Index (FRI) computation module.

This module provides a comprehensive suite of tools for computing the Farmer Risk Index
based on multiple environmental factors including groundwater, rainfall, NDVI, and soil moisture.

Main Components:
- FRICalculator: Main calculator orchestrating the entire FRI computation
- AnomalyProcessor: Normalizes anomalies across different datasets
- WeightManager: Manages configurable weights for risk factors
- TemporalSmoother: Applies temporal smoothing for stability
- FRICombiner: Combines multiple risk factors into composite scores
- RiskCategorizer: Converts continuous scores to risk categories
- FRIValidator: Validates computation results and methodology
- FRIOutputGenerator: Generates various output formats

Example Usage:
    from risk import FRICalculator, FRICalculationConfig

    # Configure FRI calculation
    config = FRICalculationConfig(
        default_weights={'groundwater': 0.4, 'rainfall': 0.3, 'ndvi': 0.2, 'soil_moisture': 0.1},
        normalization_method='z_score',
        smoothing_window=3
    )

    # Initialize calculator
    calculator = FRICalculator(config)

    # Calculate FRI scores
    result = calculator.calculate_fri(input_data)

    # Access results
    fri_scores = result.fri_scores
    risk_categories = result.risk_categories
"""

from .fri_calculator import FRICalculator, FRICalculationConfig, FRICalculationResult
from .anomaly_processor import AnomalyProcessor, NormalizationConfig, AnomalyResult
from .weight_manager import WeightManager, WeightConfig
from .temporal_smoother import TemporalSmoother, SmoothingConfig, SmoothingResult
from .fri_combiner import FRICombiner, CombinationConfig, CombinationResult
from .risk_categorizer import RiskCategorizer, RiskThresholds, RiskCategoryResult
from .fri_validator import FRIValidator, ValidationConfig, ValidationResult
from .fri_output import FRIOutputGenerator, OutputConfig, OutputResult

__version__ = "1.0.0"
__author__ = "Maharashtra Groundwater Monitoring System"
__description__ = "Farmer Risk Index (FRI) computation engine"

__all__ = [
    # Main calculator
    'FRICalculator',
    'FRICalculationConfig',
    'FRICalculationResult',

    # Component processors
    'AnomalyProcessor',
    'NormalizationConfig',
    'AnomalyResult',

    'WeightManager',
    'WeightConfig',

    'TemporalSmoother',
    'SmoothingConfig',
    'SmoothingResult',

    'FRICombiner',
    'CombinationConfig',
    'CombinationResult',

    'RiskCategorizer',
    'RiskThresholds',
    'RiskCategoryResult',

    'FRIValidator',
    'ValidationConfig',
    'ValidationResult',

    'FRIOutputGenerator',
    'OutputConfig',
    'OutputResult'
]