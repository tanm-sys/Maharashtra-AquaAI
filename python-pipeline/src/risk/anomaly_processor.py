"""
Anomaly Processor for Farmer Risk Index (FRI) computation.

This module handles normalization of anomalies across different datasets and scales,
including missing data handling and outlier detection.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
from scipy import stats
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

@dataclass
class NormalizationConfig:
    """Configuration for anomaly normalization strategies."""
    method: str = 'z_score'  # 'z_score', 'min_max', 'robust', 'percentile'
    clip_outliers: bool = True
    outlier_threshold: float = 3.0
    handle_missing: str = 'interpolate'  # 'interpolate', 'drop', 'fill_mean'
    fill_value: Optional[float] = None

@dataclass
class AnomalyResult:
    """Result container for processed anomalies."""
    normalized_values: pd.DataFrame
    original_stats: Dict[str, Dict[str, float]]
    normalization_params: Dict[str, Dict[str, float]]
    missing_data_info: Dict[str, int]

class AnomalyProcessor:
    """
    Processor for normalizing anomalies across different environmental datasets.

    Handles multiple normalization strategies and missing data scenarios for
    consistent risk factor scaling in FRI computation.
    """

    def __init__(self, config: Optional[NormalizationConfig] = None):
        """
        Initialize the Anomaly Processor.

        Args:
            config: Normalization configuration parameters
        """
        self.config = config or NormalizationConfig()
        self.logger = logging.getLogger(__name__)
        self._fitted_params = {}

    def normalize_anomalies(
        self,
        anomaly_data: pd.DataFrame,
        temporal_dim: str = 'date',
        spatial_dim: str = 'taluka_id',
        value_cols: Optional[List[str]] = None
    ) -> AnomalyResult:
        """
        Normalize anomalies using the configured method.

        Args:
            anomaly_data: DataFrame with anomaly values
            temporal_dim: Name of temporal dimension column
            spatial_dim: Name of spatial dimension column
            value_cols: Columns to normalize (if None, infer from data)

        Returns:
            AnomalyResult with normalized values and metadata
        """
        self.logger.info(f"Normalizing anomalies using {self.config.method} method")

        # Validate input data
        if anomaly_data.empty:
            raise ValueError("Empty anomaly data provided")

        # Identify value columns if not specified
        if value_cols is None:
            value_cols = [col for col in anomaly_data.columns
                         if col not in [temporal_dim, spatial_dim]]

        if not value_cols:
            raise ValueError("No value columns identified for normalization")

        # Store original statistics
        original_stats = self._compute_original_stats(anomaly_data, value_cols)

        # Handle missing data
        cleaned_data = self._handle_missing_data(anomaly_data.copy(), value_cols)

        # Normalize each value column
        normalized_data = cleaned_data.copy()
        normalization_params = {}

        for col in value_cols:
            if col not in cleaned_data.columns:
                self.logger.warning(f"Column {col} not found after cleaning")
                continue

            norm_result = self._normalize_column(
                cleaned_data[col],
                method=self.config.method,
                col_name=col
            )
            normalized_data[col] = norm_result['normalized']
            normalization_params[col] = norm_result['params']

        # Convert to 0-100 scale
        scaled_data = self._scale_to_risk_range(normalized_data, value_cols)

        # Create result object
        result = AnomalyResult(
            normalized_values=scaled_data,
            original_stats=original_stats,
            normalization_params=normalization_params,
            missing_data_info=self._get_missing_info(anomaly_data, value_cols)
        )

        self.logger.info(f"Normalization complete. Processed {len(value_cols)} columns")
        return result

    def _compute_original_stats(self, data: pd.DataFrame, columns: List[str]) -> Dict[str, Dict[str, float]]:
        """Compute original statistics for each column."""
        stats_dict = {}

        for col in columns:
            if col in data.columns:
                values = data[col].dropna()
                if len(values) > 0:
                    stats_dict[col] = {
                        'mean': float(values.mean()),
                        'std': float(values.std()),
                        'min': float(values.min()),
                        'max': float(values.max()),
                        'median': float(values.median()),
                        'count': int(len(values))
                    }

        return stats_dict

    def _handle_missing_data(self, data: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """Handle missing data according to configuration."""
        cleaned_data = data.copy()

        for col in columns:
            if col not in cleaned_data.columns:
                continue

            missing_count = cleaned_data[col].isna().sum()
            if missing_count > 0:
                self.logger.info(f"Handling {missing_count} missing values in {col}")

                if self.config.handle_missing == 'interpolate':
                    cleaned_data[col] = cleaned_data[col].interpolate(method='linear')
                    # Fill remaining NaNs at boundaries
                    if self.config.fill_value is not None:
                        cleaned_data[col] = cleaned_data[col].fillna(self.config.fill_value)
                    else:
                        cleaned_data[col] = cleaned_data[col].fillna(cleaned_data[col].mean())

                elif self.config.handle_missing == 'drop':
                    cleaned_data = cleaned_data.dropna(subset=[col])
                elif self.config.handle_missing == 'fill_mean':
                    cleaned_data[col] = cleaned_data[col].fillna(cleaned_data[col].mean())

        return cleaned_data

    def _normalize_column(self, series: pd.Series, method: str, col_name: str) -> Dict:
        """Normalize a single column using specified method."""
        values = series.dropna()
        if len(values) == 0:
            return {'normalized': series, 'params': {}}

        result = {'normalized': series.copy(), 'params': {}}

        if method == 'z_score':
            result = self._z_score_normalize(values, series, col_name)
        elif method == 'min_max':
            result = self._min_max_normalize(values, series, col_name)
        elif method == 'robust':
            result = self._robust_normalize(values, series, col_name)
        elif method == 'percentile':
            result = self._percentile_normalize(values, series, col_name)
        else:
            raise ValueError(f"Unknown normalization method: {method}")

        return result

    def _z_score_normalize(self, values: pd.Series, original_series: pd.Series, col_name: str) -> Dict:
        """Z-score normalization."""
        mean_val = values.mean()
        std_val = values.std()

        if std_val == 0:
            # Handle constant values
            normalized = pd.Series(0.5, index=original_series.index)
        else:
            normalized = (original_series - mean_val) / std_val

        # Clip outliers if configured
        if self.config.clip_outliers:
            normalized = np.clip(normalized, -self.config.outlier_threshold, self.config.outlier_threshold)

        return {
            'normalized': normalized,
            'params': {'mean': mean_val, 'std': std_val}
        }

    def _min_max_normalize(self, values: pd.Series, original_series: pd.Series, col_name: str) -> Dict:
        """Min-max normalization."""
        min_val = values.min()
        max_val = values.max()

        if max_val == min_val:
            # Handle constant values
            normalized = pd.Series(0.5, index=original_series.index)
        else:
            normalized = (original_series - min_val) / (max_val - min_val)

        return {
            'normalized': normalized,
            'params': {'min': min_val, 'max': max_val}
        }

    def _robust_normalize(self, values: pd.Series, original_series: pd.Series, col_name: str) -> Dict:
        """Robust normalization using median and IQR."""
        median_val = values.median()
        q75, q25 = values.quantile([0.75, 0.25])
        iqr_val = q75 - q25

        if iqr_val == 0:
            # Handle constant values
            normalized = pd.Series(0.5, index=original_series.index)
        else:
            normalized = (original_series - median_val) / iqr_val

        # Clip outliers if configured
        if self.config.clip_outliers:
            normalized = np.clip(normalized, -self.config.outlier_threshold, self.config.outlier_threshold)

        return {
            'normalized': normalized,
            'params': {'median': median_val, 'iqr': iqr_val}
        }

    def _percentile_normalize(self, values: pd.Series, original_series: pd.Series, col_name: str) -> Dict:
        """Percentile-based normalization."""
        # Use rank-based approach for percentile normalization
        from scipy.stats import rankdata

        if len(values) == 0:
            normalized = pd.Series(0.5, index=original_series.index)
        else:
            # Convert to percentile ranks (0-1 scale)
            ranks = rankdata(values, method='average')
            normalized = (ranks - 1) / (len(values) - 1)

        return {
            'normalized': normalized,
            'params': {'percentile_based': True}
        }

    def _scale_to_risk_range(self, data: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """Scale normalized values to 0-100 risk range."""
        scaled_data = data.copy()

        for col in columns:
            if col in scaled_data.columns:
                # Convert to 0-100 scale, handling negative values appropriately
                values = scaled_data[col]

                # For risk scoring, we want higher anomalies (more negative for drought indicators)
                # to result in higher risk scores. This depends on the specific indicator.
                # For now, we'll use a symmetric scaling approach.
                abs_max = max(abs(values.min()), abs(values.max()))

                if abs_max > 0:
                    # Scale to -50 to +50 range first
                    scaled = values * (50 / abs_max)
                    # Then shift to 0-100 range
                    scaled = scaled + 50
                    # Clip to ensure 0-100 bounds
                    scaled = np.clip(scaled, 0, 100)
                else:
                    scaled = pd.Series(50, index=values.index)  # Neutral score for constant values

                scaled_data[col] = scaled

        return scaled_data

    def _get_missing_info(self, data: pd.DataFrame, columns: List[str]) -> Dict[str, int]:
        """Get missing data information for each column."""
        missing_info = {}

        for col in columns:
            if col in data.columns:
                missing_info[col] = int(data[col].isna().sum())

        return missing_info

    def detect_outliers(self, data: pd.DataFrame, columns: Optional[List[str]] = None,
                       method: str = 'iqr') -> Dict[str, List[int]]:
        """
        Detect outliers in anomaly data.

        Args:
            data: DataFrame with anomaly values
            columns: Columns to check (if None, use all numeric columns)
            method: Outlier detection method ('iqr', 'z_score', 'isolation_forest')

        Returns:
            Dictionary mapping column names to lists of outlier indices
        """
        if columns is None:
            columns = [col for col in data.columns if data[col].dtype in ['float64', 'int64']]

        outliers = {}

        for col in columns:
            if col not in data.columns:
                continue

            values = data[col].dropna()
            if len(values) == 0:
                continue

            outlier_indices = []

            if method == 'iqr':
                Q1 = values.quantile(0.25)
                Q3 = values.quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR

                outlier_mask = (values < lower_bound) | (values > upper_bound)
                outlier_indices = values[outlier_mask].index.tolist()

            elif method == 'z_score':
                z_scores = np.abs(stats.zscore(values))
                outlier_indices = values[z_scores > self.config.outlier_threshold].index.tolist()

            outliers[col] = outlier_indices

        return outliers

    def get_normalization_summary(self) -> Dict:
        """Get summary of normalization parameters and statistics."""
        return {
            'method': self.config.method,
            'clip_outliers': self.config.clip_outliers,
            'outlier_threshold': self.config.outlier_threshold,
            'missing_data_strategy': self.config.handle_missing,
            'fitted_parameters': self._fitted_params
        }