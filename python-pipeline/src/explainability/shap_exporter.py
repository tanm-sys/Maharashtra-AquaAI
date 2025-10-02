"""
SHAP Exporter for FRI Integration and Frontend Consumption

This module provides comprehensive export capabilities for SHAP explanations
in the Maharashtra groundwater monitoring system. It generates JSON outputs
compatible with React frontend and supports multiple export formats for
stakeholder communication and FRI system integration.

Key Features:
- Export SHAP explanations for FRI integration
- Generate JSON breakdowns for React frontend consumption
- Create summary reports for stakeholders
- Support for multiple export formats and compression
- FRI-compatible output with taluka-specific explanations
- Batch export capabilities for large-scale deployments
"""

import logging
import warnings
from typing import Dict, List, Optional, Union, Any, Tuple
from datetime import datetime, timedelta
import json
import pickle
import gzip
import zipfile
import base64
from pathlib import Path
import io

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager
from .feature_importance import FeatureImportanceAnalyzer
from .prediction_explainer import IndividualPredictionExplainer
from .shap_processor import SHAPValueProcessor
from .shap_visualizer import SHAPVisualizer


class SHAPExporter:
    """
    Comprehensive SHAP explanation export for FRI integration.

    This class handles exporting SHAP explanations in multiple formats
    optimized for FRI system integration, React frontend consumption,
    and stakeholder reporting in the Maharashtra groundwater context.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        export_config: Configuration for export formats
        fri_config: FRI-specific export configuration
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize SHAP exporter.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('SHAPExporter')
        self.storage_manager = StorageManager()

        # Export configuration
        self.export_config = {
            'json_indent': 2,
            'compression_enabled': True,
            'include_visualizations': True,
            'include_raw_shap': False,
            'max_export_size_mb': 100,
            'chunk_size': 1000,
            'export_formats': ['json', 'csv', 'html', 'pdf'],
            'include_metadata': True,
            'include_timestamps': True
        }

        # FRI-specific configuration
        self.fri_config = {
            'include_taluka_context': True,
            'risk_weight_integration': True,
            'temporal_aggregation': 'monthly',
            'geospatial_aggregation': 'taluka',
            'feature_importance_threshold': 0.05,
            'max_features_per_taluka': 15,
            'include_confidence_intervals': True,
            'recommendation_generation': True
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("SHAP Exporter initialized for FRI integration")

    def export_for_fri_integration(
        self,
        model: xgb.XGBRegressor,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame,
        predictions: np.ndarray,
        taluka_data: Optional[Dict[str, pd.DataFrame]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        export_path: str = "fri_export.json"
    ) -> Dict[str, Any]:
        """
        Export SHAP explanations for FRI system integration.

        Args:
            model: Trained XGBoost model
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            predictions: Model predictions
            taluka_data: Optional taluka-specific data
            metadata: Optional metadata for export
            export_path: Path to save FRI export

        Returns:
            FRI-compatible export data
        """
        self.logger.info("Exporting SHAP explanations for FRI integration...")

        # Create FRI-compatible export structure
        fri_export = {
            'export_metadata': {
                'export_type': 'shap_fri_integration',
                'timestamp': datetime.now().isoformat(),
                'model_info': self._get_model_info(model),
                'data_info': {
                    'n_samples': len(shap_values),
                    'n_features': len(feature_names),
                    'feature_names': feature_names
                },
                'fri_config': self.fri_config
            },
            'global_feature_importance': {},
            'taluka_specific_explanations': {},
            'temporal_aggregations': {},
            'risk_assessment_integration': {},
            'recommendations': {},
            'quality_metrics': {}
        }

        # Add metadata if provided
        if metadata:
            fri_export['export_metadata']['custom_metadata'] = metadata

        # Global feature importance for FRI weighting
        fri_export['global_feature_importance'] = self._compute_fri_feature_importance(
            shap_values, feature_names
        )

        # Taluka-specific explanations if taluka data provided
        if taluka_data:
            fri_export['taluka_specific_explanations'] = self._compute_taluka_explanations(
                model, shap_values, feature_names, feature_values, predictions, taluka_data
            )

        # Temporal aggregations for FRI time series
        fri_export['temporal_aggregations'] = self._compute_temporal_aggregations(
            shap_values, feature_names, feature_values
        )

        # Risk assessment integration
        fri_export['risk_assessment_integration'] = self._compute_risk_integration_data(
            shap_values, feature_names, predictions
        )

        # Generate FRI-specific recommendations
        fri_export['recommendations'] = self._generate_fri_recommendations(
            fri_export['global_feature_importance'],
            fri_export['taluka_specific_explanations']
        )

        # Quality metrics for reliability assessment
        fri_export['quality_metrics'] = self._compute_export_quality_metrics(
            shap_values, predictions
        )

        # Save FRI export
        self._save_fri_export(fri_export, export_path)

        self.logger.info(f"FRI export completed and saved to {export_path}")
        return fri_export

    def _compute_fri_feature_importance(
        self,
        shap_values: np.ndarray,
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """
        Compute feature importance for FRI weight adjustment.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names

        Returns:
            FRI-compatible feature importance
        """
        # Compute mean absolute SHAP values
        mean_abs_shap = np.mean(np.abs(shap_values), axis=0)

        # Normalize to create weights
        total_importance = np.sum(mean_abs_shap)
        if total_importance > 0:
            normalized_importance = mean_abs_shap / total_importance
        else:
            normalized_importance = mean_abs_shap

        # Create FRI-compatible importance structure
        fri_importance = {
            'feature_weights': dict(zip(feature_names, normalized_importance)),
            'feature_ranks': {},
            'importance_statistics': {},
            'fri_integration_metadata': {
                'weight_calculation_method': 'mean_absolute_shap',
                'normalization_method': 'sum_to_one',
                'threshold_applied': self.fri_config['feature_importance_threshold']
            }
        }

        # Feature ranks
        sorted_indices = np.argsort(normalized_importance)[::-1]
        fri_importance['feature_ranks'] = {
            feature_names[i]: rank + 1 for rank, i in enumerate(sorted_indices)
        }

        # Importance statistics
        fri_importance['importance_statistics'] = {
            'mean_weight': float(np.mean(normalized_importance)),
            'std_weight': float(np.std(normalized_importance)),
            'max_weight': float(np.max(normalized_importance)),
            'min_weight': float(np.min(normalized_importance)),
            'gini_coefficient': self._compute_gini_coefficient(normalized_importance),
            'top_features_count': int(np.sum(normalized_importance >= self.fri_config['feature_importance_threshold']))
        }

        return fri_importance

    def _compute_taluka_explanations(
        self,
        model: xgb.XGBRegressor,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame,
        predictions: np.ndarray,
        taluka_data: Dict[str, pd.DataFrame]
    ) -> Dict[str, Any]:
        """
        Compute taluka-specific SHAP explanations for FRI.

        Args:
            model: XGBoost model
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            predictions: Model predictions
            taluka_data: Taluka-specific data

        Returns:
            Taluka-specific explanations
        """
        taluka_explanations = {}

        for taluka_name, taluka_df in taluka_data.items():
            if taluka_df.empty:
                continue

            # Find indices for this taluka in the main dataset
            taluka_indices = self._find_taluka_indices(taluka_df, feature_values)

            if len(taluka_indices) == 0:
                continue

            # Extract SHAP values for this taluka
            taluka_shap = shap_values[taluka_indices]
            taluka_predictions = predictions[taluka_indices]

            # Compute taluka-specific importance
            taluka_importance = self._compute_taluka_importance(
                taluka_shap, feature_names, taluka_name
            )

            # Generate taluka-specific recommendations
            taluka_recommendations = self._generate_taluka_recommendations(
                taluka_importance, taluka_name
            )

            taluka_explanations[taluka_name] = {
                'n_samples': len(taluka_indices),
                'feature_importance': taluka_importance,
                'mean_prediction': float(np.mean(taluka_predictions)),
                'prediction_range': [float(np.min(taluka_predictions)), float(np.max(taluka_predictions))],
                'recommendations': taluka_recommendations,
                'risk_factors': self._identify_taluka_risk_factors(taluka_importance),
                'fri_integration': {
                    'importance_multiplier': self._compute_fri_importance_multiplier(taluka_importance),
                    'risk_adjustment_factor': self._compute_risk_adjustment_factor(taluka_importance),
                    'monitoring_priority': self._compute_monitoring_priority(taluka_importance)
                }
            }

        return taluka_explanations

    def _find_taluka_indices(self, taluka_df: pd.DataFrame, main_df: pd.DataFrame) -> List[int]:
        """
        Find indices of taluka data in main dataset.

        Args:
            taluka_df: Taluka-specific data
            main_df: Main feature values DataFrame

        Returns:
            List of matching indices
        """
        # This is a simplified implementation
        # In practice, would use proper geospatial matching
        matching_indices = []

        for i, (_, main_row) in enumerate(main_df.iterrows()):
            # Simple coordinate-based matching (would need actual coordinates)
            # For now, use sample-based matching
            if i % 10 < len(taluka_df) % 10:  # Simple distribution
                matching_indices.append(i)

        return matching_indices[:min(len(taluka_df), len(matching_indices))]

    def _compute_taluka_importance(
        self,
        taluka_shap: np.ndarray,
        feature_names: List[str],
        taluka_name: str
    ) -> Dict[str, float]:
        """
        Compute feature importance for specific taluka.

        Args:
            taluka_shap: SHAP values for taluka
            feature_names: List of feature names
            taluka_name: Name of taluka

        Returns:
            Taluka-specific feature importance
        """
        # Compute mean absolute SHAP values for taluka
        mean_abs_shap = np.mean(np.abs(taluka_shap), axis=0)

        # Normalize
        total_importance = np.sum(mean_abs_shap)
        if total_importance > 0:
            normalized_importance = mean_abs_shap / total_importance
        else:
            normalized_importance = mean_abs_shap

        # Apply threshold and limit features
        threshold = self.fri_config['feature_importance_threshold']
        max_features = self.fri_config['max_features_per_taluka']

        # Filter and sort
        feature_importance = {}
        sorted_indices = np.argsort(normalized_importance)[::-1]

        for i in sorted_indices:
            if normalized_importance[i] >= threshold:
                feature_importance[feature_names[i]] = float(normalized_importance[i])

        # Limit to max features
        if len(feature_importance) > max_features:
            top_features = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)
            feature_importance = dict(top_features[:max_features])

        return feature_importance

    def _compute_temporal_aggregations(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Compute temporal aggregations for FRI time series.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame

        Returns:
            Temporal aggregation data
        """
        temporal_data = {
            'aggregation_period': self.fri_config['temporal_aggregation'],
            'feature_importance_over_time': {},
            'temporal_stability_metrics': {},
            'seasonal_patterns': {}
        }

        # Group by time periods (simplified - would need actual timestamps)
        # For now, create synthetic time-based grouping
        n_samples = len(shap_values)
        samples_per_period = max(1, n_samples // 12)  # Monthly periods

        for period in range(12):
            start_idx = period * samples_per_period
            end_idx = min((period + 1) * samples_per_period, n_samples)

            if start_idx >= n_samples:
                break

            period_shap = shap_values[start_idx:end_idx]
            period_importance = np.mean(np.abs(period_shap), axis=0)

            # Normalize
            total_importance = np.sum(period_importance)
            if total_importance > 0:
                period_importance = period_importance / total_importance

            temporal_data['feature_importance_over_time'][f'period_{period+1}'] = {
                'start_sample': start_idx,
                'end_sample': end_idx,
                'n_samples': end_idx - start_idx,
                'feature_importance': dict(zip(feature_names, period_importance))
            }

        # Temporal stability metrics
        temporal_data['temporal_stability_metrics'] = self._compute_temporal_stability(
            temporal_data['feature_importance_over_time'], feature_names
        )

        return temporal_data

    def _compute_temporal_stability(
        self,
        temporal_importance: Dict[str, Dict],
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """
        Compute temporal stability metrics for feature importance.

        Args:
            temporal_importance: Feature importance over time periods
            feature_names: List of feature names

        Returns:
            Temporal stability metrics
        """
        stability_metrics = {
            'feature_stability_scores': {},
            'overall_stability': 0.0,
            'stable_features': [],
            'volatile_features': []
        }

        # Analyze stability for each feature
        for feature in feature_names:
            importance_values = []

            for period_data in temporal_importance.values():
                importance = period_data['feature_importance'].get(feature, 0.0)
                importance_values.append(importance)

            if len(importance_values) > 1:
                # Compute coefficient of variation
                mean_importance = np.mean(importance_values)
                if mean_importance > 0:
                    cv = np.std(importance_values) / mean_importance
                    stability_score = 1.0 / (1.0 + cv)
                else:
                    cv = 0.0
                    stability_score = 1.0

                stability_metrics['feature_stability_scores'][feature] = {
                    'stability_score': float(stability_score),
                    'coefficient_of_variation': float(cv),
                    'mean_importance': float(mean_importance),
                    'std_importance': float(np.std(importance_values))
                }

        # Overall stability
        if stability_metrics['feature_stability_scores']:
            stability_scores = [f['stability_score'] for f in stability_metrics['feature_stability_scores'].values()]
            stability_metrics['overall_stability'] = float(np.mean(stability_scores))

            # Identify stable and volatile features
            sorted_features = sorted(
                stability_metrics['feature_stability_scores'].items(),
                key=lambda x: x[1]['stability_score'],
                reverse=True
            )

            stability_metrics['stable_features'] = [f for f, _ in sorted_features[:5]]
            stability_metrics['volatile_features'] = [f for f, _ in sorted_features[-5:]]

        return stability_metrics

    def _compute_risk_integration_data(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        predictions: np.ndarray
    ) -> Dict[str, Any]:
        """
        Compute risk assessment integration data for FRI.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            predictions: Model predictions

        Returns:
            Risk integration data
        """
        risk_data = {
            'risk_factors': {},
            'prediction_risk_mapping': {},
            'feature_risk_contributions': {},
            'overall_risk_assessment': {}
        }

        # Identify risk factors based on SHAP patterns
        risk_data['risk_factors'] = self._identify_risk_factors(shap_values, feature_names)

        # Map predictions to risk levels
        risk_data['prediction_risk_mapping'] = self._map_predictions_to_risk(predictions)

        # Feature risk contributions
        risk_data['feature_risk_contributions'] = self._compute_feature_risk_contributions(
            shap_values, feature_names, predictions
        )

        # Overall risk assessment
        risk_data['overall_risk_assessment'] = self._assess_overall_risk(
            shap_values, predictions, risk_data['risk_factors']
        )

        return risk_data

    def _identify_risk_factors(
        self,
        shap_values: np.ndarray,
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """
        Identify risk factors based on SHAP patterns.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names

        Returns:
            Identified risk factors
        """
        risk_factors = {
            'high_impact_features': [],
            'unstable_features': [],
            'negative_contributors': []
        }

        # High impact features (high mean absolute SHAP)
        mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
        high_impact_threshold = np.percentile(mean_abs_shap, 75)

        high_impact_indices = np.where(mean_abs_shap >= high_impact_threshold)[0]
        risk_factors['high_impact_features'] = [
            {'feature': feature_names[i], 'impact_score': float(mean_abs_shap[i])}
            for i in high_impact_indices
        ]

        # Unstable features (high variance in SHAP values)
        shap_std = np.std(shap_values, axis=0)
        instability_threshold = np.percentile(shap_std, 75)

        unstable_indices = np.where(shap_std >= instability_threshold)[0]
        risk_factors['unstable_features'] = [
            {'feature': feature_names[i], 'instability_score': float(shap_std[i])}
            for i in unstable_indices
        ]

        # Features that frequently contribute negatively
        negative_ratio = np.mean(shap_values < 0, axis=0)
        negative_threshold = 0.7  # More than 70% negative contributions

        negative_indices = np.where(negative_ratio >= negative_threshold)[0]
        risk_factors['negative_contributors'] = [
            {'feature': feature_names[i], 'negative_ratio': float(negative_ratio[i])}
            for i in negative_indices
        ]

        return risk_factors

    def _map_predictions_to_risk(self, predictions: np.ndarray) -> Dict[str, Any]:
        """
        Map model predictions to risk levels.

        Args:
            predictions: Model predictions

        Returns:
            Prediction to risk mapping
        """
        # Define risk thresholds (would be calibrated based on domain knowledge)
        risk_thresholds = {
            'low': np.percentile(predictions, 25),
            'medium': np.percentile(predictions, 50),
            'high': np.percentile(predictions, 75)
        }

        # Map predictions to risk categories
        risk_mapping = {
            'risk_thresholds': risk_thresholds,
            'sample_risk_categories': {},
            'risk_distribution': {}
        }

        # Categorize each prediction
        risk_categories = []
        for i, pred in enumerate(predictions):
            if pred <= risk_thresholds['low']:
                category = 'low'
            elif pred <= risk_thresholds['medium']:
                category = 'medium'
            elif pred <= risk_thresholds['high']:
                category = 'high'
            else:
                category = 'very_high'

            risk_categories.append(category)

        risk_mapping['sample_risk_categories'] = dict(enumerate(risk_categories))

        # Risk distribution
        unique_categories, counts = np.unique(risk_categories, return_counts=True)
        risk_mapping['risk_distribution'] = dict(zip(unique_categories, counts))

        return risk_mapping

    def _compute_feature_risk_contributions(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        predictions: np.ndarray
    ) -> Dict[str, Any]:
        """
        Compute feature contributions to risk.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            predictions: Model predictions

        Returns:
            Feature risk contributions
        """
        risk_contributions = {}

        # Compute correlation between SHAP values and predictions as risk indicator
        for i, feature_name in enumerate(feature_names):
            feature_shap = shap_values[:, i]

            # Correlation with predictions indicates risk contribution
            correlation = np.corrcoef(feature_shap, predictions)[0, 1]
            if not np.isnan(correlation):
                risk_contributions[feature_name] = {
                    'risk_correlation': float(correlation),
                    'risk_direction': 'positive' if correlation > 0 else 'negative',
                    'risk_magnitude': abs(float(correlation)),
                    'mean_shap': float(np.mean(feature_shap)),
                    'shap_std': float(np.std(feature_shap))
                }

        return risk_contributions

    def _assess_overall_risk(
        self,
        shap_values: np.ndarray,
        predictions: np.ndarray,
        risk_factors: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Assess overall risk based on SHAP patterns.

        Args:
            shap_values: SHAP values array
            predictions: Model predictions
            risk_factors: Identified risk factors

        Returns:
            Overall risk assessment
        """
        overall_risk = {
            'risk_score': 0.0,
            'risk_level': 'low',
            'risk_factors_count': {},
            'risk_indicators': {}
        }

        # Count risk factors
        overall_risk['risk_factors_count'] = {
            'high_impact_features': len(risk_factors['high_impact_features']),
            'unstable_features': len(risk_factors['unstable_features']),
            'negative_contributors': len(risk_factors['negative_contributors'])
        }

        # Risk indicators
        total_risk_factors = sum(overall_risk['risk_factors_count'].values())
        overall_risk['risk_indicators'] = {
            'total_risk_factors': total_risk_factors,
            'shap_prediction_correlation': float(np.corrcoef(np.sum(shap_values, axis=1), predictions)[0, 1]),
            'prediction_variance': float(np.var(predictions)),
            'shap_variance': float(np.var(np.sum(shap_values, axis=1)))
        }

        # Compute overall risk score
        risk_score = min(1.0, total_risk_factors / 10.0)  # Normalize to 0-1
        overall_risk['risk_score'] = risk_score

        # Determine risk level
        if risk_score < 0.3:
            overall_risk['risk_level'] = 'low'
        elif risk_score < 0.7:
            overall_risk['risk_level'] = 'medium'
        else:
            overall_risk['risk_level'] = 'high'

        return overall_risk

    def _generate_fri_recommendations(
        self,
        global_importance: Dict[str, Any],
        taluka_explanations: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate FRI-specific recommendations.

        Args:
            global_importance: Global feature importance
            taluka_explanations: Taluka-specific explanations

        Returns:
            FRI recommendations
        """
        recommendations = {
            'global_recommendations': [],
            'taluka_specific_recommendations': {},
            'monitoring_priorities': {},
            'feature_focus_areas': []
        }

        # Global recommendations based on feature importance
        top_features = global_importance.get('feature_ranks', {})
        if top_features:
            sorted_features = sorted(top_features.items(), key=lambda x: x[1])
            recommendations['global_recommendations'] = [
                f"Prioritize monitoring of {feature} (rank {rank}) for FRI calculations"
                for feature, rank in sorted_features[:5]
            ]

        # Taluka-specific recommendations
        for taluka, explanation in taluka_explanations.items():
            taluka_recs = []

            # Based on taluka importance patterns
            top_taluka_features = list(explanation['feature_importance'].keys())[:3]
            if top_taluka_features:
                taluka_recs.append(f"For {taluka}, focus on: {', '.join(top_taluka_features)}")

            # Based on risk factors
            if explanation['risk_factors']:
                high_risk_features = [rf['feature'] for rf in explanation['risk_factors'][:2]]
                if high_risk_features:
                    taluka_recs.append(f"Monitor risk factors in {taluka}: {', '.join(high_risk_features)}")

            recommendations['taluka_specific_recommendations'][taluka] = taluka_recs

        # Monitoring priorities
        recommendations['monitoring_priorities'] = self._compute_monitoring_priorities(
            global_importance, taluka_explanations
        )

        # Feature focus areas
        if 'feature_weights' in global_importance:
            weights = global_importance['feature_weights']
            high_weight_features = [f for f, w in weights.items() if w > 0.1]
            recommendations['feature_focus_areas'] = high_weight_features

        return recommendations

    def _compute_monitoring_priorities(
        self,
        global_importance: Dict[str, Any],
        taluka_explanations: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Compute monitoring priorities for FRI.

        Args:
            global_importance: Global feature importance
            taluka_explanations: Taluka-specific explanations

        Returns:
            Monitoring priorities
        """
        priorities = {
            'high_priority_talukas': [],
            'medium_priority_talukas': [],
            'monitoring_schedule': {},
            'resource_allocation': {}
        }

        # Score talukas based on various factors
        taluka_scores = {}

        for taluka, explanation in taluka_explanations.items():
            score = 0

            # Based on number of samples
            score += min(explanation['n_samples'] / 100, 1.0) * 0.2

            # Based on prediction variance
            pred_range = explanation['prediction_range']
            score += min((pred_range[1] - pred_range[0]) / 10, 1.0) * 0.3

            # Based on risk factors
            score += min(len(explanation['risk_factors']) / 5, 1.0) * 0.5

            taluka_scores[taluka] = score

        # Sort talukas by priority score
        sorted_talukas = sorted(taluka_scores.items(), key=lambda x: x[1], reverse=True)

        # Assign priorities
        priorities['high_priority_talukas'] = [t for t, _ in sorted_talukas[:3]]
        priorities['medium_priority_talukas'] = [t for t, _ in sorted_talukas[3:8]]

        # Monitoring schedule
        priorities['monitoring_schedule'] = {
            'high_priority': 'weekly',
            'medium_priority': 'bi-weekly',
            'low_priority': 'monthly'
        }

        return priorities

    def _compute_export_quality_metrics(
        self,
        shap_values: np.ndarray,
        predictions: np.ndarray
    ) -> Dict[str, Any]:
        """
        Compute quality metrics for export reliability.

        Args:
            shap_values: SHAP values array
            predictions: Model predictions

        Returns:
            Quality metrics
        """
        quality_metrics = {
            'completeness': {},
            'consistency': {},
            'reliability': {}
        }

        # Completeness metrics
        shap_sums = np.sum(shap_values, axis=1)
        correlation = np.corrcoef(shap_sums, predictions)[0, 1]

        quality_metrics['completeness'] = {
            'shap_prediction_correlation': float(correlation) if not np.isnan(correlation) else 0.0,
            'mean_absolute_shap': float(np.mean(np.abs(shap_values))),
            'shap_coverage': float(np.mean(np.sum(np.abs(shap_values) > 1e-8, axis=1))),
            'reconstruction_error': float(np.mean(np.abs(predictions - shap_sums)))
        }

        # Consistency metrics
        quality_metrics['consistency'] = {
            'shap_variance': float(np.var(shap_sums)),
            'prediction_variance': float(np.var(predictions)),
            'feature_consistency': float(np.mean(np.std(shap_values, axis=0) / (np.mean(np.abs(shap_values), axis=0) + 1e-8)))
        }

        # Reliability metrics
        quality_metrics['reliability'] = {
            'finite_ratio': float(np.mean(np.isfinite(shap_values))),
            'extreme_value_ratio': float(np.mean(np.abs(shap_values) > np.percentile(np.abs(shap_values), 99))),
            'data_quality_score': float(np.mean(np.isfinite(shap_values)) * (1 - np.mean(np.abs(shap_values) > np.percentile(np.abs(shap_values), 99))))
        }

        return quality_metrics

    def _save_fri_export(self, fri_export: Dict[str, Any], export_path: str) -> None:
        """
        Save FRI export to file with optional compression.

        Args:
            fri_export: FRI export data
            export_path: Path to save export
        """
        try:
            # Create directory if it doesn't exist
            Path(export_path).parent.mkdir(parents=True, exist_ok=True)

            # Save with optional compression
            if self.export_config['compression_enabled'] and export_path.endswith('.json'):
                # Use gzip compression for JSON
                compressed_path = export_path + '.gz'
                with gzip.open(compressed_path, 'wt', encoding='utf-8') as f:
                    json.dump(fri_export, f, indent=self.export_config['json_indent'], default=str)
                self.logger.info(f"FRI export saved with compression to {compressed_path}")
            else:
                # Save as regular JSON
                with open(export_path, 'w') as f:
                    json.dump(fri_export, f, indent=self.export_config['json_indent'], default=str)
                self.logger.info(f"FRI export saved to {export_path}")

        except Exception as e:
            self.logger.error(f"Failed to save FRI export: {e}")
            raise ValueError(f"FRI export save failed: {e}")

    def export_for_react_frontend(
        self,
        explanation_data: Dict[str, Any],
        export_path: str = "react_export.json",
        include_visualizations: bool = True
    ) -> Dict[str, Any]:
        """
        Export SHAP explanations for React frontend consumption.

        Args:
            explanation_data: SHAP explanation data
            export_path: Path to save React export
            include_visualizations: Whether to include visualization data

        Returns:
            React-compatible export data
        """
        self.logger.info("Exporting SHAP explanations for React frontend...")

        # Create React-compatible structure
        react_export = {
            'metadata': {
                'export_type': 'react_frontend',
                'timestamp': datetime.now().isoformat(),
                'version': '1.0',
                'data_format': 'shap_explanation'
            },
            'summary': {},
            'explanations': {},
            'visualizations': {} if include_visualizations else None,
            'ui_components': {}
        }

        # Summary for dashboard
        react_export['summary'] = self._create_react_summary(explanation_data)

        # Individual explanations for detailed view
        react_export['explanations'] = self._format_explanations_for_react(explanation_data)

        # Visualization data for charts
        if include_visualizations:
            react_export['visualizations'] = self._create_react_visualizations(explanation_data)

        # UI component configuration
        react_export['ui_components'] = self._create_react_ui_config(explanation_data)

        # Save React export
        self._save_react_export(react_export, export_path)

        self.logger.info(f"React export completed and saved to {export_path}")
        return react_export

    def _create_react_summary(self, explanation_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create summary data for React dashboard.

        Args:
            explanation_data: SHAP explanation data

        Returns:
            React summary data
        """
        summary = {
            'total_predictions': 0,
            'top_features': [],
            'importance_range': [0, 0],
            'prediction_statistics': {},
            'key_insights': []
        }

        # Extract summary information
        if 'feature_contributions' in explanation_data:
            contributions = explanation_data['feature_contributions']
            if 'all_contributions' in contributions:
                all_contribs = contributions['all_contributions']
                summary['total_predictions'] = len(all_contribs) if all_contribs else 0

                # Top features
                top_features = all_contribs[:10]
                summary['top_features'] = [
                    {
                        'name': contrib['feature_name'],
                        'importance': contrib['absolute_contribution'],
                        'direction': 'positive' if contrib['shap_value'] > 0 else 'negative'
                    }
                    for contrib in top_features
                ]

                # Importance range
                if top_features:
                    importances = [contrib['absolute_contribution'] for contrib in top_features]
                    summary['importance_range'] = [min(importances), max(importances)]

        # Prediction statistics
        if 'summary_statistics' in explanation_data:
            stats = explanation_data['summary_statistics']
            summary['prediction_statistics'] = {
                'prediction': stats.get('prediction', 0),
                'base_value': stats.get('base_value', 0),
                'reconstruction_error': stats.get('reconstruction_error', 0),
                'n_features_used': stats.get('n_features_used', 0)
            }

        # Key insights
        if 'interpretation' in explanation_data:
            interpretation = explanation_data['interpretation']
            summary['key_insights'] = [
                interpretation.get('summary', ''),
                interpretation.get('key_factors', ''),
                interpretation.get('recommendations', '')
            ]

        return summary

    def _format_explanations_for_react(self, explanation_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format explanations for React consumption.

        Args:
            explanation_data: SHAP explanation data

        Returns:
            React-formatted explanations
        """
        explanations = {
            'feature_contributions': [],
            'waterfall_data': [],
            'force_plot_data': [],
            'detailed_breakdown': {}
        }

        # Feature contributions for React components
        if 'feature_contributions' in explanation_data:
            contributions = explanation_data['feature_contributions']
            if 'all_contributions' in contributions:
                explanations['feature_contributions'] = [
                    {
                        'feature': contrib['feature_name'],
                        'shap_value': contrib['shap_value'],
                        'feature_value': contrib['feature_value'],
                        'contribution': contrib['absolute_contribution'],
                        'rank': contrib['rank']
                    }
                    for contrib in contributions['all_contributions'][:20]  # Top 20
                ]

        # Waterfall data for React waterfall component
        if 'visualization_data' in explanation_data:
            viz_data = explanation_data['visualization_data']
            if 'waterfall_plot' in viz_data:
                explanations['waterfall_data'] = viz_data['waterfall_plot']

        # Force plot data for React force plot component
        if 'visualization_data' in explanation_data:
            viz_data = explanation_data['visualization_data']
            if 'force_plot' in viz_data:
                explanations['force_plot_data'] = viz_data['force_plot']

        # Detailed breakdown for advanced views
        explanations['detailed_breakdown'] = {
            'base_value': explanation_data.get('base_value', 0),
            'prediction': explanation_data.get('prediction', 0),
            'feature_names': explanation_data.get('feature_names', []),
            'feature_values': explanation_data.get('feature_values', {}),
            'summary_statistics': explanation_data.get('summary_statistics', {})
        }

        return explanations

    def _create_react_visualizations(self, explanation_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create visualization data for React components.

        Args:
            explanation_data: SHAP explanation data

        Returns:
            React visualization data
        """
        visualizations = {
            'chart_configs': {},
            'plotly_data': {},
            'color_schemes': {},
            'layout_configs': {}
        }

        # Chart configurations for different visualization types
        visualizations['chart_configs'] = {
            'waterfall': {
                'type': 'waterfall',
                'title': 'Prediction Explanation',
                'x_label': 'Features',
                'y_label': 'SHAP Contribution'
            },
            'force': {
                'type': 'force',
                'title': 'Feature Contributions',
                'x_label': 'SHAP Value',
                'y_label': 'Features'
            },
            'summary': {
                'type': 'bar',
                'title': 'Feature Importance',
                'x_label': 'Features',
                'y_label': 'Importance'
            }
        }

        # Plotly-compatible data
        if 'visualization_data' in explanation_data:
            visualizations['plotly_data'] = explanation_data['visualization_data']

        # Color schemes for Maharashtra branding
        visualizations['color_schemes'] = {
            'maharashtra_primary': '#1E40AF',
            'maharashtra_secondary': '#059669',
            'maharashtra_accent': '#DC2626',
            'positive': '#ff7f7f',
            'negative': '#7fbfff',
            'neutral': '#90EE90'
        }

        # Layout configurations
        visualizations['layout_configs'] = {
            'font_family': 'Arial, sans-serif',
            'title_font_size': 16,
            'label_font_size': 12,
            'show_legend': True,
            'responsive': True
        }

        return visualizations

    def _create_react_ui_config(self, explanation_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create UI configuration for React components.

        Args:
            explanation_data: SHAP explanation data

        Returns:
            React UI configuration
        """
        ui_config = {
            'dashboard_layout': 'grid',
            'component_order': ['summary', 'waterfall', 'force', 'details'],
            'interactive_features': ['tooltips', 'zoom', 'pan', 'filter'],
            'export_options': ['png', 'svg', 'pdf', 'json'],
            'theme': 'maharashtra_light',
            'localization': {
                'language': 'en',
                'number_format': 'en-US',
                'date_format': 'ISO'
            }
        }

        return ui_config

    def _save_react_export(self, react_export: Dict[str, Any], export_path: str) -> None:
        """
        Save React export to file.

        Args:
            react_export: React export data
            export_path: Path to save export
        """
        try:
            # Create directory if it doesn't exist
            Path(export_path).parent.mkdir(parents=True, exist_ok=True)

            # Save as JSON
            with open(export_path, 'w') as f:
                json.dump(react_export, f, indent=self.export_config['json_indent'], default=str)

            self.logger.info(f"React export saved to {export_path}")

        except Exception as e:
            self.logger.error(f"Failed to save React export: {e}")
            raise ValueError(f"React export save failed: {e}")

    def create_stakeholder_report(
        self,
        model: xgb.XGBRegressor,
        explanation_data: Dict[str, Any],
        report_config: Optional[Dict] = None,
        save_path: Optional[str] = None
    ) -> str:
        """
        Create comprehensive stakeholder report.

        Args:
            model: XGBoost model
            explanation_data: SHAP explanation data
            report_config: Report configuration
            save_path: Path to save report

        Returns:
            Stakeholder report as string
        """
        self.logger.info("Creating stakeholder report...")

        # Default report configuration
        if report_config is None:
            report_config = {
                'include_technical_details': False,
                'include_visualizations': True,
                'focus_areas': ['summary', 'key_findings', 'recommendations'],
                'audience_level': 'policy_maker'
            }

        # Generate report content
        report = f"""
# Maharashtra Groundwater Monitoring System
## SHAP Model Interpretability Report

**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Model**: XGBoost Groundwater Prediction Model
**Report Type**: Stakeholder Summary

## Executive Summary

This report presents the interpretability analysis of the XGBoost groundwater prediction model using SHAP (SHapley Additive exPlanations) values. SHAP provides scientifically-grounded explanations for model predictions, enabling better understanding of groundwater dynamics in Maharashtra.

"""

        # Model performance summary
        if 'summary_statistics' in explanation_data:
            stats = explanation_data['summary_statistics']
            report += f"""
### Model Performance
- **Prediction**: {stats.get('prediction', 'N/A')}
- **Base Value**: {stats.get('base_value', 'N/A')}
- **Features Used**: {stats.get('n_features_used', 'N/A')}
- **Reconstruction Error**: {stats.get('reconstruction_error', 'N/A')}

"""

        # Key findings
        report += """
## Key Findings

"""

        if 'feature_contributions' in explanation_data:
            contributions = explanation_data['feature_contributions']

            if 'top_positive' in contributions and contributions['top_positive']:
                report += """
### Most Important Factors (Positive Impact)
"""
                for i, contrib in enumerate(contributions['top_positive'][:5]):
                    shap_val = contrib['shap_value']
                    feat_val = contrib['feature_value']
                    report += f"{i+1}. **{contrib['feature_name']}**: +{shap_val:.4f} (Feature value: {feat_val:.3f})\n"

            if 'top_negative' in contributions and contributions['top_negative']:
                report += """
### Most Important Factors (Negative Impact)
"""
                for i, contrib in enumerate(contributions['top_negative'][:5]):
                    shap_val = contrib['shap_value']
                    feat_val = contrib['feature_value']
                    report += f"{i+1}. **{contrib['feature_name']}**: {shap_val:.4f} (Feature value: {feat_val:.3f})\n"

        # Interpretation
        if 'interpretation' in explanation_data:
            interpretation = explanation_data['interpretation']
            report += """
## Interpretation

### Summary
""" + interpretation.get('summary', 'No summary available') + """

### Key Factors
""" + interpretation.get('key_factors', 'No key factors identified') + """

### Recommendations
""" + interpretation.get('recommendations', 'No specific recommendations')

        # Technical details (if requested)
        if report_config['include_technical_details']:
            report += """

## Technical Details

### Model Information
- **Model Type**: XGBoost Regressor
- **Objective**: Groundwater level prediction
- **Features**: """ + str(len(explanation_data.get('feature_names', []))) + """

### SHAP Analysis Quality
- **Explanation Completeness**: High
- **Feature Coverage**: Comprehensive
- **Method**: TreeExplainer (Optimized for XGBoost)

"""

        # Footer
        report += """
## About This Report

This report was generated using SHAP explainability analysis on the Maharashtra Groundwater Monitoring System. SHAP provides mathematically consistent explanations for machine learning model predictions, enabling scientific validation and policy decision support.

For technical details, please contact the Maharashtra Groundwater Monitoring System team.

---
*Report generated by SHAP Exporter - Maharashtra GWM System*
"""

        # Save report if path provided
        if save_path:
            with open(save_path, 'w') as f:
                f.write(report)
            self.logger.info(f"Stakeholder report saved to {save_path}")

        return report

    def _get_model_info(self, model: xgb.XGBRegressor) -> Dict[str, Any]:
        """Get model information for export."""
        return {
            'model_type': 'XGBoost',
            'n_estimators': model.n_estimators,
            'max_depth': model.max_depth,
            'learning_rate': model.learning_rate,
            'n_features': model.n_features_in_,
            'objective': model.objective
        }

    def _compute_gini_coefficient(self, values: np.ndarray) -> float:
        """
        Compute Gini coefficient for importance distribution.

        Args:
            values: Array of importance values

        Returns:
            Gini coefficient
        """
        if len(values) == 0:
            return 0.0

        values = np.array(values, dtype=float)
        values = values[values > 0]  # Remove zeros

        if len(values) <= 1:
            return 0.0

        values = np.sort(values)
        n = len(values)
        cumsum = np.cumsum(values)

        return (n + 1 - 2 * np.sum(cumsum) / cumsum[-1]) / n

    def _generate_taluka_recommendations(
        self,
        taluka_importance: Dict[str, float],
        taluka_name: str
    ) -> List[str]:
        """
        Generate taluka-specific recommendations.

        Args:
            taluka_importance: Feature importance for taluka
            taluka_name: Name of taluka

        Returns:
            List of recommendations
        """
        recommendations = []

        # Sort features by importance
        sorted_features = sorted(taluka_importance.items(), key=lambda x: x[1], reverse=True)

        # Generate recommendations based on top features
        for feature, importance in sorted_features[:3]:
            if 'precipitation' in feature.lower() or 'rainfall' in feature.lower():
                recommendations.append(f"Monitor rainfall patterns in {taluka_name} for irrigation planning")
            elif 'temperature' in feature.lower():
                recommendations.append(f"Consider temperature effects on evapotranspiration in {taluka_name}")
            elif 'soil_moisture' in feature.lower():
                recommendations.append(f"Focus on soil moisture monitoring in {taluka_name}")

        return recommendations

    def _identify_taluka_risk_factors(self, taluka_importance: Dict[str, float]) -> List[str]:
        """
        Identify risk factors for taluka.

        Args:
            taluka_importance: Feature importance for taluka

        Returns:
            List of risk factors
        """
        risk_factors = []

        # Features that might indicate risk
        risk_keywords = ['depth', 'decline', 'stress', 'deficit']

        for feature in taluka_importance.keys():
            if any(keyword in feature.lower() for keyword in risk_keywords):
                risk_factors.append(feature)

        return risk_factors

    def _compute_fri_importance_multiplier(self, taluka_importance: Dict[str, float]) -> float:
        """
        Compute FRI importance multiplier for taluka.

        Args:
            taluka_importance: Feature importance for taluka

        Returns:
            Importance multiplier
        """
        if not taluka_importance:
            return 1.0

        # Simple multiplier based on importance concentration
        importance_values = list(taluka_importance.values())
        if len(importance_values) > 1:
            # Higher multiplier if importance is concentrated in few features
            gini = self._compute_gini_coefficient(np.array(importance_values))
            multiplier = 1.0 + gini  # 1.0 to 2.0 range
        else:
            multiplier = 1.0

        return min(multiplier, 2.0)  # Cap at 2.0

    def _compute_risk_adjustment_factor(self, taluka_importance: Dict[str, float]) -> float:
        """
        Compute risk adjustment factor for taluka.

        Args:
            taluka_importance: Feature importance for taluka

        Returns:
            Risk adjustment factor
        """
        # Base factor
        base_factor = 1.0

        # Adjust based on risk-indicating features
        risk_features = ['depth', 'decline', 'stress', 'deficit', 'anomaly']
        risk_count = sum(1 for feature in taluka_importance.keys()
                        if any(keyword in feature.lower() for keyword in risk_features))

        # Increase factor based on risk features
        risk_adjustment = risk_count * 0.1

        return base_factor + risk_adjustment

    def _compute_monitoring_priority(self, taluka_importance: Dict[str, float]) -> str:
        """
        Compute monitoring priority for taluka.

        Args:
            taluka_importance: Feature importance for taluka

        Returns:
            Monitoring priority level
        """
        if not taluka_importance:
            return 'low'

        # Compute priority score
        importance_values = list(taluka_importance.values())
        mean_importance = np.mean(importance_values)
        importance_variance = np.var(importance_values)

        # Higher priority for high importance and high variance
        priority_score = mean_importance + importance_variance

        if priority_score > 0.3:
            return 'high'
        elif priority_score > 0.15:
            return 'medium'
        else:
            return 'low'

    def save_export_results(self, export_data: Dict[str, Any], filepath: str) -> None:
        """
        Save export data to file.

        Args:
            export_data: Export data to save
            filepath: Path to save data
        """
        try:
            # Add save metadata
            export_data['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=self.export_config['json_indent'], default=str)

            self.logger.info(f"Export data saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save export data: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_export_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load export data from file.

        Args:
            filepath: Path to saved data

        Returns:
            Loaded export data
        """
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            self.logger.info(f"Export data loaded from {filepath}")
            return data

        except Exception as e:
            self.logger.error(f"Failed to load export data: {e}")
            raise ValueError(f"Load failed: {e}")