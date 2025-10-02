"""
SHAP Value Processor for Model Interpretability Analysis

This module provides comprehensive SHAP value processing and analysis capabilities
for XGBoost groundwater models in the Maharashtra monitoring system. It handles
SHAP value post-processing, statistical analysis, and insight generation.

Key Features:
- Process and analyze SHAP values for insights
- Compute SHAP-based feature attributions
- Generate summary statistics and confidence intervals
- Handle missing data and edge cases in SHAP computations
- Advanced SHAP value transformations and aggregations
- Feature interaction analysis using SHAP values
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
from scipy.cluster.hierarchy import linkage, dendrogram, fcluster
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.linear_model import LinearRegression
import networkx as nx

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager


class SHAPValueProcessor:
    """
    Comprehensive SHAP value processing and analysis.

    This class provides advanced SHAP value processing capabilities including
    statistical analysis, feature attribution computation, interaction analysis,
    and handling of edge cases specific to groundwater modeling.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        explainer_manager: SHAP explainer manager instance
        processing_config: Configuration for SHAP value processing
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize SHAP value processor.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('SHAPValueProcessor')
        self.storage_manager = StorageManager()
        self.explainer_manager = SHAPExplainerManager(config)

        # Processing configuration
        self.processing_config = {
            'confidence_level': 0.95,
            'min_shap_threshold': 1e-8,
            'max_features_analysis': 50,
            'interaction_threshold': 0.1,
            'clustering_method': 'ward',
            'outlier_detection_method': 'isolation_forest',
            'missing_value_strategy': 'interpolation',
            'aggregation_methods': ['mean', 'median', 'std', 'quantile_25', 'quantile_75']
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("SHAP Value Processor initialized")

    def process_shap_values(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Optional[pd.DataFrame] = None,
        predictions: Optional[np.ndarray] = None,
        processing_config: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Process SHAP values for comprehensive analysis.

        Args:
            shap_values: SHAP values array (n_samples, n_features)
            feature_names: List of feature names
            feature_values: Feature values DataFrame (optional)
            predictions: Model predictions (optional)
            processing_config: Custom processing configuration

        Returns:
            Comprehensive SHAP value analysis
        """
        self.logger.info(f"Processing SHAP values for {len(feature_names)} features...")

        # Merge configurations
        config = {**self.processing_config, **(processing_config or {})}

        # Basic validation
        if shap_values.shape[1] != len(feature_names):
            raise ValueError(f"SHAP values shape {shap_values.shape} doesn't match feature names count {len(feature_names)}")

        processing_results = {
            'timestamp': datetime.now().isoformat(),
            'n_samples': shap_values.shape[0],
            'n_features': shap_values.shape[1],
            'feature_names': feature_names,
            'processing_config': config,
            'basic_statistics': {},
            'feature_attributions': {},
            'interaction_analysis': {},
            'confidence_intervals': {},
            'outlier_analysis': {},
            'quality_metrics': {}
        }

        # Basic statistics
        processing_results['basic_statistics'] = self._compute_shap_statistics(shap_values)

        # Feature attributions
        processing_results['feature_attributions'] = self._compute_feature_attributions(
            shap_values, feature_names, feature_values, config
        )

        # Interaction analysis
        if config.get('interaction_analysis', True):
            processing_results['interaction_analysis'] = self._analyze_shap_interactions(
                shap_values, feature_names, config
            )

        # Confidence intervals
        processing_results['confidence_intervals'] = self._compute_confidence_intervals(
            shap_values, config['confidence_level']
        )

        # Outlier analysis
        processing_results['outlier_analysis'] = self._detect_shap_outliers(
            shap_values, config
        )

        # Quality metrics
        processing_results['quality_metrics'] = self._compute_quality_metrics(
            shap_values, predictions
        )

        self.logger.info("SHAP value processing completed")
        return processing_results

    def _compute_shap_statistics(self, shap_values: np.ndarray) -> Dict[str, Any]:
        """
        Compute basic statistics for SHAP values.

        Args:
            shap_values: SHAP values array

        Returns:
            Basic statistics dictionary
        """
        statistics = {
            'global_statistics': {},
            'feature_wise_statistics': {},
            'distribution_analysis': {}
        }

        # Global statistics across all values
        all_shap_values = shap_values.flatten()
        statistics['global_statistics'] = {
            'mean': float(np.mean(all_shap_values)),
            'std': float(np.std(all_shap_values)),
            'min': float(np.min(all_shap_values)),
            'max': float(np.max(all_shap_values)),
            'median': float(np.median(all_shap_values)),
            'q25': float(np.percentile(all_shap_values, 25)),
            'q75': float(np.percentile(all_shap_values, 75)),
            'skewness': float(stats.skew(all_shap_values)),
            'kurtosis': float(stats.kurtosis(all_shap_values)),
            'n_total_values': int(all_shap_values.shape[0])
        }

        # Feature-wise statistics
        for i in range(shap_values.shape[1]):
            feature_shap = shap_values[:, i]
            statistics['feature_wise_statistics'][f'feature_{i}'] = {
                'mean': float(np.mean(feature_shap)),
                'std': float(np.std(feature_shap)),
                'min': float(np.min(feature_shap)),
                'max': float(np.max(feature_shap)),
                'median': float(np.median(feature_shap)),
                'mean_absolute': float(np.mean(np.abs(feature_shap))),
                'max_absolute': float(np.max(np.abs(feature_shap))),
                'positive_ratio': float(np.mean(feature_shap > 0)),
                'negative_ratio': float(np.mean(feature_shap < 0)),
                'zero_ratio': float(np.mean(np.abs(feature_shap) < 1e-8))
            }

        # Distribution analysis
        statistics['distribution_analysis'] = {
            'normality_test_pvalue': float(stats.shapiro(all_shap_values[:5000])[1]),  # Test on subset
            'symmetry_measure': float(np.mean(np.abs(all_shap_values)) / (np.std(all_shap_values) + 1e-8)),
            'heavy_tail_indicator': float(stats.kurtosis(all_shap_values))
        }

        return statistics

    def _compute_feature_attributions(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Optional[pd.DataFrame],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Compute feature attributions and importance metrics.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            config: Processing configuration

        Returns:
            Feature attribution analysis
        """
        attributions = {
            'mean_absolute_attributions': {},
            'attribution_rankings': {},
            'attribution_stability': {},
            'feature_clusters': {},
            'attribution_patterns': {}
        }

        # Mean absolute attributions (global feature importance)
        mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
        attributions['mean_absolute_attributions'] = dict(zip(feature_names, mean_abs_shap))

        # Sort features by mean absolute attribution
        sorted_features = sorted(
            attributions['mean_absolute_attributions'].items(),
            key=lambda x: x[1],
            reverse=True
        )
        attributions['attribution_rankings'] = {
            'by_mean_absolute': sorted_features,
            'top_features': [name for name, _ in sorted_features[:config['max_features_analysis']]]
        }

        # Attribution stability analysis
        attributions['attribution_stability'] = self._analyze_attribution_stability(
            shap_values, feature_names
        )

        # Feature clustering based on attribution patterns
        attributions['feature_clusters'] = self._cluster_features_by_attribution(
            shap_values, feature_names, config
        )

        # Attribution patterns analysis
        attributions['attribution_patterns'] = self._analyze_attribution_patterns(
            shap_values, feature_names, feature_values
        )

        return attributions

    def _analyze_attribution_stability(self, shap_values: np.ndarray, feature_names: List[str]) -> Dict[str, Any]:
        """
        Analyze stability of feature attributions across samples.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names

        Returns:
            Attribution stability analysis
        """
        stability_results = {
            'coefficient_of_variation': {},
            'stability_scores': {},
            'consistency_metrics': {}
        }

        for i, feature_name in enumerate(feature_names):
            feature_shap = shap_values[:, i]

            # Coefficient of variation
            mean_shap = np.mean(feature_shap)
            std_shap = np.std(feature_shap)

            if abs(mean_shap) > 1e-8:
                cv = std_shap / abs(mean_shap)
                stability_score = 1.0 / (1.0 + cv)
            else:
                cv = 0.0
                stability_score = 1.0

            stability_results['coefficient_of_variation'][feature_name] = float(cv)
            stability_results['stability_scores'][feature_name] = float(stability_score)

            # Consistency metrics
            stability_results['consistency_metrics'][feature_name] = {
                'sign_consistency': float(np.mean(np.sign(feature_shap))),
                'magnitude_consistency': float(1.0 - cv) if cv < 1.0 else 0.0,
                'directional_stability': float(np.mean(feature_shap > 0))  # Proportion positive
            }

        return stability_results

    def _cluster_features_by_attribution(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Cluster features based on attribution patterns.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            config: Processing configuration

        Returns:
            Feature clustering results
        """
        clustering_results = {
            'clusters': {},
            'cluster_characteristics': {},
            'cluster_similarity': {}
        }

        try:
            # Compute correlation matrix of SHAP values across features
            # Use mean absolute SHAP for correlation
            mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
            correlation_matrix = np.corrcoef(np.abs(shap_values).T)

            # Perform hierarchical clustering
            linkage_matrix = linkage(correlation_matrix, method=config['clustering_method'])

            # Cut dendrogram to get clusters
            n_clusters = min(10, len(feature_names) // 3) if len(feature_names) > 5 else 2
            clusters = fcluster(linkage_matrix, n_clusters, criterion='maxclust')

            # Organize results by cluster
            for i, (feature_name, cluster_id) in enumerate(zip(feature_names, clusters)):
                cluster_key = f'attribution_cluster_{cluster_id}'

                if cluster_key not in clustering_results['clusters']:
                    clustering_results['clusters'][cluster_key] = []

                clustering_results['clusters'][cluster_key].append(feature_name)

            # Analyze cluster characteristics
            for cluster_id in np.unique(clusters):
                cluster_key = f'attribution_cluster_{cluster_id}'
                cluster_features = clustering_results['clusters'][cluster_key]

                # Get SHAP values for cluster features
                cluster_indices = [feature_names.index(f) for f in cluster_features]
                cluster_shap = shap_values[:, cluster_indices]

                clustering_results['cluster_characteristics'][cluster_key] = {
                    'n_features': len(cluster_features),
                    'features': cluster_features,
                    'mean_attribution': float(np.mean(mean_abs_shap[cluster_indices])),
                    'attribution_pattern': np.mean(cluster_shap, axis=0).tolist(),
                    'pattern_consistency': float(np.std(np.mean(np.abs(cluster_shap), axis=1)))
                }

        except Exception as e:
            self.logger.warning(f"Feature clustering failed: {e}")
            clustering_results['error'] = str(e)

        return clustering_results

    def _analyze_attribution_patterns(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Optional[pd.DataFrame]
    ) -> Dict[str, Any]:
        """
        Analyze patterns in feature attributions.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame

        Returns:
            Attribution pattern analysis
        """
        patterns = {
            'correlation_patterns': {},
            'conditional_patterns': {},
            'temporal_patterns': {}
        }

        # Correlation between feature attributions
        if shap_values.shape[1] > 1:
            attribution_correlations = np.corrcoef(shap_values.T)

            # Find highly correlated attribution pairs
            correlated_pairs = []
            for i in range(len(feature_names)):
                for j in range(i+1, len(feature_names)):
                    corr = attribution_correlations[i, j]
                    if abs(corr) > 0.5:  # Threshold for significant correlation
                        correlated_pairs.append({
                            'feature1': feature_names[i],
                            'feature2': feature_names[j],
                            'correlation': float(corr),
                            'abs_correlation': abs(float(corr))
                        })

            # Sort by absolute correlation
            correlated_pairs.sort(key=lambda x: x['abs_correlation'], reverse=True)
            patterns['correlation_patterns'] = {
                'correlated_pairs': correlated_pairs[:20],  # Top 20 pairs
                'correlation_matrix': attribution_correlations.tolist()
            }

        # Conditional patterns (if feature values available)
        if feature_values is not None:
            patterns['conditional_patterns'] = self._analyze_conditional_patterns(
                shap_values, feature_names, feature_values
            )

        return patterns

    def _analyze_conditional_patterns(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Analyze conditional patterns in attributions.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame

        Returns:
            Conditional pattern analysis
        """
        conditional_patterns = {
            'feature_value_relationships': {},
            'attribution_ranges': {}
        }

        for i, feature_name in enumerate(feature_names[:10]):  # Analyze top 10 features
            if feature_name in feature_values.columns:
                feature_vals = feature_values[feature_name].values
                feature_shap = shap_values[:, i]

                # Analyze relationship between feature value and SHAP value
                if len(np.unique(feature_vals)) > 3:  # Sufficient variation
                    correlation = np.corrcoef(feature_vals, feature_shap)[0, 1]
                    if not np.isnan(correlation):
                        conditional_patterns['feature_value_relationships'][feature_name] = {
                            'correlation': float(correlation),
                            'relationship_type': 'positive' if correlation > 0.3 else 'negative' if correlation < -0.3 else 'weak',
                            'relationship_strength': abs(float(correlation))
                        }

                # Attribution ranges by feature value quantiles
                try:
                    quantiles = np.quantile(feature_vals, [0.25, 0.5, 0.75])
                    attribution_ranges = []

                    for q in range(len(quantiles)):
                        if q == 0:
                            mask = feature_vals <= quantiles[q]
                        elif q == len(quantiles) - 1:
                            mask = feature_vals >= quantiles[q]
                        else:
                            mask = (feature_vals >= quantiles[q-1]) & (feature_vals <= quantiles[q])

                        if np.sum(mask) > 0:
                            range_shap = feature_shap[mask]
                            attribution_ranges.append({
                                'quantile': float(quantiles[q]),
                                'mean_attribution': float(np.mean(range_shap)),
                                'std_attribution': float(np.std(range_shap)),
                                'n_samples': int(np.sum(mask))
                            })

                    conditional_patterns['attribution_ranges'][feature_name] = attribution_ranges

                except Exception as e:
                    self.logger.warning(f"Failed to analyze attribution ranges for {feature_name}: {e}")

        return conditional_patterns

    def _analyze_shap_interactions(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Analyze interactions between features using SHAP values.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            config: Processing configuration

        Returns:
            SHAP interaction analysis
        """
        interaction_results = {
            'interaction_matrix': {},
            'top_interactions': {},
            'interaction_network': {},
            'interaction_clusters': {}
        }

        try:
            # Compute interaction matrix using SHAP interaction values
            # For efficiency, use correlation of SHAP values as proxy for interactions
            shap_correlation = np.corrcoef(shap_values.T)

            # Find significant interactions
            interactions = []
            for i in range(len(feature_names)):
                for j in range(i+1, len(feature_names)):
                    interaction_strength = abs(shap_correlation[i, j])
                    if interaction_strength > config['interaction_threshold']:
                        interactions.append({
                            'feature1': feature_names[i],
                            'feature2': feature_names[j],
                            'interaction_strength': float(interaction_strength),
                            'interaction_type': 'synergistic' if shap_correlation[i, j] > 0 else 'antagonistic'
                        })

            # Sort by interaction strength
            interactions.sort(key=lambda x: x['interaction_strength'], reverse=True)
            interaction_results['top_interactions'] = interactions[:50]  # Top 50 interactions

            # Create interaction network
            interaction_results['interaction_network'] = self._create_interaction_network(
                interactions[:20], feature_names  # Top 20 for network
            )

            # Cluster features by interaction patterns
            interaction_results['interaction_clusters'] = self._cluster_by_interactions(
                shap_correlation, feature_names, config
            )

        except Exception as e:
            self.logger.warning(f"SHAP interaction analysis failed: {e}")
            interaction_results['error'] = str(e)

        return interaction_results

    def _create_interaction_network(
        self,
        top_interactions: List[Dict],
        feature_names: List[str]
    ) -> Dict[str, Any]:
        """
        Create interaction network from top interactions.

        Args:
            top_interactions: Top feature interactions
            feature_names: List of feature names

        Returns:
            Interaction network data
        """
        network_data = {
            'nodes': [],
            'edges': [],
            'network_metrics': {}
        }

        # Create nodes (features)
        for feature in feature_names:
            network_data['nodes'].append({
                'id': feature,
                'degree': 0,  # Will be updated
                'importance': 0.0  # Will be updated
            })

        # Create edges (interactions)
        for interaction in top_interactions:
            network_data['edges'].append({
                'source': interaction['feature1'],
                'target': interaction['feature2'],
                'weight': interaction['interaction_strength'],
                'type': interaction['interaction_type']
            })

            # Update node degrees
            for node in network_data['nodes']:
                if node['id'] == interaction['feature1'] or node['id'] == interaction['feature2']:
                    node['degree'] += 1

        # Network metrics
        if network_data['edges']:
            network_data['network_metrics'] = {
                'n_nodes': len(network_data['nodes']),
                'n_edges': len(network_data['edges']),
                'density': len(network_data['edges']) / (len(network_data['nodes']) * (len(network_data['nodes']) - 1) / 2),
                'max_degree': max(node['degree'] for node in network_data['nodes']) if network_data['nodes'] else 0
            }

        return network_data

    def _cluster_by_interactions(
        self,
        interaction_matrix: np.ndarray,
        feature_names: List[str],
        config: Dict
    ) -> Dict[str, Any]:
        """
        Cluster features based on interaction patterns.

        Args:
            interaction_matrix: Feature interaction matrix
            feature_names: List of feature names
            config: Processing configuration

        Returns:
            Interaction-based clustering results
        """
        clustering_results = {
            'clusters': {},
            'cluster_interactions': {}
        }

        try:
            # Use interaction matrix for clustering
            linkage_matrix = linkage(interaction_matrix, method=config['clustering_method'])

            # Cut dendrogram
            n_clusters = min(8, len(feature_names) // 4) if len(feature_names) > 5 else 2
            clusters = fcluster(linkage_matrix, n_clusters, criterion='maxclust')

            # Organize by cluster
            for i, (feature_name, cluster_id) in enumerate(zip(feature_names, clusters)):
                cluster_key = f'interaction_cluster_{cluster_id}'

                if cluster_key not in clustering_results['clusters']:
                    clustering_results['clusters'][cluster_key] = []

                clustering_results['clusters'][cluster_key].append(feature_name)

            # Analyze cluster interaction patterns
            for cluster_id in np.unique(clusters):
                cluster_key = f'interaction_cluster_{cluster_id}'
                cluster_features = clustering_results['clusters'][cluster_key]

                if len(cluster_features) > 1:
                    cluster_indices = [feature_names.index(f) for f in cluster_features]
                    cluster_interactions = interaction_matrix[np.ix_(cluster_indices, cluster_indices)]

                    clustering_results['cluster_interactions'][cluster_key] = {
                        'n_features': len(cluster_features),
                        'features': cluster_features,
                        'mean_internal_interaction': float(np.mean(cluster_interactions)),
                        'max_internal_interaction': float(np.max(cluster_interactions)),
                        'interaction_cohesion': float(np.mean(cluster_interactions))
                    }

        except Exception as e:
            self.logger.warning(f"Interaction clustering failed: {e}")
            clustering_results['error'] = str(e)

        return clustering_results

    def _compute_confidence_intervals(
        self,
        shap_values: np.ndarray,
        confidence_level: float = 0.95
    ) -> Dict[str, Any]:
        """
        Compute confidence intervals for SHAP values.

        Args:
            shap_values: SHAP values array
            confidence_level: Confidence level for intervals

        Returns:
            Confidence interval analysis
        """
        confidence_results = {
            'global_confidence': {},
            'feature_confidence_intervals': {},
            'confidence_statistics': {}
        }

        # Global confidence interval for all SHAP values
        all_shap_values = shap_values.flatten()
        if len(all_shap_values) > 0:
            mean_shap = np.mean(all_shap_values)
            std_shap = np.std(all_shap_values)
            n_samples = len(all_shap_values)

            # Standard error
            std_error = std_shap / np.sqrt(n_samples)

            # Confidence interval
            t_value = stats.t.ppf((1 + confidence_level) / 2, n_samples - 1)
            margin_error = t_value * std_error

            confidence_results['global_confidence'] = {
                'mean': float(mean_shap),
                'confidence_interval': [float(mean_shap - margin_error), float(mean_shap + margin_error)],
                'margin_error': float(margin_error),
                'confidence_level': confidence_level,
                'standard_error': float(std_error)
            }

        # Feature-wise confidence intervals
        for i in range(shap_values.shape[1]):
            feature_shap = shap_values[:, i]
            mean_feature = np.mean(feature_shap)
            std_feature = np.std(feature_shap)
            n_feature_samples = len(feature_shap)

            if n_feature_samples > 1:
                std_error_feature = std_feature / np.sqrt(n_feature_samples)
                t_value_feature = stats.t.ppf((1 + confidence_level) / 2, n_feature_samples - 1)
                margin_error_feature = t_value_feature * std_error_feature

                confidence_results['feature_confidence_intervals'][f'feature_{i}'] = {
                    'mean': float(mean_feature),
                    'confidence_interval': [float(mean_feature - margin_error_feature), float(mean_feature + margin_error_feature)],
                    'margin_error': float(margin_error_feature),
                    'confidence_level': confidence_level,
                    'standard_error': float(std_error_feature),
                    'n_samples': n_feature_samples
                }

        # Confidence statistics
        confidence_results['confidence_statistics'] = {
            'avg_margin_error': np.mean([v['margin_error'] for v in confidence_results['feature_confidence_intervals'].values()]),
            'max_margin_error': np.max([v['margin_error'] for v in confidence_results['feature_confidence_intervals'].values()]),
            'min_margin_error': np.min([v['margin_error'] for v in confidence_results['feature_confidence_intervals'].values()]),
            'confidence_interval_widths': [v['confidence_interval'][1] - v['confidence_interval'][0] for v in confidence_results['feature_confidence_intervals'].values()]
        }

        return confidence_results

    def _detect_shap_outliers(
        self,
        shap_values: np.ndarray,
        config: Dict
    ) -> Dict[str, Any]:
        """
        Detect outliers in SHAP values.

        Args:
            shap_values: SHAP values array
            config: Processing configuration

        Returns:
            Outlier detection results
        """
        outlier_results = {
            'outlier_samples': {},
            'outlier_features': {},
            'outlier_statistics': {}
        }

        try:
            # Sample-wise outliers (samples with unusual SHAP patterns)
            sample_shap_magnitudes = np.sum(np.abs(shap_values), axis=1)

            # Use IQR method for outlier detection
            q75, q25 = np.percentile(sample_shap_magnitudes, [75, 25])
            iqr = q75 - q25
            lower_bound = q25 - 1.5 * iqr
            upper_bound = q75 + 1.5 * iqr

            outlier_sample_indices = np.where(
                (sample_shap_magnitudes < lower_bound) | (sample_shap_magnitudes > upper_bound)
            )[0]

            outlier_results['outlier_samples'] = {
                'indices': outlier_sample_indices.tolist(),
                'n_outliers': len(outlier_sample_indices),
                'outlier_ratio': float(len(outlier_sample_indices) / len(shap_values)),
                'bounds': [float(lower_bound), float(upper_bound)]
            }

            # Feature-wise outliers (features with unusual SHAP distributions)
            for i in range(shap_values.shape[1]):
                feature_shap = shap_values[:, i]

                # Use modified Z-score for outlier detection
                median_shap = np.median(feature_shap)
                mad = np.median(np.abs(feature_shap - median_shap))

                if mad > 0:
                    modified_z_scores = 0.6745 * (feature_shap - median_shap) / mad
                    outlier_feature_indices = np.where(np.abs(modified_z_scores) > 3.5)[0]

                    if len(outlier_feature_indices) > 0:
                        outlier_results['outlier_features'][f'feature_{i}'] = {
                            'indices': outlier_feature_indices.tolist(),
                            'n_outliers': len(outlier_feature_indices),
                            'max_modified_z': float(np.max(np.abs(modified_z_scores))),
                            'outlier_ratio': float(len(outlier_feature_indices) / len(feature_shap))
                        }

            # Overall outlier statistics
            outlier_results['outlier_statistics'] = {
                'total_outlier_samples': len(outlier_sample_indices),
                'total_outlier_features': len(outlier_results['outlier_features']),
                'outlier_sample_rate': float(len(outlier_sample_indices) / len(shap_values)),
                'outlier_feature_rate': float(len(outlier_results['outlier_features']) / shap_values.shape[1])
            }

        except Exception as e:
            self.logger.warning(f"SHAP outlier detection failed: {e}")
            outlier_results['error'] = str(e)

        return outlier_results

    def _compute_quality_metrics(
        self,
        shap_values: np.ndarray,
        predictions: Optional[np.ndarray]
    ) -> Dict[str, Any]:
        """
        Compute quality metrics for SHAP values.

        Args:
            shap_values: SHAP values array
            predictions: Model predictions (optional)

        Returns:
            Quality metrics
        """
        quality_metrics = {
            'completeness_metrics': {},
            'consistency_metrics': {},
            'reliability_metrics': {}
        }

        # Completeness metrics (how well SHAP values explain predictions)
        if predictions is not None:
            # Reconstruct predictions from SHAP values (assuming we have base value)
            # For now, use correlation between SHAP sum and predictions as proxy
            shap_sums = np.sum(shap_values, axis=1)

            if len(shap_sums) > 1:
                correlation = np.corrcoef(shap_sums, predictions)[0, 1]
                if not np.isnan(correlation):
                    quality_metrics['completeness_metrics'] = {
                        'shap_prediction_correlation': float(correlation),
                        'reconstruction_r2': float(r2_score(predictions, shap_sums)),
                        'reconstruction_rmse': float(np.sqrt(mean_squared_error(predictions, shap_sums))),
                        'mean_absolute_reconstruction_error': float(np.mean(np.abs(predictions - shap_sums)))
                    }

        # Consistency metrics (internal consistency of SHAP values)
        shap_magnitudes = np.abs(shap_values)
        quality_metrics['consistency_metrics'] = {
            'feature_attribution_consistency': float(np.mean(np.std(shap_magnitudes, axis=0) / (np.mean(shap_magnitudes, axis=0) + 1e-8))),
            'sample_attribution_consistency': float(np.mean(np.std(shap_magnitudes, axis=1) / (np.mean(shap_magnitudes, axis=1) + 1e-8))),
            'sparsity_measure': float(np.mean(shap_magnitudes < 1e-6))  # Proportion of near-zero attributions
        }

        # Reliability metrics
        quality_metrics['reliability_metrics'] = {
            'finite_ratio': float(np.mean(np.isfinite(shap_values))),
            'extreme_value_ratio': float(np.mean(np.abs(shap_values) > np.percentile(np.abs(shap_values), 99))),
            'normalization_check': float(np.std(np.sum(shap_values, axis=1)))  # Should be low if properly normalized
        }

        return quality_metrics

    def handle_missing_shap_values(
        self,
        shap_values: np.ndarray,
        missing_strategy: str = 'interpolation'
    ) -> np.ndarray:
        """
        Handle missing or invalid SHAP values.

        Args:
            shap_values: SHAP values array (potentially with missing values)
            missing_strategy: Strategy for handling missing values

        Returns:
            SHAP values with missing values handled
        """
        if missing_strategy == 'interpolation':
            # Linear interpolation for missing values
            shap_clean = np.where(np.isfinite(shap_values), shap_values, np.nan)

            # Interpolate along samples for each feature
            for feature_idx in range(shap_values.shape[1]):
                feature_shap = shap_clean[:, feature_idx]

                if np.any(np.isnan(feature_shap)):
                    # Simple interpolation
                    valid_indices = np.where(np.isfinite(feature_shap))[0]
                    if len(valid_indices) > 1:
                        shap_clean[:, feature_idx] = np.interp(
                            np.arange(len(feature_shap)),
                            valid_indices,
                            feature_shap[valid_indices]
                        )

        elif missing_strategy == 'zero':
            # Replace missing values with zero
            shap_clean = np.where(np.isfinite(shap_values), shap_values, 0.0)

        elif missing_strategy == 'mean':
            # Replace missing values with feature mean
            shap_clean = shap_values.copy()
            for feature_idx in range(shap_values.shape[1]):
                feature_shap = shap_values[:, feature_idx]
                feature_mean = np.mean(feature_shap[np.isfinite(feature_shap)])

                mask = ~np.isfinite(feature_shap)
                shap_clean[mask, feature_idx] = feature_mean

        else:
            raise ValueError(f"Unknown missing value strategy: {missing_strategy}")

        return shap_clean

    def aggregate_shap_values(
        self,
        shap_values: np.ndarray,
        aggregation_methods: Optional[List[str]] = None
    ) -> Dict[str, np.ndarray]:
        """
        Aggregate SHAP values using multiple methods.

        Args:
            shap_values: SHAP values array
            aggregation_methods: List of aggregation methods

        Returns:
            Dictionary of aggregated SHAP values
        """
        if aggregation_methods is None:
            aggregation_methods = self.processing_config['aggregation_methods']

        aggregated_results = {}

        for method in aggregation_methods:
            if method == 'mean':
                aggregated_results['mean'] = np.mean(shap_values, axis=0)
            elif method == 'median':
                aggregated_results['median'] = np.median(shap_values, axis=0)
            elif method == 'std':
                aggregated_results['std'] = np.std(shap_values, axis=0)
            elif method == 'quantile_25':
                aggregated_results['quantile_25'] = np.percentile(shap_values, 25, axis=0)
            elif method == 'quantile_75':
                aggregated_results['quantile_75'] = np.percentile(shap_values, 75, axis=0)
            elif method == 'mean_absolute':
                aggregated_results['mean_absolute'] = np.mean(np.abs(shap_values), axis=0)
            elif method == 'max_absolute':
                aggregated_results['max_absolute'] = np.max(np.abs(shap_values), axis=0)

        return aggregated_results

    def save_processing_results(self, processing_results: Dict[str, Any], filepath: str) -> None:
        """
        Save SHAP processing results to file.

        Args:
            processing_results: Processing results to save
            filepath: Path to save results
        """
        try:
            # Add save metadata
            processing_results['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(processing_results, f, indent=2, default=str)

            self.logger.info(f"SHAP processing results saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save processing results: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_processing_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load SHAP processing results from file.

        Args:
            filepath: Path to saved results

        Returns:
            Loaded processing results
        """
        try:
            with open(filepath, 'r') as f:
                results = json.load(f)

            self.logger.info(f"SHAP processing results loaded from {filepath}")
            return results

        except Exception as e:
            self.logger.error(f"Failed to load processing results: {e}")
            raise ValueError(f"Load failed: {e}")