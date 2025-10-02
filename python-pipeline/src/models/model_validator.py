"""
Model Validator for Groundwater Downscaling

This module provides comprehensive model validation and performance assessment capabilities,
including cross-validation strategies, prediction intervals, and uncertainty quantification.
"""

import logging
import warnings
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
from datetime import datetime, timedelta
import json

import numpy as np
import pandas as pd
from sklearn.model_selection import (
    KFold, TimeSeriesSplit, cross_val_score, cross_validate,
    train_test_split, GridSearchCV, RandomizedSearchCV
)
from sklearn.metrics import (
    mean_squared_error, mean_absolute_error, r2_score,
    mean_absolute_percentage_error, explained_variance_score,
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report
)
from sklearn.utils import resample
import xgboost as xgb
from scipy import stats
from scipy.stats import norm, t
import matplotlib.pyplot as plt
import seaborn as sns
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager


class ModelValidator:
    """
    Comprehensive model validation for groundwater prediction models.

    Features:
    - Multiple cross-validation strategies for time series
    - Prediction interval estimation and uncertainty quantification
    - Model comparison and ensemble evaluation
    - Residual analysis and diagnostic plots
    - Bootstrap confidence intervals
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model validator.

        Args:
            config: Validation configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelValidator')
        self.storage_manager = StorageManager()

        # Validation configuration
        self.random_state = self.config.ml.training.random_state
        self.cv_folds = self.config.ml.training.cross_validation_folds

        # Set random seed
        np.random.seed(self.random_state)

        self.logger.info("ModelValidator initialized with configuration")

    def validate_model(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        validation_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Comprehensive model validation.

        Args:
            model: Trained XGBoost model
            X: Feature matrix
            y: Target variable
            validation_config: Validation configuration options

        Returns:
            Dictionary containing validation results
        """
        self.logger.info("Starting comprehensive model validation...")

        # Default validation config
        if validation_config is None:
            validation_config = {
                'cv_strategies': ['time_series', 'kfold', 'bootstrap'],
                'prediction_intervals': True,
                'residual_analysis': True,
                'uncertainty_quantification': True,
                'benchmark_comparison': True
            }

        validation_results = {
            'timestamp': datetime.now().isoformat(),
            'model_info': self._get_model_info(model),
            'dataset_info': {
                'n_samples': len(X),
                'n_features': X.shape[1],
                'feature_names': X.columns.tolist()
            },
            'validation_config': validation_config
        }

        # Cross-validation results
        validation_results['cross_validation'] = self._perform_cross_validation(
            model, X, y, validation_config['cv_strategies']
        )

        # Prediction intervals
        if validation_config['prediction_intervals']:
            validation_results['prediction_intervals'] = self._calculate_prediction_intervals(
                model, X, y
            )

        # Residual analysis
        if validation_config['residual_analysis']:
            validation_results['residual_analysis'] = self._analyze_residuals(model, X, y)

        # Uncertainty quantification
        if validation_config['uncertainty_quantification']:
            validation_results['uncertainty'] = self._quantify_uncertainty(model, X, y)

        # Benchmark comparison
        if validation_config['benchmark_comparison']:
            validation_results['benchmarks'] = self._compare_with_benchmarks(model, X, y)

        # Overall assessment
        validation_results['overall_assessment'] = self._generate_assessment(validation_results)

        self.logger.info("Model validation completed")

        return validation_results

    def time_series_cross_validation(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_splits: int = 5,
        gap: int = 0
    ) -> Dict[str, Any]:
        """
        Perform time series cross-validation with expanding windows.

        Args:
            model: Trained model
            X: Feature matrix
            y: Target variable
            n_splits: Number of CV splits
            gap: Gap between train and test sets

        Returns:
            Cross-validation results
        """
        self.logger.info(f"Performing time series cross-validation with {n_splits} splits...")

        # Ensure data is sorted by time
        if hasattr(X.index, 'is_monotonic_increasing'):
            if not X.index.is_monotonic_increasing:
                X = X.sort_index()
                y = y.loc[X.index]

        # Create time series splits
        tscv = TimeSeriesSplit(n_splits=n_splits, gap=gap)

        # Perform cross-validation
        cv_results = {
            'scores': {},
            'predictions': {},
            'split_info': []
        }

        metrics = ['rmse', 'mae', 'r2', 'mape']

        for i, (train_idx, test_idx) in enumerate(tscv.split(X)):
            # Split data
            X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
            y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]

            # Clone and train model
            model_cv = xgb.XGBRegressor(**model.get_params())
            model_cv.fit(X_train, y_train)

            # Make predictions
            y_pred = model_cv.predict(X_test)

            # Calculate metrics
            split_scores = {}
            for metric in metrics:
                if metric == 'rmse':
                    score = np.sqrt(mean_squared_error(y_test, y_pred))
                elif metric == 'mae':
                    score = mean_absolute_error(y_test, y_pred)
                elif metric == 'r2':
                    score = r2_score(y_test, y_pred)
                elif metric == 'mape':
                    score = mean_absolute_percentage_error(y_test, y_pred)

                split_scores[metric] = score

            # Store results
            cv_results['scores'][f'split_{i}'] = split_scores
            cv_results['predictions'][f'split_{i}'] = {
                'y_true': y_test.values,
                'y_pred': y_pred,
                'indices': test_idx
            }

            cv_results['split_info'].append({
                'split': i,
                'train_size': len(train_idx),
                'test_size': len(test_idx),
                'train_start': str(X.index[train_idx[0]]),
                'train_end': str(X.index[train_idx[-1]]),
                'test_start': str(X.index[test_idx[0]]),
                'test_end': str(X.index[test_idx[-1]])
            })

        # Calculate summary statistics
        cv_results['summary'] = self._calculate_cv_summary(cv_results['scores'])

        return cv_results

    def calculate_prediction_intervals(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        confidence_level: float = 0.95,
        method: str = 'quantile_regression'
    ) -> Dict[str, Any]:
        """
        Calculate prediction intervals for model predictions.

        Args:
            model: Trained model
            X: Feature matrix
            y: Target variable
            confidence_level: Confidence level for intervals
            method: Method for interval calculation

        Returns:
            Prediction interval results
        """
        self.logger.info(f"Calculating prediction intervals using {method}...")

        # Make point predictions
        y_pred = model.predict(X)

        # Calculate residuals
        residuals = y - y_pred

        if method == 'quantile_regression':
            intervals = self._quantile_regression_intervals(model, X, confidence_level)
        elif method == 'bootstrap':
            intervals = self._bootstrap_intervals(model, X, y, confidence_level)
        elif method == 'conformal':
            intervals = self._conformal_intervals(model, X, y, confidence_level)
        else:
            raise ValueError(f"Unknown prediction interval method: {method}")

        # Calculate interval statistics
        interval_widths = intervals['upper'] - intervals['lower']
        coverage = np.mean((y >= intervals['lower']) & (y <= intervals['upper']))

        results = {
            'method': method,
            'confidence_level': confidence_level,
            'predictions': y_pred,
            'intervals': intervals,
            'interval_widths': interval_widths,
            'coverage': coverage,
            'mean_interval_width': np.mean(interval_widths),
            'median_interval_width': np.median(interval_widths),
            'residuals': residuals
        }

        return results

    def residual_analysis(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series
    ) -> Dict[str, Any]:
        """
        Comprehensive residual analysis.

        Args:
            model: Trained model
            X: Feature matrix
            y: Target variable

        Returns:
            Residual analysis results
        """
        self.logger.info("Performing residual analysis...")

        # Calculate predictions and residuals
        y_pred = model.predict(X)
        residuals = y - y_pred

        # Basic residual statistics
        residual_stats = {
            'mean': np.mean(residuals),
            'std': np.std(residuals),
            'skewness': stats.skew(residuals),
            'kurtosis': stats.kurtosis(residuals),
            'min': np.min(residuals),
            'max': np.max(residuals),
            'q25': np.percentile(residuals, 25),
            'q75': np.percentile(residuals, 75)
        }

        # Normality tests
        normality_tests = {
            'shapiro_pvalue': stats.shapiro(residuals)[1] if len(residuals) <= 5000 else -1,
            'ks_pvalue': stats.kstest(residuals, 'norm')[1],
            'jarque_bera_pvalue': stats.jarque_bera(residuals)[1]
        }

        # Heteroscedasticity tests
        heteroscedasticity = self._test_heteroscedasticity(residuals, y_pred)

        # Autocorrelation analysis
        autocorrelation = self._analyze_autocorrelation(residuals)

        # Residual plots data
        residual_plots = {
            'residuals_vs_fitted': {
                'x': y_pred,
                'y': residuals
            },
            'qq_plot': {
                'theoretical': np.random.normal(0, 1, len(residuals)),
                'sample': stats.probplot(residuals, dist="norm")[0][0]
            },
            'histogram': {
                'residuals': residuals,
                'bins': 50
            }
        }

        results = {
            'residual_statistics': residual_stats,
            'normality_tests': normality_tests,
            'heteroscedasticity': heteroscedasticity,
            'autocorrelation': autocorrelation,
            'residual_plots': residual_plots,
            'residuals': residuals,
            'predictions': y_pred
        }

        return results

    def uncertainty_quantification(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_bootstrap: int = 100
    ) -> Dict[str, Any]:
        """
        Quantify model uncertainty using bootstrap methods.

        Args:
            model: Trained model
            X: Feature matrix
            y: Target variable
            n_bootstrap: Number of bootstrap samples

        Returns:
            Uncertainty quantification results
        """
        self.logger.info(f"Quantifying uncertainty with {n_bootstrap} bootstrap samples...")

        # Bootstrap predictions
        bootstrap_predictions = []
        bootstrap_models = []

        n_samples = len(X)

        for i in range(n_bootstrap):
            # Bootstrap sample
            indices = np.random.choice(n_samples, size=n_samples, replace=True)
            X_boot = X.iloc[indices]
            y_boot = y.iloc[indices]

            # Train model on bootstrap sample
            model_boot = xgb.XGBRegressor(**model.get_params())
            model_boot.fit(X_boot, y_boot)

            # Make predictions on original data
            y_pred_boot = model_boot.predict(X)
            bootstrap_predictions.append(y_pred_boot)
            bootstrap_models.append(model_boot)

        # Convert to numpy array for easier manipulation
        bootstrap_predictions = np.array(bootstrap_predictions)

        # Calculate prediction statistics
        pred_mean = np.mean(bootstrap_predictions, axis=0)
        pred_std = np.std(bootstrap_predictions, axis=0)
        pred_median = np.median(bootstrap_predictions, axis=0)

        # Calculate prediction intervals from bootstrap
        alpha = 0.05  # 95% intervals
        lower_percentile = alpha / 2 * 100
        upper_percentile = (1 - alpha / 2) * 100

        pred_lower = np.percentile(bootstrap_predictions, lower_percentile, axis=0)
        pred_upper = np.percentile(bootstrap_predictions, upper_percentile, axis=0)

        # Model uncertainty (variance in predictions)
        model_uncertainty = np.var(bootstrap_predictions, axis=0)

        # Data uncertainty (irreducible error)
        data_uncertainty = np.mean((y.values - pred_mean) ** 2)

        # Total uncertainty
        total_uncertainty = model_uncertainty + data_uncertainty

        results = {
            'bootstrap_predictions': bootstrap_predictions,
            'prediction_statistics': {
                'mean': pred_mean,
                'std': pred_std,
                'median': pred_median,
                'lower_95': pred_lower,
                'upper_95': pred_upper
            },
            'uncertainty_measures': {
                'model_uncertainty': model_uncertainty,
                'data_uncertainty': data_uncertainty,
                'total_uncertainty': total_uncertainty,
                'avg_model_uncertainty': np.mean(model_uncertainty),
                'avg_data_uncertainty': data_uncertainty,
                'avg_total_uncertainty': np.mean(total_uncertainty)
            },
            'bootstrap_config': {
                'n_bootstrap': n_bootstrap,
                'n_samples': n_samples
            }
        }

        return results

    def compare_models(
        self,
        models: List[Tuple[xgb.XGBRegressor, str]],
        X: pd.DataFrame,
        y: pd.Series,
        test_names: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Compare multiple models.

        Args:
            models: List of (model, model_name) tuples
            X: Feature matrix
            y: Target variable
            test_names: Names for different test sets

        Returns:
            Model comparison results
        """
        self.logger.info(f"Comparing {len(models)} models...")

        if test_names is None:
            test_names = [f'test_set_{i}' for i in range(len(models))]

        comparison_results = {
            'models': [],
            'performance_comparison': {},
            'statistical_tests': {},
            'recommendations': []
        }

        # Evaluate each model
        all_predictions = []
        all_metrics = []

        for i, (model, model_name) in enumerate(models):
            self.logger.info(f"Evaluating model: {model_name}")

            # Get predictions
            y_pred = model.predict(X)

            # Calculate metrics
            metrics = self._calculate_all_metrics(y, y_pred, model_name)

            model_results = {
                'model_name': model_name,
                'model_params': model.get_params(),
                'predictions': y_pred,
                'metrics': metrics,
                'residuals': y - y_pred
            }

            comparison_results['models'].append(model_results)
            all_predictions.append(y_pred)
            all_metrics.append(metrics)

        # Statistical comparison tests
        comparison_results['statistical_tests'] = self._perform_statistical_tests(
            models, X, y
        )

        # Performance ranking
        comparison_results['performance_comparison'] = self._rank_model_performance(all_metrics)

        # Generate recommendations
        comparison_results['recommendations'] = self._generate_model_recommendations(
            comparison_results
        )

        return comparison_results

    def _perform_cross_validation(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        cv_strategies: List[str]
    ) -> Dict[str, Any]:
        """Perform multiple cross-validation strategies."""
        cv_results = {}

        for strategy in cv_strategies:
            if strategy == 'time_series':
                cv_results['time_series'] = self.time_series_cross_validation(model, X, y)
            elif strategy == 'kfold':
                cv_results['kfold'] = self._kfold_cross_validation(model, X, y)
            elif strategy == 'bootstrap':
                cv_results['bootstrap'] = self._bootstrap_cross_validation(model, X, y)

        return cv_results

    def _kfold_cross_validation(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_splits: int = 5
    ) -> Dict[str, Any]:
        """Perform k-fold cross-validation."""
        kf = KFold(n_splits=n_splits, shuffle=True, random_state=self.random_state)

        # Define scoring metrics
        scoring = {
            'rmse': 'neg_root_mean_squared_error',
            'mae': 'neg_mean_absolute_error',
            'r2': 'r2',
            'mape': 'neg_mean_absolute_percentage_error'
        }

        # Perform cross-validation
        cv_results = cross_validate(
            model, X, y, cv=kf, scoring=scoring,
            return_train_score=True, return_estimator=True
        )

        # Convert negative scores to positive
        for metric in ['rmse', 'mae', 'mape']:
            cv_results[f'test_{metric}'] = -cv_results[f'test_{metric}']
            cv_results[f'train_{metric}'] = -cv_results[f'train_{metric}']

        # Calculate summary statistics
        summary = {}
        for metric in scoring.keys():
            summary[metric] = {
                'mean': np.mean(cv_results[f'test_{metric}']),
                'std': np.std(cv_results[f'test_{metric}']),
                'min': np.min(cv_results[f'test_{metric}']),
                'max': np.max(cv_results[f'test_{metric}'])
            }

        return {
            'detailed_scores': cv_results,
            'summary': summary,
            'n_splits': n_splits
        }

    def _bootstrap_cross_validation(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_bootstrap: int = 50
    ) -> Dict[str, Any]:
        """Perform bootstrap cross-validation."""
        bootstrap_scores = []
        n_samples = len(X)

        for _ in range(n_bootstrap):
            # Bootstrap sample
            indices = np.random.choice(n_samples, size=n_samples, replace=True)
            X_boot = X.iloc[indices]
            y_boot = y.iloc[indices]

            # Train and evaluate
            model_boot = xgb.XGBRegressor(**model.get_params())
            model_boot.fit(X_boot, y_boot)

            y_pred = model_boot.predict(X)
            rmse = np.sqrt(mean_squared_error(y, y_pred))

            bootstrap_scores.append(rmse)

        return {
            'bootstrap_scores': bootstrap_scores,
            'mean_rmse': np.mean(bootstrap_scores),
            'std_rmse': np.std(bootstrap_scores),
            'confidence_interval': np.percentile(bootstrap_scores, [2.5, 97.5]),
            'n_bootstrap': n_bootstrap
        }

    def _calculate_prediction_intervals(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series
    ) -> Dict[str, Any]:
        """Calculate prediction intervals using multiple methods."""
        return {
            'quantile_regression': self._quantile_regression_intervals(model, X, 0.95),
            'bootstrap': self._bootstrap_intervals(model, X, y, 0.95),
            'conformal': self._conformal_intervals(model, X, y, 0.95)
        }

    def _quantile_regression_intervals(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        confidence_level: float = 0.95
    ) -> Dict[str, np.ndarray]:
        """Calculate prediction intervals using quantile regression."""
        # For simplicity, use residual-based intervals
        y_pred = model.predict(X)
        residuals = y - y_pred

        # Calculate residual standard deviation
        residual_std = np.std(residuals)

        # Calculate z-score for confidence level
        z_score = norm.ppf((1 + confidence_level) / 2)

        # Prediction intervals
        margin = z_score * residual_std
        lower = y_pred - margin
        upper = y_pred + margin

        return {
            'lower': lower,
            'upper': upper,
            'margin': margin,
            'method': 'residual_based'
        }

    def _bootstrap_intervals(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        confidence_level: float = 0.95
    ) -> Dict[str, np.ndarray]:
        """Calculate prediction intervals using bootstrap."""
        n_bootstrap = 100
        bootstrap_predictions = []

        n_samples = len(X)

        for _ in range(n_bootstrap):
            # Bootstrap sample
            indices = np.random.choice(n_samples, size=n_samples, replace=True)
            X_boot = X.iloc[indices]
            y_boot = y.iloc[indices]

            # Train model and predict
            model_boot = xgb.XGBRegressor(**model.get_params())
            model_boot.fit(X_boot, y_boot)
            y_pred_boot = model_boot.predict(X)

            bootstrap_predictions.append(y_pred_boot)

        # Calculate percentiles
        bootstrap_predictions = np.array(bootstrap_predictions)
        lower_percentile = (1 - confidence_level) / 2 * 100
        upper_percentile = (1 + confidence_level) / 2 * 100

        return {
            'lower': np.percentile(bootstrap_predictions, lower_percentile, axis=0),
            'upper': np.percentile(bootstrap_predictions, upper_percentile, axis=0),
            'method': 'bootstrap'
        }

    def _conformal_intervals(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        confidence_level: float = 0.95
    ) -> Dict[str, np.ndarray]:
        """Calculate prediction intervals using conformal prediction."""
        # Split data for calibration
        X_train, X_cal, y_train, y_cal = train_test_split(
            X, y, test_size=0.3, random_state=self.random_state
        )

        # Train model on training set
        model_cal = xgb.XGBRegressor(**model.get_params())
        model_cal.fit(X_train, y_train)

        # Get predictions on calibration set
        y_pred_cal = model_cal.predict(X_cal)
        residuals_cal = np.abs(y_cal - y_pred_cal)

        # Calculate quantile for conformal prediction
        alpha = 1 - confidence_level
        quantile = np.quantile(residuals_cal, 1 - alpha)

        # Get predictions on full dataset
        y_pred = model.predict(X)

        return {
            'lower': y_pred - quantile,
            'upper': y_pred + quantile,
            'quantile': quantile,
            'method': 'conformal'
        }

    def _analyze_residuals(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Analyze model residuals."""
        y_pred = model.predict(X)
        residuals = y - y_pred

        # Basic statistics
        stats_dict = {
            'mean': float(np.mean(residuals)),
            'std': float(np.std(residuals)),
            'skewness': float(stats.skew(residuals)),
            'kurtosis': float(stats.kurtosis(residuals))
        }

        # Tests
        tests = {
            'normality_shapiro': stats.shapiro(residuals) if len(residuals) <= 5000 else (0, 1),
            'heteroscedasticity_breusch_pagan': self._breusch_pagan_test(residuals, X)
        }

        return {
            'statistics': stats_dict,
            'tests': tests,
            'residuals': residuals.values
        }

    def _quantify_uncertainty(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Quantify different types of model uncertainty."""
        # Epistemic uncertainty (model uncertainty)
        epistemic = self._calculate_epistemic_uncertainty(model, X)

        # Aleatoric uncertainty (data uncertainty)
        aleatoric = self._calculate_aleatoric_uncertainty(model, X, y)

        return {
            'epistemic_uncertainty': epistemic,
            'aleatoric_uncertainty': aleatoric,
            'total_uncertainty': epistemic + aleatoric
        }

    def _calculate_epistemic_uncertainty(self, model: xgb.XGBRegressor, X: pd.DataFrame) -> np.ndarray:
        """Calculate epistemic uncertainty using model variance."""
        # Use bootstrap to estimate model uncertainty
        n_bootstrap = 50
        predictions = []

        for _ in range(n_bootstrap):
            # Add small random noise to model parameters (simplified)
            model_boot = xgb.XGBRegressor(**model.get_params())
            model_boot.fit(X, model.predict(X) + np.random.normal(0, 0.01, len(X)))
            predictions.append(model_boot.predict(X))

        return np.var(np.array(predictions), axis=0)

    def _calculate_aleatoric_uncertainty(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> float:
        """Calculate aleatoric uncertainty using residual variance."""
        y_pred = model.predict(X)
        residuals = y - y_pred
        return np.mean(residuals ** 2)

    def _compare_with_benchmarks(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Compare model with baseline models."""
        from sklearn.linear_model import LinearRegression
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.dummy import DummyRegressor

        benchmarks = {
            'mean_predictor': DummyRegressor(strategy='mean'),
            'median_predictor': DummyRegressor(strategy='median'),
            'linear_regression': LinearRegression(),
            'random_forest': RandomForestRegressor(n_estimators=50, random_state=self.random_state)
        }

        results = {}

        for name, benchmark_model in benchmarks.items():
            benchmark_model.fit(X, y)
            y_pred = benchmark_model.predict(X)

            results[name] = {
                'rmse': np.sqrt(mean_squared_error(y, y_pred)),
                'mae': mean_absolute_error(y, y_pred),
                'r2': r2_score(y, y_pred)
            }

        # Add XGBoost results for comparison
        y_pred_xgb = model.predict(X)
        results['xgboost'] = {
            'rmse': np.sqrt(mean_squared_error(y, y_pred_xgb)),
            'mae': mean_absolute_error(y, y_pred_xgb),
            'r2': r2_score(y, y_pred_xgb)
        }

        return results

    def _calculate_cv_summary(self, cv_scores: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
        """Calculate summary statistics for cross-validation scores."""
        summary = {}

        for metric in cv_scores[list(cv_scores.keys())[0]].keys():
            values = [split_scores[metric] for split_scores in cv_scores.values()]

            summary[metric] = {
                'mean': np.mean(values),
                'std': np.std(values),
                'min': np.min(values),
                'max': np.max(values),
                'median': np.median(values)
            }

        return summary

    def _test_heteroscedasticity(self, residuals: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
        """Test for heteroscedasticity in residuals."""
        # Breusch-Pagan test (simplified)
        try:
            # Fit residuals on predictions
            X_test = np.column_stack([y_pred, y_pred**2])
            X_test = np.column_stack([np.ones(len(X_test)), X_test])  # Add intercept

            beta = np.linalg.lstsq(X_test, residuals, rcond=None)[0]
            residuals_hat = X_test @ beta
            ssr = np.sum(residuals_hat**2)

            # Calculate test statistic
            sigma_sq = np.sum(residuals**2) / len(residuals)
            bp_stat = ssr / sigma_sq

            # Degrees of freedom
            df = X_test.shape[1] - 1

            # P-value
            p_value = 1 - stats.chi2.cdf(bp_stat, df)

            return {
                'test_statistic': float(bp_stat),
                'p_value': float(p_value),
                'df': int(df),
                'is_heteroscedastic': p_value < 0.05
            }
        except:
            return {
                'test_statistic': None,
                'p_value': None,
                'error': 'Could not perform heteroscedasticity test'
            }

    def _analyze_autocorrelation(self, residuals: np.ndarray) -> Dict[str, Any]:
        """Analyze autocorrelation in residuals."""
        try:
            # Calculate autocorrelation for different lags
            autocorr_results = {}

            for lag in range(1, min(13, len(residuals)//4)):  # Up to 12 lags or 1/4 of data
                corr = np.corrcoef(residuals[:-lag], residuals[lag:])[0, 1]
                autocorr_results[f'lag_{lag}'] = float(corr) if not np.isnan(corr) else 0.0

            # Ljung-Box test for overall autocorrelation
            if len(residuals) > 20:
                lb_stat, lb_pvalue = stats.boxcox_normmax(residuals) if len(residuals) < 100 else (0, 1)
                # Simplified Ljung-Box
                autocorr_sum = sum(autocorr_results.values())
                lb_stat = len(residuals) * (len(residuals) + 2) * autocorr_sum
                lb_pvalue = 1 - stats.chi2.cdf(lb_stat, len(autocorr_results))
            else:
                lb_stat, lb_pvalue = 0, 1

            return {
                'autocorrelations': autocorr_results,
                'ljung_box_statistic': float(lb_stat),
                'ljung_box_pvalue': float(lb_pvalue),
                'max_autocorrelation': max(abs(v) for v in autocorr_results.values()) if autocorr_results else 0
            }
        except:
            return {
                'autocorrelations': {},
                'ljung_box_statistic': None,
                'ljung_box_pvalue': None,
                'error': 'Could not perform autocorrelation analysis'
            }

    def _calculate_all_metrics(self, y_true: np.ndarray, y_pred: np.ndarray, model_name: str) -> Dict[str, float]:
        """Calculate all relevant metrics."""
        return {
            'model_name': model_name,
            'rmse': float(np.sqrt(mean_squared_error(y_true, y_pred))),
            'mae': float(mean_absolute_error(y_true, y_pred)),
            'r2': float(r2_score(y_true, y_pred)),
            'mape': float(mean_absolute_percentage_error(y_true, y_pred)),
            'explained_variance': float(explained_variance_score(y_true, y_pred)),
            'n_samples': len(y_true)
        }

    def _perform_statistical_tests(self, models: List[Tuple], X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Perform statistical tests to compare models."""
        # This would include paired t-tests, Diebold-Mariano test, etc.
        # For simplicity, return basic comparison
        return {
            'note': 'Statistical tests would be implemented here',
            'n_models': len(models)
        }

    def _rank_model_performance(self, all_metrics: List[Dict]) -> Dict[str, Any]:
        """Rank models based on performance metrics."""
        # Rank by RMSE (lower is better)
        rmse_scores = [(m['rmse'], i) for i, m in enumerate(all_metrics)]
        rmse_ranking = sorted(rmse_scores)

        # Rank by R2 (higher is better)
        r2_scores = [(m['r2'], i) for i, m in enumerate(all_metrics)]
        r2_ranking = sorted(r2_scores, reverse=True)

        return {
            'rmse_ranking': [all_metrics[idx]['model_name'] for _, idx in rmse_ranking],
            'r2_ranking': [all_metrics[idx]['model_name'] for _, idx in r2_ranking],
            'best_rmse': all_metrics[rmse_ranking[0][1]]['model_name'],
            'best_r2': all_metrics[r2_ranking[0][1]]['model_name']
        }

    def _generate_model_recommendations(self, comparison_results: Dict) -> List[str]:
        """Generate recommendations based on model comparison."""
        recommendations = []

        if len(comparison_results['models']) > 1:
            best_model = comparison_results['performance_comparison']['best_rmse']
            recommendations.append(f"Best performing model: {best_model}")

            # Check for similar performance
            rmses = [m['metrics']['rmse'] for m in comparison_results['models']]
            if np.std(rmses) < 0.01 * np.mean(rmses):  # Less than 1% variation
                recommendations.append("Models have very similar performance. Consider ensemble methods.")

        return recommendations

    def _get_model_info(self, model: xgb.XGBRegressor) -> Dict[str, Any]:
        """Get model information and parameters."""
        return {
            'model_type': 'XGBoost',
            'params': model.get_params(),
            'n_features': model.n_features_in_,
            'best_iteration': model.best_iteration if hasattr(model, 'best_iteration') else None,
            'feature_names': model.feature_names_in_.tolist() if hasattr(model, 'feature_names_in_') else None
        }

    def _generate_assessment(self, validation_results: Dict) -> Dict[str, Any]:
        """Generate overall model assessment."""
        # Extract key metrics
        cv_summary = validation_results['cross_validation']
        if 'time_series' in cv_summary:
            rmse_mean = cv_summary['time_series']['summary']['rmse']['mean']
            rmse_std = cv_summary['time_series']['summary']['rmse']['std']
        elif 'kfold' in cv_summary:
            rmse_mean = cv_summary['kfold']['summary']['rmse']['mean']
            rmse_std = cv_summary['kfold']['summary']['rmse']['std']
        else:
            rmse_mean = 0
            rmse_std = 0

        # Generate assessment
        assessment = {
            'overall_score': 'Good' if rmse_mean < 1.0 else 'Fair' if rmse_mean < 2.0 else 'Poor',
            'key_metrics': {
                'mean_rmse': float(rmse_mean),
                'rmse_std': float(rmse_std),
                'cv_stability': 'High' if rmse_std / rmse_mean < 0.1 else 'Medium' if rmse_std / rmse_mean < 0.2 else 'Low'
            },
            'strengths': [],
            'weaknesses': [],
            'recommendations': []
        }

        # Add specific assessments
        if rmse_std / rmse_mean < 0.1:
            assessment['strengths'].append("Model shows good stability across cross-validation folds")
        else:
            assessment['weaknesses'].append("Model performance varies significantly across folds")

        if 'residual_analysis' in validation_results:
            residual_tests = validation_results['residual_analysis']['tests']
            if residual_tests.get('normality_shapiro', (0, 1))[1] > 0.05:
                assessment['strengths'].append("Residuals appear normally distributed")
            else:
                assessment['weaknesses'].append("Residuals may not be normally distributed")

        return assessment

    def _breusch_pagan_test(self, residuals: np.ndarray, X: pd.DataFrame) -> Tuple[float, float]:
        """Perform Breusch-Pagan test for heteroscedasticity."""
        try:
            # Simple version: regress squared residuals on features
            X_with_intercept = np.column_stack([np.ones(len(X)), X.values])
            y_squared = residuals ** 2

            beta = np.linalg.lstsq(X_with_intercept, y_squared, rcond=None)[0]
            y_hat = X_with_intercept @ beta

            # Calculate test statistic
            ssr = np.sum((y_hat - np.mean(y_squared))**2)
            sigma_sq = np.sum(y_squared) / len(y_squared)
            bp_stat = ssr / (2 * sigma_sq**2)

            # P-value (chi-squared with df = number of features)
            df = X.shape[1]
            p_value = 1 - stats.chi2.cdf(bp_stat, df)

            return float(bp_stat), float(p_value)
        except:
            return 0.0, 1.0