"""
Model Ensemble for Groundwater Downscaling

This module provides ensemble modeling capabilities for combining multiple XGBoost models,
including weighted ensembles, stacking, and diversity analysis.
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
from sklearn.model_selection import KFold, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.linear_model import LinearRegression, Ridge, Lasso
from sklearn.ensemble import StackingRegressor, VotingRegressor
import xgboost as xgb
from scipy import stats
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from ..models.model_persistence import ModelPersistence


class ModelEnsemble:
    """
    Ensemble modeling for improved groundwater predictions.

    Features:
    - Weighted ensemble strategies based on validation performance
    - Stacking and blending techniques
    - Ensemble diversity and correlation analysis
    - Dynamic weight optimization
    - Ensemble performance monitoring
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model ensemble.

        Args:
            config: Ensemble configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelEnsemble')
        self.storage_manager = StorageManager()
        self.model_persistence = ModelPersistence()

        # Ensemble configuration
        self.random_state = self.config.ml.training.random_state

        # Ensemble storage
        self.ensemble_path = Path(self.config.data.model_path) / "ensembles"
        self.ensemble_path.mkdir(parents=True, exist_ok=True)

        # Set random seed
        np.random.seed(self.random_state)

        self.logger.info("ModelEnsemble initialized with configuration")

    def create_weighted_ensemble(
        self,
        model_paths: List[str],
        weights: Optional[List[float]] = None,
        X_val: Optional[pd.DataFrame] = None,
        y_val: Optional[pd.Series] = None,
        ensemble_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create weighted ensemble of multiple models.

        Args:
            model_paths: List of paths to trained models
            weights: Model weights (optimized if None)
            X_val: Validation features for weight optimization
            y_val: Validation targets for weight optimization
            ensemble_config: Ensemble configuration options

        Returns:
            Dictionary containing ensemble model and metadata
        """
        self.logger.info(f"Creating weighted ensemble with {len(model_paths)} models...")

        # Default ensemble config
        if ensemble_config is None:
            ensemble_config = {
                'weight_optimization': 'validation_performance',
                'combination_method': 'weighted_average',
                'diversity_bonus': True,
                'correlation_penalty': True,
                'performance_monitoring': True
            }

        # Load all models
        models = []
        model_artifacts = []

        for model_path in model_paths:
            try:
                artifact = self.model_persistence.load_model(model_path)
                models.append(artifact['model'])
                model_artifacts.append(artifact)
            except Exception as e:
                self.logger.warning(f"Failed to load model {model_path}: {e}")
                continue

        if len(models) < 2:
            raise ValueError("Need at least 2 models for ensemble")

        # Optimize weights if not provided
        if weights is None:
            weights = self._optimize_ensemble_weights(
                models, X_val, y_val, ensemble_config
            )
        else:
            # Normalize provided weights
            weights = np.array(weights) / np.sum(weights)

        # Create ensemble predictions function
        def ensemble_predict(X):
            predictions = []

            for model in models:
                pred = model.predict(X)
                predictions.append(pred)

            # Weighted combination
            if ensemble_config['combination_method'] == 'weighted_average':
                ensemble_pred = np.average(predictions, axis=0, weights=weights)
            elif ensemble_config['combination_method'] == 'median':
                ensemble_pred = np.median(predictions, axis=0)
            elif ensemble_config['combination_method'] == 'trimmed_mean':
                # Remove outliers and average
                pred_array = np.array(predictions)
                lower_idx = int(0.1 * len(predictions))
                upper_idx = int(0.9 * len(predictions))
                sorted_preds = np.sort(pred_array, axis=0)
                trimmed_preds = sorted_preds[lower_idx:upper_idx]
                ensemble_pred = np.mean(trimmed_preds, axis=0)
            else:
                ensemble_pred = np.average(predictions, axis=0, weights=weights)

            return ensemble_pred

        # Create ensemble metadata
        ensemble_metadata = {
            'ensemble_type': 'weighted_ensemble',
            'n_models': len(models),
            'model_paths': model_paths,
            'weights': weights.tolist(),
            'combination_method': ensemble_config['combination_method'],
            'weight_optimization_method': ensemble_config['weight_optimization'],
            'created_at': datetime.now().isoformat(),
            'model_artifacts': model_artifacts
        }

        # Evaluate ensemble if validation data provided
        ensemble_performance = None
        if X_val is not None and y_val is not None:
            ensemble_performance = self._evaluate_ensemble(
                ensemble_predict, X_val, y_val, models, weights
            )

        ensemble_results = {
            'ensemble_function': ensemble_predict,
            'metadata': ensemble_metadata,
            'performance': ensemble_performance,
            'models': models,
            'model_artifacts': model_artifacts,
            'weights': weights
        }

        self.logger.info(f"Weighted ensemble created with {len(models)} models")
        self.logger.info(f"Ensemble weights: {weights}")

        return ensemble_results

    def create_stacking_ensemble(
        self,
        base_models: List[xgb.XGBRegressor],
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame,
        y_val: pd.Series,
        meta_model_type: str = 'linear',
        stacking_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create stacking ensemble with meta-learner.

        Args:
            base_models: List of base XGBoost models
            X_train: Training features
            y_train: Training targets
            X_val: Validation features
            y_val: Validation targets
            meta_model_type: Type of meta-learner ('linear', 'ridge', 'lasso')
            stacking_config: Stacking configuration options

        Returns:
            Dictionary containing stacking ensemble results
        """
        self.logger.info(f"Creating stacking ensemble with {len(base_models)} base models...")

        # Default stacking config
        if stacking_config is None:
            stacking_config = {
                'cv_folds': 5,
                'passthrough': True,
                'final_estimator_only': False,
                'meta_model_alpha': 1.0
            }

        # Create base model tuples for stacking
        base_model_tuples = [(f'model_{i}', model) for i, model in enumerate(base_models)]

        # Create meta-learner
        if meta_model_type == 'linear':
            meta_model = LinearRegression()
        elif meta_model_type == 'ridge':
            meta_model = Ridge(alpha=stacking_config['meta_model_alpha'])
        elif meta_model_type == 'lasso':
            meta_model = Lasso(alpha=stacking_config['meta_model_alpha'])
        else:
            meta_model = LinearRegression()

        # Create stacking regressor
        stacking_regressor = StackingRegressor(
            estimators=base_model_tuples,
            final_estimator=meta_model,
            cv=KFold(n_splits=stacking_config['cv_folds'], shuffle=True, random_state=self.random_state),
            passthrough=stacking_config['passthrough']
        )

        # Train stacking ensemble
        self.logger.info("Training stacking ensemble...")
        stacking_regressor.fit(X_train, y_train)

        # Evaluate ensemble
        train_predictions = stacking_regressor.predict(X_train)
        val_predictions = stacking_regressor.predict(X_val)

        train_metrics = self._calculate_metrics(y_train, train_predictions)
        val_metrics = self._calculate_metrics(y_val, val_predictions)

        # Analyze meta-learner coefficients
        meta_learner_info = self._analyze_meta_learner(stacking_regressor, meta_model)

        stacking_results = {
            'stacking_regressor': stacking_regressor,
            'base_models': base_models,
            'meta_model': meta_model,
            'performance': {
                'train': train_metrics,
                'validation': val_metrics
            },
            'meta_learner_info': meta_learner_info,
            'metadata': {
                'ensemble_type': 'stacking',
                'n_base_models': len(base_models),
                'meta_model_type': meta_model_type,
                'cv_folds': stacking_config['cv_folds'],
                'created_at': datetime.now().isoformat()
            }
        }

        self.logger.info("Stacking ensemble training completed")
        self.logger.info(f"Train RMSE: {train_metrics['rmse']".4f"}, Val RMSE: {val_metrics['rmse']".4f"}")

        return stacking_results

    def create_bootstrap_ensemble(
        self,
        base_model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_bootstrap_models: int = 10,
        bootstrap_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create bootstrap ensemble from single model.

        Args:
            base_model: Base XGBoost model to bootstrap
            X: Feature matrix
            y: Target variable
            n_bootstrap_models: Number of bootstrap models to create
            bootstrap_config: Bootstrap configuration options

        Returns:
            Dictionary containing bootstrap ensemble results
        """
        self.logger.info(f"Creating bootstrap ensemble with {n_bootstrap_models} models...")

        # Default bootstrap config
        if bootstrap_config is None:
            bootstrap_config = {
                'sample_fraction': 0.8,
                'feature_fraction': 0.8,
                'diversity_enhancement': True,
                'aggregation_method': 'median'
            }

        bootstrap_models = []
        bootstrap_weights = []

        n_samples = len(X)

        for i in range(n_bootstrap_models):
            # Create bootstrap sample
            sample_indices = np.random.choice(
                n_samples,
                size=int(n_samples * bootstrap_config['sample_fraction']),
                replace=True
            )

            X_boot = X.iloc[sample_indices]
            y_boot = y.iloc[sample_indices]

            # Create model variant with diversity enhancement
            model_params = base_model.get_params()

            if bootstrap_config['diversity_enhancement']:
                # Introduce controlled diversity
                model_params['learning_rate'] *= np.random.uniform(0.9, 1.1)
                model_params['subsample'] = min(1.0, model_params.get('subsample', 0.8) * np.random.uniform(0.9, 1.1))
                model_params['colsample_bytree'] = min(1.0, model_params.get('colsample_bytree', 0.8) * np.random.uniform(0.9, 1.1))

            # Train bootstrap model
            bootstrap_model = xgb.XGBRegressor(**model_params, random_state=self.random_state + i)
            bootstrap_model.fit(X_boot, y_boot)

            bootstrap_models.append(bootstrap_model)

            # Calculate weight based on out-of-bag performance
            oob_mask = ~np.isin(np.arange(n_samples), sample_indices)
            if oob_mask.sum() > 0:
                X_oob = X.iloc[oob_mask]
                y_oob = y.iloc[oob_mask]
                oob_pred = bootstrap_model.predict(X_oob)
                oob_rmse = np.sqrt(mean_squared_error(y_oob, oob_pred))
                # Convert to weight (lower RMSE = higher weight)
                weight = 1.0 / (1.0 + oob_rmse)
            else:
                weight = 1.0 / n_bootstrap_models  # Equal weight if no OOB

            bootstrap_weights.append(weight)

        # Normalize weights
        bootstrap_weights = np.array(bootstrap_weights) / np.sum(bootstrap_weights)

        # Create ensemble prediction function
        def bootstrap_ensemble_predict(X_new):
            predictions = []

            for model in bootstrap_models:
                pred = model.predict(X_new)
                predictions.append(pred)

            # Combine predictions
            if bootstrap_config['aggregation_method'] == 'weighted_average':
                ensemble_pred = np.average(predictions, axis=0, weights=bootstrap_weights)
            elif bootstrap_config['aggregation_method'] == 'median':
                ensemble_pred = np.median(predictions, axis=0)
            elif bootstrap_config['aggregation_method'] == 'trimmed_mean':
                pred_array = np.array(predictions)
                lower_idx = max(1, int(0.1 * len(predictions)))
                upper_idx = min(len(predictions) - 1, int(0.9 * len(predictions)))
                sorted_preds = np.sort(pred_array, axis=0)
                ensemble_pred = np.mean(sorted_preds[lower_idx:upper_idx], axis=0)
            else:
                ensemble_pred = np.average(predictions, axis=0, weights=bootstrap_weights)

            return ensemble_pred

        # Evaluate bootstrap ensemble
        ensemble_predictions = bootstrap_ensemble_predict(X)
        ensemble_metrics = self._calculate_metrics(y, ensemble_predictions)

        bootstrap_results = {
            'ensemble_function': bootstrap_ensemble_predict,
            'bootstrap_models': bootstrap_models,
            'bootstrap_weights': bootstrap_weights.tolist(),
            'performance': ensemble_metrics,
            'diversity_metrics': self._calculate_ensemble_diversity(bootstrap_models, X),
            'metadata': {
                'ensemble_type': 'bootstrap',
                'n_bootstrap_models': n_bootstrap_models,
                'base_model_params': base_model.get_params(),
                'aggregation_method': bootstrap_config['aggregation_method'],
                'created_at': datetime.now().isoformat()
            }
        }

        self.logger.info("Bootstrap ensemble created successfully")
        self.logger.info(f"Ensemble RMSE: {ensemble_metrics['rmse']".4f"}")

        return bootstrap_results

    def optimize_ensemble_weights(
        self,
        models: List[xgb.XGBRegressor],
        X_val: pd.DataFrame,
        y_val: pd.Series,
        optimization_method: str = 'differential_evolution',
        constraint: str = 'sum_to_one'
    ) -> np.ndarray:
        """
        Optimize ensemble weights using various methods.

        Args:
            models: List of models for ensemble
            X_val: Validation features
            y_val: Validation targets
            optimization_method: Weight optimization method
            constraint: Weight constraint ('sum_to_one', 'positive_only')

        Returns:
            Optimized ensemble weights
        """
        self.logger.info(f"Optimizing ensemble weights using {optimization_method}...")

        # Get predictions from all models
        model_predictions = []

        for model in models:
            pred = model.predict(X_val)
            model_predictions.append(pred)

        model_predictions = np.array(model_predictions)

        if optimization_method == 'differential_evolution':
            weights = self._optimize_weights_differential_evolution(
                model_predictions, y_val, constraint
            )
        elif optimization_method == 'coordinate_descent':
            weights = self._optimize_weights_coordinate_descent(
                model_predictions, y_val, constraint
            )
        elif optimization_method == 'nonlinear_optimization':
            weights = self._optimize_weights_nonlinear(
                model_predictions, y_val, constraint
            )
        else:
            # Default to equal weights
            weights = np.ones(len(models)) / len(models)

        return weights

    def analyze_ensemble_diversity(
        self,
        models: List[xgb.XGBRegressor],
        X: pd.DataFrame,
        diversity_metrics: List[str] = ['correlation', 'disagreement', 'variance']
    ) -> Dict[str, Any]:
        """
        Analyze diversity among ensemble models.

        Args:
            models: List of models to analyze
            X: Feature matrix for prediction
            diversity_metrics: List of diversity metrics to calculate

        Returns:
            Dictionary containing diversity analysis results
        """
        self.logger.info(f"Analyzing ensemble diversity using {len(diversity_metrics)} metrics...")

        # Get predictions from all models
        predictions = []
        for model in models:
            pred = model.predict(X)
            predictions.append(pred)

        predictions = np.array(predictions)

        diversity_results = {
            'n_models': len(models),
            'prediction_correlations': {},
            'diversity_metrics': {},
            'pairwise_diversity': {}
        }

        # Calculate pairwise correlations
        for i in range(len(models)):
            for j in range(i + 1, len(models)):
                corr = np.corrcoef(predictions[i], predictions[j])[0, 1]
                diversity_results['prediction_correlations'][f'model_{i}_model_{j}'] = float(corr)

        # Calculate diversity metrics
        if 'correlation' in diversity_metrics:
            # Average correlation between models
            correlations = list(diversity_results['prediction_correlations'].values())
            diversity_results['diversity_metrics']['correlation'] = float(np.mean(correlations))

        if 'disagreement' in diversity_metrics:
            # Average disagreement (1 - |correlation|)
            correlations = list(diversity_results['prediction_correlations'].values())
            disagreement = 1.0 - np.abs(correlations)
            diversity_results['diversity_metrics']['disagreement'] = float(np.mean(disagreement))

        if 'variance' in diversity_metrics:
            # Variance in predictions across models
            prediction_variance = np.var(predictions, axis=0)
            diversity_results['diversity_metrics']['variance'] = {
                'mean': float(np.mean(prediction_variance)),
                'std': float(np.std(prediction_variance)),
                'min': float(np.min(prediction_variance)),
                'max': float(np.max(prediction_variance))
            }

        # Calculate pairwise diversity measures
        for i in range(len(models)):
            for j in range(i + 1, len(models)):
                pair_key = f'model_{i}_model_{j}'

                # Prediction difference
                pred_diff = np.mean(np.abs(predictions[i] - predictions[j]))
                diversity_results['pairwise_diversity'][pair_key] = {
                    'prediction_difference': float(pred_diff),
                    'correlation': diversity_results['prediction_correlations'][pair_key]
                }

        # Overall diversity assessment
        diversity_results['diversity_assessment'] = self._assess_ensemble_diversity(diversity_results)

        return diversity_results

    def _optimize_ensemble_weights(
        self,
        models: List[xgb.XGBRegressor],
        X_val: pd.DataFrame,
        y_val: pd.Series,
        config: Dict
    ) -> np.ndarray:
        """Optimize ensemble weights based on validation performance."""
        if config['weight_optimization'] == 'validation_performance':
            return self._optimize_weights_validation_performance(models, X_val, y_val)
        elif config['weight_optimization'] == 'cross_validation':
            return self._optimize_weights_cross_validation(models, X_val, y_val)
        elif config['weight_optimization'] == 'diversity_aware':
            return self._optimize_weights_diversity_aware(models, X_val, y_val, config)
        else:
            return self._optimize_weights_validation_performance(models, X_val, y_val)

    def _optimize_weights_validation_performance(
        self,
        models: List[xgb.XGBRegressor],
        X_val: pd.DataFrame,
        y_val: pd.Series
    ) -> np.ndarray:
        """Optimize weights based on individual model validation performance."""
        model_performances = []

        for model in models:
            pred = model.predict(X_val)
            rmse = np.sqrt(mean_squared_error(y_val, pred))
            model_performances.append(rmse)

        # Convert RMSE to weights (lower RMSE = higher weight)
        weights = 1.0 / (np.array(model_performances) + 1e-8)
        weights = weights / np.sum(weights)

        return weights

    def _optimize_weights_cross_validation(
        self,
        models: List[xgb.XGBRegressor],
        X: pd.DataFrame,
        y: pd.Series
    ) -> np.ndarray:
        """Optimize weights using cross-validation."""
        # Simple CV-based weight optimization
        n_models = len(models)

        # Use coordinate descent-like approach
        weights = np.ones(n_models) / n_models

        for _ in range(10):  # 10 iterations
            best_weights = weights.copy()
            best_score = float('inf')

            for i in range(n_models):
                # Try different weights for model i
                for weight_factor in [0.5, 0.8, 1.0, 1.2, 1.5]:
                    test_weights = weights.copy()
                    test_weights[i] *= weight_factor
                    test_weights = test_weights / np.sum(test_weights)  # Renormalize

                    # Evaluate ensemble
                    ensemble_pred = self._weighted_prediction(models, X, test_weights)
                    score = np.sqrt(mean_squared_error(y, ensemble_pred))

                    if score < best_score:
                        best_score = score
                        best_weights = test_weights.copy()

            weights = best_weights

        return weights

    def _optimize_weights_diversity_aware(
        self,
        models: List[xgb.XGBRegressor],
        X_val: pd.DataFrame,
        y_val: pd.Series,
        config: Dict
    ) -> np.ndarray:
        """Optimize weights considering both performance and diversity."""
        # Get individual model predictions
        predictions = []
        for model in models:
            pred = model.predict(X_val)
            predictions.append(pred)

        predictions = np.array(predictions)

        # Calculate performance scores (negative RMSE for minimization)
        performance_scores = []
        for pred in predictions:
            rmse = np.sqrt(mean_squared_error(y_val, pred))
            performance_scores.append(-rmse)  # Negative for minimization

        # Calculate diversity scores (correlation-based)
        diversity_scores = []
        for i, pred_i in enumerate(predictions):
            correlations = []
            for j, pred_j in enumerate(predictions):
                if i != j:
                    corr = np.corrcoef(pred_i, pred_j)[0, 1]
                    correlations.append(abs(corr))
            avg_correlation = np.mean(correlations)
            diversity_score = 1.0 - avg_correlation  # Higher is more diverse
            diversity_scores.append(diversity_score)

        # Combine performance and diversity
        if config['diversity_bonus']:
            combined_scores = np.array(performance_scores) + 0.1 * np.array(diversity_scores)
        else:
            combined_scores = np.array(performance_scores)

        # Apply correlation penalty if enabled
        if config['correlation_penalty']:
            for i in range(len(models)):
                # Penalize highly correlated models
                correlations = []
                for j in range(len(models)):
                    if i != j:
                        corr = np.corrcoef(predictions[i], predictions[j])[0, 1]
                        correlations.append(abs(corr))

                avg_correlation = np.mean(correlations)
                if avg_correlation > 0.8:  # High correlation threshold
                    combined_scores[i] *= 0.9  # Penalty

        # Convert to weights
        weights = combined_scores - np.min(combined_scores) + 0.1  # Ensure positive
        weights = weights / np.sum(weights)

        return weights

    def _weighted_prediction(self, models: List[xgb.XGBRegressor], X: pd.DataFrame, weights: np.ndarray) -> np.ndarray:
        """Generate weighted predictions from multiple models."""
        predictions = []

        for model in models:
            pred = model.predict(X)
            predictions.append(pred)

        return np.average(predictions, axis=0, weights=weights)

    def _evaluate_ensemble(
        self,
        ensemble_predict: Callable,
        X_val: pd.DataFrame,
        y_val: pd.Series,
        base_models: List[xgb.XGBRegressor],
        weights: np.ndarray
    ) -> Dict[str, Any]:
        """Evaluate ensemble performance."""
        # Ensemble predictions
        ensemble_pred = ensemble_predict(X_val)

        # Individual model predictions for comparison
        individual_predictions = []
        individual_metrics = []

        for model in base_models:
            pred = model.predict(X_val)
            individual_predictions.append(pred)
            metrics = self._calculate_metrics(y_val, pred)
            individual_metrics.append(metrics)

        # Ensemble metrics
        ensemble_metrics = self._calculate_metrics(y_val, ensemble_pred)

        # Calculate improvement over best individual model
        individual_rmses = [m['rmse'] for m in individual_metrics]
        best_individual_rmse = min(individual_rmses)
        improvement = (best_individual_rmse - ensemble_metrics['rmse']) / best_individual_rmse

        return {
            'ensemble_metrics': ensemble_metrics,
            'individual_metrics': individual_metrics,
            'improvement_over_best': float(improvement),
            'diversity_bonus': improvement > 0.02,  # More than 2% improvement
            'weights_effectiveness': self._assess_weight_effectiveness(weights, individual_rmses)
        }

    def _calculate_metrics(self, y_true: pd.Series, y_pred: np.ndarray) -> Dict[str, float]:
        """Calculate comprehensive metrics."""
        return {
            'rmse': float(np.sqrt(mean_squared_error(y_true, y_pred))),
            'mae': float(mean_absolute_error(y_true, y_pred)),
            'r2': float(r2_score(y_true, y_pred)),
            'mape': float(np.mean(np.abs((y_true - y_pred) / (y_true + 1e-8))) * 100)
        }

    def _analyze_meta_learner(self, stacking_regressor: StackingRegressor, meta_model) -> Dict[str, Any]:
        """Analyze meta-learner in stacking ensemble."""
        try:
            # Get meta-learner coefficients if linear model
            if hasattr(meta_model, 'coef_'):
                coefficients = meta_model.coef_

                # Map coefficients to model names
                model_names = [name for name, _ in stacking_regressor.estimators_]
                coef_dict = dict(zip(model_names, coefficients))

                return {
                    'coefficients': coef_dict,
                    'intercept': float(meta_model.intercept_),
                    'coefficient_magnitude': float(np.sum(np.abs(coefficients))),
                    'dominant_models': [name for name, coef in coef_dict.items() if abs(coef) > np.mean(np.abs(coefficients))]
                }
            else:
                return {
                    'note': 'Meta-learner does not provide interpretable coefficients',
                    'model_type': meta_model.__class__.__name__
                }
        except Exception as e:
            return {'error': f'Failed to analyze meta-learner: {e}'}

    def _calculate_ensemble_diversity(self, models: List[xgb.XGBRegressor], X: pd.DataFrame) -> Dict[str, Any]:
        """Calculate diversity metrics for ensemble."""
        predictions = []
        for model in models:
            pred = model.predict(X)
            predictions.append(pred)

        predictions = np.array(predictions)

        # Prediction correlation matrix
        correlation_matrix = np.corrcoef(predictions)

        # Diversity metrics
        diversity_metrics = {
            'mean_correlation': float(np.mean(correlation_matrix[np.triu_indices(len(models), k=1)])),
            'max_correlation': float(np.max(correlation_matrix[np.triu_indices(len(models), k=1)])),
            'min_correlation': float(np.min(correlation_matrix[np.triu_indices(len(models), k=1)])),
            'correlation_std': float(np.std(correlation_matrix[np.triu_indices(len(models), k=1)]))
        }

        # Prediction variance
        prediction_variance = np.var(predictions, axis=0)
        diversity_metrics['prediction_variance'] = {
            'mean': float(np.mean(prediction_variance)),
            'std': float(np.std(prediction_variance))
        }

        return diversity_metrics

    def _assess_ensemble_diversity(self, diversity_results: Dict) -> Dict[str, Any]:
        """Assess overall ensemble diversity."""
        mean_correlation = diversity_results['diversity_metrics'].get('correlation', 0)

        if mean_correlation < 0.3:
            diversity_level = 'high'
            assessment = 'Ensemble shows good diversity'
        elif mean_correlation < 0.6:
            diversity_level = 'medium'
            assessment = 'Ensemble has moderate diversity'
        else:
            diversity_level = 'low'
            assessment = 'Ensemble may lack sufficient diversity'

        return {
            'diversity_level': diversity_level,
            'assessment': assessment,
            'recommendations': self._get_diversity_recommendations(diversity_level)
        }

    def _get_diversity_recommendations(self, diversity_level: str) -> List[str]:
        """Get recommendations based on diversity level."""
        if diversity_level == 'high':
            return ["Ensemble diversity is good", "Consider if additional models would help"]
        elif diversity_level == 'medium':
            return ["Consider adding more diverse models", "Try different model architectures"]
        else:
            return ["Low diversity detected", "Add more diverse models", "Consider different feature sets"]

    def _assess_weight_effectiveness(self, weights: np.ndarray, individual_rmses: List[float]) -> Dict[str, Any]:
        """Assess how effective the ensemble weights are."""
        # Compare weights with inverse RMSE (should be correlated)
        inverse_rmses = 1.0 / (np.array(individual_rmses) + 1e-8)
        inverse_rmses = inverse_rmses / np.sum(inverse_rmses)

        # Calculate correlation between weights and inverse RMSE
        correlation = np.corrcoef(weights, inverse_rmses)[0, 1]

        return {
            'weight_rmse_correlation': float(correlation),
            'effective_weighting': abs(correlation) > 0.5,
            'weight_distribution': {
                'min': float(np.min(weights)),
                'max': float(np.max(weights)),
                'std': float(np.std(weights))
            }
        }

    def _optimize_weights_differential_evolution(
        self,
        predictions: np.ndarray,
        y_true: pd.Series,
        constraint: str
    ) -> np.ndarray:
        """Optimize weights using differential evolution."""
        from scipy.optimize import differential_evolution

        n_models = predictions.shape[0]

        def objective(weights):
            weights = np.array(weights)
            if constraint == 'sum_to_one':
                weights = weights / np.sum(weights)  # Normalize

            ensemble_pred = np.average(predictions, axis=0, weights=weights)
            return np.sqrt(mean_squared_error(y_true, ensemble_pred))

        # Bounds for weights
        bounds = [(0.1, 2.0)] * n_models  # Allow some models to have higher weight

        # Optimize
        result = differential_evolution(
            objective, bounds,
            maxiter=100, popsize=15,
            seed=self.random_state
        )

        optimal_weights = result.x
        if constraint == 'sum_to_one':
            optimal_weights = optimal_weights / np.sum(optimal_weights)

        return optimal_weights

    def _optimize_weights_coordinate_descent(
        self,
        predictions: np.ndarray,
        y_true: pd.Series,
        constraint: str
    ) -> np.ndarray:
        """Optimize weights using coordinate descent."""
        n_models = predictions.shape[0]
        weights = np.ones(n_models) / n_models

        for _ in range(20):  # 20 iterations
            for i in range(n_models):
                # Try different weight for model i
                best_weight = weights[i]
                best_score = float('inf')

                for factor in [0.5, 0.8, 1.0, 1.2, 1.5]:
                    test_weights = weights.copy()
                    test_weights[i] *= factor

                    if constraint == 'sum_to_one':
                        test_weights = test_weights / np.sum(test_weights)

                    ensemble_pred = np.average(predictions, axis=0, weights=test_weights)
                    score = np.sqrt(mean_squared_error(y_true, ensemble_pred))

                    if score < best_score:
                        best_score = score
                        best_weight = test_weights[i]

                weights[i] = best_weight

            if constraint == 'sum_to_one':
                weights = weights / np.sum(weights)

        return weights

    def _optimize_weights_nonlinear(
        self,
        predictions: np.ndarray,
        y_true: pd.Series,
        constraint: str
    ) -> np.ndarray:
        """Optimize weights using nonlinear optimization."""
        from scipy.optimize import minimize

        n_models = predictions.shape[0]

        def objective(weights):
            weights = np.abs(weights)  # Ensure positive weights
            if constraint == 'sum_to_one':
                weights = weights / np.sum(weights)

            ensemble_pred = np.average(predictions, axis=0, weights=weights)
            return np.sqrt(mean_squared_error(y_true, ensemble_pred))

        # Initial weights
        initial_weights = np.ones(n_models) / n_models

        # Constraints
        constraints = []
        if constraint == 'sum_to_one':
            constraints.append({'type': 'eq', 'fun': lambda w: np.sum(w) - 1.0})

        # Bounds
        bounds = [(0.01, 2.0)] * n_models

        # Optimize
        result = minimize(
            objective, initial_weights, method='SLSQP',
            bounds=bounds, constraints=constraints
        )

        optimal_weights = np.abs(result.x)
        if constraint == 'sum_to_one':
            optimal_weights = optimal_weights / np.sum(optimal_weights)

        return optimal_weights

    def save_ensemble(self, ensemble_results: Dict[str, Any], ensemble_name: str, version: Optional[str] = None) -> str:
        """
        Save ensemble model to disk.

        Args:
            ensemble_results: Ensemble results from creation functions
            ensemble_name: Name for the ensemble
            version: Version string (auto-generated if None)

        Returns:
            Path to saved ensemble
        """
        if version is None:
            version = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Create ensemble directory
        ensemble_dir = self.ensemble_path / ensemble_name / version
        ensemble_dir.mkdir(parents=True, exist_ok=True)

        # Save ensemble metadata
        metadata_path = ensemble_dir / "ensemble_metadata.json"
        with open(metadata_path, 'w') as f:
            json.dump(ensemble_results['metadata'], f, indent=2, default=str)

        # Save base models if available
        if 'model_artifacts' in ensemble_results:
            for i, artifact in enumerate(ensemble_results['model_artifacts']):
                model_path = ensemble_dir / f"base_model_{i}.pkl"
                with open(model_path, 'wb') as f:
                    pickle.dump(artifact, f)

        # Save stacking regressor if available
        if 'stacking_regressor' in ensemble_results:
            stacking_path = ensemble_dir / "stacking_regressor.pkl"
            with open(stacking_path, 'wb') as f:
                pickle.dump(ensemble_results['stacking_regressor'], f)

        self.logger.info(f"Ensemble saved to {ensemble_dir}")
        return str(ensemble_dir)

    def load_ensemble(self, ensemble_path: str) -> Dict[str, Any]:
        """
        Load ensemble from disk.

        Args:
            ensemble_path: Path to saved ensemble

        Returns:
            Loaded ensemble results
        """
        ensemble_dir = Path(ensemble_path)

        # Load metadata
        metadata_path = ensemble_dir / "ensemble_metadata.json"
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)

        # Load base models if available
        model_artifacts = []
        for model_file in ensemble_dir.glob("base_model_*.pkl"):
            with open(model_file, 'rb') as f:
                artifact = pickle.load(f)
            model_artifacts.append(artifact)

        # Load stacking regressor if available
        stacking_path = ensemble_dir / "stacking_regressor.pkl"
        stacking_regressor = None
        if stacking_path.exists():
            with open(stacking_path, 'rb') as f:
                stacking_regressor = pickle.load(f)

        ensemble_results = {
            'metadata': metadata,
            'model_artifacts': model_artifacts,
            'stacking_regressor': stacking_regressor
        }

        self.logger.info(f"Ensemble loaded from {ensemble_path}")
        return ensemble_results

    def compare_ensembles(
        self,
        ensembles: List[Dict[str, Any]],
        X_test: pd.DataFrame,
        y_test: pd.Series
    ) -> Dict[str, Any]:
        """
        Compare multiple ensemble approaches.

        Args:
            ensembles: List of ensemble results to compare
            X_test: Test features
            y_test: Test targets

        Returns:
            Ensemble comparison results
        """
        comparison_results = {
            'ensembles': [],
            'performance_comparison': {},
            'ranking': {},
            'recommendations': []
        }

        for i, ensemble in enumerate(ensembles):
            # Evaluate ensemble
            if 'ensemble_function' in ensemble:
                predictions = ensemble['ensemble_function'](X_test)
            elif 'stacking_regressor' in ensemble:
                predictions = ensemble['stacking_regressor'].predict(X_test)
            else:
                continue

            metrics = self._calculate_metrics(y_test, predictions)

            ensemble_info = {
                'ensemble_index': i,
                'ensemble_type': ensemble['metadata'].get('ensemble_type', 'unknown'),
                'n_models': ensemble['metadata'].get('n_models', 0),
                'performance': metrics
            }

            comparison_results['ensembles'].append(ensemble_info)

        # Rank ensembles
        rmse_scores = [(e['performance']['rmse'], i) for i, e in enumerate(comparison_results['ensembles'])]
        rmse_ranking = sorted(rmse_scores)

        comparison_results['ranking'] = {
            'by_rmse': [comparison_results['ensembles'][idx]['ensemble_type'] for _, idx in rmse_ranking]
        }

        # Generate recommendations
        if len(comparison_results['ensembles']) > 1:
            best_ensemble = comparison_results['ensembles'][rmse_ranking[0][1]]
            comparison_results['recommendations'].append(f"Best ensemble: {best_ensemble['ensemble_type']}")

        return comparison_results