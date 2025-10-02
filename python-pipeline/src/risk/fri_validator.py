"""
FRI Validator for Farmer Risk Index (FRI) computation.

This module validates FRI computation results, performs cross-validation against
known drought events, and provides statistical validation of risk scores.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
from scipy import stats
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import cross_val_score, KFold
import json

@dataclass
class ValidationConfig:
    """Configuration for FRI validation."""
    cross_validation_folds: int = 5
    statistical_tests: List[str] = None  # 'ks_test', 'correlation', 'autocorrelation'
    drought_event_threshold: float = 0.7  # Threshold for drought event detection
    validation_metrics: List[str] = None  # 'rmse', 'mae', 'r2', 'accuracy'
    significance_level: float = 0.05

    def __post_init__(self):
        if self.statistical_tests is None:
            self.statistical_tests = ['correlation', 'autocorrelation']
        if self.validation_metrics is None:
            self.validation_metrics = ['rmse', 'mae', 'r2']

@dataclass
class ValidationResult:
    """Result container for FRI validation."""
    validation_scores: Dict[str, float]
    statistical_tests: Dict[str, Dict[str, float]]
    cross_validation_results: Dict[str, List[float]]
    drought_validation: Dict[str, Dict[str, float]]
    sensitivity_analysis: Dict[str, List[float]]
    validation_summary: Dict[str, str]

class FRIValidator:
    """
    Validator for FRI computation results and methodology.

    Performs comprehensive validation including statistical tests,
    cross-validation, drought event validation, and sensitivity analysis.
    """

    def __init__(self, config: Optional[ValidationConfig] = None):
        """
        Initialize the FRI Validator.

        Args:
            config: Validation configuration parameters
        """
        self.config = config or ValidationConfig()
        self.logger = logging.getLogger(__name__)
        self._validation_history = []

    def validate_fri_computation(self, fri_results: pd.DataFrame,
                               reference_data: Optional[pd.DataFrame] = None,
                               drought_events: Optional[pd.DataFrame] = None) -> ValidationResult:
        """
        Perform comprehensive validation of FRI computation.

        Args:
            fri_results: DataFrame with FRI computation results
            reference_data: Optional reference data for validation
            drought_events: Optional known drought events for validation

        Returns:
            ValidationResult with comprehensive validation metrics
        """
        self.logger.info("Starting comprehensive FRI validation")

        # Basic validation scores
        validation_scores = self._calculate_validation_scores(fri_results)

        # Statistical tests
        statistical_tests = self._perform_statistical_tests(fri_results)

        # Cross-validation
        cross_validation_results = self._perform_cross_validation(fri_results)

        # Drought event validation
        drought_validation = {}
        if drought_events is not None:
            drought_validation = self._validate_against_drought_events(fri_results, drought_events)

        # Sensitivity analysis
        sensitivity_analysis = self._perform_sensitivity_analysis(fri_results)

        # Generate validation summary
        validation_summary = self._generate_validation_summary(
            validation_scores, statistical_tests, drought_validation
        )

        # Store validation history
        self._validation_history.append({
            'timestamp': pd.Timestamp.now(),
            'validation_scores': validation_scores.copy(),
            'summary': validation_summary.copy()
        })

        return ValidationResult(
            validation_scores=validation_scores,
            statistical_tests=statistical_tests,
            cross_validation_results=cross_validation_results,
            drought_validation=drought_validation,
            sensitivity_analysis=sensitivity_analysis,
            validation_summary=validation_summary
        )

    def _calculate_validation_scores(self, fri_results: pd.DataFrame) -> Dict[str, float]:
        """Calculate basic validation scores for FRI results."""
        scores = {}

        if 'fri_score' not in fri_results.columns:
            self.logger.warning("FRI score column not found in results")
            return scores

        fri_scores = fri_results['fri_score'].dropna()

        if len(fri_scores) == 0:
            return scores

        # Basic statistical validation
        scores['mean_score'] = float(fri_scores.mean())
        scores['std_score'] = float(fri_scores.std())
        scores['min_score'] = float(fri_scores.min())
        scores['max_score'] = float(fri_scores.max())
        scores['median_score'] = float(fri_scores.median())

        # Score distribution validation
        scores['score_range'] = scores['max_score'] - scores['min_score']
        scores['coefficient_variation'] = scores['std_score'] / scores['mean_score'] if scores['mean_score'] > 0 else 0

        # Check for reasonable score bounds
        scores['within_bounds'] = float((fri_scores >= 0) & (fri_scores <= 100)).mean()

        # Check for temporal consistency (if date column exists)
        if 'date' in fri_results.columns:
            temporal_consistency = self._check_temporal_consistency(fri_results)
            scores.update(temporal_consistency)

        return scores

    def _check_temporal_consistency(self, fri_results: pd.DataFrame) -> Dict[str, float]:
        """Check temporal consistency of FRI scores."""
        consistency_metrics = {}

        if 'date' not in fri_results.columns:
            return consistency_metrics

        # Sort by date
        sorted_data = fri_results.sort_values('date')

        # Calculate autocorrelation
        scores = sorted_data['fri_score'].dropna()
        if len(scores) > 1:
            consistency_metrics['autocorrelation_lag1'] = float(scores.autocorr(lag=1))

        # Calculate month-over-month changes
        if len(scores) > 2:
            month_changes = scores.diff().dropna()
            consistency_metrics['mean_monthly_change'] = float(month_changes.mean())
            consistency_metrics['monthly_volatility'] = float(month_changes.std())

        return consistency_metrics

    def _perform_statistical_tests(self, fri_results: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Perform statistical tests on FRI results."""
        statistical_tests = {}

        fri_scores = fri_results['fri_score'].dropna()

        if len(fri_scores) == 0:
            return statistical_tests

        # Kolmogorov-Smirnov test for normality
        if 'ks_test' in self.config.statistical_tests:
            try:
                ks_statistic, ks_pvalue = stats.kstest(fri_scores, 'norm',
                                                     args=(fri_scores.mean(), fri_scores.std()))
                statistical_tests['kolmogorov_smirnov'] = {
                    'statistic': float(ks_statistic),
                    'p_value': float(ks_pvalue),
                    'normal_distribution': ks_pvalue > self.config.significance_level
                }
            except Exception as e:
                self.logger.warning(f"KS test failed: {e}")

        # Correlation analysis
        if 'correlation' in self.config.statistical_tests:
            correlation_results = self._analyze_correlations(fri_results)
            statistical_tests.update(correlation_results)

        # Autocorrelation analysis
        if 'autocorrelation' in self.config.statistical_tests:
            autocorr_results = self._analyze_autocorrelations(fri_results)
            statistical_tests.update(autocorr_results)

        return statistical_tests

    def _analyze_correlations(self, fri_results: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Analyze correlations between FRI components."""
        correlation_results = {}

        # Correlation between FRI score and risk factors
        numeric_cols = [col for col in fri_results.columns
                       if fri_results[col].dtype in ['float64', 'int64'] and col != 'fri_score']

        for col in numeric_cols:
            if col in fri_results.columns and fri_results[col].notna().any():
                valid_data = fri_results[['fri_score', col]].dropna()
                if len(valid_data) > 1:
                    correlation = valid_data['fri_score'].corr(valid_data[col])
                    correlation_results[f'correlation_{col}'] = {
                        'correlation_coefficient': float(correlation),
                        'sample_size': int(len(valid_data))
                    }

        return correlation_results

    def _analyze_autocorrelations(self, fri_results: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Analyze autocorrelations in FRI time series."""
        autocorr_results = {}

        if 'date' not in fri_results.columns:
            return autocorr_results

        # Sort by date and calculate autocorrelations
        sorted_data = fri_results.sort_values('date')
        scores = sorted_data['fri_score'].dropna()

        if len(scores) > 2:
            # Calculate autocorrelations for different lags
            for lag in [1, 3, 6, 12]:
                if len(scores) > lag:
                    autocorr = scores.autocorr(lag=lag)
                    autocorr_results[f'autocorrelation_lag_{lag}'] = {
                        'autocorrelation': float(autocorr),
                        'lag': lag
                    }

        return autocorr_results

    def _perform_cross_validation(self, fri_results: pd.DataFrame) -> Dict[str, List[float]]:
        """Perform cross-validation on FRI computation."""
        cv_results = {}

        if len(fri_results) < self.config.cross_validation_folds:
            self.logger.warning("Insufficient data for cross-validation")
            return cv_results

        # Prepare data for cross-validation
        scores = fri_results['fri_score'].dropna()

        if len(scores) < self.config.cross_validation_folds:
            return cv_results

        # Simple cross-validation: split into folds and calculate statistics
        kf = KFold(n_splits=self.config.cross_validation_folds, shuffle=True, random_state=42)

        fold_statistics = []

        for train_idx, test_idx in kf.split(scores):
            train_scores = scores.iloc[train_idx]
            test_scores = scores.iloc[test_idx]

            # Calculate statistics for this fold
            fold_stats = {
                'train_mean': float(train_scores.mean()),
                'test_mean': float(test_scores.mean()),
                'train_std': float(train_scores.std()),
                'test_std': float(test_scores.std())
            }

            fold_statistics.append(fold_stats)

        # Aggregate cross-validation results
        cv_results['cross_validation'] = fold_statistics

        # Calculate overall CV statistics
        if fold_statistics:
            train_means = [fold['train_mean'] for fold in fold_statistics]
            test_means = [fold['test_mean'] for fold in fold_statistics]

            cv_results['cv_summary'] = {
                'mean_train_mean': float(np.mean(train_means)),
                'std_train_mean': float(np.std(train_means)),
                'mean_test_mean': float(np.mean(test_means)),
                'std_test_mean': float(np.std(test_means)),
                'train_test_bias': float(np.mean(test_means) - np.mean(train_means))
            }

        return cv_results

    def _validate_against_drought_events(self, fri_results: pd.DataFrame,
                                       drought_events: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Validate FRI scores against known drought events."""
        drought_validation = {}

        if 'date' not in fri_results.columns or 'date' not in drought_events.columns:
            self.logger.warning("Date columns required for drought validation")
            return drought_validation

        # Merge FRI results with drought events
        merged_data = pd.merge(fri_results, drought_events, on='date', how='inner')

        if merged_data.empty:
            self.logger.warning("No overlapping data for drought validation")
            return drought_validation

        # Calculate validation metrics for drought periods
        drought_periods = merged_data[merged_data['drought_event'] == True]
        non_drought_periods = merged_data[merged_data['drought_event'] == False]

        if not drought_periods.empty and not non_drought_periods.empty:
            drought_validation['drought_comparison'] = {
                'mean_fri_drought': float(drought_periods['fri_score'].mean()),
                'mean_fri_non_drought': float(non_drought_periods['fri_score'].mean()),
                'fri_difference': float(drought_periods['fri_score'].mean() - non_drought_periods['fri_score'].mean()),
                'drought_detection_rate': float((drought_periods['fri_score'] > self.config.drought_event_threshold).mean()),
                'false_positive_rate': float((non_drought_periods['fri_score'] > self.config.drought_event_threshold).mean())
            }

        # Temporal validation - check if FRI scores increase during drought events
        if len(merged_data) > 1:
            drought_temporal = self._analyze_drought_temporal_patterns(merged_data)
            drought_validation.update(drought_temporal)

        return drought_validation

    def _analyze_drought_temporal_patterns(self, merged_data: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """Analyze temporal patterns during drought events."""
        temporal_patterns = {}

        # Group by drought event status and calculate temporal statistics
        for drought_status in merged_data['drought_event'].unique():
            status_data = merged_data[merged_data['drought_event'] == drought_status]

            if len(status_data) > 1:
                scores = status_data['fri_score']

                # Calculate temporal change patterns
                score_changes = scores.diff().dropna()

                temporal_patterns[f'drought_{drought_status}'] = {
                    'mean_score_change': float(score_changes.mean()),
                    'score_change_volatility': float(score_changes.std()),
                    'max_score_increase': float(score_changes.max()),
                    'max_score_decrease': float(score_changes.min())
                }

        return temporal_patterns

    def _perform_sensitivity_analysis(self, fri_results: pd.DataFrame) -> Dict[str, List[float]]:
        """Perform sensitivity analysis on FRI parameters."""
        sensitivity_results = {}

        # Sensitivity to different statistical measures
        fri_scores = fri_results['fri_score'].dropna()

        if len(fri_scores) == 0:
            return sensitivity_results

        # Test sensitivity to outliers
        outlier_sensitivity = self._test_outlier_sensitivity(fri_scores)
        sensitivity_results['outlier_sensitivity'] = outlier_sensitivity

        # Test sensitivity to data transformations
        transformation_sensitivity = self._test_transformation_sensitivity(fri_scores)
        sensitivity_results['transformation_sensitivity'] = transformation_sensitivity

        return sensitivity_results

    def _test_outlier_sensitivity(self, scores: pd.Series) -> List[float]:
        """Test sensitivity to outliers in FRI scores."""
        original_mean = scores.mean()
        original_std = scores.std()

        # Test with different outlier removal thresholds
        sensitivities = []

        for threshold in [1, 1.5, 2, 2.5, 3]:
            # Remove outliers using IQR method
            Q1 = scores.quantile(0.25)
            Q3 = scores.quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - threshold * IQR
            upper_bound = Q3 + threshold * IQR

            filtered_scores = scores[(scores >= lower_bound) & (scores <= upper_bound)]
            filtered_mean = filtered_scores.mean()

            # Calculate sensitivity as relative change in mean
            sensitivity = abs(filtered_mean - original_mean) / original_mean if original_mean != 0 else 0
            sensitivities.append(float(sensitivity))

        return sensitivities

    def _test_transformation_sensitivity(self, scores: pd.Series) -> List[float]:
        """Test sensitivity to data transformations."""
        original_mean = scores.mean()

        # Test different transformations
        transformations = [
            ('log', lambda x: np.log(x + 1)),  # Log transformation
            ('sqrt', lambda x: np.sqrt(x)),    # Square root transformation
            ('square', lambda x: x ** 2),      # Square transformation
            ('standardize', lambda x: (x - x.mean()) / x.std())  # Standardization
        ]

        sensitivities = []

        for name, transform_func in transformations:
            try:
                transformed_scores = transform_func(scores)
                if transformed_scores.isna().sum() == 0:  # Only if transformation is valid
                    transformed_mean = transformed_scores.mean()
                    sensitivity = abs(transformed_mean - original_mean) / original_mean if original_mean != 0 else 0
                    sensitivities.append(float(sensitivity))
                else:
                    sensitivities.append(0.0)
            except:
                sensitivities.append(0.0)

        return sensitivities

    def _generate_validation_summary(self, validation_scores: Dict[str, float],
                                   statistical_tests: Dict[str, Dict[str, float]],
                                   drought_validation: Dict[str, Dict[str, float]]) -> Dict[str, str]:
        """Generate human-readable validation summary."""
        summary = {}

        # Overall score validation
        if 'mean_score' in validation_scores and 'within_bounds' in validation_scores:
            mean_score = validation_scores['mean_score']
            bounds_compliance = validation_scores['within_bounds']

            if bounds_compliance >= 0.95:
                summary['score_validation'] = f"PASS: FRI scores are well-bounded (mean: {mean_score:.1f})"
            elif bounds_compliance >= 0.8:
                summary['score_validation'] = f"WARNING: Some FRI scores out of bounds (mean: {mean_score:.1f})"
            else:
                summary['score_validation'] = f"FAIL: Many FRI scores out of bounds (mean: {mean_score:.1f})"

        # Statistical validation
        if 'kolmogorov_smirnov' in statistical_tests:
            ks_test = statistical_tests['kolmogorov_smirnov']
            if ks_test.get('normal_distribution', False):
                summary['distribution'] = "PASS: FRI scores follow normal distribution"
            else:
                summary['distribution'] = "INFO: FRI scores do not follow normal distribution"

        # Drought validation
        if 'drought_comparison' in drought_validation:
            drought_comp = drought_validation['drought_comparison']
            fri_difference = drought_comp.get('fri_difference', 0)

            if fri_difference > 10:
                summary['drought_validation'] = f"PASS: FRI scores significantly higher during drought events (+{fri_difference:.1f})"
            elif fri_difference > 5:
                summary['drought_validation'] = f"WARNING: FRI scores moderately higher during drought events (+{fri_difference:.1f})"
            else:
                summary['drought_validation'] = f"INFO: Limited differentiation in FRI scores during drought events (+{fri_difference:.1f})"

        return summary

    def export_validation_report(self, validation_result: ValidationResult,
                               filepath: str, format: str = 'json') -> None:
        """
        Export validation report to file.

        Args:
            validation_result: ValidationResult to export
            filepath: Path to export file
            format: Export format ('json', 'csv')
        """
        if format == 'json':
            export_data = {
                'validation_scores': validation_result.validation_scores,
                'statistical_tests': validation_result.statistical_tests,
                'cross_validation_results': validation_result.cross_validation_results,
                'drought_validation': validation_result.drought_validation,
                'sensitivity_analysis': validation_result.sensitivity_analysis,
                'validation_summary': validation_result.validation_summary,
                'config': {
                    'cross_validation_folds': self.config.cross_validation_folds,
                    'statistical_tests': self.config.statistical_tests,
                    'significance_level': self.config.significance_level
                },
                'export_timestamp': pd.Timestamp.now().isoformat()
            }

            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2)

        elif format == 'csv':
            # Export validation scores as CSV
            scores_df = pd.DataFrame([
                {'metric': metric, 'value': value}
                for metric, value in validation_result.validation_scores.items()
            ])
            scores_df.to_csv(filepath, index=False)

        self.logger.info(f"Validation report exported to {filepath}")

    def get_validation_summary(self) -> Dict:
        """Get summary of validator configuration and history."""
        return {
            'config': {
                'cross_validation_folds': self.config.cross_validation_folds,
                'statistical_tests': self.config.statistical_tests,
                'validation_metrics': self.config.validation_metrics,
                'significance_level': self.config.significance_level
            },
            'validation_history_length': len(self._validation_history),
            'last_validation': self._validation_history[-1] if self._validation_history else None
        }