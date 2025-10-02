"""
Risk Categorizer for Farmer Risk Index (FRI) computation.

This module converts continuous FRI scores to categorical risk levels and
provides risk interpretation and recommendations.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
import json

@dataclass
class RiskThresholds:
    """Configuration for risk thresholds and categories."""
    low_threshold: float = 25.0
    medium_threshold: float = 50.0
    high_threshold: float = 75.0
    critical_threshold: float = 90.0

    # Custom category names
    category_names: Dict[str, str] = None

    def __post_init__(self):
        if self.category_names is None:
            self.category_names = {
                'low': 'Low Risk',
                'medium': 'Medium Risk',
                'high': 'High Risk',
                'critical': 'Critical Risk'
            }

@dataclass
class RiskCategoryResult:
    """Result container for risk categorization."""
    risk_categories: pd.DataFrame
    risk_trends: pd.DataFrame
    recommendations: pd.DataFrame
    category_distribution: Dict[str, float]
    trend_analysis: Dict[str, Dict[str, float]]

class RiskCategorizer:
    """
    Categorizer for converting FRI scores to risk levels.

    Provides risk categorization, trend analysis, and generates
    actionable recommendations based on risk levels.
    """

    def __init__(self, thresholds: Optional[RiskThresholds] = None):
        """
        Initialize the Risk Categorizer.

        Args:
            thresholds: Risk threshold configuration
        """
        self.thresholds = thresholds or RiskThresholds()
        self.logger = logging.getLogger(__name__)
        self._category_cache = {}

    def categorize_risk(self, fri_scores: pd.DataFrame,
                       score_column: str = 'fri_score',
                       temporal_col: str = 'date',
                       spatial_col: str = 'taluka_id') -> RiskCategoryResult:
        """
        Categorize FRI scores into risk levels.

        Args:
            fri_scores: DataFrame with FRI scores
            score_column: Name of FRI score column
            temporal_col: Name of temporal column
            spatial_col: Name of spatial column

        Returns:
            RiskCategoryResult with categories and analysis
        """
        self.logger.info("Categorizing FRI scores into risk levels")

        if score_column not in fri_scores.columns:
            raise ValueError(f"Score column '{score_column}' not found in data")

        # Create risk categories
        categorized_data = fri_scores.copy()
        categorized_data['risk_category'] = self._assign_risk_categories(
            fri_scores[score_column]
        )
        categorized_data['risk_level'] = self._assign_risk_levels(
            fri_scores[score_column]
        )

        # Analyze trends
        trend_data = self._analyze_risk_trends(categorized_data, score_column, temporal_col, spatial_col)

        # Generate recommendations
        recommendations = self._generate_recommendations(categorized_data, spatial_col)

        # Calculate category distribution
        category_distribution = self._calculate_category_distribution(categorized_data)

        # Perform trend analysis
        trend_analysis = self._perform_trend_analysis(categorized_data, score_column, temporal_col, spatial_col)

        return RiskCategoryResult(
            risk_categories=categorized_data,
            risk_trends=trend_data,
            recommendations=recommendations,
            category_distribution=category_distribution,
            trend_analysis=trend_analysis
        )

    def _assign_risk_categories(self, scores: pd.Series) -> pd.Series:
        """Assign risk categories based on thresholds."""
        categories = pd.Series(index=scores.index, dtype=str)

        categories[scores <= self.thresholds.low_threshold] = self.thresholds.category_names['low']
        categories[(scores > self.thresholds.low_threshold) &
                  (scores <= self.thresholds.medium_threshold)] = self.thresholds.category_names['medium']
        categories[(scores > self.thresholds.medium_threshold) &
                  (scores <= self.thresholds.high_threshold)] = self.thresholds.category_names['high']
        categories[scores > self.thresholds.high_threshold] = self.thresholds.category_names['critical']

        return categories

    def _assign_risk_levels(self, scores: pd.Series) -> pd.Series:
        """Assign numeric risk levels (1-4)."""
        levels = pd.Series(index=scores.index, dtype=int)

        levels[scores <= self.thresholds.low_threshold] = 1
        levels[(scores > self.thresholds.low_threshold) &
               (scores <= self.thresholds.medium_threshold)] = 2
        levels[(scores > self.thresholds.medium_threshold) &
               (scores <= self.thresholds.high_threshold)] = 3
        levels[scores > self.thresholds.high_threshold] = 4

        return levels

    def _analyze_risk_trends(self, data: pd.DataFrame, score_column: str,
                           temporal_col: str, spatial_col: str) -> pd.DataFrame:
        """Analyze risk trends over time."""
        trend_data = data.copy()

        # Calculate rolling risk trends
        if temporal_col in data.columns:
            trend_data = trend_data.sort_values(temporal_col)

            # Calculate trend indicators
            trend_data['risk_trend_3m'] = trend_data.groupby(spatial_col)[score_column] \
                .rolling(3, min_periods=1).mean().reset_index(0, drop=True)
            trend_data['risk_trend_6m'] = trend_data.groupby(spatial_col)[score_column] \
                .rolling(6, min_periods=1).mean().reset_index(0, drop=True)

            # Calculate trend direction
            trend_data['trend_direction'] = self._calculate_trend_direction(
                trend_data, score_column, spatial_col
            )

        return trend_data

    def _calculate_trend_direction(self, data: pd.DataFrame, score_column: str,
                                 spatial_col: str) -> pd.Series:
        """Calculate trend direction for each spatial unit."""
        trend_directions = pd.Series(index=data.index, dtype=str)

        for spatial_unit in data[spatial_col].unique():
            mask = data[spatial_col] == spatial_unit
            unit_scores = data.loc[mask, score_column]

            if len(unit_scores) >= 2:
                # Simple trend: compare recent vs earlier values
                midpoint = len(unit_scores) // 2
                early_avg = unit_scores.iloc[:midpoint].mean()
                late_avg = unit_scores.iloc[midpoint:].mean()

                if late_avg > early_avg + 5:
                    trend_directions.loc[mask] = 'increasing'
                elif late_avg < early_avg - 5:
                    trend_directions.loc[mask] = 'decreasing'
                else:
                    trend_directions.loc[mask] = 'stable'
            else:
                trend_directions.loc[mask] = 'insufficient_data'

        return trend_directions

    def _generate_recommendations(self, data: pd.DataFrame, spatial_col: str) -> pd.DataFrame:
        """Generate recommendations based on risk categories."""
        recommendations = pd.DataFrame(index=data.index)

        # Generate recommendations based on risk level and trend
        for idx, row in data.iterrows():
            risk_level = row['risk_level']
            trend = row.get('trend_direction', 'unknown')

            recommendation = self._get_recommendation_text(risk_level, trend)
            recommendations.loc[idx, 'recommendation'] = recommendation

            # Generate specific actions
            actions = self._get_recommendation_actions(risk_level, trend)
            recommendations.loc[idx, 'actions'] = '; '.join(actions)

        return recommendations

    def _get_recommendation_text(self, risk_level: int, trend: str) -> str:
        """Get recommendation text based on risk level and trend."""
        recommendations = {
            1: {
                'stable': 'Continue normal agricultural practices with routine monitoring.',
                'increasing': 'Monitor conditions closely as risk may be developing.',
                'decreasing': 'Risk levels are improving; maintain current practices.',
                'unknown': 'Maintain normal monitoring and agricultural practices.'
            },
            2: {
                'stable': 'Implement moderate water conservation measures.',
                'increasing': 'Increase water conservation efforts and prepare contingency plans.',
                'decreasing': 'Continue water conservation but conditions may be improving.',
                'unknown': 'Implement water conservation measures as precautionary step.'
            },
            3: {
                'stable': 'Implement strict water management and conservation strategies.',
                'increasing': 'URGENT: Activate drought response protocols and water rationing.',
                'decreasing': 'Continue water management but monitor for sustained improvement.',
                'unknown': 'Implement comprehensive water management and conservation plan.'
            },
            4: {
                'stable': 'CRITICAL: Immediate action required - extreme water scarcity conditions.',
                'increasing': 'CRITICAL EMERGENCY: Maximum water conservation and emergency response.',
                'decreasing': 'CRITICAL: Maintain emergency measures until sustained improvement.',
                'unknown': 'CRITICAL: Implement all emergency water conservation protocols.'
            }
        }

        return recommendations.get(risk_level, {}).get(trend, 'No recommendation available')

    def _get_recommendation_actions(self, risk_level: int, trend: str) -> List[str]:
        """Get specific action items for recommendations."""
        actions = []

        if risk_level >= 2:
            actions.append('Reduce irrigation frequency')
            actions.append('Implement drip irrigation systems')

        if risk_level >= 3:
            actions.append('Establish water harvesting structures')
            actions.append('Switch to drought-resistant crops')
            actions.append('Coordinate with local authorities for water management')

        if risk_level >= 4:
            actions.append('Activate emergency water supply systems')
            actions.append('Implement crop insurance claims')
            actions.append('Prepare for potential crop failure scenarios')

        if trend == 'increasing' and risk_level >= 2:
            actions.append('Prepare contingency plans for worsening conditions')

        return actions

    def _calculate_category_distribution(self, data: pd.DataFrame) -> Dict[str, float]:
        """Calculate distribution of risk categories."""
        category_counts = data['risk_category'].value_counts()
        total = len(data)

        distribution = {}
        for category in self.thresholds.category_names.values():
            count = category_counts.get(category, 0)
            distribution[category] = count / total if total > 0 else 0

        return distribution

    def _perform_trend_analysis(self, data: pd.DataFrame, score_column: str,
                              temporal_col: str, spatial_col: str) -> Dict[str, Dict[str, float]]:
        """Perform comprehensive trend analysis."""
        trend_analysis = {}

        # Overall trend statistics
        if not data.empty:
            trend_analysis['overall'] = {
                'mean_score': float(data[score_column].mean()),
                'score_volatility': float(data[score_column].std()),
                'risk_level_distribution': data['risk_level'].value_counts().to_dict(),
                'trend_directions': data['trend_direction'].value_counts().to_dict()
            }

        # Spatial trend analysis
        spatial_trends = {}
        for spatial_unit in data[spatial_col].unique():
            unit_data = data[data[spatial_col] == spatial_unit]
            if not unit_data.empty:
                spatial_trends[spatial_unit] = {
                    'mean_risk_score': float(unit_data[score_column].mean()),
                    'risk_trend': unit_data['trend_direction'].iloc[-1] if len(unit_data) > 0 else 'unknown',
                    'current_risk_level': int(unit_data['risk_level'].iloc[-1]) if len(unit_data) > 0 else 0
                }

        trend_analysis['spatial'] = spatial_trends

        # Temporal trend analysis
        if temporal_col in data.columns:
            temporal_trends = {}
            for time_unit in data[temporal_col].unique():
                time_data = data[data[temporal_col] == time_unit]
                if not time_data.empty:
                    temporal_trends[str(time_unit)] = {
                        'mean_risk_score': float(time_data[score_column].mean()),
                        'high_risk_areas': int((time_data['risk_level'] >= 3).sum()),
                        'critical_risk_areas': int((time_data['risk_level'] >= 4).sum())
                    }

            trend_analysis['temporal'] = temporal_trends

        return trend_analysis

    def create_risk_alerts(self, risk_data: pd.DataFrame,
                          alert_thresholds: Optional[Dict[str, float]] = None) -> pd.DataFrame:
        """
        Create risk alerts based on thresholds and trends.

        Args:
            risk_data: DataFrame with risk categorization results
            alert_thresholds: Custom alert thresholds

        Returns:
            DataFrame with alert information
        """
        if alert_thresholds is None:
            alert_thresholds = {
                'high_risk_alert': 3,  # Risk level 3 or higher
                'critical_risk_alert': 4,  # Risk level 4
                'increasing_trend_alert': True  # Alert on increasing trends
            }

        alerts = pd.DataFrame(index=risk_data.index)

        # Risk level alerts
        alerts['high_risk_alert'] = risk_data['risk_level'] >= alert_thresholds['high_risk_alert']
        alerts['critical_risk_alert'] = risk_data['risk_level'] >= alert_thresholds['critical_risk_alert']

        # Trend alerts
        if 'trend_direction' in risk_data.columns and alert_thresholds.get('increasing_trend_alert'):
            alerts['increasing_trend_alert'] = risk_data['trend_direction'] == 'increasing'

        # Generate alert messages
        alerts['alert_message'] = self._generate_alert_messages(alerts, risk_data)

        return alerts

    def _generate_alert_messages(self, alerts: pd.DataFrame, risk_data: pd.DataFrame) -> pd.Series:
        """Generate human-readable alert messages."""
        messages = pd.Series(index=alerts.index, dtype=str)

        for idx, row in alerts.iterrows():
            alert_messages = []

            if row.get('critical_risk_alert', False):
                risk_level = risk_data.loc[idx, 'risk_level']
                taluka = risk_data.loc[idx, 'taluka_id'] if 'taluka_id' in risk_data.columns else 'Unknown'
                alert_messages.append(f"CRITICAL RISK ALERT: Taluka {taluka} at risk level {risk_level}")

            elif row.get('high_risk_alert', False):
                risk_level = risk_data.loc[idx, 'risk_level']
                taluka = risk_data.loc[idx, 'taluka_id'] if 'taluka_id' in risk_data.columns else 'Unknown'
                alert_messages.append(f"HIGH RISK ALERT: Taluka {taluka} at risk level {risk_level}")

            if row.get('increasing_trend_alert', False):
                taluka = risk_data.loc[idx, 'taluka_id'] if 'taluka_id' in risk_data.columns else 'Unknown'
                alert_messages.append(f"RISK INCREASING: Taluka {taluka} showing upward risk trend")

            messages.loc[idx] = '; '.join(alert_messages) if alert_messages else 'No alerts'

        return messages

    def export_risk_summary(self, risk_result: RiskCategoryResult,
                           filepath: str, format: str = 'json') -> None:
        """
        Export risk categorization summary to file.

        Args:
            risk_result: RiskCategoryResult to export
            filepath: Path to export file
            format: Export format ('json', 'csv')
        """
        if format == 'json':
            export_data = {
                'category_distribution': risk_result.category_distribution,
                'trend_analysis': risk_result.trend_analysis,
                'thresholds': {
                    'low_threshold': self.thresholds.low_threshold,
                    'medium_threshold': self.thresholds.medium_threshold,
                    'high_threshold': self.thresholds.high_threshold,
                    'critical_threshold': self.thresholds.critical_threshold
                },
                'category_names': self.thresholds.category_names,
                'export_timestamp': pd.Timestamp.now().isoformat()
            }

            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2)

        elif format == 'csv':
            # Export category distribution
            summary_df = pd.DataFrame([
                {'metric': 'category', 'value': category, 'count': count}
                for category, count in risk_result.category_distribution.items()
            ])
            summary_df.to_csv(filepath, index=False)

        self.logger.info(f"Risk summary exported to {filepath}")

    def get_risk_summary(self) -> Dict:
        """Get summary of risk categorizer configuration."""
        return {
            'thresholds': {
                'low_threshold': self.thresholds.low_threshold,
                'medium_threshold': self.thresholds.medium_threshold,
                'high_threshold': self.thresholds.high_threshold,
                'critical_threshold': self.thresholds.critical_threshold
            },
            'category_names': self.thresholds.category_names,
            'cache_size': len(self._category_cache)
        }