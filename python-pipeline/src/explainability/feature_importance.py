"""
Feature Importance Analyzer for SHAP-based Model Interpretability

This module provides comprehensive feature importance analysis using SHAP values
for XGBoost groundwater models in the Maharashtra monitoring system. It supports
global feature importance computation, temporal analysis, and geospatial context.

Key Features:
- Global feature importance using SHAP values
- Feature importance rankings and statistical analysis
- Temporal feature importance evolution
- Geospatial feature importance for talukas
- Feature interaction analysis and correlation studies
- Multiple importance aggregation methods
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
from sklearn.metrics import mutual_info_score
from sklearn.preprocessing import StandardScaler
import geopandas as gpd

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager


class FeatureImportanceAnalyzer:
    """
    Comprehensive feature importance analysis using SHAP values.

    This class provides multiple methods for computing and analyzing feature
    importance in XGBoost groundwater models, with support for temporal
    and geospatial analysis specific to Maharashtra's taluka structure.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        explainer_manager: SHAP explainer manager instance
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize feature importance analyzer.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('FeatureImportanceAnalyzer')
        self.storage_manager = StorageManager()
        self.explainer_manager = SHAPExplainerManager(config)

        # Analysis configuration
        self.analysis_config = {
            'importance_methods': ['shap', 'gain', 'split', 'permutation'],
            'aggregation_methods': ['mean_abs', 'mean', 'median', 'std'],
            'top_k_features': 20,
            'clustering_threshold': 0.7,
            'temporal_window': 30,  # days
            'geospatial_analysis': True,
            'interaction_analysis': True
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("Feature Importance Analyzer initialized")

    def compute_global_importance(
        self,
        model: xgb.XGBRegressor,
        background_data: pd.DataFrame,
        test_data: pd.DataFrame,
        feature_names: Optional[List[str]] = None,
        methods: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Compute global feature importance using multiple methods.

        Args:
            model: Trained XGBoost model
            background_data: Background data for SHAP
            test_data: Test data for importance computation
            feature_names: List of feature names (uses data columns if None)
            methods: List of importance methods to use

        Returns:
            Dictionary containing comprehensive feature importance analysis
        """
        self.logger.info("Computing global feature importance...")

        # Set feature names
        if feature_names is None:
            feature_names = test_data.columns.tolist()

        # Set methods
        if methods is None:
            methods = self.analysis_config['importance_methods']

        importance_results = {
            'timestamp': datetime.now().isoformat(),
            'model_info': self._get_model_summary(model),
            'dataset_info': {
                'n_background_samples': len(background_data),
                'n_test_samples': len(test_data),
                'n_features': len(feature_names),
                'feature_names': feature_names
            },
            'methods': methods,
            'importance_scores': {},
            'feature_rankings': {},
            'consensus_analysis': {},
            'statistical_summary': {}
        }

        # Compute importance using each method
        for method in methods:
            try:
                if method == 'shap':
                    importance_scores = self._compute_shap_importance(
                        model, background_data, test_data
                    )
                elif method == 'gain':
                    importance_scores = self._compute_gain_importance(model)
                elif method == 'split':
                    importance_scores = self._compute_split_importance(model)
                elif method == 'permutation':
                    importance_scores = self._compute_permutation_importance(
                        model, test_data
                    )
                else:
                    self.logger.warning(f"Unknown importance method: {method}")
                    continue

                importance_results['importance_scores'][method] = importance_scores

                # Compute rankings for this method
                rankings = sorted(
                    importance_scores.items(),
                    key=lambda x: x[1],
                    reverse=True
                )
                importance_results['feature_rankings'][method] = rankings

            except Exception as e:
                self.logger.error(f"Failed to compute {method} importance: {e}")
                continue

        # Consensus analysis across methods
        importance_results['consensus_analysis'] = self._compute_consensus_importance(
            importance_results['importance_scores']
        )

        # Statistical summary
        importance_results['statistical_summary'] = self._compute_importance_statistics(
            importance_results['importance_scores']
        )

        self.logger.info("Global feature importance computation completed")
        return importance_results

    def _compute_shap_importance(
        self,
        model: xgb.XGBRegressor,
        background_data: pd.DataFrame,
        test_data: pd.DataFrame
    ) -> Dict[str, float]:
        """
        Compute SHAP-based feature importance.

        Args:
            model: XGBoost model
            background_data: Background data for SHAP
            test_data: Test data for SHAP computation

        Returns:
            Dictionary of feature importance scores
        """
        try:
            # Create SHAP explainer
            explainer = self.explainer_manager.create_explainer(
                model, 'xgboost', background_data
            )

            # Compute SHAP values
            shap_values = self.explainer_manager.compute_shap_values(
                explainer, test_data, max_evals=1000
            )

            # Calculate mean absolute SHAP values for importance
            importance_scores = np.abs(shap_values).mean(axis=0)

            # Map to feature names
            feature_names = test_data.columns
            importance_dict = dict(zip(feature_names, importance_scores))

            # Normalize to sum to 1
            total = sum(importance_dict.values())
            if total > 0:
                importance_dict = {k: v/total for k, v in importance_dict.items()}

            return importance_dict

        except Exception as e:
            self.logger.error(f"SHAP importance computation failed: {e}")
            return {}

    def _compute_gain_importance(self, model: xgb.XGBRegressor) -> Dict[str, float]:
        """Compute gain-based feature importance from XGBoost."""
        try:
            importance_dict = model.get_booster().get_score(importance_type='gain')

            # Normalize to sum to 1
            total = sum(importance_dict.values())
            if total > 0:
                importance_dict = {k: v/total for k, v in importance_dict.items()}

            return importance_dict

        except Exception as e:
            self.logger.error(f"Gain importance computation failed: {e}")
            return {}

    def _compute_split_importance(self, model: xgb.XGBRegressor) -> Dict[str, float]:
        """Compute split-based feature importance from XGBoost."""
        try:
            importance_dict = model.get_booster().get_score(importance_type='weight')

            # Normalize to sum to 1
            total = sum(importance_dict.values())
            if total > 0:
                importance_dict = {k: v/total for k, v in importance_dict.items()}

            return importance_dict

        except Exception as e:
            self.logger.error(f"Split importance computation failed: {e}")
            return {}

    def _compute_permutation_importance(
        self,
        model: xgb.XGBRegressor,
        test_data: pd.DataFrame,
        n_repeats: int = 5
    ) -> Dict[str, float]:
        """
        Compute permutation feature importance.

        Args:
            model: XGBoost model
            test_data: Test data for permutation
            n_repeats: Number of permutation repeats

        Returns:
            Dictionary of permutation importance scores
        """
        try:
            baseline_score = model.score(test_data.values, model.predict(test_data.values))
            importance_scores = {}

            for feature in test_data.columns:
                scores = []

                for _ in range(n_repeats):
                    # Permute feature
                    test_permuted = test_data.copy()
                    test_permuted[feature] = np.random.permutation(test_permuted[feature])

                    # Calculate score with permuted feature
                    permuted_score = model.score(test_permuted.values, model.predict(test_permuted.values))
                    scores.append(baseline_score - permuted_score)

                importance_scores[feature] = np.mean(scores)

            # Normalize to sum to 1
            total = sum(importance_scores.values())
            if total > 0:
                importance_scores = {k: v/total for k, v in importance_scores.items()}

            return importance_scores

        except Exception as e:
            self.logger.error(f"Permutation importance computation failed: {e}")
            return {}

    def _compute_consensus_importance(self, importance_scores: Dict[str, Dict]) -> Dict[str, Any]:
        """
        Compute consensus importance across multiple methods.

        Args:
            importance_scores: Dictionary of importance scores by method

        Returns:
            Consensus importance analysis
        """
        consensus_results = {
            'method_agreement': {},
            'consensus_ranking': [],
            'feature_stability': {},
            'top_features_consensus': []
        }

        if not importance_scores:
            return consensus_results

        # Get all features present in any method
        all_features = set()
        for method_scores in importance_scores.values():
            all_features.update(method_scores.keys())

        # Compute agreement between methods
        method_pairs = []
        for i, method1 in enumerate(importance_scores.keys()):
            for method2 in list(importance_scores.keys())[i+1:]:
                agreement = self._compute_method_agreement(
                    importance_scores[method1],
                    importance_scores[method2],
                    all_features
                )
                consensus_results['method_agreement'][f'{method1}_{method2}'] = agreement
                method_pairs.append((method1, method2, agreement))

        # Consensus ranking using Borda count
        consensus_ranking = self._compute_borda_ranking(importance_scores, all_features)
        consensus_results['consensus_ranking'] = consensus_ranking

        # Feature stability across methods
        for feature in all_features:
            method_scores = []
            for method, scores in importance_scores.items():
                if feature in scores:
                    method_scores.append(scores[feature])

            if len(method_scores) > 1:
                consensus_results['feature_stability'][feature] = {
                    'mean': np.mean(method_scores),
                    'std': np.std(method_scores),
                    'cv': np.std(method_scores) / np.mean(method_scores) if np.mean(method_scores) > 0 else 0,
                    'n_methods': len(method_scores)
                }

        # Top features by consensus
        top_features = [feature for feature, _ in consensus_ranking[:self.analysis_config['top_k_features']]]
        consensus_results['top_features_consensus'] = top_features

        return consensus_results

    def _compute_method_agreement(
        self,
        scores1: Dict[str, float],
        scores2: Dict[str, float],
        features: set
    ) -> Dict[str, float]:
        """
        Compute agreement between two importance methods.

        Args:
            scores1: Importance scores from method 1
            scores2: Importance scores from method 2
            features: Common features to compare

        Returns:
            Agreement metrics between methods
        """
        common_features = features.intersection(set(scores1.keys())).intersection(set(scores2.keys()))

        if len(common_features) < 2:
            return {'correlation': 0.0, 'rank_correlation': 0.0, 'common_features': 0}

        # Extract scores for common features
        scores1_common = [scores1[f] for f in common_features]
        scores2_common = [scores2[f] for f in common_features]

        # Compute correlations
        correlation = np.corrcoef(scores1_common, scores2_common)[0, 1]
        if np.isnan(correlation):
            correlation = 0.0

        # Rank correlation (Spearman)
        rank1 = [scores1[f] for f in common_features]
        rank2 = [scores2[f] for f in common_features]
        rank_correlation = stats.spearmanr(rank1, rank2)[0]
        if np.isnan(rank_correlation):
            rank_correlation = 0.0

        return {
            'correlation': float(correlation),
            'rank_correlation': float(rank_correlation),
            'common_features': len(common_features)
        }

    def _compute_borda_ranking(
        self,
        importance_scores: Dict[str, Dict],
        features: set
    ) -> List[Tuple[str, float]]:
        """
        Compute Borda count ranking across methods.

        Args:
            importance_scores: Importance scores by method
            features: Features to rank

        Returns:
            List of (feature, borda_score) tuples sorted by score
        """
        borda_scores = {feature: 0 for feature in features}

        for method, scores in importance_scores.items():
            # Sort features by importance score for this method
            method_ranking = sorted(
                [(f, scores.get(f, 0)) for f in features],
                key=lambda x: x[1],
                reverse=True
            )

            # Assign Borda points (higher rank = more points)
            for rank, (feature, _) in enumerate(method_ranking):
                borda_scores[feature] += len(features) - rank

        # Convert to list and sort by Borda score
        ranking = [(feature, score) for feature, score in borda_scores.items()]
        ranking.sort(key=lambda x: x[1], reverse=True)

        return ranking

    def _compute_importance_statistics(self, importance_scores: Dict[str, Dict]) -> Dict[str, Any]:
        """
        Compute statistical summary of importance scores.

        Args:
            importance_scores: Importance scores by method

        Returns:
            Statistical summary
        """
        stats_summary = {
            'method_statistics': {},
            'feature_statistics': {},
            'overall_statistics': {}
        }

        # Statistics by method
        for method, scores in importance_scores.items():
            if scores:
                scores_list = list(scores.values())
                stats_summary['method_statistics'][method] = {
                    'mean': np.mean(scores_list),
                    'std': np.std(scores_list),
                    'min': np.min(scores_list),
                    'max': np.max(scores_list),
                    'median': np.median(scores_list),
                    'q25': np.percentile(scores_list, 25),
                    'q75': np.percentile(scores_list, 75)
                }

        # Overall statistics across all methods and features
        all_scores = []
        for scores in importance_scores.values():
            all_scores.extend(scores.values())

        if all_scores:
            stats_summary['overall_statistics'] = {
                'mean': np.mean(all_scores),
                'std': np.std(all_scores),
                'min': np.min(all_scores),
                'max': np.max(all_scores),
                'median': np.median(all_scores),
                'n_total_scores': len(all_scores)
            }

        return stats_summary

    def analyze_temporal_importance(
        self,
        models: Dict[str, xgb.XGBRegressor],
        data_by_date: Dict[str, pd.DataFrame],
        feature_names: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Analyze how feature importance changes over time.

        Args:
            models: Dictionary of models by date (format: {'YYYY-MM-DD': model})
            data_by_date: Dictionary of datasets by date
            feature_names: List of feature names

        Returns:
            Temporal importance analysis
        """
        self.logger.info("Analyzing temporal feature importance evolution...")

        temporal_results = {
            'dates': list(models.keys()),
            'feature_importance_over_time': {},
            'importance_trends': {},
            'stability_analysis': {},
            'temporal_clusters': {}
        }

        # Sort dates chronologically
        sorted_dates = sorted(models.keys())

        # Compute importance for each time period
        for date in sorted_dates:
            model = models[date]
            data = data_by_date.get(date, pd.DataFrame())

            if data.empty or feature_names is None:
                continue

            # Compute SHAP importance for this time period
            background_data = data.sample(min(500, len(data)), random_state=self.config.ml.training.random_state)
            importance_scores = self._compute_shap_importance(model, background_data, data)

            # Store importance over time
            for feature in feature_names:
                if feature not in temporal_results['feature_importance_over_time']:
                    temporal_results['feature_importance_over_time'][feature] = []

                importance = importance_scores.get(feature, 0.0)
                temporal_results['feature_importance_over_time'][feature].append({
                    'date': date,
                    'importance': importance
                })

        # Analyze trends for each feature
        for feature, importance_series in temporal_results['feature_importance_over_time'].items():
            if len(importance_series) > 3:
                temporal_results['importance_trends'][feature] = self._analyze_importance_trend(importance_series)

        # Feature stability analysis
        temporal_results['stability_analysis'] = self._analyze_feature_stability(
            temporal_results['feature_importance_over_time']
        )

        # Temporal clustering of features
        temporal_results['temporal_clusters'] = self._cluster_temporal_patterns(
            temporal_results['feature_importance_over_time']
        )

        self.logger.info("Temporal importance analysis completed")
        return temporal_results

    def _analyze_importance_trend(self, importance_series: List[Dict]) -> Dict[str, Any]:
        """
        Analyze trend in feature importance over time.

        Args:
            importance_series: List of {'date': str, 'importance': float} dicts

        Returns:
            Trend analysis results
        """
        if len(importance_series) < 3:
            return {'trend': 'insufficient_data'}

        # Extract importance values and dates
        dates = [item['date'] for item in importance_series]
        importances = [item['importance'] for item in importance_series]

        # Convert dates to numeric for trend analysis
        date_nums = [(datetime.strptime(date, '%Y-%m-%d') - datetime.strptime(dates[0], '%Y-%m-%d')).days
                    for date in dates]

        # Compute linear trend
        if len(set(date_nums)) > 1:
            slope, intercept, r_value, p_value, std_err = stats.linregress(date_nums, importances)

            # Determine trend direction and strength
            if p_value < 0.05:  # Statistically significant
                if slope > 0.001:
                    trend = 'increasing'
                elif slope < -0.001:
                    trend = 'decreasing'
                else:
                    trend = 'stable'
            else:
                trend = 'no_significant_trend'

            return {
                'trend': trend,
                'slope': float(slope),
                'r_squared': float(r_value**2),
                'p_value': float(p_value),
                'trend_strength': abs(slope)
            }
        else:
            return {'trend': 'insufficient_variation'}

    def _analyze_feature_stability(self, importance_over_time: Dict[str, List]) -> Dict[str, Any]:
        """
        Analyze stability of feature importance over time.

        Args:
            importance_over_time: Feature importance over time

        Returns:
            Stability analysis results
        """
        stability_results = {
            'feature_stability_scores': {},
            'most_stable_features': [],
            'least_stable_features': []
        }

        for feature, series in importance_over_time.items():
            if len(series) < 3:
                continue

            importances = [item['importance'] for item in series]

            # Compute coefficient of variation as stability measure
            mean_importance = np.mean(importances)
            if mean_importance > 0:
                cv = np.std(importances) / mean_importance
                stability_score = 1.0 / (1.0 + cv)  # Higher score = more stable

                stability_results['feature_stability_scores'][feature] = {
                    'stability_score': float(stability_score),
                    'coefficient_of_variation': float(cv),
                    'mean_importance': float(mean_importance),
                    'std_importance': float(np.std(importances))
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

    def _cluster_temporal_patterns(self, importance_over_time: Dict[str, List]) -> Dict[str, Any]:
        """
        Cluster features based on temporal importance patterns.

        Args:
            importance_over_time: Feature importance over time

        Returns:
            Temporal clustering results
        """
        clustering_results = {
            'clusters': {},
            'cluster_characteristics': {},
            'feature_clusters': {}
        }

        # Prepare data for clustering
        features = []
        time_series = []

        for feature, series in importance_over_time.items():
            if len(series) >= 5:  # Need minimum data points
                importances = [item['importance'] for item in series]
                features.append(feature)
                time_series.append(importances)

        if len(time_series) < 3:
            return clustering_results

        # Convert to numpy array
        ts_array = np.array(time_series)

        # Normalize time series
        ts_normalized = (ts_array - ts_array.mean(axis=1, keepdims=True)) / (ts_array.std(axis=1, keepdims=True) + 1e-8)

        # Compute correlation matrix
        correlation_matrix = np.corrcoef(ts_normalized)

        # Perform hierarchical clustering
        try:
            linkage_matrix = linkage(correlation_matrix, method='ward')

            # Cut dendrogram to get clusters
            n_clusters = min(5, len(features) // 3) if len(features) > 5 else 2
            clusters = fcluster(linkage_matrix, n_clusters, criterion='maxclust')

            # Organize results by cluster
            for i, (feature, cluster_id) in enumerate(zip(features, clusters)):
                cluster_key = f'cluster_{cluster_id}'

                if cluster_key not in clustering_results['clusters']:
                    clustering_results['clusters'][cluster_key] = []

                clustering_results['clusters'][cluster_key].append(feature)
                clustering_results['feature_clusters'][feature] = cluster_id

            # Analyze cluster characteristics
            for cluster_id in np.unique(clusters):
                cluster_key = f'cluster_{cluster_id}'
                cluster_features = clustering_results['clusters'][cluster_key]

                # Average time series for cluster
                cluster_ts = [time_series[features.index(f)] for f in cluster_features]
                avg_ts = np.mean(cluster_ts, axis=0)

                clustering_results['cluster_characteristics'][cluster_key] = {
                    'n_features': len(cluster_features),
                    'features': cluster_features,
                    'average_pattern': avg_ts.tolist(),
                    'pattern_stability': float(np.std(avg_ts))
                }

        except Exception as e:
            self.logger.warning(f"Temporal clustering failed: {e}")
            clustering_results['error'] = str(e)

        return clustering_results

    def analyze_geospatial_importance(
        self,
        model: xgb.XGBRegressor,
        taluka_data: Dict[str, pd.DataFrame],
        taluka_boundaries: Optional[gpd.GeoDataFrame] = None,
        feature_names: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Analyze feature importance by taluka (geospatial analysis).

        Args:
            model: XGBoost model
            taluka_data: Dictionary of data by taluka name
            taluka_boundaries: Geospatial boundaries for talukas
            feature_names: List of feature names

        Returns:
            Geospatial importance analysis
        """
        self.logger.info("Analyzing geospatial feature importance...")

        geospatial_results = {
            'talukas': list(taluka_data.keys()),
            'taluka_importance': {},
            'regional_patterns': {},
            'feature_variations': {},
            'geospatial_clusters': {}
        }

        # Compute importance for each taluka
        for taluka, data in taluka_data.items():
            if data.empty or len(data) < 10:
                continue

            # Sample data for SHAP computation
            sample_data = data.sample(min(200, len(data)), random_state=self.config.ml.training.random_state)
            background_data = sample_data.sample(min(100, len(sample_data)), random_state=self.config.ml.training.random_state)

            # Compute SHAP importance for this taluka
            importance_scores = self._compute_shap_importance(model, background_data, sample_data)

            geospatial_results['taluka_importance'][taluka] = {
                'importance_scores': importance_scores,
                'n_samples': len(data),
                'top_features': sorted(importance_scores.items(), key=lambda x: x[1], reverse=True)[:10]
            }

        # Analyze regional patterns
        geospatial_results['regional_patterns'] = self._analyze_regional_patterns(
            geospatial_results['taluka_importance']
        )

        # Feature variation across talukas
        geospatial_results['feature_variations'] = self._analyze_feature_variations(
            geospatial_results['taluka_importance'], feature_names
        )

        # Geospatial clustering
        if taluka_boundaries is not None:
            geospatial_results['geospatial_clusters'] = self._cluster_geospatial_patterns(
                geospatial_results['taluka_importance'], taluka_boundaries
            )

        self.logger.info("Geospatial importance analysis completed")
        return geospatial_results

    def _analyze_regional_patterns(self, taluka_importance: Dict[str, Dict]) -> Dict[str, Any]:
        """
        Analyze regional patterns in feature importance.

        Args:
            taluka_importance: Importance scores by taluka

        Returns:
            Regional pattern analysis
        """
        regional_patterns = {
            'consistent_features': [],
            'variable_features': [],
            'regional_markers': {}
        }

        # Get all features
        all_features = set()
        for taluka_data in taluka_importance.values():
            all_features.update(taluka_data['importance_scores'].keys())

        # Analyze consistency across talukas
        feature_consistency = {}

        for feature in all_features:
            importance_values = []

            for taluka_data in taluka_importance.values():
                if feature in taluka_data['importance_scores']:
                    importance_values.append(taluka_data['importance_scores'][feature])

            if len(importance_values) > 3:
                consistency_score = 1.0 / (1.0 + np.std(importance_values) / (np.mean(importance_values) + 1e-8))
                feature_consistency[feature] = {
                    'consistency_score': float(consistency_score),
                    'mean_importance': float(np.mean(importance_values)),
                    'std_importance': float(np.std(importance_values)),
                    'n_talukas': len(importance_values)
                }

        # Sort by consistency
        consistent_features = sorted(
            feature_consistency.items(),
            key=lambda x: x[1]['consistency_score'],
            reverse=True
        )

        regional_patterns['consistent_features'] = [f for f, _ in consistent_features[:10]]
        regional_patterns['variable_features'] = [f for f, _ in consistent_features[-10:]]

        return regional_patterns

    def _analyze_feature_variations(self, taluka_importance: Dict[str, Dict], feature_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Analyze how feature importance varies across talukas.

        Args:
            taluka_importance: Importance scores by taluka
            feature_names: List of feature names to analyze

        Returns:
            Feature variation analysis
        """
        if feature_names is None:
            # Get features from first taluka
            first_taluka = next(iter(taluka_importance.values()))
            feature_names = list(first_taluka['importance_scores'].keys())

        variation_results = {}

        for feature in feature_names[:20]:  # Top 20 features
            importance_values = []

            for taluka_data in taluka_importance.values():
                if feature in taluka_data['importance_scores']:
                    importance_values.append(taluka_data['importance_scores'][feature])

            if len(importance_values) > 3:
                variation_results[feature] = {
                    'variation_coefficient': float(np.std(importance_values) / np.mean(importance_values)),
                    'min_importance': float(np.min(importance_values)),
                    'max_importance': float(np.max(importance_values)),
                    'range': float(np.max(importance_values) - np.min(importance_values)),
                    'n_talukas': len(importance_values)
                }

        return variation_results

    def _cluster_geospatial_patterns(self, taluka_importance: Dict[str, Dict], boundaries: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Cluster talukas based on feature importance patterns.

        Args:
            taluka_importance: Importance scores by taluka
            boundaries: Geospatial boundaries

        Returns:
            Geospatial clustering results
        """
        clustering_results = {
            'clusters': {},
            'spatial_analysis': {}
        }

        # Prepare feature matrix for clustering
        features = []
        taluka_names = []

        # Get all features
        all_features = set()
        for taluka_data in taluka_importance.values():
            all_features.update(taluka_data['importance_scores'].keys())

        # Create feature matrix
        for taluka, taluka_data in taluka_importance.items():
            feature_vector = []
            for feature in sorted(all_features):
                importance = taluka_data['importance_scores'].get(feature, 0.0)
                feature_vector.append(importance)

            features.append(feature_vector)
            taluka_names.append(taluka)

        if len(features) < 3:
            return clustering_results

        # Perform clustering
        try:
            from sklearn.cluster import KMeans

            # Determine number of clusters
            n_clusters = min(5, len(taluka_names) // 3) if len(taluka_names) > 5 else 2

            kmeans = KMeans(n_clusters=n_clusters, random_state=self.config.ml.training.random_state)
            clusters = kmeans.fit_predict(features)

            # Organize results
            for i, (taluka, cluster_id) in enumerate(zip(taluka_names, clusters)):
                cluster_key = f'importance_cluster_{cluster_id}'

                if cluster_key not in clustering_results['clusters']:
                    clustering_results['clusters'][cluster_key] = []

                clustering_results['clusters'][cluster_key].append(taluka)

        except Exception as e:
            self.logger.warning(f"Geospatial clustering failed: {e}")
            clustering_results['error'] = str(e)

        return clustering_results

    def _get_model_summary(self, model: xgb.XGBRegressor) -> Dict[str, Any]:
        """Get model summary information."""
        return {
            'model_type': 'XGBoost',
            'n_estimators': model.n_estimators,
            'max_depth': model.max_depth,
            'learning_rate': model.learning_rate,
            'n_features': model.n_features_in_,
            'objective': model.objective
        }

    def save_importance_results(self, importance_results: Dict[str, Any], filepath: str) -> None:
        """
        Save importance analysis results to file.

        Args:
            importance_results: Importance analysis results
            filepath: Path to save results
        """
        try:
            # Add save metadata
            importance_results['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to file
            with open(filepath, 'w') as f:
                json.dump(importance_results, f, indent=2, default=str)

            self.logger.info(f"Importance results saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save importance results: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_importance_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load importance analysis results from file.

        Args:
            filepath: Path to saved results

        Returns:
            Loaded importance results
        """
        try:
            with open(filepath, 'r') as f:
                results = json.load(f)

            self.logger.info(f"Importance results loaded from {filepath}")
            return results

        except Exception as e:
            self.logger.error(f"Failed to load importance results: {e}")
            raise ValueError(f"Load failed: {e}")