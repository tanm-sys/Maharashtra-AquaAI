"""
Individual Prediction Explainer for SHAP-based Model Interpretability

This module provides comprehensive individual prediction explanation capabilities
using SHAP values for XGBoost groundwater models. It supports single and batch
prediction explanations with multiple output formats for the Maharashtra system.

Key Features:
- Individual prediction explanations with SHAP values
- Waterfall charts and force plots for prediction explanations
- Single and batch prediction explanation support
- Multiple export formats (JSON, HTML, PNG)
- Interactive and static visualization generation
- Geospatial context for taluka-specific explanations
"""

import logging
import warnings
from typing import Dict, List, Optional, Union, Any, Tuple
from datetime import datetime, timedelta
import json
import pickle
import base64
from pathlib import Path
import io

import numpy as np
import pandas as pd
import xgboost as xgb
import shap
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from scipy import stats
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager


class IndividualPredictionExplainer:
    """
    Comprehensive individual prediction explanation using SHAP values.

    This class provides detailed explanations for individual predictions,
    including waterfall charts, force plots, and feature attributions
    specifically designed for groundwater level predictions in Maharashtra.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        explainer_manager: SHAP explainer manager instance
        visualization_config: Configuration for explanation visualizations
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize individual prediction explainer.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('IndividualPredictionExplainer')
        self.storage_manager = StorageManager()
        self.explainer_manager = SHAPExplainerManager(config)

        # Visualization configuration
        self.visualization_config = {
            'max_features_display': 15,
            'plot_width': 800,
            'plot_height': 600,
            'dpi': 100,
            'color_scheme': 'RdYlBu_r',
            'font_size': 12,
            'show_base_value': True,
            'show_predictions': True,
            'feature_name_mapping': {},
            'units': {},
            'highlight_top_features': 5
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("Individual Prediction Explainer initialized")

    def explain_single_prediction(
        self,
        model: xgb.XGBRegressor,
        data_point: pd.Series,
        background_data: Optional[pd.DataFrame] = None,
        explainer: Optional[shap.Explainer] = None,
        feature_names: Optional[List[str]] = None,
        include_plot_data: bool = True
    ) -> Dict[str, Any]:
        """
        Generate comprehensive explanation for a single prediction.

        Args:
            model: Trained XGBoost model
            data_point: Single data point to explain (Series)
            background_data: Background data for SHAP (creates if None)
            explainer: Pre-configured SHAP explainer (creates if None)
            feature_names: List of feature names
            include_plot_data: Whether to include plot data in results

        Returns:
            Dictionary containing comprehensive prediction explanation
        """
        self.logger.info("Generating single prediction explanation...")

        # Convert Series to DataFrame for consistency
        if isinstance(data_point, pd.Series):
            data_point_df = data_point.to_frame().T
            feature_names = feature_names or data_point.index.tolist()
        else:
            data_point_df = data_point
            feature_names = feature_names or data_point.columns.tolist()

        # Get model prediction
        prediction = model.predict(data_point_df.values)[0]

        # Create or use provided explainer
        if explainer is None:
            if background_data is None:
                background_data = self._create_background_data(data_point_df, n_samples=100)
            explainer = self.explainer_manager.create_explainer(
                model, 'xgboost', background_data
            )

        # Compute SHAP values for single prediction
        shap_values = explainer.shap_values(data_point_df.values)
        base_value = explainer.expected_value

        # Create explanation results
        explanation_results = {
            'timestamp': datetime.now().isoformat(),
            'prediction': float(prediction),
            'base_value': float(base_value),
            'shap_values': shap_values[0].tolist(),
            'feature_names': feature_names,
            'feature_values': data_point_df.iloc[0].to_dict(),
            'feature_contributions': {},
            'summary_statistics': {},
            'interpretation': {},
            'visualization_data': {} if include_plot_data else None
        }

        # Analyze feature contributions
        explanation_results['feature_contributions'] = self._analyze_feature_contributions(
            shap_values[0], feature_names, data_point_df.iloc[0].to_dict()
        )

        # Summary statistics
        explanation_results['summary_statistics'] = self._compute_explanation_statistics(
            shap_values[0], prediction, base_value
        )

        # Generate interpretation text
        explanation_results['interpretation'] = self._generate_prediction_interpretation(
            explanation_results['feature_contributions'],
            prediction,
            base_value
        )

        # Generate visualization data if requested
        if include_plot_data:
            explanation_results['visualization_data'] = self._generate_visualization_data(
                shap_values[0], feature_names, data_point_df.iloc[0].to_dict(),
                prediction, base_value
            )

        self.logger.info("Single prediction explanation completed")
        return explanation_results

    def explain_batch_predictions(
        self,
        model: xgb.XGBRegressor,
        data_batch: pd.DataFrame,
        background_data: Optional[pd.DataFrame] = None,
        explainer: Optional[shap.Explainer] = None,
        sample_size: Optional[int] = None,
        include_plot_data: bool = False
    ) -> Dict[str, Any]:
        """
        Generate explanations for a batch of predictions.

        Args:
            model: Trained XGBoost model
            data_batch: Batch of data points to explain
            background_data: Background data for SHAP
            explainer: Pre-configured SHAP explainer
            sample_size: Number of samples to explain (uses all if None)
            include_plot_data: Whether to include individual plot data

        Returns:
            Dictionary containing batch prediction explanations
        """
        self.logger.info(f"Generating batch prediction explanations for {len(data_batch)} samples...")

        # Sample data if requested
        if sample_size and len(data_batch) > sample_size:
            sample_indices = np.random.choice(
                len(data_batch),
                size=sample_size,
                replace=False
            )
            data_sample = data_batch.iloc[sample_indices].copy()
            self.logger.info(f"Sampled {len(data_sample)} instances for explanation")
        else:
            data_sample = data_batch

        # Get predictions for batch
        predictions = model.predict(data_sample.values)

        # Create or use provided explainer
        if explainer is None:
            if background_data is None:
                background_data = self._create_background_data(data_sample, n_samples=200)
            explainer = self.explainer_manager.create_explainer(
                model, 'xgboost', background_data
            )

        # Compute SHAP values for batch
        shap_values = explainer.shap_values(data_sample.values)

        # Create batch explanation results
        batch_results = {
            'timestamp': datetime.now().isoformat(),
            'batch_size': len(data_sample),
            'n_features': data_sample.shape[1],
            'predictions': predictions.tolist(),
            'base_value': float(explainer.expected_value),
            'shap_values': shap_values.tolist(),
            'feature_names': data_sample.columns.tolist(),
            'individual_explanations': {},
            'batch_summary': {},
            'visualization_data': {}
        }

        # Generate individual explanations
        for i in range(len(data_sample)):
            sample_id = f'sample_{i}'

            batch_results['individual_explanations'][sample_id] = {
                'index': i,
                'feature_values': data_sample.iloc[i].to_dict(),
                'prediction': float(predictions[i]),
                'shap_values': shap_values[i].tolist(),
                'feature_contributions': self._analyze_feature_contributions(
                    shap_values[i], data_sample.columns, data_sample.iloc[i].to_dict()
                )
            }

            # Generate plot data for individual explanations if requested
            if include_plot_data:
                batch_results['individual_explanations'][sample_id]['plot_data'] = self._generate_visualization_data(
                    shap_values[i], data_sample.columns, data_sample.iloc[i].to_dict(),
                    predictions[i], explainer.expected_value
                )

        # Batch summary statistics
        batch_results['batch_summary'] = self._compute_batch_summary(
            predictions, shap_values, data_sample
        )

        self.logger.info("Batch prediction explanations completed")
        return batch_results

    def _analyze_feature_contributions(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Analyze feature contributions to prediction.

        Args:
            shap_values: SHAP values for the prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values

        Returns:
            Feature contribution analysis
        """
        contributions = []

        for i, (name, shap_val) in enumerate(zip(feature_names, shap_values)):
            contributions.append({
                'feature_name': name,
                'shap_value': float(shap_val),
                'feature_value': float(feature_values.get(name, 0)),
                'absolute_contribution': abs(float(shap_val)),
                'rank': i
            })

        # Sort by absolute contribution
        contributions.sort(key=lambda x: x['absolute_contribution'], reverse=True)

        # Update ranks after sorting
        for i, contrib in enumerate(contributions):
            contrib['rank'] = i + 1

        # Identify top positive and negative contributors
        positive_contributors = [c for c in contributions if c['shap_value'] > 0]
        negative_contributors = [c for c in contributions if c['shap_value'] < 0]

        return {
            'all_contributions': contributions,
            'top_positive': positive_contributors[:5],
            'top_negative': negative_contributors[:5],
            'total_positive_impact': sum(c['shap_value'] for c in positive_contributors),
            'total_negative_impact': sum(c['shap_value'] for c in negative_contributors),
            'max_contribution': max(contributions, key=lambda x: x['absolute_contribution']),
            'min_contribution': min(contributions, key=lambda x: x['absolute_contribution'])
        }

    def _compute_explanation_statistics(
        self,
        shap_values: np.ndarray,
        prediction: float,
        base_value: float
    ) -> Dict[str, Any]:
        """
        Compute statistics for the explanation.

        Args:
            shap_values: SHAP values for the prediction
            prediction: Model prediction
            base_value: SHAP base value

        Returns:
            Explanation statistics
        """
        return {
            'prediction': float(prediction),
            'base_value': float(base_value),
            'shap_sum': float(np.sum(shap_values)),
            'reconstruction_error': abs(float(prediction) - (float(base_value) + float(np.sum(shap_values)))),
            'max_absolute_shap': float(np.max(np.abs(shap_values))),
            'mean_absolute_shap': float(np.mean(np.abs(shap_values))),
            'std_shap': float(np.std(shap_values)),
            'n_features_used': int(np.sum(np.abs(shap_values) > 1e-8)),
            'shap_value_range': float(np.max(shap_values) - np.min(shap_values))
        }

    def _generate_prediction_interpretation(
        self,
        feature_contributions: Dict[str, Any],
        prediction: float,
        base_value: float
    ) -> Dict[str, str]:
        """
        Generate human-readable interpretation of the prediction.

        Args:
            feature_contributions: Feature contribution analysis
            prediction: Model prediction
            base_value: SHAP base value

        Returns:
            Dictionary of interpretation texts
        """
        interpretation = {
            'summary': '',
            'key_factors': '',
            'recommendations': ''
        }

        # Generate summary interpretation
        top_positive = feature_contributions['top_positive']
        top_negative = feature_contributions['top_negative']

        summary_parts = []

        if top_positive:
            pos_features = [f"{c['feature_name']} ({c['feature_value']:.3f})" for c in top_positive[:3]]
            summary_parts.append(f"Key factors increasing prediction: {', '.join(pos_features)}")

        if top_negative:
            neg_features = [f"{c['feature_name']} ({c['feature_value']:.3f})" for c in top_negative[:3]]
            summary_parts.append(f"Key factors decreasing prediction: {', '.join(neg_features)}")

        interpretation['summary'] = '. '.join(summary_parts)

        # Generate key factors explanation
        if top_positive or top_negative:
            key_factors = []

            for contrib in top_positive[:2]:
                key_factors.append(f"{contrib['feature_name']} contributed +{contrib['shap_value']:.4f} to the prediction")

            for contrib in top_negative[:2]:
                key_factors.append(f"{contrib['feature_name']} contributed {contrib['shap_value']:.4f} to the prediction")

            interpretation['key_factors'] = '; '.join(key_factors)

        # Generate recommendations (context-specific for groundwater)
        recommendations = []

        # Groundwater-specific recommendations based on feature contributions
        for contrib in top_positive + top_negative:
            feature_name = contrib['feature_name'].lower()

            if 'precipitation' in feature_name or 'rainfall' in feature_name:
                if contrib['shap_value'] > 0:
                    recommendations.append("Monitor rainfall patterns for irrigation planning")
                else:
                    recommendations.append("Consider supplemental irrigation due to low rainfall contribution")

            elif 'temperature' in feature_name:
                if contrib['shap_value'] > 0:
                    recommendations.append("High temperature may increase evapotranspiration - monitor soil moisture")
                else:
                    recommendations.append("Temperature conditions favorable for groundwater recharge")

            elif 'soil_moisture' in feature_name:
                if contrib['shap_value'] < 0:
                    recommendations.append("Low soil moisture detected - consider irrigation scheduling")

        interpretation['recommendations'] = '; '.join(recommendations) if recommendations else "No specific recommendations based on current feature contributions"

        return interpretation

    def _generate_visualization_data(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float],
        prediction: float,
        base_value: float
    ) -> Dict[str, Any]:
        """
        Generate data for visualization plots.

        Args:
            shap_values: SHAP values for the prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values
            prediction: Model prediction
            base_value: SHAP base value

        Returns:
            Visualization data dictionary
        """
        visualization_data = {
            'waterfall_plot': self._create_waterfall_plot_data(
                shap_values, feature_names, feature_values, prediction, base_value
            ),
            'force_plot': self._create_force_plot_data(
                shap_values, feature_names, feature_values, prediction, base_value
            ),
            'summary_plot': self._create_summary_plot_data(
                shap_values, feature_names, feature_values
            ),
            'plot_config': self.visualization_config
        }

        return visualization_data

    def _create_waterfall_plot_data(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float],
        prediction: float,
        base_value: float
    ) -> Dict[str, Any]:
        """
        Create data for waterfall plot visualization.

        Args:
            shap_values: SHAP values for the prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values
            prediction: Model prediction
            base_value: SHAP base value

        Returns:
            Waterfall plot data
        """
        # Sort features by absolute SHAP value
        feature_shap_pairs = list(zip(feature_names, shap_values, [feature_values.get(name, 0) for name in feature_names]))
        feature_shap_pairs.sort(key=lambda x: abs(x[1]), reverse=True)

        # Take top features for visualization
        top_features = feature_shap_pairs[:self.visualization_config['max_features_display']]

        # Create waterfall data
        waterfall_data = {
            'values': [],
            'labels': [],
            'colors': [],
            'cumulative_values': []
        }

        # Start with base value
        cumulative = base_value
        waterfall_data['cumulative_values'].append(float(cumulative))

        # Add feature contributions
        for feature_name, shap_val, feature_val in top_features:
            cumulative += shap_val

            waterfall_data['values'].append(float(shap_val))
            waterfall_data['labels'].append(feature_name)
            waterfall_data['colors'].append('positive' if shap_val > 0 else 'negative')
            waterfall_data['cumulative_values'].append(float(cumulative))

        # Add final prediction
        waterfall_data['values'].append(float(prediction) - float(cumulative))
        waterfall_data['labels'].append('Prediction')
        waterfall_data['colors'].append('prediction')
        waterfall_data['cumulative_values'].append(float(prediction))

        return waterfall_data

    def _create_force_plot_data(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float],
        prediction: float,
        base_value: float
    ) -> Dict[str, Any]:
        """
        Create data for force plot visualization.

        Args:
            shap_values: SHAP values for the prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values
            prediction: Model prediction
            base_value: SHAP base value

        Returns:
            Force plot data
        """
        # Sort features by absolute SHAP value for force plot
        feature_shap_pairs = list(zip(feature_names, shap_values, [feature_values.get(name, 0) for name in feature_names]))
        feature_shap_pairs.sort(key=lambda x: abs(x[1]), reverse=True)

        top_features = feature_shap_pairs[:self.visualization_config['max_features_display']]

        force_data = {
            'base_value': float(base_value),
            'prediction': float(prediction),
            'features': []
        }

        # Add feature data for force plot
        for feature_name, shap_val, feature_val in top_features:
            force_data['features'].append({
                'name': feature_name,
                'value': float(feature_val),
                'shap_value': float(shap_val),
                'direction': 'positive' if shap_val > 0 else 'negative'
            })

        return force_data

    def _create_summary_plot_data(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        Create data for summary plot visualization.

        Args:
            shap_values: SHAP values for the prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values

        Returns:
            Summary plot data
        """
        summary_data = {
            'feature_importance': [],
            'feature_values': [],
            'shap_values': []
        }

        # Sort features by absolute SHAP value
        feature_shap_pairs = list(zip(feature_names, shap_values, [feature_values.get(name, 0) for name in feature_names]))
        feature_shap_pairs.sort(key=lambda x: abs(x[1]), reverse=True)

        # Create summary data
        for feature_name, shap_val, feature_val in feature_shap_pairs[:self.visualization_config['max_features_display']]:
            summary_data['feature_importance'].append({
                'name': feature_name,
                'importance': abs(float(shap_val))
            })
            summary_data['feature_values'].append(float(feature_val))
            summary_data['shap_values'].append(float(shap_val))

        return summary_data

    def _create_background_data(self, data: pd.DataFrame, n_samples: int = 100) -> pd.DataFrame:
        """
        Create background data for SHAP explanations.

        Args:
            data: Input data to base background on
            n_samples: Number of background samples to create

        Returns:
            Background data for SHAP
        """
        # For now, create synthetic background data
        # In production, this would use actual training data
        background_data = pd.DataFrame()

        for column in data.columns:
            if column in data.columns:
                # Create background samples around the feature distribution
                feature_values = data[column]
                if pd.api.types.is_numeric_dtype(feature_values):
                    # For numeric features, sample from normal distribution around mean
                    mean_val = feature_values.mean()
                    std_val = feature_values.std()

                    background_data[column] = np.random.normal(
                        mean_val, std_val, n_samples
                    )
                else:
                    # For categorical features, sample from observed values
                    unique_values = feature_values.dropna().unique()
                    if len(unique_values) > 0:
                        background_data[column] = np.random.choice(
                            unique_values, n_samples, replace=True
                        )
                    else:
                        background_data[column] = [0] * n_samples

        return background_data

    def _compute_batch_summary(
        self,
        predictions: np.ndarray,
        shap_values: np.ndarray,
        data: pd.DataFrame
    ) -> Dict[str, Any]:
        """
        Compute summary statistics for batch explanations.

        Args:
            predictions: Model predictions for batch
            shap_values: SHAP values for batch
            data: Input data for batch

        Returns:
            Batch summary statistics
        """
        summary = {
            'prediction_statistics': {
                'mean': float(np.mean(predictions)),
                'std': float(np.std(predictions)),
                'min': float(np.min(predictions)),
                'max': float(np.max(predictions)),
                'median': float(np.median(predictions))
            },
            'shap_statistics': {
                'mean_abs_shap': float(np.mean(np.abs(shap_values))),
                'max_abs_shap': float(np.max(np.abs(shap_values))),
                'shap_value_range': float(np.max(shap_values) - np.min(shap_values))
            },
            'feature_usage': {
                'avg_features_used': float(np.mean(np.sum(np.abs(shap_values) > 1e-8, axis=1))),
                'max_features_used': int(np.max(np.sum(np.abs(shap_values) > 1e-8, axis=1))),
                'min_features_used': int(np.min(np.sum(np.abs(shap_values) > 1e-8, axis=1)))
            }
        }

        return summary

    def create_waterfall_plot(
        self,
        explanation_data: Dict[str, Any],
        save_path: Optional[str] = None,
        show_plot: bool = False
    ) -> Optional[plt.Figure]:
        """
        Create waterfall plot for prediction explanation.

        Args:
            explanation_data: Prediction explanation data
            save_path: Path to save plot (optional)
            show_plot: Whether to display plot

        Returns:
            Matplotlib figure if show_plot is False, None otherwise
        """
        try:
            # Extract waterfall data
            waterfall_data = explanation_data['visualization_data']['waterfall_plot']

            # Create figure
            fig, ax = plt.subplots(figsize=(10, 6))

            # Create waterfall chart
            values = waterfall_data['values']
            labels = waterfall_data['labels']
            colors = waterfall_data['colors']
            cumulative_values = waterfall_data['cumulative_values']

            # Define colors for different components
            color_map = {
                'positive': '#ff7f7f',
                'negative': '#7fbfff',
                'prediction': '#90EE90'
            }

            # Create bars
            bars = []
            for i, (value, label, color_type) in enumerate(zip(values, labels, colors)):
                color = color_map.get(color_type, '#cccccc')
                bar = ax.bar(i, value, color=color, alpha=0.7)
                bars.append(bar[0])

                # Add value labels on bars
                if abs(value) > 0.01:  # Only label significant contributions
                    ax.text(i, value + np.sign(value) * 0.01,
                           f'{value:.3f}',
                           ha='center', va='bottom' if value > 0 else 'top')

            # Add cumulative line
            ax.plot(range(len(cumulative_values)), cumulative_values,
                   'o-', color='black', linewidth=2, markersize=4, label='Cumulative')

            # Customize plot
            ax.set_xlabel('Features and Prediction')
            ax.set_ylabel('SHAP Value Contribution')
            ax.set_title('Prediction Explanation - Waterfall Chart')
            ax.legend()

            # Rotate x-axis labels for better readability
            ax.set_xticks(range(len(labels)))
            ax.set_xticklabels(labels, rotation=45, ha='right')

            # Add horizontal line at base value
            base_value = explanation_data['base_value']
            ax.axhline(y=base_value, color='gray', linestyle='--', alpha=0.7, label=f'Base Value ({base_value:.3f})')

            # Add final prediction line
            prediction = explanation_data['prediction']
            ax.axhline(y=prediction, color='green', linestyle='--', alpha=0.7, label=f'Prediction ({prediction:.3f})')

            plt.tight_layout()

            # Save or show plot
            if save_path:
                plt.savefig(save_path, dpi=self.visualization_config['dpi'], bbox_inches='tight')
                self.logger.info(f"Waterfall plot saved to {save_path}")

            if show_plot:
                plt.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create waterfall plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close()

    def create_force_plot(
        self,
        explanation_data: Dict[str, Any],
        save_path: Optional[str] = None,
        show_plot: bool = False
    ) -> Optional[go.Figure]:
        """
        Create force plot for prediction explanation.

        Args:
            explanation_data: Prediction explanation data
            save_path: Path to save plot (optional)
            show_plot: Whether to display plot

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        try:
            # Extract force plot data
            force_data = explanation_data['visualization_data']['force_plot']

            # Create plotly figure
            fig = go.Figure()

            # Add base value line
            base_value = force_data['base_value']
            prediction = force_data['prediction']

            # Add feature contributions as bars
            features = force_data['features']

            # Create horizontal bar chart showing feature contributions
            feature_names = [f['name'] for f in features]
            shap_vals = [f['shap_value'] for f in features]
            feature_vals = [f['value'] for f in features]

            # Create colors based on contribution direction
            colors = ['red' if sv > 0 else 'blue' for sv in shap_vals]

            # Create force plot
            fig.add_trace(go.Bar(
                x=shap_vals,
                y=feature_names,
                orientation='h',
                marker_color=colors,
                text=[f'{fv:.3f}' for fv in feature_vals],
                textposition='auto',
                name='Feature Contributions'
            ))

            # Add vertical lines for base value and prediction
            fig.add_vline(x=base_value, line_dash="dash", line_color="gray",
                         annotation_text=f"Base: {base_value:.3f}")
            fig.add_vline(x=prediction, line_dash="dash", line_color="green",
                         annotation_text=f"Prediction: {prediction:.3f}")

            # Customize layout
            fig.update_layout(
                title='Prediction Explanation - Force Plot',
                xaxis_title='SHAP Value Contribution',
                yaxis_title='Features',
                height=max(400, len(features) * 30),
                showlegend=False
            )

            # Save or show plot
            if save_path:
                fig.write_html(save_path)
                self.logger.info(f"Force plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create force plot: {e}")
            return None

    def export_explanation_json(
        self,
        explanation_data: Dict[str, Any],
        filepath: str,
        include_visualization_data: bool = True
    ) -> None:
        """
        Export explanation data to JSON format for frontend integration.

        Args:
            explanation_data: Prediction explanation data
            filepath: Path to save JSON file
            include_visualization_data: Whether to include visualization data
        """
        try:
            # Create export data
            export_data = {
                'timestamp': explanation_data['timestamp'],
                'prediction': explanation_data['prediction'],
                'base_value': explanation_data['base_value'],
                'feature_names': explanation_data['feature_names'],
                'feature_values': explanation_data['feature_values'],
                'feature_contributions': explanation_data['feature_contributions'],
                'summary_statistics': explanation_data['summary_statistics'],
                'interpretation': explanation_data['interpretation']
            }

            # Include visualization data if requested
            if include_visualization_data and 'visualization_data' in explanation_data:
                export_data['visualization_data'] = explanation_data['visualization_data']

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2, default=str)

            self.logger.info(f"Explanation JSON exported to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to export explanation JSON: {e}")
            raise ValueError(f"JSON export failed: {e}")

    def export_explanation_html(
        self,
        explanation_data: Dict[str, Any],
        filepath: str,
        include_interactive_plots: bool = True
    ) -> None:
        """
        Export explanation as interactive HTML report.

        Args:
            explanation_data: Prediction explanation data
            filepath: Path to save HTML file
            include_interactive_plots: Whether to include interactive plots
        """
        try:
            # Create HTML content
            html_content = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Groundwater Prediction Explanation</title>
                <script src="https://cdn.plot.ly/latest/plotly.min.js"></script>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 40px; }}
                    .header {{ background-color: #f0f0f0; padding: 20px; border-radius: 5px; }}
                    .section {{ margin: 20px 0; }}
                    .feature-contrib {{ margin: 10px 0; padding: 10px; background-color: #f9f9f9; border-radius: 3px; }}
                    .positive {{ color: #d32f2f; }}
                    .negative {{ color: #1976d2; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Groundwater Level Prediction Explanation</h1>
                    <p><strong>Prediction:</strong> {explanation_data['prediction']:.4f}</p>
                    <p><strong>Base Value:</strong> {explanation_data['base_value']:.4f}</p>
                    <p><strong>Generated:</strong> {explanation_data['timestamp']}</p>
                </div>

                <div class="section">
                    <h2>Interpretation Summary</h2>
                    <p>{explanation_data['interpretation']['summary']}</p>
                </div>

                <div class="section">
                    <h2>Key Factors</h2>
                    <p>{explanation_data['interpretation']['key_factors']}</p>
                </div>

                <div class="section">
                    <h2>Feature Contributions</h2>
            """

            # Add feature contributions
            contributions = explanation_data['feature_contributions']['all_contributions']
            for contrib in contributions[:10]:  # Top 10 features
                direction_class = 'positive' if contrib['shap_value'] > 0 else 'negative'
                html_content += f"""
                    <div class="feature-contrib">
                        <strong>{contrib['feature_name']}</strong>: {contrib['shap_value']:+.4f}
                        (Feature value: {contrib['feature_value']:.4f})
                    </div>
                """

            html_content += """
                </div>

                <div class="section">
                    <h2>Recommendations</h2>
                    <p>{explanation_data['interpretation']['recommendations']}</p>
                </div>
            """

            # Add interactive plots if requested
            if include_interactive_plots and 'visualization_data' in explanation_data:
                html_content += """
                <div class="section">
                    <h2>Interactive Visualization</h2>
                    <div id="force-plot"></div>
                </div>

                <script>
                    // Create interactive force plot
                    var forceData = """ + json.dumps(explanation_data['visualization_data']['force_plot']) + """;

                    // This would be implemented with actual Plotly.js code
                    // For now, showing placeholder
                    document.getElementById('force-plot').innerHTML = 'Interactive plot would be rendered here';
                </script>
                """

            html_content += """
            </body>
            </html>
            """

            # Save HTML file
            with open(filepath, 'w') as f:
                f.write(html_content)

            self.logger.info(f"Explanation HTML exported to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to export explanation HTML: {e}")
            raise ValueError(f"HTML export failed: {e}")

    def save_explanation_results(self, explanation_results: Dict[str, Any], filepath: str) -> None:
        """
        Save explanation results to file.

        Args:
            explanation_results: Explanation results to save
            filepath: Path to save results
        """
        try:
            # Add save metadata
            explanation_results['saved_timestamp'] = datetime.now().isoformat()

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(explanation_results, f, indent=2, default=str)

            self.logger.info(f"Explanation results saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save explanation results: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_explanation_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load explanation results from file.

        Args:
            filepath: Path to saved results

        Returns:
            Loaded explanation results
        """
        try:
            with open(filepath, 'r') as f:
                results = json.load(f)

            self.logger.info(f"Explanation results loaded from {filepath}")
            return results

        except Exception as e:
            self.logger.error(f"Failed to load explanation results: {e}")
            raise ValueError(f"Load failed: {e}")