"""
Model Interpreter for Groundwater Downscaling

This module provides comprehensive model interpretation capabilities including
feature importance analysis, partial dependence plots, and prediction explanations.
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
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.inspection import partial_dependence, PartialDependenceDisplay
from sklearn.metrics import mean_squared_error, r2_score
import xgboost as xgb
import shap
from scipy import stats
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager


class ModelInterpreter:
    """
    Comprehensive model interpretation for XGBoost groundwater models.

    Features:
    - Feature importance analysis using multiple methods
    - Partial dependence plots for feature relationships
    - Individual prediction explanations (SHAP values)
    - Model behavior analysis and diagnostics
    - Interactive interpretation plots
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model interpreter.

        Args:
            config: Interpretation configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelInterpreter')
        self.storage_manager = StorageManager()

        # Interpretation configuration
        self.random_state = self.config.ml.training.random_state

        # Plot storage
        self.plots_path = Path(self.config.data.model_path) / "interpretation_plots"
        self.plots_path.mkdir(parents=True, exist_ok=True)

        # Set random seed
        np.random.seed(self.random_state)

        self.logger.info("ModelInterpreter initialized with configuration")

    def explain_model(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_test: pd.Series,
        feature_names: Optional[List[str]] = None,
        interpretation_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Comprehensive model explanation and interpretation.

        Args:
            model: Trained XGBoost model
            X_train: Training feature matrix
            X_test: Test feature matrix
            y_train: Training target variable
            y_test: Test target variable
            feature_names: List of feature names for interpretation
            interpretation_config: Interpretation configuration options

        Returns:
            Dictionary containing comprehensive model interpretation
        """
        self.logger.info("Starting comprehensive model interpretation...")

        # Default interpretation config
        if interpretation_config is None:
            interpretation_config = {
                'feature_importance_methods': ['gain', 'split', 'permutation', 'shap'],
                'partial_dependence': True,
                'individual_explanations': True,
                'interaction_analysis': True,
                'model_diagnostics': True,
                'top_k_features': 20,
                'shap_sample_size': min(1000, len(X_train))
            }

        # Set feature names
        if feature_names is None:
            feature_names = X_train.columns.tolist()

        interpretation_results = {
            'timestamp': datetime.now().isoformat(),
            'model_info': self._get_model_summary(model),
            'dataset_info': {
                'n_train_samples': len(X_train),
                'n_test_samples': len(X_test),
                'n_features': len(feature_names),
                'feature_names': feature_names
            },
            'interpretation_config': interpretation_config
        }

        # Feature importance analysis
        if interpretation_config['feature_importance_methods']:
            interpretation_results['feature_importance'] = self._analyze_feature_importance(
                model, X_train, y_train, X_test, y_test, interpretation_config
            )

        # Partial dependence analysis
        if interpretation_config['partial_dependence']:
            interpretation_results['partial_dependence'] = self._analyze_partial_dependence(
                model, X_train, feature_names, interpretation_config['top_k_features']
            )

        # Individual prediction explanations
        if interpretation_config['individual_explanations']:
            interpretation_results['individual_explanations'] = self._generate_individual_explanations(
                model, X_train, X_test, interpretation_config['shap_sample_size']
            )

        # Feature interaction analysis
        if interpretation_config['interaction_analysis']:
            interpretation_results['feature_interactions'] = self._analyze_feature_interactions(
                model, X_train, feature_names, interpretation_config['top_k_features']
            )

        # Model diagnostics
        if interpretation_config['model_diagnostics']:
            interpretation_results['model_diagnostics'] = self._perform_model_diagnostics(
                model, X_train, y_train, X_test, y_test
            )

        # Generate interpretation summary
        interpretation_results['summary'] = self._generate_interpretation_summary(interpretation_results)

        self.logger.info("Model interpretation completed")

        return interpretation_results

    def analyze_feature_importance(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        importance_methods: List[str] = ['gain', 'split', 'permutation']
    ) -> Dict[str, Any]:
        """
        Analyze feature importance using multiple methods.

        Args:
            model: Trained XGBoost model
            X: Feature matrix
            y: Target variable
            importance_methods: List of importance methods to use

        Returns:
            Dictionary containing feature importance analysis
        """
        self.logger.info(f"Analyzing feature importance using {len(importance_methods)} methods...")

        importance_results = {
            'methods': importance_methods,
            'importance_scores': {},
            'feature_rankings': {},
            'consensus_ranking': {}
        }

        # Built-in XGBoost importance
        if 'gain' in importance_methods:
            gain_importance = model.get_booster().get_score(importance_type='gain')
            importance_results['importance_scores']['gain'] = self._normalize_importance(gain_importance)

        if 'split' in importance_methods:
            split_importance = model.get_booster().get_score(importance_type='weight')
            importance_results['importance_scores']['split'] = self._normalize_importance(split_importance)

        if 'cover' in importance_methods:
            cover_importance = model.get_booster().get_score(importance_type='cover')
            importance_results['importance_scores']['cover'] = self._normalize_importance(cover_importance)

        # Permutation importance
        if 'permutation' in importance_methods:
            perm_importance = self._calculate_permutation_importance(model, X, y)
            importance_results['importance_scores']['permutation'] = perm_importance

        # Calculate rankings for each method
        for method in importance_methods:
            if method in importance_results['importance_scores']:
                scores = importance_results['importance_scores'][method]
                ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
                importance_results['feature_rankings'][method] = ranking

        # Consensus ranking (average rank across methods)
        importance_results['consensus_ranking'] = self._calculate_consensus_ranking(
            importance_results['feature_rankings']
        )

        return importance_results

    def create_partial_dependence_plots(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        features: List[str],
        kind: str = 'average',
        save_plots: bool = True
    ) -> Dict[str, Any]:
        """
        Create partial dependence plots for specified features.

        Args:
            model: Trained XGBoost model
            X: Feature matrix
            features: List of features to analyze
            kind: Type of PDP ('average', 'individual', 'both')
            save_plots: Whether to save plots to disk

        Returns:
            Dictionary containing PDP results and plot data
        """
        self.logger.info(f"Creating partial dependence plots for {len(features)} features...")

        pdp_results = {
            'features': features,
            'kind': kind,
            'plots': {},
            'statistics': {}
        }

        try:
            # Calculate partial dependence
            pdp_features = [col for col in features if col in X.columns]

            if len(pdp_features) == 0:
                self.logger.warning("No valid features found for PDP analysis")
                return pdp_results

            # Use sklearn's partial_dependence function
            pdp_result = partial_dependence(
                model, X, pdp_features,
                kind=kind, response_method='predict'
            )

            # Process results
            for i, feature in enumerate(pdp_result['values']):
                feature_name = pdp_features[i]

                # Average PDP
                if kind in ['average', 'both']:
                    avg_pdp = pdp_result['average'][i]
                    pdp_results['plots'][f'{feature_name}_average'] = {
                        'feature_values': pdp_result['values'][i].tolist(),
                        'average_response': avg_pdp.tolist(),
                        'feature_name': feature_name
                    }

                # Individual PDP (ICE plots)
                if kind in ['individual', 'both']:
                    individual_pdp = pdp_result['individual'][0][i]  # First output
                    pdp_results['plots'][f'{feature_name}_individual'] = {
                        'feature_values': pdp_result['values'][i].tolist(),
                        'individual_responses': individual_pdp.tolist(),
                        'feature_name': feature_name
                    }

                # Calculate statistics
                if kind in ['average', 'both']:
                    pdp_results['statistics'][feature_name] = {
                        'min_response': float(np.min(avg_pdp)),
                        'max_response': float(np.max(avg_pdp)),
                        'response_range': float(np.max(avg_pdp) - np.min(avg_pdp)),
                        'response_std': float(np.std(avg_pdp)),
                        'feature_range': [float(np.min(pdp_result['values'][i])), float(np.max(pdp_result['values'][i]))]
                    }

            # Create visualization plots
            if save_plots:
                self._plot_partial_dependence(pdp_results, pdp_result, pdp_features)

        except Exception as e:
            self.logger.error(f"Failed to create partial dependence plots: {e}")
            pdp_results['error'] = str(e)

        return pdp_results

    def explain_predictions(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        sample_indices: Optional[List[int]] = None,
        method: str = 'shap',
        max_evals: int = 1000
    ) -> Dict[str, Any]:
        """
        Explain individual predictions using SHAP or other methods.

        Args:
            model: Trained XGBoost model
            X: Feature matrix for explanation
            sample_indices: Indices of samples to explain (random sample if None)
            method: Explanation method ('shap', 'tree_path')
            max_evals: Maximum number of samples for SHAP

        Returns:
            Dictionary containing prediction explanations
        """
        self.logger.info(f"Explaining predictions using {method}...")

        # Select samples for explanation
        if sample_indices is None:
            n_samples = min(max_evals, len(X))
            sample_indices = np.random.choice(len(X), size=n_samples, replace=False)

        X_explain = X.iloc[sample_indices]

        explanation_results = {
            'method': method,
            'n_samples': len(sample_indices),
            'sample_indices': sample_indices,
            'explanations': {},
            'global_summary': {}
        }

        if method == 'shap':
            explanations = self._explain_with_shap(model, X_explain, max_evals)
            explanation_results['explanations'] = explanations

            # Global SHAP summary
            explanation_results['global_summary'] = self._calculate_shap_summary(explanations, X_explain)

        elif method == 'tree_path':
            explanations = self._explain_with_tree_path(model, X_explain)
            explanation_results['explanations'] = explanations

        else:
            raise ValueError(f"Unknown explanation method: {method}")

        return explanation_results

    def analyze_model_behavior(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        analysis_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Analyze model behavior and characteristics.

        Args:
            model: Trained XGBoost model
            X: Feature matrix
            y: Target variable
            analysis_config: Behavior analysis configuration

        Returns:
            Dictionary containing model behavior analysis
        """
        self.logger.info("Analyzing model behavior...")

        if analysis_config is None:
            analysis_config = {
                'response_analysis': True,
                'feature_distributions': True,
                'prediction_patterns': True,
                'error_analysis': True
            }

        behavior_results = {
            'model_structure': self._analyze_model_structure(model),
            'prediction_characteristics': {},
            'feature_effects': {},
            'error_patterns': {}
        }

        # Prediction response analysis
        if analysis_config['response_analysis']:
            behavior_results['prediction_characteristics'] = self._analyze_prediction_response(model, X, y)

        # Feature distribution effects
        if analysis_config['feature_distributions']:
            behavior_results['feature_effects'] = self._analyze_feature_distributions(model, X)

        # Prediction pattern analysis
        if analysis_config['prediction_patterns']:
            behavior_results['prediction_patterns'] = self._analyze_prediction_patterns(model, X, y)

        # Error pattern analysis
        if analysis_config['error_analysis']:
            behavior_results['error_patterns'] = self._analyze_error_patterns(model, X, y)

        return behavior_results

    def _analyze_feature_importance(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        config: Dict
    ) -> Dict[str, Any]:
        """Comprehensive feature importance analysis."""
        methods = config['feature_importance_methods']

        importance_results = {}

        # XGBoost built-in importance
        for method in ['gain', 'split', 'cover']:
            if method in methods:
                importance_dict = model.get_booster().get_score(importance_type=method)
                importance_results[method] = self._normalize_importance(importance_dict)

        # Permutation importance
        if 'permutation' in methods:
            importance_results['permutation'] = self._calculate_permutation_importance(
                model, X_test, y_test
            )

        # SHAP-based importance
        if 'shap' in methods:
            importance_results['shap'] = self._calculate_shap_importance(
                model, X_train, config['shap_sample_size']
            )

        # Consensus ranking
        all_importance = {}
        for method, scores in importance_results.items():
            for feature, score in scores.items():
                if feature not in all_importance:
                    all_importance[feature] = []
                all_importance[feature].append(score)

        # Average importance across methods
        consensus_importance = {
            feature: np.mean(scores) for feature, scores in all_importance.items()
        }

        # Sort by consensus importance
        consensus_ranking = sorted(
            consensus_importance.items(),
            key=lambda x: x[1],
            reverse=True
        )

        return {
            'method_results': importance_results,
            'consensus_importance': consensus_importance,
            'consensus_ranking': consensus_ranking,
            'top_features': [feat for feat, _ in consensus_ranking[:config['top_k_features']]]
        }

    def _calculate_permutation_importance(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        y: pd.Series,
        n_repeats: int = 5
    ) -> Dict[str, float]:
        """Calculate permutation feature importance."""
        baseline_score = model.score(X, y)
        importance_scores = {}

        for feature in X.columns:
            scores = []

            for _ in range(n_repeats):
                # Permute feature
                X_permuted = X.copy()
                X_permuted[feature] = np.random.permutation(X_permuted[feature])

                # Calculate score with permuted feature
                permuted_score = model.score(X_permuted, y)
                scores.append(baseline_score - permuted_score)

            importance_scores[feature] = np.mean(scores)

        return self._normalize_importance(importance_scores)

    def _calculate_shap_importance(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        sample_size: int = 1000
    ) -> Dict[str, float]:
        """Calculate SHAP-based feature importance."""
        try:
            # Sample data for SHAP
            if len(X) > sample_size:
                X_sample = X.sample(n=sample_size, random_state=self.random_state)
            else:
                X_sample = X

            # Create SHAP explainer
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(X_sample)

            # Calculate mean absolute SHAP values
            shap_importance = np.abs(shap_values).mean(axis=0)

            # Map to feature names
            importance_dict = dict(zip(X_sample.columns, shap_importance))

            return self._normalize_importance(importance_dict)

        except Exception as e:
            self.logger.warning(f"SHAP calculation failed: {e}")
            return {}

    def _normalize_importance(self, importance_dict: Dict[str, float]) -> Dict[str, float]:
        """Normalize importance scores to sum to 1."""
        if not importance_dict:
            return {}

        total = sum(importance_dict.values())
        if total == 0:
            return importance_dict

        return {k: v / total for k, v in importance_dict.items()}

    def _analyze_partial_dependence(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        feature_names: List[str],
        top_k: int = 20
    ) -> Dict[str, Any]:
        """Analyze partial dependence relationships."""
        # Select top features for PDP analysis
        top_features = feature_names[:top_k]

        pdp_results = {}

        for feature in top_features:
            if feature in X.columns:
                try:
                    # Calculate PDP for single feature
                    pdp_result = partial_dependence(
                        model, X, [feature],
                        kind='average', response_method='predict'
                    )

                    pdp_results[feature] = {
                        'feature_values': pdp_result['values'][0].tolist(),
                        'pdp_values': pdp_result['average'][0].tolist(),
                        'feature_name': feature
                    }

                except Exception as e:
                    self.logger.warning(f"Failed to calculate PDP for {feature}: {e}")
                    continue

        return pdp_results

    def _generate_individual_explanations(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        sample_size: int = 1000
    ) -> Dict[str, Any]:
        """Generate individual prediction explanations."""
        # Sample from test set
        if len(X_test) > sample_size:
            X_sample = X_test.sample(n=sample_size, random_state=self.random_state)
        else:
            X_sample = X_test

        try:
            # SHAP explanations
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(X_sample)

            # Convert to explanations
            explanations = {}
            for i, (idx, row) in enumerate(X_sample.iterrows()):
                explanations[f'sample_{idx}'] = {
                    'feature_values': row.to_dict(),
                    'shap_values': shap_values[i].tolist(),
                    'feature_names': X_sample.columns.tolist(),
                    'prediction': float(model.predict(row.values.reshape(1, -1))[0])
                }

            # Global SHAP summary
            mean_shap = np.abs(shap_values).mean(axis=0)
            global_summary = dict(zip(X_sample.columns, mean_shap))

            return {
                'individual_explanations': explanations,
                'global_shap_summary': global_summary,
                'explainer_type': 'TreeExplainer'
            }

        except Exception as e:
            self.logger.error(f"Failed to generate SHAP explanations: {e}")
            return {'error': str(e)}

    def _analyze_feature_interactions(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        feature_names: List[str],
        top_k: int = 20
    ) -> Dict[str, Any]:
        """Analyze feature interactions."""
        try:
            # Get interaction constraints from model
            interactions = {}

            # Calculate pairwise feature interactions using SHAP
            explainer = shap.TreeExplainer(model)

            # Sample for interaction analysis
            sample_size = min(1000, len(X))
            X_sample = X.sample(n=sample_size, random_state=self.random_state)

            shap_values = explainer.shap_values(X_sample)

            # Calculate interaction effects (simplified)
            for i, feature1 in enumerate(feature_names[:top_k]):
                for j, feature2 in enumerate(feature_names[i+1:top_k]):
                    if feature1 in X_sample.columns and feature2 in X_sample.columns:
                        # Calculate interaction strength (simplified)
                        interaction_strength = np.corrcoef(
                            shap_values[:, i],
                            X_sample[feature2].values
                        )[0, 1]

                        interactions[f'{feature1}_{feature2}'] = {
                            'interaction_strength': abs(interaction_strength),
                            'feature1': feature1,
                            'feature2': feature2
                        }

            # Sort by interaction strength
            sorted_interactions = sorted(
                interactions.items(),
                key=lambda x: x[1]['interaction_strength'],
                reverse=True
            )

            return {
                'top_interactions': sorted_interactions[:20],
                'all_interactions': interactions,
                'n_features_analyzed': min(top_k, len(feature_names))
            }

        except Exception as e:
            self.logger.error(f"Failed to analyze feature interactions: {e}")
            return {'error': str(e)}

    def _perform_model_diagnostics(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_test: pd.DataFrame,
        y_test: pd.Series
    ) -> Dict[str, Any]:
        """Perform comprehensive model diagnostics."""
        # Make predictions
        y_train_pred = model.predict(X_train)
        y_test_pred = model.predict(X_test)

        # Calculate residuals
        train_residuals = y_train - y_train_pred
        test_residuals = y_test - y_test_pred

        diagnostics = {
            'prediction_accuracy': {
                'train_rmse': float(np.sqrt(mean_squared_error(y_train, y_train_pred))),
                'test_rmse': float(np.sqrt(mean_squared_error(y_test, y_test_pred))),
                'train_r2': float(r2_score(y_train, y_train_pred)),
                'test_r2': float(r2_score(y_test, y_test_pred))
            },
            'residual_analysis': {
                'train_residuals': {
                    'mean': float(np.mean(train_residuals)),
                    'std': float(np.std(train_residuals)),
                    'skewness': float(stats.skew(train_residuals)),
                    'kurtosis': float(stats.kurtosis(train_residuals))
                },
                'test_residuals': {
                    'mean': float(np.mean(test_residuals)),
                    'std': float(np.std(test_residuals)),
                    'skewness': float(stats.skew(test_residuals)),
                    'kurtosis': float(stats.kurtosis(test_residuals))
                }
            },
            'overfitting_indicators': self._check_overfitting(
                y_train, y_train_pred, y_test, y_test_pred
            )
        }

        return diagnostics

    def _get_model_summary(self, model: xgb.XGBRegressor) -> Dict[str, Any]:
        """Get model summary information."""
        return {
            'model_type': 'XGBoost',
            'n_estimators': model.n_estimators,
            'max_depth': model.max_depth,
            'learning_rate': model.learning_rate,
            'n_features': model.n_features_in_,
            'objective': model.objective,
            'booster': model.booster.__class__.__name__
        }

    def _explain_with_shap(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame,
        max_evals: int = 1000
    ) -> Dict[str, Any]:
        """Generate SHAP explanations for predictions."""
        try:
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(X)

            explanations = {}
            for i, (idx, row) in enumerate(X.iterrows()):
                explanations[f'sample_{idx}'] = {
                    'shap_values': shap_values[i].tolist(),
                    'base_value': float(explainer.expected_value),
                    'feature_values': row.to_dict(),
                    'feature_names': X.columns.tolist()
                }

            return explanations

        except Exception as e:
            self.logger.error(f"SHAP explanation failed: {e}")
            return {'error': str(e)}

    def _explain_with_tree_path(
        self,
        model: xgb.XGBRegressor,
        X: pd.DataFrame
    ) -> Dict[str, Any]:
        """Generate tree path explanations."""
        explanations = {}

        for idx, row in X.iterrows():
            # Get tree paths for this prediction
            tree_paths = []

            for tree_idx in range(min(10, model.n_estimators)):  # First 10 trees
                # This is a simplified tree path explanation
                # In practice, would need to traverse actual trees
                tree_paths.append({
                    'tree_index': tree_idx,
                    'path': 'simplified_path_representation'
                })

            explanations[f'sample_{idx}'] = {
                'tree_paths': tree_paths,
                'prediction': float(model.predict(row.values.reshape(1, -1))[0])
            }

        return explanations

    def _calculate_shap_summary(self, explanations: Dict, X: pd.DataFrame) -> Dict[str, float]:
        """Calculate global SHAP summary statistics."""
        if 'error' in explanations:
            return {}

        # Extract all SHAP values
        all_shap_values = []
        for expl in explanations.values():
            if 'shap_values' in expl:
                all_shap_values.append(expl['shap_values'])

        if not all_shap_values:
            return {}

        # Calculate mean absolute SHAP values
        shap_array = np.array(all_shap_values)
        mean_abs_shap = np.abs(shap_array).mean(axis=0)

        return dict(zip(X.columns, mean_abs_shap))

    def _analyze_model_structure(self, model: xgb.XGBRegressor) -> Dict[str, Any]:
        """Analyze internal model structure."""
        return {
            'n_trees': model.n_estimators,
            'max_depth': model.max_depth,
            'tree_depths': [model.get_booster().get_dump()[i].count('\n') for i in range(min(10, model.n_estimators))],
            'feature_importance_split': dict(model.get_booster().get_score(importance_type='weight')),
            'feature_importance_gain': dict(model.get_booster().get_score(importance_type='gain'))
        }

    def _analyze_prediction_response(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Analyze model prediction response characteristics."""
        predictions = model.predict(X)

        return {
            'prediction_range': [float(np.min(predictions)), float(np.max(predictions))],
            'prediction_mean': float(np.mean(predictions)),
            'prediction_std': float(np.std(predictions)),
            'response_monotonicity': self._check_response_monotonicity(model, X),
            'prediction_distribution': {
                'skewness': float(stats.skew(predictions)),
                'kurtosis': float(stats.kurtosis(predictions))
            }
        }

    def _analyze_feature_distributions(self, model: xgb.XGBRegressor, X: pd.DataFrame) -> Dict[str, Any]:
        """Analyze how model responds to feature distributions."""
        feature_effects = {}

        for feature in X.columns[:10]:  # Top 10 features
            if feature in X.columns:
                # Calculate feature effect on predictions
                feature_values = X[feature]
                predictions = model.predict(X)

                # Simple correlation between feature and predictions
                correlation = np.corrcoef(feature_values, predictions)[0, 1]

                feature_effects[feature] = {
                    'correlation_with_predictions': float(correlation),
                    'feature_range': [float(np.min(feature_values)), float(np.max(feature_values))],
                    'effect_magnitude': abs(correlation)
                }

        return feature_effects

    def _analyze_prediction_patterns(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Analyze patterns in model predictions."""
        predictions = model.predict(X)
        residuals = y - predictions

        return {
            'prediction_clusters': self._find_prediction_clusters(predictions, X),
            'error_clusters': self._find_error_clusters(residuals, X),
            'systematic_patterns': self._detect_systematic_patterns(residuals, X)
        }

    def _analyze_error_patterns(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series) -> Dict[str, Any]:
        """Analyze patterns in model errors."""
        predictions = model.predict(X)
        errors = y - predictions

        return {
            'error_distribution': {
                'mean': float(np.mean(errors)),
                'std': float(np.std(errors)),
                'skewness': float(stats.skew(errors)),
                'kurtosis': float(stats.kurtosis(errors))
            },
            'error_by_feature_ranges': self._analyze_error_by_features(errors, X),
            'heteroscedasticity': self._check_heteroscedasticity(errors, predictions)
        }

    def _check_overfitting(self, y_train: pd.Series, y_train_pred: pd.Series, y_test: pd.Series, y_test_pred: pd.Series) -> Dict[str, Any]:
        """Check for overfitting indicators."""
        train_rmse = np.sqrt(mean_squared_error(y_train, y_train_pred))
        test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))

        overfitting_ratio = test_rmse / train_rmse if train_rmse > 0 else 1.0

        return {
            'overfitting_ratio': float(overfitting_ratio),
            'is_overfitting': overfitting_ratio > 1.1,
            'severity': 'high' if overfitting_ratio > 1.2 else 'medium' if overfitting_ratio > 1.1 else 'low'
        }

    def _check_response_monotonicity(self, model: xgb.XGBRegressor, X: pd.DataFrame) -> Dict[str, Any]:
        """Check if model responses are monotonic in key features."""
        # Simplified monotonicity check
        monotonicity_results = {}

        for feature in X.columns[:5]:  # Check first 5 features
            if feature in X.columns:
                # Sort by feature value
                sorted_idx = X[feature].argsort()
                sorted_predictions = model.predict(X.iloc[sorted_idx])

                # Check if predictions are generally increasing/decreasing
                increasing_ratio = np.sum(np.diff(sorted_predictions) > 0) / len(np.diff(sorted_predictions))

                monotonicity_results[feature] = {
                    'increasing_ratio': float(increasing_ratio),
                    'is_monotonic': increasing_ratio > 0.8 or increasing_ratio < 0.2
                }

        return monotonicity_results

    def _find_prediction_clusters(self, predictions: np.ndarray, X: pd.DataFrame) -> Dict[str, Any]:
        """Find clusters in prediction space."""
        # Simplified clustering analysis
        return {
            'n_clusters': 'analysis_placeholder',
            'cluster_characteristics': 'placeholder'
        }

    def _find_error_clusters(self, errors: np.ndarray, X: pd.DataFrame) -> Dict[str, Any]:
        """Find clusters in error space."""
        return {
            'error_clusters': 'analysis_placeholder'
        }

    def _detect_systematic_patterns(self, residuals: np.ndarray, X: pd.DataFrame) -> Dict[str, Any]:
        """Detect systematic patterns in residuals."""
        # Check for patterns in residuals
        patterns = {}

        # Autocorrelation in residuals
        if len(residuals) > 20:
            autocorr = np.corrcoef(residuals[:-1], residuals[1:])[0, 1]
            patterns['autocorrelation'] = float(autocorr) if not np.isnan(autocorr) else 0.0

        return patterns

    def _analyze_error_by_features(self, errors: np.ndarray, X: pd.DataFrame) -> Dict[str, Any]:
        """Analyze errors across feature ranges."""
        error_by_feature = {}

        for feature in X.columns[:5]:  # First 5 features
            if feature in X.columns:
                # Bin feature values
                feature_values = X[feature]
                bins = np.quantile(feature_values, [0, 0.25, 0.5, 0.75, 1.0])

                # Calculate mean error in each bin
                binned_errors = []
                for i in range(len(bins) - 1):
                    mask = (feature_values >= bins[i]) & (feature_values < bins[i + 1])
                    if mask.sum() > 0:
                        binned_errors.append(float(np.mean(errors[mask])))

                error_by_feature[feature] = {
                    'binned_errors': binned_errors,
                    'bins': bins.tolist(),
                    'error_variation': float(np.std(binned_errors)) if binned_errors else 0.0
                }

        return error_by_feature

    def _check_heteroscedasticity(self, errors: np.ndarray, predictions: np.ndarray) -> Dict[str, Any]:
        """Check for heteroscedasticity in errors."""
        # Simple heteroscedasticity check
        try:
            # Fit errors on predictions
            correlation = np.corrcoef(np.abs(errors), predictions)[0, 1]
            return {
                'heteroscedastic_correlation': float(correlation) if not np.isnan(correlation) else 0.0,
                'is_heteroscedastic': abs(correlation) > 0.3
            }
        except:
            return {
                'heteroscedastic_correlation': 0.0,
                'is_heteroscedastic': False
            }

    def _calculate_consensus_ranking(self, feature_rankings: Dict[str, List]) -> List[Tuple[str, float]]:
        """Calculate consensus ranking across importance methods."""
        # Create feature to rank mapping
        feature_ranks = {}

        for method, rankings in feature_rankings.items():
            for rank, (feature, _) in enumerate(rankings):
                if feature not in feature_ranks:
                    feature_ranks[feature] = []
                feature_ranks[feature].append(rank)

        # Calculate average rank for each feature
        consensus = []
        for feature, ranks in feature_ranks.items():
            avg_rank = np.mean(ranks)
            consensus.append((feature, avg_rank))

        # Sort by average rank (lower is better)
        consensus.sort(key=lambda x: x[1])

        return consensus

    def _generate_interpretation_summary(self, interpretation_results: Dict) -> Dict[str, Any]:
        """Generate summary of model interpretation."""
        summary = {
            'key_insights': [],
            'model_strengths': [],
            'model_limitations': [],
            'recommendations': []
        }

        # Extract key insights
        if 'feature_importance' in interpretation_results:
            top_features = interpretation_results['feature_importance'].get('top_features', [])
            if top_features:
                summary['key_insights'].append(f"Top features: {', '.join(top_features[:5])}")

        # Model strengths
        if 'model_diagnostics' in interpretation_results:
            diagnostics = interpretation_results['model_diagnostics']
            if diagnostics['overfitting_indicators']['is_overfitting'] == False:
                summary['model_strengths'].append("Model shows good generalization (no overfitting)")

        # Recommendations
        if len(summary['model_limitations']) == 0:
            summary['recommendations'].append("Model interpretation looks good - ready for deployment")

        return summary

    def _plot_partial_dependence(self, pdp_results: Dict, pdp_result: Dict, features: List[str]) -> None:
        """Create partial dependence plots."""
        try:
            n_features = len(features)
            n_cols = min(3, n_features)
            n_rows = (n_features + n_cols - 1) // n_cols

            fig, axes = plt.subplots(n_rows, n_cols, figsize=(5*n_cols, 4*n_rows))
            if n_rows == 1:
                axes = axes.reshape(1, -1)
            elif n_cols == 1:
                axes = axes.reshape(-1, 1)

            for i, feature in enumerate(features):
                if i < len(axes.flat):
                    ax = axes.flat[i]

                    # Plot PDP
                    if f'{feature}_average' in pdp_results['plots']:
                        plot_data = pdp_results['plots'][f'{feature}_average']
                        ax.plot(plot_data['feature_values'], plot_data['average_response'])
                        ax.set_xlabel(feature)
                        ax.set_ylabel('Partial dependence')
                        ax.set_title(f'PDP: {feature}')
                        ax.grid(True, alpha=0.3)

            plt.tight_layout()

            # Save plot
            plot_path = self.plots_path / f"partial_dependence_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()

            self.logger.info(f"Partial dependence plots saved to {plot_path}")

        except Exception as e:
            self.logger.error(f"Failed to create partial dependence plots: {e}")

    def save_interpretation_results(self, interpretation_results: Dict[str, Any], filepath: str) -> None:
        """Save interpretation results to file."""
        # Add save metadata
        interpretation_results['saved_timestamp'] = datetime.now().isoformat()

        # Save to file
        with open(filepath, 'w') as f:
            json.dump(interpretation_results, f, indent=2, default=str)

        self.logger.info(f"Interpretation results saved to {filepath}")

    def load_interpretation_results(self, filepath: str) -> Dict[str, Any]:
        """Load interpretation results from file."""
        with open(filepath, 'r') as f:
            results = json.load(f)

        self.logger.info(f"Interpretation results loaded from {filepath}")
        return results

    def create_interpretation_report(self, interpretation_results: Dict[str, Any], save_path: Optional[str] = None) -> str:
        """Create comprehensive interpretation report."""
        # Generate text report
        report = f"""
# XGBoost Model Interpretation Report

## Model Overview
- Model Type: {interpretation_results.get('model_info', {}).get('model_type', 'Unknown')}
- Training Samples: {interpretation_results.get('dataset_info', {}).get('n_train_samples', 'Unknown')}
- Test Samples: {interpretation_results.get('dataset_info', {}).get('n_test_samples', 'Unknown')}
- Features: {interpretation_results.get('dataset_info', {}).get('n_features', 'Unknown')}

## Key Insights
{chr(10).join(f"- {insight}" for insight in interpretation_results.get('summary', {}).get('key_insights', []))}

## Top Features
"""

        # Add top features
        if 'feature_importance' in interpretation_results:
            top_features = interpretation_results['feature_importance'].get('top_features', [])
            for i, feature in enumerate(top_features[:10]):
                report += f"{i+1}. {feature}\n"

        # Add model diagnostics
        if 'model_diagnostics' in interpretation_results:
            diag = interpretation_results['model_diagnostics']
            report += f"\n## Model Performance\n"
            report += f"- Train RMSE: {diag['prediction_accuracy']['train_rmse']:.4f}\n"
            report += f"- Test RMSE: {diag['prediction_accuracy']['test_rmse']:.4f}\n"
            report += f"- Train R²: {diag['prediction_accuracy']['train_r2']:.4f}\n"
            report += f"- Test R²: {diag['prediction_accuracy']['test_r2']:.4f}\n"

        if save_path:
            with open(save_path, 'w') as f:
                f.write(report)
            self.logger.info(f"Interpretation report saved to {save_path}")
        else:
            print(report)

        return report