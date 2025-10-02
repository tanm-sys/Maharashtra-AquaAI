"""
Model Interpreter Integration for SHAP-based Explainability

This module integrates SHAP explanations with the existing model interpreter
system for XGBoost groundwater models. It combines SHAP values with traditional
XGBoost feature importance and provides comprehensive model interpretation reports.

Key Features:
- Integrate SHAP explanations with existing model interpreter
- Combine SHAP values with XGBoost feature importance
- Generate comprehensive model interpretation reports
- Support for multiple explanation formats and visualizations
- Bridge between SHAP explainability and FRI system integration
"""

import logging
import warnings
from typing import Dict, List, Optional, Union, Any, Tuple
from datetime import datetime, timedelta
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
from sklearn.metrics import mean_squared_error, r2_score, accuracy_score
from sklearn.inspection import partial_dependence, PartialDependenceDisplay

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager
from .feature_importance import FeatureImportanceAnalyzer
from .prediction_explainer import IndividualPredictionExplainer
from .shap_processor import SHAPValueProcessor


class ModelInterpreterIntegration:
    """
    Integrated model interpreter combining SHAP and traditional methods.

    This class serves as the main integration point for SHAP explainability
    within the existing model interpreter framework. It combines SHAP-based
    explanations with XGBoost built-in importance and provides unified
    interpretation capabilities for the Maharashtra groundwater system.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        shap_manager: SHAP explainer manager
        importance_analyzer: Feature importance analyzer
        prediction_explainer: Individual prediction explainer
        shap_processor: SHAP value processor
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize integrated model interpreter.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelInterpreterIntegration')
        self.storage_manager = StorageManager()

        # Initialize SHAP components
        self.shap_manager = SHAPExplainerManager(config)
        self.importance_analyzer = FeatureImportanceAnalyzer(config)
        self.prediction_explainer = IndividualPredictionExplainer(config)
        self.shap_processor = SHAPValueProcessor(config)

        # Integration configuration
        self.integration_config = {
            'combine_shap_with_xgboost': True,
            'weight_shap_importance': 0.6,
            'weight_xgboost_importance': 0.4,
            'min_feature_threshold': 0.01,
            'max_features_report': 25,
            'include_interactions': True,
            'include_temporal_analysis': True,
            'include_geospatial_analysis': True,
            'generate_recommendations': True
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("Model Interpreter Integration initialized")

    def explain_model_comprehensive(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_test: pd.Series,
        feature_names: Optional[List[str]] = None,
        background_data: Optional[pd.DataFrame] = None,
        interpretation_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive model explanation combining SHAP and traditional methods.

        Args:
            model: Trained XGBoost model
            X_train: Training feature matrix
            X_test: Test feature matrix
            y_train: Training target variable
            y_test: Test target variable
            feature_names: List of feature names
            background_data: Background data for SHAP
            interpretation_config: Custom interpretation configuration

        Returns:
            Comprehensive model interpretation results
        """
        self.logger.info("Starting comprehensive model interpretation with SHAP integration...")

        # Merge configurations
        config = {**self.integration_config, **(interpretation_config or {})}

        # Set feature names
        if feature_names is None:
            feature_names = X_train.columns.tolist()

        # Prepare background data for SHAP
        if background_data is None:
            background_data = X_train.sample(
                min(500, len(X_train)),
                random_state=self.config.ml.training.random_state
            )

        comprehensive_results = {
            'timestamp': datetime.now().isoformat(),
            'model_info': self._get_model_summary(model),
            'dataset_info': {
                'n_train_samples': len(X_train),
                'n_test_samples': len(X_test),
                'n_features': len(feature_names),
                'feature_names': feature_names
            },
            'interpretation_config': config,
            'traditional_analysis': {},
            'shap_analysis': {},
            'integrated_analysis': {},
            'model_diagnostics': {},
            'recommendations': {}
        }

        # Traditional XGBoost analysis
        comprehensive_results['traditional_analysis'] = self._perform_traditional_analysis(
            model, X_train, X_test, y_train, y_test, feature_names
        )

        # SHAP-based analysis
        comprehensive_results['shap_analysis'] = self._perform_shap_analysis(
            model, X_train, X_test, background_data, feature_names, config
        )

        # Integrated analysis combining both methods
        comprehensive_results['integrated_analysis'] = self._perform_integrated_analysis(
            comprehensive_results['traditional_analysis'],
            comprehensive_results['shap_analysis'],
            config
        )

        # Model diagnostics
        comprehensive_results['model_diagnostics'] = self._perform_model_diagnostics(
            model, X_train, X_test, y_train, y_test
        )

        # Generate recommendations
        if config['generate_recommendations']:
            comprehensive_results['recommendations'] = self._generate_model_recommendations(
                comprehensive_results
            )

        self.logger.info("Comprehensive model interpretation completed")
        return comprehensive_results

    def _perform_traditional_analysis(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_test: pd.Series,
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """
        Perform traditional XGBoost interpretation analysis.

        Args:
            model: XGBoost model
            X_train: Training data
            X_test: Test data
            y_train: Training targets
            y_test: Test targets
            feature_names: Feature names

        Returns:
            Traditional analysis results
        """
        traditional_results = {
            'feature_importance': {},
            'partial_dependence': {},
            'model_structure': {},
            'prediction_analysis': {}
        }

        # XGBoost built-in feature importance
        try:
            # Gain importance
            gain_importance = model.get_booster().get_score(importance_type='gain')
            traditional_results['feature_importance']['gain'] = self._normalize_importance(gain_importance)

            # Split importance
            split_importance = model.get_booster().get_score(importance_type='weight')
            traditional_results['feature_importance']['split'] = self._normalize_importance(split_importance)

            # Cover importance
            cover_importance = model.get_booster().get_score(importance_type='cover')
            traditional_results['feature_importance']['cover'] = self._normalize_importance(cover_importance)

        except Exception as e:
            self.logger.warning(f"Traditional feature importance computation failed: {e}")

        # Model structure analysis
        traditional_results['model_structure'] = {
            'n_trees': model.n_estimators,
            'max_depth': model.max_depth,
            'learning_rate': model.learning_rate,
            'n_features': model.n_features_in_,
            'tree_depths': [model.get_booster().get_dump()[i].count('\n') for i in range(min(10, model.n_estimators))],
            'feature_importance_split': dict(model.get_booster().get_score(importance_type='weight')),
            'feature_importance_gain': dict(model.get_booster().get_score(importance_type='gain'))
        }

        # Prediction analysis
        train_predictions = model.predict(X_train)
        test_predictions = model.predict(X_test)

        traditional_results['prediction_analysis'] = {
            'train_performance': {
                'rmse': float(np.sqrt(mean_squared_error(y_train, train_predictions))),
                'r2': float(r2_score(y_train, train_predictions)),
                'mean_absolute_error': float(np.mean(np.abs(y_train - train_predictions)))
            },
            'test_performance': {
                'rmse': float(np.sqrt(mean_squared_error(y_test, test_predictions))),
                'r2': float(r2_score(y_test, test_predictions)),
                'mean_absolute_error': float(np.mean(np.abs(y_test - test_predictions)))
            },
            'prediction_statistics': {
                'train_predictions_range': [float(np.min(train_predictions)), float(np.max(train_predictions))],
                'test_predictions_range': [float(np.min(test_predictions)), float(np.max(test_predictions))],
                'prediction_std': float(np.std(test_predictions))
            }
        }

        return traditional_results

    def _perform_shap_analysis(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        background_data: pd.DataFrame,
        feature_names: List[str],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Perform comprehensive SHAP-based analysis.

        Args:
            model: XGBoost model
            X_train: Training data
            X_test: Test data
            background_data: Background data for SHAP
            feature_names: Feature names
            config: Integration configuration

        Returns:
            SHAP analysis results
        """
        shap_results = {
            'global_explanations': {},
            'local_explanations': {},
            'feature_importance': {},
            'interaction_analysis': {},
            'quality_assessment': {}
        }

        # Global SHAP explanations (feature importance)
        try:
            global_importance = self.importance_analyzer.compute_global_importance(
                model, background_data, X_test, feature_names
            )
            shap_results['global_explanations'] = global_importance

            # Extract SHAP-based feature importance
            if 'importance_scores' in global_importance and 'shap' in global_importance['importance_scores']:
                shap_results['feature_importance'] = global_importance['importance_scores']['shap']

        except Exception as e:
            self.logger.warning(f"Global SHAP analysis failed: {e}")

        # Local SHAP explanations (individual predictions)
        try:
            # Explain a sample of predictions
            sample_size = min(100, len(X_test))
            sample_indices = np.random.choice(len(X_test), size=sample_size, replace=False)
            X_sample = X_test.iloc[sample_indices]

            local_explanations = self.prediction_explainer.explain_batch_predictions(
                model, X_sample, background_data, sample_size=min(50, sample_size)
            )
            shap_results['local_explanations'] = local_explanations

        except Exception as e:
            self.logger.warning(f"Local SHAP analysis failed: {e}")

        # SHAP interaction analysis
        if config['include_interactions']:
            try:
                # Compute SHAP values for interaction analysis
                explainer = self.shap_manager.create_explainer(model, 'xgboost', background_data)
                shap_values = self.shap_manager.compute_shap_values(explainer, X_test, max_evals=500)

                # Process SHAP values for interaction analysis
                processed_shap = self.shap_processor.process_shap_values(
                    shap_values, feature_names, X_test
                )

                if 'interaction_analysis' in processed_shap:
                    shap_results['interaction_analysis'] = processed_shap['interaction_analysis']

            except Exception as e:
                self.logger.warning(f"SHAP interaction analysis failed: {e}")

        # SHAP quality assessment
        try:
            explainer = self.shap_manager.create_explainer(model, 'xgboost', background_data)
            test_shap_values = self.shap_manager.compute_shap_values(explainer, X_test, max_evals=200)

            quality_assessment = self.shap_processor.process_shap_values(
                test_shap_values, feature_names, X_test, model.predict(X_test)
            )
            shap_results['quality_assessment'] = quality_assessment['quality_metrics']

        except Exception as e:
            self.logger.warning(f"SHAP quality assessment failed: {e}")

        return shap_results

    def _perform_integrated_analysis(
        self,
        traditional_results: Dict[str, Any],
        shap_results: Dict[str, Any],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Perform integrated analysis combining traditional and SHAP methods.

        Args:
            traditional_results: Traditional analysis results
            shap_results: SHAP analysis results
            config: Integration configuration

        Returns:
            Integrated analysis results
        """
        integrated_results = {
            'combined_feature_importance': {},
            'method_comparison': {},
            'consensus_features': {},
            'feature_stability': {},
            'integrated_rankings': {}
        }

        if not config['combine_shap_with_xgboost']:
            return integrated_results

        # Combine feature importance from different methods
        combined_importance = self._combine_importance_methods(
            traditional_results, shap_results, config
        )
        integrated_results['combined_feature_importance'] = combined_importance

        # Method comparison
        integrated_results['method_comparison'] = self._compare_importance_methods(
            traditional_results, shap_results
        )

        # Consensus features (features important across multiple methods)
        integrated_results['consensus_features'] = self._identify_consensus_features(
            traditional_results, shap_results, config
        )

        # Feature stability analysis
        integrated_results['feature_stability'] = self._analyze_feature_stability(
            traditional_results, shap_results
        )

        # Integrated rankings
        integrated_results['integrated_rankings'] = self._create_integrated_rankings(
            combined_importance, config
        )

        return integrated_results

    def _combine_importance_methods(
        self,
        traditional_results: Dict[str, Any],
        shap_results: Dict[str, Any],
        config: Dict
    ) -> Dict[str, float]:
        """
        Combine importance scores from different methods.

        Args:
            traditional_results: Traditional analysis results
            shap_results: SHAP analysis results
            config: Integration configuration

        Returns:
            Combined importance scores
        """
        combined_importance = {}
        feature_scores = {}

        # Collect scores from traditional methods
        if 'feature_importance' in traditional_results:
            for method, scores in traditional_results['feature_importance'].items():
                weight = config.get(f'weight_{method}', 0.25)
                for feature, score in scores.items():
                    if feature not in feature_scores:
                        feature_scores[feature] = {}
                    feature_scores[feature][f'traditional_{method}'] = score * weight

        # Collect scores from SHAP
        if 'feature_importance' in shap_results:
            shap_weight = config['weight_shap_importance']
            for feature, score in shap_results['feature_importance'].items():
                if feature not in feature_scores:
                    feature_scores[feature] = {}
                feature_scores[feature]['shap'] = score * shap_weight

        # Combine scores for each feature
        for feature, method_scores in feature_scores.items():
            if method_scores:
                # Average across available methods
                combined_score = np.mean(list(method_scores.values()))

                # Apply threshold
                if combined_score >= config['min_feature_threshold']:
                    combined_importance[feature] = combined_score

        # Normalize to sum to 1
        total = sum(combined_importance.values())
        if total > 0:
            combined_importance = {k: v/total for k, v in combined_importance.items()}

        return combined_importance

    def _compare_importance_methods(
        self,
        traditional_results: Dict[str, Any],
        shap_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Compare importance rankings between methods.

        Args:
            traditional_results: Traditional analysis results
            shap_results: SHAP analysis results

        Returns:
            Method comparison results
        """
        comparison_results = {
            'method_correlations': {},
            'ranking_agreements': {},
            'feature_rank_differences': {}
        }

        # Get all features
        all_features = set()
        method_importance = {}

        # Collect importance from traditional methods
        if 'feature_importance' in traditional_results:
            for method, scores in traditional_results['feature_importance'].items():
                method_name = f'xgboost_{method}'
                method_importance[method_name] = scores
                all_features.update(scores.keys())

        # Collect importance from SHAP
        if 'feature_importance' in shap_results:
            method_importance['shap'] = shap_results['feature_importance']
            all_features.update(shap_results['feature_importance'].keys())

        # Compare each pair of methods
        method_names = list(method_importance.keys())

        for i, method1 in enumerate(method_names):
            for method2 in method_names[i+1:]:
                scores1 = [method_importance[method1].get(f, 0) for f in all_features]
                scores2 = [method_importance[method2].get(f, 0) for f in all_features]

                # Compute correlation
                if len(scores1) > 1 and len(scores2) > 1:
                    correlation = np.corrcoef(scores1, scores2)[0, 1]
                    if not np.isnan(correlation):
                        comparison_results['method_correlations'][f'{method1}_{method2}'] = float(correlation)

        return comparison_results

    def _identify_consensus_features(
        self,
        traditional_results: Dict[str, Any],
        shap_results: Dict[str, Any],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Identify features that are consistently important across methods.

        Args:
            traditional_results: Traditional analysis results
            shap_results: SHAP analysis results
            config: Integration configuration

        Returns:
            Consensus feature analysis
        """
        consensus_results = {
            'consensus_features': [],
            'method_agreement_scores': {},
            'feature_consistency': {}
        }

        # Get all features
        all_features = set()
        method_importance = {}

        # Collect from traditional methods
        if 'feature_importance' in traditional_results:
            for method, scores in traditional_results['feature_importance'].items():
                method_name = f'xgboost_{method}'
                method_importance[method_name] = scores
                all_features.update(scores.keys())

        # Collect from SHAP
        if 'feature_importance' in shap_results:
            method_importance['shap'] = shap_results['feature_importance']
            all_features.update(shap_results['feature_importance'].keys())

        # Find consensus features
        consensus_features = []
        for feature in all_features:
            # Count how many methods consider this feature important
            importance_count = 0
            importance_scores = []

            for method, scores in method_importance.items():
                if feature in scores:
                    score = scores[feature]
                    importance_scores.append(score)
                    if score >= config['min_feature_threshold']:
                        importance_count += 1

            # Feature is consensus if important in multiple methods
            if importance_count >= 2 and importance_scores:
                consensus_features.append({
                    'feature': feature,
                    'mean_importance': float(np.mean(importance_scores)),
                    'importance_consistency': float(np.std(importance_scores) / (np.mean(importance_scores) + 1e-8)),
                    'n_methods_important': importance_count,
                    'max_importance': float(np.max(importance_scores))
                })

        # Sort by mean importance
        consensus_features.sort(key=lambda x: x['mean_importance'], reverse=True)
        consensus_results['consensus_features'] = consensus_features[:config['max_features_report']]

        # Extract feature names for easy access
        consensus_results['consensus_feature_names'] = [f['feature'] for f in consensus_features[:config['max_features_report']]]

        return consensus_results

    def _analyze_feature_stability(
        self,
        traditional_results: Dict[str, Any],
        shap_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Analyze stability of feature importance across methods.

        Args:
            traditional_results: Traditional analysis results
            shap_results: SHAP analysis results

        Returns:
            Feature stability analysis
        """
        stability_results = {
            'feature_stability_scores': {},
            'most_stable_features': [],
            'least_stable_features': []
        }

        # Get all features
        all_features = set()
        method_importance = {}

        # Collect from traditional methods
        if 'feature_importance' in traditional_results:
            for method, scores in traditional_results['feature_importance'].items():
                method_name = f'xgboost_{method}'
                method_importance[method_name] = scores
                all_features.update(scores.keys())

        # Collect from SHAP
        if 'feature_importance' in shap_results:
            method_importance['shap'] = shap_results['feature_importance']
            all_features.update(shap_results['feature_importance'].keys())

        # Analyze stability for each feature
        for feature in all_features:
            importance_values = []

            for method, scores in method_importance.items():
                if feature in scores:
                    importance_values.append(scores[feature])

            if len(importance_values) > 1:
                # Compute coefficient of variation as stability measure
                mean_importance = np.mean(importance_values)
                if mean_importance > 0:
                    cv = np.std(importance_values) / mean_importance
                    stability_score = 1.0 / (1.0 + cv)
                else:
                    cv = 0.0
                    stability_score = 1.0

                stability_results['feature_stability_scores'][feature] = {
                    'stability_score': float(stability_score),
                    'coefficient_of_variation': float(cv),
                    'mean_importance': float(mean_importance),
                    'std_importance': float(np.std(importance_values)),
                    'n_methods': len(importance_values)
                }

        # Sort features by stability
        stability_ranking = sorted(
            stability_results['feature_stability_scores'].items(),
            key=lambda x: x[1]['stability_score'],
            reverse=True
        )

        stability_results['most_stable_features'] = [f for f, _ in stability_ranking[:10]]
        stability_results['least_stable_features'] = [f for f, _ in stability_ranking[-10:]]

        return stability_results

    def _create_integrated_rankings(
        self,
        combined_importance: Dict[str, float],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Create integrated feature rankings.

        Args:
            combined_importance: Combined importance scores
            config: Integration configuration

        Returns:
            Integrated ranking results
        """
        rankings = {
            'top_features': [],
            'feature_categories': {},
            'importance_distribution': {}
        }

        # Sort features by combined importance
        sorted_features = sorted(combined_importance.items(), key=lambda x: x[1], reverse=True)

        # Top features
        rankings['top_features'] = [
            {'feature': feature, 'importance': score, 'rank': i+1}
            for i, (feature, score) in enumerate(sorted_features[:config['max_features_report']])
        ]

        # Categorize features by importance level
        importance_values = list(combined_importance.values())
        if importance_values:
            q75, q50, q25 = np.percentile(importance_values, [75, 50, 25])

            for feature, importance in combined_importance.items():
                if importance >= q75:
                    category = 'high_importance'
                elif importance >= q50:
                    category = 'medium_importance'
                elif importance >= q25:
                    category = 'low_importance'
                else:
                    category = 'minimal_importance'

                rankings['feature_categories'][feature] = {
                    'category': category,
                    'importance': importance,
                    'normalized_importance': importance / q75 if q75 > 0 else 0
                }

        # Importance distribution
        rankings['importance_distribution'] = {
            'mean': float(np.mean(importance_values)),
            'std': float(np.std(importance_values)),
            'skewness': float(stats.skew(importance_values)),
            'kurtosis': float(stats.kurtosis(importance_values)),
            'gini_coefficient': self._compute_gini_coefficient(importance_values)
        }

        return rankings

    def _perform_model_diagnostics(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        X_test: pd.DataFrame,
        y_train: pd.Series,
        y_test: pd.Series
    ) -> Dict[str, Any]:
        """
        Perform comprehensive model diagnostics.

        Args:
            model: XGBoost model
            X_train: Training data
            X_test: Test data
            y_train: Training targets
            y_test: Test targets

        Returns:
            Model diagnostics results
        """
        # Get predictions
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
                'test_r2': float(r2_score(y_test, y_test_pred)),
                'train_mae': float(np.mean(np.abs(train_residuals))),
                'test_mae': float(np.mean(np.abs(test_residuals)))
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
            'overfitting_indicators': self._check_overfitting(y_train_pred, y_test_pred, y_train, y_test),
            'prediction_patterns': self._analyze_prediction_patterns(y_train_pred, y_test_pred, X_test)
        }

        return diagnostics

    def _check_overfitting(
        self,
        y_train_pred: np.ndarray,
        y_test_pred: np.ndarray,
        y_train: pd.Series,
        y_test: pd.Series
    ) -> Dict[str, Any]:
        """
        Check for overfitting indicators.

        Args:
            y_train_pred: Training predictions
            y_test_pred: Test predictions
            y_train: Training targets
            y_test: Test targets

        Returns:
            Overfitting analysis
        """
        train_rmse = np.sqrt(mean_squared_error(y_train, y_train_pred))
        test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))

        overfitting_ratio = test_rmse / train_rmse if train_rmse > 0 else 1.0

        return {
            'overfitting_ratio': float(overfitting_ratio),
            'is_overfitting': overfitting_ratio > 1.1,
            'severity': 'high' if overfitting_ratio > 1.2 else 'medium' if overfitting_ratio > 1.1 else 'low',
            'performance_gap': float(test_rmse - train_rmse)
        }

    def _analyze_prediction_patterns(
        self,
        y_train_pred: np.ndarray,
        y_test_pred: np.ndarray,
        X_test: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Analyze patterns in model predictions.

        Args:
            y_train_pred: Training predictions
            y_test_pred: Test predictions
            X_test: Test features

        Returns:
            Prediction pattern analysis
        """
        patterns = {
            'prediction_range': [float(np.min(y_test_pred)), float(np.max(y_test_pred))],
            'prediction_distribution': {
                'mean': float(np.mean(y_test_pred)),
                'std': float(np.std(y_test_pred)),
                'skewness': float(stats.skew(y_test_pred)),
                'kurtosis': float(stats.kurtosis(y_test_pred))
            }
        }

        # Analyze prediction patterns by feature ranges
        for feature in X_test.columns[:5]:  # Analyze first 5 features
            if feature in X_test.columns:
                feature_values = X_test[feature]
                try:
                    quantiles = np.quantile(feature_values, [0.25, 0.5, 0.75])

                    for i, q in enumerate(quantiles):
                        if i == 0:
                            mask = feature_values <= q
                        elif i == len(quantiles) - 1:
                            mask = feature_values >= q
                        else:
                            mask = (feature_values >= quantiles[i-1]) & (feature_values <= q)

                        if np.sum(mask) > 0:
                            pattern_key = f'{feature}_quantile_{i+1}'
                            patterns[pattern_key] = {
                                'quantile_value': float(q),
                                'mean_prediction': float(np.mean(y_test_pred[mask])),
                                'std_prediction': float(np.std(y_test_pred[mask])),
                                'n_samples': int(np.sum(mask))
                            }
                except Exception as e:
                    self.logger.warning(f"Failed to analyze prediction patterns for {feature}: {e}")

        return patterns

    def _generate_model_recommendations(self, comprehensive_results: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate model improvement recommendations.

        Args:
            comprehensive_results: Comprehensive analysis results

        Returns:
            Model recommendations
        """
        recommendations = {
            'feature_engineering': [],
            'model_tuning': [],
            'data_quality': [],
            'deployment_considerations': []
        }

        # Feature engineering recommendations
        if 'integrated_analysis' in comprehensive_results:
            integrated = comprehensive_results['integrated_analysis']

            # Check for low importance features
            if 'combined_feature_importance' in integrated:
                low_importance_features = [
                    feature for feature, importance in integrated['combined_feature_importance'].items()
                    if importance < 0.01
                ]

                if low_importance_features:
                    recommendations['feature_engineering'].append(
                        f"Consider removing or transforming low-importance features: {', '.join(low_importance_features[:5])}"
                    )

            # Check for feature stability
            if 'feature_stability' in integrated:
                stability = integrated['feature_stability']
                unstable_features = [
                    feature for feature, stability_data in stability['feature_stability_scores'].items()
                    if stability_data['stability_score'] < 0.5
                ]

                if unstable_features:
                    recommendations['feature_engineering'].append(
                        f"Investigate unstable features for potential data quality issues: {', '.join(unstable_features[:5])}"
                    )

        # Model tuning recommendations
        if 'model_diagnostics' in comprehensive_results:
            diagnostics = comprehensive_results['model_diagnostics']

            if diagnostics['overfitting_indicators']['is_overfitting']:
                recommendations['model_tuning'].append(
                    "Model shows signs of overfitting - consider regularization, early stopping, or more training data"
                )

            if diagnostics['prediction_accuracy']['test_r2'] < 0.7:
                recommendations['model_tuning'].append(
                    "Model R² is below 0.7 - consider feature engineering, hyperparameter tuning, or ensemble methods"
                )

        # Data quality recommendations
        if 'shap_analysis' in comprehensive_results:
            shap_analysis = comprehensive_results['shap_analysis']

            if 'quality_assessment' in shap_analysis:
                quality = shap_analysis['quality_assessment']

                if quality.get('completeness_metrics', {}).get('shap_prediction_correlation', 1.0) < 0.8:
                    recommendations['data_quality'].append(
                        "SHAP explanations show weak correlation with predictions - check for data leakage or model issues"
                    )

        # Deployment considerations
        recommendations['deployment_considerations'] = [
            "Monitor feature importance drift in production",
            "Implement SHAP-based explanations for model predictions",
            "Consider ensemble methods for improved stability",
            "Regular model retraining based on performance monitoring"
        ]

        return recommendations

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

    def _normalize_importance(self, importance_dict: Dict[str, float]) -> Dict[str, float]:
        """Normalize importance scores to sum to 1."""
        if not importance_dict:
            return {}

        total = sum(importance_dict.values())
        if total == 0:
            return importance_dict

        return {k: v / total for k, v in importance_dict.items()}

    def _compute_gini_coefficient(self, values: List[float]) -> float:
        """
        Compute Gini coefficient for importance distribution.

        Args:
            values: List of importance values

        Returns:
            Gini coefficient
        """
        if len(values) == 0:
            return 0.0

        values = np.array(values, dtype=float)
        values = values[values > 0]  # Remove zeros for Gini calculation

        if len(values) <= 1:
            return 0.0

        values = np.sort(values)
        n = len(values)
        cumsum = np.cumsum(values)

        return (n + 1 - 2 * np.sum(cumsum) / cumsum[-1]) / n

    def save_interpretation_results(self, interpretation_results: Dict[str, Any], filepath: str) -> None:
        """
        Save comprehensive interpretation results to file.

        Args:
            interpretation_results: Interpretation results to save
            filepath: Path to save results
        """
        try:
            # Add save metadata
            interpretation_results['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(interpretation_results, f, indent=2, default=str)

            self.logger.info(f"Comprehensive interpretation results saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save interpretation results: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_interpretation_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load comprehensive interpretation results from file.

        Args:
            filepath: Path to saved results

        Returns:
            Loaded interpretation results
        """
        try:
            with open(filepath, 'r') as f:
                results = json.load(f)

            self.logger.info(f"Comprehensive interpretation results loaded from {filepath}")
            return results

        except Exception as e:
            self.logger.error(f"Failed to load interpretation results: {e}")
            raise ValueError(f"Load failed: {e}")

    def create_interpretation_report(
        self,
        interpretation_results: Dict[str, Any],
        save_path: Optional[str] = None,
        include_visualizations: bool = True
    ) -> str:
        """
        Create comprehensive interpretation report.

        Args:
            interpretation_results: Interpretation results
            save_path: Path to save report (optional)
            include_visualizations: Whether to include visualization recommendations

        Returns:
            Comprehensive interpretation report as string
        """
        # Generate text report
        report = """
# XGBoost Model Comprehensive Interpretation Report

## Model Overview
- **Model Type**: """ + str(interpretation_results.get('model_info', {}).get('model_type', 'Unknown')) + """
- **Training Samples**: """ + str(interpretation_results.get('dataset_info', {}).get('n_train_samples', 'Unknown')) + """
- **Test Samples**: """ + str(interpretation_results.get('dataset_info', {}).get('n_test_samples', 'Unknown')) + """
- **Features**: """ + str(interpretation_results.get('dataset_info', {}).get('n_features', 'Unknown')) + """
- **Generated**: """ + str(interpretation_results.get('timestamp', 'Unknown')) + """

## Model Performance
"""

        # Add model performance
        if 'model_diagnostics' in interpretation_results:
            diag = interpretation_results['model_diagnostics']
            train_rmse = diag['prediction_accuracy']['train_rmse']
            test_rmse = diag['prediction_accuracy']['test_rmse']
            train_r2 = diag['prediction_accuracy']['train_r2']
            test_r2 = diag['prediction_accuracy']['test_r2']

            report += f"""
- **Train RMSE**: {train_rmse:.4f}
- **Test RMSE**: {test_rmse:.4f}
- **Train R²**: {train_r2:.4f}
- **Test R²**: {test_r2:.4f}

## Overfitting Analysis
"""
            overfitting_ratio = diag['overfitting_indicators']['overfitting_ratio']
            is_overfitting = diag['overfitting_indicators']['is_overfitting']
            severity = diag['overfitting_indicators']['severity']

            report += f"""
- **Overfitting Ratio**: {overfitting_ratio:.3f}
- **Overfitting Status**: {'Yes' if is_overfitting else 'No'}
- **Severity**: {severity}

## Top Features (Integrated Analysis)
"""

        # Add top features
        if 'integrated_analysis' in interpretation_results:
            integrated = interpretation_results['integrated_analysis']

            if 'integrated_rankings' in integrated and 'top_features' in integrated['integrated_rankings']:
                top_features = integrated['integrated_rankings']['top_features']
                for i, feature_info in enumerate(top_features[:15]):
                    importance_val = feature_info['importance']
                    report += f"{i+1}. **{feature_info['feature']}**: {importance_val:.4f}\n"

        # Add SHAP quality assessment
        if 'shap_analysis' in interpretation_results:
            shap_analysis = interpretation_results['shap_analysis']

            if 'quality_assessment' in shap_analysis:
                quality = shap_analysis['quality_assessment']
                report += "\n## SHAP Quality Assessment\n"
                if 'completeness_metrics' in quality:
                    comp = quality['completeness_metrics']
                    shap_corr = comp.get('shap_prediction_correlation', 'N/A')
                    recon_r2 = comp.get('reconstruction_r2', 'N/A')
                    recon_rmse = comp.get('reconstruction_rmse', 'N/A')
                    report += f"""
- **SHAP-Prediction Correlation**: {shap_corr:.3f}
- **Reconstruction R²**: {recon_r2:.3f}
- **Reconstruction RMSE**: {recon_rmse:.3f}

## Recommendations
"""

        # Add recommendations
        if 'recommendations' in interpretation_results:
            recs = interpretation_results['recommendations']

            for category, category_recs in recs.items():
                if category_recs:
                    report += f"\n### {category.replace('_', ' ').title()}\n"
                    for rec in category_recs:
                        report += f"- {rec}\n"

        if save_path:
            with open(save_path, 'w') as f:
                f.write(report)
            self.logger.info(f"Comprehensive interpretation report saved to {save_path}")
        else:
            print(report)

        return report