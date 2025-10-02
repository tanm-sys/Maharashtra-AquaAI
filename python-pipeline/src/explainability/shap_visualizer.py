"""
SHAP Visualizer for Publication-Ready Model Interpretability

This module provides comprehensive visualization capabilities for SHAP explanations
in the Maharashtra groundwater monitoring system. It creates publication-ready plots
with custom styling and branding for Maharashtra groundwater context.

Key Features:
- Publication-ready SHAP visualizations
- Summary plots, waterfall plots, and force plots
- Interactive HTML plots and static image exports
- Custom styling and branding for Maharashtra groundwater context
- Multiple visualization formats and configurations
- Batch visualization generation and management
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
import plotly.figure_factory as ff

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from .shap_explainer import SHAPExplainerManager
from .feature_importance import FeatureImportanceAnalyzer
from .prediction_explainer import IndividualPredictionExplainer
from .shap_processor import SHAPValueProcessor


class SHAPVisualizer:
    """
    Comprehensive SHAP visualization for model interpretability.

    This class provides publication-ready SHAP visualizations including
    summary plots, waterfall charts, force plots, and custom visualizations
    specifically designed for the Maharashtra groundwater monitoring context.

    Attributes:
        config: Pipeline configuration
        storage_manager: Storage manager for caching results
        logger: Logger instance
        visualization_config: Configuration for SHAP visualizations
        style_config: Styling configuration for plots
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize SHAP visualizer.

        Args:
            config: Configuration dictionary (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('SHAPVisualizer')
        self.storage_manager = StorageManager()

        # Visualization configuration
        self.visualization_config = {
            'max_features_display': 20,
            'plot_width': 800,
            'plot_height': 600,
            'dpi': 300,
            'color_scheme': 'RdYlBu_r',
            'font_size': 12,
            'show_base_value': True,
            'show_predictions': True,
            'feature_name_mapping': {},
            'units': {},
            'highlight_top_features': 5,
            'maharashtra_branding': True,
            'include_confidence_intervals': True,
            'interactive_plots': True,
            'static_plots': True
        }

        # Maharashtra-specific styling
        self.style_config = {
            'maharashtra_colors': {
                'primary': '#1E40AF',      # Blue
                'secondary': '#059669',    # Green
                'accent': '#DC2626',       # Red
                'background': '#F8FAFC',   # Light gray
                'text': '#1E293B'          # Dark gray
            },
            'maharashtra_fonts': {
                'title': {'fontsize': 16, 'fontweight': 'bold', 'fontname': 'Arial'},
                'subtitle': {'fontsize': 14, 'fontweight': 'regular', 'fontname': 'Arial'},
                'labels': {'fontsize': 12, 'fontweight': 'regular', 'fontname': 'Arial'},
                'legend': {'fontsize': 10, 'fontweight': 'regular', 'fontname': 'Arial'}
            },
            'maharashtra_layout': {
                'grid': True,
                'spine_alpha': 0.3,
                'tick_alpha': 0.7,
                'legend_position': 'best'
            }
        }

        # Set random seed for reproducibility
        np.random.seed(self.config.ml.training.random_state)

        self.logger.info("SHAP Visualizer initialized with Maharashtra styling")

    def create_summary_plot(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Optional[pd.DataFrame] = None,
        max_features: int = 20,
        plot_type: str = 'bar',
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create SHAP summary plot showing feature importance.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values for coloring
            max_features: Maximum number of features to display
            plot_type: Type of plot ('bar', 'dot', 'violin', 'layered_violin')
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info(f"Creating SHAP summary plot with {len(feature_names)} features...")

        try:
            # Prepare data for summary plot
            if shap_values.shape[1] != len(feature_names):
                raise ValueError("SHAP values shape doesn't match feature names")

            # Select top features by mean absolute SHAP value
            mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
            top_feature_indices = np.argsort(mean_abs_shap)[::-1][:max_features]

            top_features = [feature_names[i] for i in top_feature_indices]
            top_shap_values = shap_values[:, top_feature_indices]

            # Create summary plot based on type
            if plot_type == 'bar':
                fig = self._create_bar_summary_plot(top_features, top_shap_values, mean_abs_shap[top_feature_indices])
            elif plot_type == 'dot':
                fig = self._create_dot_summary_plot(top_features, top_shap_values, feature_values)
            elif plot_type == 'violin':
                fig = self._create_violin_summary_plot(top_features, top_shap_values)
            elif plot_type == 'layered_violin':
                fig = self._create_layered_violin_plot(top_features, top_shap_values)
            else:
                raise ValueError(f"Unknown plot type: {plot_type}")

            # Apply Maharashtra styling
            self._apply_maharashtra_styling(fig, title or "SHAP Feature Importance Summary")

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Summary plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create summary plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def _create_bar_summary_plot(
        self,
        features: List[str],
        shap_values: np.ndarray,
        mean_abs_shap: np.ndarray
    ) -> go.Figure:
        """
        Create bar summary plot for feature importance.

        Args:
            features: Feature names
            shap_values: SHAP values
            mean_abs_shap: Mean absolute SHAP values

        Returns:
            Plotly bar figure
        """
        # Create horizontal bar chart
        colors = [self.style_config['maharashtra_colors']['primary']] * len(features)

        fig = go.Figure(data=[
            go.Bar(
                y=features,
                x=mean_abs_shap,
                orientation='h',
                marker_color=colors,
                marker_line_color=self.style_config['maharashtra_colors']['secondary'],
                marker_line_width=1,
                opacity=0.8
            )
        ])

        # Customize layout
        fig.update_layout(
            title="SHAP Feature Importance",
            xaxis_title="Mean |SHAP Value|",
            yaxis_title="Features",
            font=self.style_config['maharashtra_fonts']['labels'],
            plot_bgcolor=self.style_config['maharashtra_colors']['background'],
            paper_bgcolor='white',
            height=max(400, len(features) * 25)
        )

        return fig

    def _create_dot_summary_plot(
        self,
        features: List[str],
        shap_values: np.ndarray,
        feature_values: Optional[pd.DataFrame]
    ) -> go.Figure:
        """
        Create dot summary plot (beeswarm plot).

        Args:
            features: Feature names
            shap_values: SHAP values
            feature_values: Feature values for coloring

        Returns:
            Plotly scatter figure
        """
        fig = go.Figure()

        # Add scatter points for each feature
        for i, feature in enumerate(features):
            feature_shap = shap_values[:, i]

            # Color by feature value if available
            if feature_values is not None and feature in feature_values.columns:
                feature_vals = feature_values[feature].values
                colors = feature_vals
                color_label = feature
            else:
                colors = [self.style_config['maharashtra_colors']['primary']] * len(feature_shap)
                color_label = None

            fig.add_trace(go.Scatter(
                x=feature_shap,
                y=[feature] * len(feature_shap),
                mode='markers',
                marker=dict(
                    size=6,
                    color=colors,
                    colorscale=self.visualization_config['color_scheme'],
                    showscale=color_label is not None,
                    colorbar=dict(title=color_label) if color_label else None,
                    opacity=0.7
                ),
                name=feature,
                showlegend=False
            ))

        # Customize layout
        fig.update_layout(
            title="SHAP Summary Plot",
            xaxis_title="SHAP Value",
            yaxis_title="Features",
            font=self.style_config['maharashtra_fonts']['labels'],
            plot_bgcolor=self.style_config['maharashtra_colors']['background'],
            paper_bgcolor='white',
            height=max(400, len(features) * 25)
        )

        return fig

    def _create_violin_summary_plot(
        self,
        features: List[str],
        shap_values: np.ndarray
    ) -> go.Figure:
        """
        Create violin summary plot.

        Args:
            features: Feature names
            shap_values: SHAP values

        Returns:
            Plotly violin figure
        """
        fig = go.Figure()

        for i, feature in enumerate(features):
            feature_shap = shap_values[:, i]

            fig.add_trace(go.Violin(
                y=[feature] * len(feature_shap),
                x=feature_shap,
                name=feature,
                box_visible=True,
                meanline_visible=True,
                fillcolor=self.style_config['maharashtra_colors']['primary'],
                line_color=self.style_config['maharashtra_colors']['secondary'],
                opacity=0.7,
                showlegend=False
            ))

        fig.update_layout(
            title="SHAP Value Distributions",
            xaxis_title="SHAP Value",
            yaxis_title="Features",
            font=self.style_config['maharashtra_fonts']['labels'],
            plot_bgcolor=self.style_config['maharashtra_colors']['background'],
            paper_bgcolor='white',
            height=max(400, len(features) * 25)
        )

        return fig

    def _create_layered_violin_plot(
        self,
        features: List[str],
        shap_values: np.ndarray
    ) -> go.Figure:
        """
        Create layered violin plot for multiple features.

        Args:
            features: Feature names
            shap_values: SHAP values

        Returns:
            Plotly layered violin figure
        """
        # Create layered violin plot using plotly figure factory
        fig = ff.create_violin(
            shap_values.T,
            features,
            colors=self.style_config['maharashtra_colors']['primary'],
            use_colorscale=False
        )

        fig.update_layout(
            title="SHAP Value Distributions (Layered)",
            xaxis_title="Features",
            yaxis_title="SHAP Value",
            font=self.style_config['maharashtra_fonts']['labels'],
            plot_bgcolor=self.style_config['maharashtra_colors']['background'],
            paper_bgcolor='white'
        )

        return fig

    def create_waterfall_plot(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float],
        prediction: float,
        base_value: float,
        max_features: int = 15,
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create waterfall plot for individual prediction explanation.

        Args:
            shap_values: SHAP values for single prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values
            prediction: Model prediction
            base_value: SHAP base value
            max_features: Maximum features to display
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info("Creating SHAP waterfall plot...")

        try:
            # Sort features by absolute SHAP value
            feature_shap_pairs = list(zip(feature_names, shap_values, [feature_values.get(name, 0) for name in feature_names]))
            feature_shap_pairs.sort(key=lambda x: abs(x[1]), reverse=True)

            # Take top features
            top_features = feature_shap_pairs[:max_features]

            # Create waterfall data
            fig = go.Figure()

            # Start with base value
            cumulative = base_value
            values = [base_value]
            labels = ['Base Value']
            colors = ['lightgray']

            # Add feature contributions
            for feature_name, shap_val, feature_val in top_features:
                cumulative += shap_val

                values.append(cumulative)
                labels.append(feature_name)
                colors.append('red' if shap_val > 0 else 'blue')

            # Add final prediction
            values.append(prediction)
            labels.append('Prediction')
            colors.append('green')

            # Create waterfall chart
            for i in range(len(values) - 1):
                fig.add_trace(go.Waterfall(
                    name="",
                    orientation="v",
                    measure=["relative"] * (len(values) - 1) + ["total"],
                    x=labels,
                    textposition="outside",
                    text=[f"{v".3f"}" for v in values],
                    y=[values[i+1] - values[i] for i in range(len(values) - 1)] + [values[-1]],
                    connector={"line": {"color": "rgb(63, 63, 63)"}},
                    decreasing={"marker": {"color": self.style_config['maharashtra_colors']['accent']}},
                    increasing={"marker": {"color": self.style_config['maharashtra_colors']['secondary']}},
                    totals={"marker": {"color": self.style_config['maharashtra_colors']['primary']}}
                ))

            # Customize layout
            fig.update_layout(
                title=title or "SHAP Waterfall Plot - Prediction Explanation",
                xaxis_title="Features",
                yaxis_title="SHAP Value Contribution",
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white',
                showlegend=False,
                height=max(400, len(top_features) * 30)
            )

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Waterfall plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create waterfall plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def create_force_plot(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: Dict[str, float],
        prediction: float,
        base_value: float,
        max_features: int = 10,
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create force plot for individual prediction explanation.

        Args:
            shap_values: SHAP values for single prediction
            feature_names: List of feature names
            feature_values: Dictionary of feature values
            prediction: Model prediction
            base_value: SHAP base value
            max_features: Maximum features to display
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info("Creating SHAP force plot...")

        try:
            # Sort features by absolute SHAP value
            feature_shap_pairs = list(zip(feature_names, shap_values, [feature_values.get(name, 0) for name in feature_names]))
            feature_shap_pairs.sort(key=lambda x: abs(x[1]), reverse=True)

            # Take top features
            top_features = feature_shap_pairs[:max_features]

            # Create force plot
            fig = go.Figure()

            # Add base value line
            fig.add_vline(x=base_value, line_dash="dash", line_color="gray",
                         annotation_text=f"Base: {base_value".3f"}")

            # Add prediction line
            fig.add_vline(x=prediction, line_dash="dash", line_color="green",
                         annotation_text=f"Prediction: {prediction".3f"}")

            # Add feature contributions as horizontal bars
            y_pos = 0
            for i, (feature_name, shap_val, feature_val) in enumerate(top_features):
                color = 'red' if shap_val > 0 else 'blue'

                fig.add_hrect(
                    y0=y_pos - 0.4,
                    y1=y_pos + 0.4,
                    x0=0,
                    x1=shap_val,
                    fillcolor=color,
                    opacity=0.7,
                    line_width=0,
                    annotation_text=f"{feature_name}: {shap_val".3f"}",
                    annotation_position="top left"
                )

                y_pos += 1

            # Customize layout
            fig.update_layout(
                title=title or "SHAP Force Plot - Feature Contributions",
                xaxis_title="SHAP Value Contribution",
                yaxis_title="Features",
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white',
                showlegend=False,
                height=max(300, len(top_features) * 40),
                xaxis=dict(range=[base_value - 0.1, prediction + 0.1])
            )

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Force plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create force plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def create_dependence_plot(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame,
        interaction_feature: Optional[str] = None,
        feature_of_interest: str = None,
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create SHAP dependence plot for feature interactions.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            interaction_feature: Feature for interaction coloring
            feature_of_interest: Main feature to analyze
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info("Creating SHAP dependence plot...")

        try:
            if feature_of_interest is None:
                # Use feature with highest mean absolute SHAP value
                mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
                feature_of_interest = feature_names[np.argmax(mean_abs_shap)]

            if feature_of_interest not in feature_names:
                raise ValueError(f"Feature {feature_of_interest} not found in feature names")

            feature_idx = feature_names.index(feature_of_interest)
            feature_shap = shap_values[:, feature_idx]
            feature_vals = feature_values[feature_of_interest].values

            # Determine interaction feature
            if interaction_feature is None:
                # Find best interaction feature based on correlation
                max_correlation = 0
                best_interaction = None

                for i, other_feature in enumerate(feature_names):
                    if i != feature_idx and other_feature in feature_values.columns:
                        other_vals = feature_values[other_feature].values
                        correlation = np.corrcoef(feature_shap, other_vals)[0, 1]
                        if not np.isnan(correlation) and abs(correlation) > max_correlation:
                            max_correlation = abs(correlation)
                            best_interaction = other_feature

                interaction_feature = best_interaction

            # Create dependence plot
            fig = go.Figure()

            if interaction_feature and interaction_feature in feature_values.columns:
                # Color by interaction feature
                interaction_vals = feature_values[interaction_feature].values

                fig.add_trace(go.Scatter(
                    x=feature_vals,
                    y=feature_shap,
                    mode='markers',
                    marker=dict(
                        size=8,
                        color=interaction_vals,
                        colorscale=self.visualization_config['color_scheme'],
                        showscale=True,
                        colorbar=dict(title=interaction_feature),
                        opacity=0.7
                    ),
                    text=[f"{fv".3f"}" for fv in feature_vals],
                    hovertemplate=f"{feature_of_interest}: %{{x}}<br>SHAP: %{{y}}<br>{interaction_feature}: %{{marker.color}}<extra></extra>",
                    name=feature_of_interest
                ))
            else:
                # Simple scatter plot
                fig.add_trace(go.Scatter(
                    x=feature_vals,
                    y=feature_shap,
                    mode='markers',
                    marker=dict(
                        size=8,
                        color=self.style_config['maharashtra_colors']['primary'],
                        opacity=0.7
                    ),
                    text=[f"{fv".3f"}" for fv in feature_vals],
                    hovertemplate=f"{feature_of_interest}: %{{x}}<br>SHAP: %{{y}}<extra></extra>",
                    name=feature_of_interest
                ))

            # Add trend line
            if len(feature_vals) > 5:
                try:
                    # Simple linear trend
                    z = np.polyfit(feature_vals, feature_shap, 1)
                    p = np.poly1d(z)

                    x_trend = np.linspace(np.min(feature_vals), np.max(feature_vals), 100)
                    y_trend = p(x_trend)

                    fig.add_trace(go.Scatter(
                        x=x_trend,
                        y=y_trend,
                        mode='lines',
                        line=dict(color=self.style_config['maharashtra_colors']['secondary'], width=2),
                        name='Trend',
                        showlegend=True
                    ))
                except:
                    pass  # Skip trend line if fitting fails

            # Customize layout
            interaction_text = f" (colored by {interaction_feature})" if interaction_feature else ""
            fig.update_layout(
                title=title or f"SHAP Dependence Plot - {feature_of_interest}{interaction_text}",
                xaxis_title=f"{feature_of_interest} Value",
                yaxis_title="SHAP Value",
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white',
                hovermode='closest'
            )

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Dependence plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create dependence plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def create_interaction_plot(
        self,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame,
        feature1: str,
        feature2: str,
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create SHAP interaction plot between two features.

        Args:
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            feature1: First feature for interaction
            feature2: Second feature for interaction
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info(f"Creating SHAP interaction plot for {feature1} and {feature2}...")

        try:
            if feature1 not in feature_names or feature2 not in feature_names:
                raise ValueError("Features not found in feature names")

            if feature1 not in feature_values.columns or feature2 not in feature_values.columns:
                raise ValueError("Features not found in feature values")

            idx1 = feature_names.index(feature1)
            idx2 = feature_names.index(feature2)

            shap1 = shap_values[:, idx1]
            shap2 = shap_values[:, idx2]
            vals1 = feature_values[feature1].values
            vals2 = feature_values[feature2].values

            # Create 3D scatter plot for interaction
            fig = go.Figure(data=[go.Scatter3d(
                x=vals1,
                y=vals2,
                z=shap1 + shap2,  # Combined SHAP values
                mode='markers',
                marker=dict(
                    size=5,
                    color=shap1 + shap2,
                    colorscale=self.visualization_config['color_scheme'],
                    opacity=0.7,
                    showscale=True,
                    colorbar=dict(title="Combined SHAP")
                ),
                text=[f"{feature1}: {v1".3f"}<br>{feature2}: {v2".3f"}<br>SHAP: {s1+s2".3f"}"
                      for v1, v2, s1, s2 in zip(vals1, vals2, shap1, shap2)],
                hovertemplate="%{text}<extra></extra>",
                name="Feature Interaction"
            )])

            # Customize layout
            fig.update_layout(
                title=title or f"SHAP Interaction Plot - {feature1} vs {feature2}",
                scene=dict(
                    xaxis_title=feature1,
                    yaxis_title=feature2,
                    zaxis_title="Combined SHAP Value",
                    camera=dict(
                        eye=dict(x=1.5, y=1.5, z=1.5)
                    )
                ),
                font=self.style_config['maharashtra_fonts']['labels'],
                paper_bgcolor='white',
                height=600
            )

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Interaction plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create interaction plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def create_temporal_importance_plot(
        self,
        temporal_importance: Dict[str, List],
        feature_names: List[str],
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create temporal feature importance evolution plot.

        Args:
            temporal_importance: Temporal importance data
            feature_names: List of feature names to plot
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info("Creating temporal importance plot...")

        try:
            fig = go.Figure()

            # Plot importance evolution for each feature
            for feature in feature_names[:10]:  # Top 10 features
                if feature in temporal_importance:
                    importance_data = temporal_importance[feature]

                    if len(importance_data) > 1:
                        dates = [item['date'] for item in importance_data]
                        importances = [item['importance'] for item in importance_data]

                        fig.add_trace(go.Scatter(
                            x=dates,
                            y=importances,
                            mode='lines+markers',
                            name=feature,
                            line=dict(width=2),
                            marker=dict(size=6),
                            opacity=0.8
                        ))

            # Customize layout
            fig.update_layout(
                title=title or "Temporal Feature Importance Evolution",
                xaxis_title="Date",
                yaxis_title="Feature Importance",
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white',
                hovermode='closest',
                height=500
            )

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Temporal importance plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create temporal importance plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def create_geospatial_importance_plot(
        self,
        geospatial_importance: Dict[str, Dict],
        taluka_boundaries: Optional[Any] = None,
        save_path: Optional[str] = None,
        show_plot: bool = False,
        title: Optional[str] = None
    ) -> Optional[go.Figure]:
        """
        Create geospatial feature importance plot for talukas.

        Args:
            geospatial_importance: Geospatial importance data
            taluka_boundaries: Geospatial boundaries for talukas
            save_path: Path to save plot
            show_plot: Whether to display plot
            title: Custom plot title

        Returns:
            Plotly figure if show_plot is False, None otherwise
        """
        self.logger.info("Creating geospatial importance plot...")

        try:
            # Create choropleth map if boundaries available
            if taluka_boundaries is not None:
                fig = self._create_choropleth_map(geospatial_importance, taluka_boundaries)
            else:
                # Create bar plot by taluka
                fig = self._create_taluka_bar_plot(geospatial_importance)

            # Apply Maharashtra styling
            self._apply_maharashtra_styling(fig, title or "Geospatial Feature Importance")

            # Save or show plot
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=self.visualization_config['plot_width'],
                                  height=self.visualization_config['plot_height'])
                self.logger.info(f"Geospatial importance plot saved to {save_path}")

            if show_plot:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create geospatial importance plot: {e}")
            return None

        finally:
            if not show_plot:
                plt.close('all')

    def _create_choropleth_map(
        self,
        geospatial_importance: Dict[str, Dict],
        boundaries: Any
    ) -> go.Figure:
        """
        Create choropleth map for geospatial importance.

        Args:
            geospatial_importance: Geospatial importance data
            boundaries: Geospatial boundaries

        Returns:
            Plotly choropleth figure
        """
        # Extract taluka names and importance values
        talukas = []
        importance_values = []

        for taluka, data in geospatial_importance.items():
            if 'importance_scores' in data:
                # Use mean importance for this taluka
                scores = list(data['importance_scores'].values())
                if scores:
                    mean_importance = np.mean(scores)
                    talukas.append(taluka)
                    importance_values.append(mean_importance)

        # Create choropleth map
        fig = go.Figure(data=go.Choropleth(
            locations=talukas,
            z=importance_values,
            locationmode='country names',  # This would need to be adjusted for taluka boundaries
            colorscale=self.visualization_config['color_scheme'],
            colorbar_title="Feature Importance",
            marker_line_color='white',
            marker_line_width=0.5
        ))

        fig.update_layout(
            title="Feature Importance by Taluka",
            geo=dict(
                showframe=False,
                showcoastlines=False,
                projection_type='natural earth'
            ),
            font=self.style_config['maharashtra_fonts']['labels'],
            paper_bgcolor='white'
        )

        return fig

    def _create_taluka_bar_plot(self, geospatial_importance: Dict[str, Dict]) -> go.Figure:
        """
        Create bar plot for taluka importance comparison.

        Args:
            geospatial_importance: Geospatial importance data

        Returns:
            Plotly bar figure
        """
        # Extract taluka names and importance values
        talukas = []
        importance_values = []

        for taluka, data in geospatial_importance.items():
            if 'importance_scores' in data:
                scores = list(data['importance_scores'].values())
                if scores:
                    mean_importance = np.mean(scores)
                    talukas.append(taluka)
                    importance_values.append(mean_importance)

        # Sort by importance
        sorted_indices = np.argsort(importance_values)[::-1]
        sorted_talukas = [talukas[i] for i in sorted_indices]
        sorted_importance = [importance_values[i] for i in sorted_indices]

        # Create horizontal bar chart
        fig = go.Figure(data=[
            go.Bar(
                y=sorted_talukas[:20],  # Top 20 talukas
                x=sorted_importance[:20],
                orientation='h',
                marker_color=self.style_config['maharashtra_colors']['primary'],
                marker_line_color=self.style_config['maharashtra_colors']['secondary'],
                marker_line_width=1,
                opacity=0.8
            )
        ])

        fig.update_layout(
            title="Feature Importance by Taluka",
            xaxis_title="Mean Feature Importance",
            yaxis_title="Taluka",
            font=self.style_config['maharashtra_fonts']['labels'],
            plot_bgcolor=self.style_config['maharashtra_colors']['background'],
            paper_bgcolor='white',
            height=max(400, len(sorted_talukas[:20]) * 15)
        )

        return fig

    def _apply_maharashtra_styling(self, fig: go.Figure, title: str) -> None:
        """
        Apply Maharashtra-specific styling to plot.

        Args:
            fig: Plotly figure
            title: Plot title
        """
        if self.visualization_config['maharashtra_branding']:
            fig.update_layout(
                title=dict(
                    text=f"<b>{title}</b><br><sub>Maharashtra Groundwater Monitoring System</sub>",
                    x=0.5,
                    font=self.style_config['maharashtra_fonts']['title']
                ),
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white'
            )

            # Add Maharashtra branding watermark
            fig.add_annotation(
                text="Maharashtra GWM",
                xref="paper", yref="paper",
                x=0.95, y=0.05,
                showarrow=False,
                font=dict(size=10, color="gray"),
                opacity=0.5
            )

    def create_comprehensive_dashboard(
        self,
        model: xgb.XGBRegressor,
        shap_values: np.ndarray,
        feature_names: List[str],
        feature_values: pd.DataFrame,
        predictions: np.ndarray,
        save_path: Optional[str] = None,
        show_dashboard: bool = False
    ) -> Optional[go.Figure]:
        """
        Create comprehensive SHAP visualization dashboard.

        Args:
            model: XGBoost model
            shap_values: SHAP values array
            feature_names: List of feature names
            feature_values: Feature values DataFrame
            predictions: Model predictions
            save_path: Path to save dashboard
            show_dashboard: Whether to display dashboard

        Returns:
            Plotly figure if show_dashboard is False, None otherwise
        """
        self.logger.info("Creating comprehensive SHAP dashboard...")

        try:
            # Create subplots dashboard
            fig = make_subplots(
                rows=2, cols=2,
                subplot_titles=('Feature Importance Summary', 'SHAP Distribution',
                              'Prediction vs SHAP Sum', 'Top Feature Interactions'),
                specs=[[{"type": "bar"}, {"type": "histogram"}],
                       [{"type": "scatter"}, {"type": "heatmap"}]]
            )

            # 1. Feature importance (top-left)
            mean_abs_shap = np.mean(np.abs(shap_values), axis=0)
            top_features = np.argsort(mean_abs_shap)[::-1][:10]

            fig.add_trace(
                go.Bar(
                    x=[feature_names[i] for i in top_features],
                    y=mean_abs_shap[top_features],
                    marker_color=self.style_config['maharashtra_colors']['primary'],
                    name="Feature Importance"
                ),
                row=1, col=1
            )

            # 2. SHAP value distribution (top-right)
            all_shap_values = shap_values.flatten()
            fig.add_trace(
                go.Histogram(
                    x=all_shap_values,
                    marker_color=self.style_config['maharashtra_colors']['secondary'],
                    opacity=0.7,
                    name="SHAP Distribution"
                ),
                row=1, col=2
            )

            # 3. Prediction vs SHAP sum (bottom-left)
            shap_sums = np.sum(shap_values, axis=1)
            fig.add_trace(
                go.Scatter(
                    x=shap_sums,
                    y=predictions,
                    mode='markers',
                    marker=dict(
                        size=6,
                        color=self.style_config['maharashtra_colors']['accent'],
                        opacity=0.7
                    ),
                    name="Predictions vs SHAP"
                ),
                row=2, col=1
            )

            # Add diagonal line
            min_val = min(np.min(shap_sums), np.min(predictions))
            max_val = max(np.max(shap_sums), np.max(predictions))
            fig.add_trace(
                go.Scatter(
                    x=[min_val, max_val],
                    y=[min_val, max_val],
                    mode='lines',
                    line=dict(color='gray', dash='dash'),
                    name="Perfect Agreement",
                    showlegend=False
                ),
                row=2, col=1
            )

            # 4. Feature interaction heatmap (bottom-right)
            # Compute SHAP correlation matrix
            shap_correlation = np.corrcoef(shap_values.T)
            top_features = np.argsort(mean_abs_shap)[::-1][:8]  # Top 8 for heatmap

            fig.add_trace(
                go.Heatmap(
                    z=shap_correlation[np.ix_(top_features, top_features)],
                    x=[feature_names[i] for i in top_features],
                    y=[feature_names[i] for i in top_features],
                    colorscale=self.visualization_config['color_scheme'],
                    name="Feature Interactions"
                ),
                row=2, col=2
            )

            # Update layout
            fig.update_layout(
                title="SHAP Analysis Dashboard - Maharashtra Groundwater Monitoring",
                font=self.style_config['maharashtra_fonts']['labels'],
                plot_bgcolor=self.style_config['maharashtra_colors']['background'],
                paper_bgcolor='white',
                height=800,
                showlegend=False
            )

            # Update axis labels
            fig.update_xaxes(title_text="Features", row=1, col=1)
            fig.update_yaxes(title_text="Importance", row=1, col=1)
            fig.update_xaxes(title_text="SHAP Value", row=1, col=2)
            fig.update_yaxes(title_text="Frequency", row=1, col=2)
            fig.update_xaxes(title_text="SHAP Sum", row=2, col=1)
            fig.update_yaxes(title_text="Prediction", row=2, col=1)
            fig.update_xaxes(title_text="Features", row=2, col=2)
            fig.update_yaxes(title_text="Features", row=2, col=2)

            # Save or show dashboard
            if save_path:
                if save_path.endswith('.html'):
                    fig.write_html(save_path)
                else:
                    fig.write_image(save_path, width=1200, height=800)
                self.logger.info(f"Comprehensive dashboard saved to {save_path}")

            if show_dashboard:
                fig.show()
            else:
                return fig

        except Exception as e:
            self.logger.error(f"Failed to create comprehensive dashboard: {e}")
            return None

        finally:
            if not show_dashboard:
                plt.close('all')

    def save_visualization_results(
        self,
        visualization_data: Dict[str, Any],
        filepath: str
    ) -> None:
        """
        Save visualization data for later use.

        Args:
            visualization_data: Visualization data to save
            filepath: Path to save data
        """
        try:
            # Add metadata
            visualization_data['saved_timestamp'] = datetime.now().isoformat()
            visualization_data['visualization_config'] = self.visualization_config
            visualization_data['style_config'] = self.style_config

            # Create directory if it doesn't exist
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)

            # Save to JSON file
            with open(filepath, 'w') as f:
                json.dump(visualization_data, f, indent=2, default=str)

            self.logger.info(f"Visualization data saved to {filepath}")

        except Exception as e:
            self.logger.error(f"Failed to save visualization data: {e}")
            raise ValueError(f"Save failed: {e}")

    def load_visualization_results(self, filepath: str) -> Dict[str, Any]:
        """
        Load visualization data from file.

        Args:
            filepath: Path to saved data

        Returns:
            Loaded visualization data
        """
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            self.logger.info(f"Visualization data loaded from {filepath}")
            return data

        except Exception as e:
            self.logger.error(f"Failed to load visualization data: {e}")
            raise ValueError(f"Load failed: {e}")