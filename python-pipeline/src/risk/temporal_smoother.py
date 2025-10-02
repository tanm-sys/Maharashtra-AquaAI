"""
Temporal Smoother for Farmer Risk Index (FRI) computation.

This module implements temporal smoothing techniques including rolling averages,
seasonal decomposition, and gap filling for stable FRI calculations.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
from scipy import stats
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.holtwinters import ExponentialSmoothing
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings('ignore')

@dataclass
class SmoothingConfig:
    """Configuration for temporal smoothing."""
    rolling_window: int = 3  # 3-month rolling window
    seasonal_periods: int = 12  # Monthly seasonality
    trend_method: str = 'rolling'  # 'rolling', 'exponential', 'decomposition'
    outlier_detection_method: str = 'iqr'  # 'iqr', 'z_score', 'isolation_forest'
    outlier_threshold: float = 1.5
    gap_filling_method: str = 'interpolation'  # 'interpolation', 'forward_fill', 'mean'
    min_periods: int = 1
    center_rolling: bool = True

@dataclass
class SmoothingResult:
    """Result container for temporal smoothing operations."""
    smoothed_data: pd.DataFrame
    trend_component: pd.DataFrame
    seasonal_component: pd.DataFrame
    residual_component: pd.DataFrame
    outlier_mask: pd.DataFrame
    gap_info: Dict[str, int]

class TemporalSmoother:
    """
    Temporal smoother for FRI time series data.

    Implements various smoothing techniques to provide stable risk assessments
    while preserving important temporal patterns and trends.
    """

    def __init__(self, config: Optional[SmoothingConfig] = None):
        """
        Initialize the Temporal Smoother.

        Args:
            config: Smoothing configuration parameters
        """
        self.config = config or SmoothingConfig()
        self.logger = logging.getLogger(__name__)
        self._fitted_models = {}

    def smooth_time_series(self, data: pd.DataFrame,
                          temporal_col: str = 'date',
                          value_cols: Optional[List[str]] = None,
                          groupby_cols: Optional[List[str]] = None) -> SmoothingResult:
        """
        Apply temporal smoothing to time series data.

        Args:
            data: DataFrame with time series data
            temporal_col: Name of temporal column (date/time)
            value_cols: Columns to smooth (if None, infer from data)
            groupby_cols: Columns to group by for separate smoothing

        Returns:
            SmoothingResult with smoothed data and components
        """
        self.logger.info(f"Applying temporal smoothing with {self.config.rolling_window}-month window")

        # Validate input data
        if data.empty:
            raise ValueError("Empty data provided for smoothing")

        if temporal_col not in data.columns:
            raise ValueError(f"Temporal column '{temporal_col}' not found in data")

        # Identify value columns if not specified
        if value_cols is None:
            value_cols = [col for col in data.columns
                         if col not in [temporal_col] + (groupby_cols or [])]

        if not value_cols:
            raise ValueError("No value columns identified for smoothing")

        # Ensure temporal column is datetime
        data = data.copy()
        data[temporal_col] = pd.to_datetime(data[temporal_col])

        # Sort by temporal column
        data = data.sort_values(temporal_col)

        # Apply smoothing
        if groupby_cols:
            smoothed_data = self._smooth_grouped_data(data, temporal_col, value_cols, groupby_cols)
        else:
            smoothed_data = self._smooth_ungrouped_data(data, temporal_col, value_cols)

        # Extract components if using decomposition
        if self.config.trend_method == 'decomposition':
            trend_data, seasonal_data, residual_data = self._decompose_time_series(
                smoothed_data, temporal_col, value_cols)
        else:
            trend_data = smoothed_data.copy()
            seasonal_data = pd.DataFrame(index=smoothed_data.index)
            residual_data = pd.DataFrame(index=smoothed_data.index)

        # Detect outliers in smoothed data
        outlier_mask = self._detect_temporal_outliers(smoothed_data, value_cols)

        # Get gap information
        gap_info = self._analyze_gaps(data, value_cols)

        return SmoothingResult(
            smoothed_data=smoothed_data,
            trend_component=trend_data,
            seasonal_component=seasonal_data,
            residual_component=residual_data,
            outlier_mask=outlier_mask,
            gap_info=gap_info
        )

    def _smooth_ungrouped_data(self, data: pd.DataFrame, temporal_col: str,
                              value_cols: List[str]) -> pd.DataFrame:
        """Apply smoothing to ungrouped data."""
        smoothed_data = data.copy()

        for col in value_cols:
            if col not in data.columns:
                continue

            if self.config.trend_method == 'rolling':
                smoothed_data[col] = self._apply_rolling_smooth(data[col])
            elif self.config.trend_method == 'exponential':
                smoothed_data[col] = self._apply_exponential_smooth(data[col])
            elif self.config.trend_method == 'decomposition':
                smoothed_data[col] = self._apply_decomposition_smooth(data, temporal_col, col)
            else:
                raise ValueError(f"Unknown trend method: {self.config.trend_method}")

        return smoothed_data

    def _smooth_grouped_data(self, data: pd.DataFrame, temporal_col: str,
                            value_cols: List[str], groupby_cols: List[str]) -> pd.DataFrame:
        """Apply smoothing to grouped data."""
        smoothed_data = data.copy()

        # Group and apply smoothing
        grouped = data.groupby(groupby_cols)

        for col in value_cols:
            if col not in data.columns:
                continue

            smoothed_values = []
            for group_keys, group_data in grouped:
                if self.config.trend_method == 'rolling':
                    smoothed_col = self._apply_rolling_smooth(group_data[col])
                elif self.config.trend_method == 'exponential':
                    smoothed_col = self._apply_exponential_smooth(group_data[col])
                elif self.config.trend_method == 'decomposition':
                    smoothed_col = self._apply_decomposition_smooth(group_data, temporal_col, col)
                else:
                    raise ValueError(f"Unknown trend method: {self.config.trend_method}")

                smoothed_values.append(smoothed_col)

            # Concatenate results back
            if smoothed_values:
                smoothed_data[col] = pd.concat(smoothed_values)

        return smoothed_data

    def _apply_rolling_smooth(self, series: pd.Series) -> pd.Series:
        """Apply rolling window smoothing."""
        if len(series) < self.config.min_periods:
            return series

        # Rolling mean with specified window
        rolled = series.rolling(
            window=self.config.rolling_window,
            min_periods=self.config.min_periods,
            center=self.config.center_rolling
        ).mean()

        return rolled

    def _apply_exponential_smooth(self, series: pd.Series) -> pd.Series:
        """Apply exponential smoothing."""
        if len(series) < self.config.min_periods:
            return series

        try:
            # Simple exponential smoothing
            model = ExponentialSmoothing(series, trend=None, seasonal=None)
            fitted_model = model.fit()
            smoothed = fitted_model.fittedvalues

            return pd.Series(smoothed, index=series.index)
        except Exception as e:
            self.logger.warning(f"Exponential smoothing failed: {e}. Using rolling mean.")
            return self._apply_rolling_smooth(series)

    def _apply_decomposition_smooth(self, data: pd.DataFrame, temporal_col: str, col: str) -> pd.Series:
        """Apply seasonal decomposition smoothing."""
        if len(data) < 2 * self.config.seasonal_periods:
            self.logger.warning(f"Insufficient data for decomposition. Using rolling mean for {col}")
            return self._apply_rolling_smooth(data[col])

        try:
            # Perform seasonal decomposition
            series = data.set_index(temporal_col)[col]
            decomposition = seasonal_decompose(
                series,
                model='additive',
                period=self.config.seasonal_periods
            )

            # Use trend + seasonal components for smoothing
            smoothed = decomposition.trend + decomposition.seasonal

            # Fill any NaN values with original data
            smoothed = smoothed.fillna(series)

            return smoothed
        except Exception as e:
            self.logger.warning(f"Decomposition smoothing failed: {e}. Using rolling mean for {col}")
            return self._apply_rolling_smooth(data[col])

    def _detect_temporal_outliers(self, data: pd.DataFrame, value_cols: List[str]) -> pd.DataFrame:
        """Detect outliers in temporal data."""
        outlier_mask = pd.DataFrame(False, index=data.index, columns=value_cols)

        for col in value_cols:
            if col not in data.columns:
                continue

            series = data[col].dropna()
            if len(series) == 0:
                continue

            if self.config.outlier_detection_method == 'iqr':
                outlier_indices = self._detect_outliers_iqr(series)
            elif self.config.outlier_detection_method == 'z_score':
                outlier_indices = self._detect_outliers_zscore(series)
            else:
                self.logger.warning(f"Unknown outlier method: {self.config.outlier_detection_method}")
                continue

            outlier_mask.loc[outlier_indices, col] = True

        return outlier_mask

    def _detect_outliers_iqr(self, series: pd.Series) -> pd.Index:
        """Detect outliers using IQR method."""
        Q1 = series.quantile(0.25)
        Q3 = series.quantile(0.75)
        IQR = Q3 - Q1

        lower_bound = Q1 - self.config.outlier_threshold * IQR
        upper_bound = Q3 + self.config.outlier_threshold * IQR

        outliers = series[(series < lower_bound) | (series > upper_bound)]
        return outliers.index

    def _detect_outliers_zscore(self, series: pd.Series) -> pd.Index:
        """Detect outliers using Z-score method."""
        z_scores = np.abs(stats.zscore(series))
        outliers = series[z_scores > self.config.outlier_threshold]
        return outliers.index

    def _analyze_gaps(self, data: pd.DataFrame, value_cols: List[str]) -> Dict[str, int]:
        """Analyze gaps in temporal data."""
        gap_info = {}

        for col in value_cols:
            if col in data.columns:
                missing_count = data[col].isna().sum()
                gap_info[col] = int(missing_count)

        return gap_info

    def fill_temporal_gaps(self, data: pd.DataFrame, temporal_col: str = 'date',
                          value_cols: Optional[List[str]] = None,
                          groupby_cols: Optional[List[str]] = None) -> pd.DataFrame:
        """
        Fill gaps in temporal data using specified method.

        Args:
            data: DataFrame with temporal gaps
            temporal_col: Name of temporal column
            value_cols: Columns to fill (if None, infer from data)
            groupby_cols: Columns to group by for separate gap filling

        Returns:
            DataFrame with filled gaps
        """
        self.logger.info(f"Filling temporal gaps using {self.config.gap_filling_method}")

        if value_cols is None:
            value_cols = [col for col in data.columns if col != temporal_col]

        filled_data = data.copy()
        filled_data[temporal_col] = pd.to_datetime(filled_data[temporal_col])

        if groupby_cols:
            filled_data = self._fill_grouped_gaps(filled_data, temporal_col, value_cols, groupby_cols)
        else:
            filled_data = self._fill_ungrouped_gaps(filled_data, temporal_col, value_cols)

        return filled_data

    def _fill_ungrouped_gaps(self, data: pd.DataFrame, temporal_col: str,
                           value_cols: List[str]) -> pd.DataFrame:
        """Fill gaps in ungrouped data."""
        filled_data = data.copy()

        for col in value_cols:
            if col not in data.columns:
                continue

            if self.config.gap_filling_method == 'interpolation':
                filled_data[col] = self._interpolate_gaps(data[col])
            elif self.config.gap_filling_method == 'forward_fill':
                filled_data[col] = data[col].fillna(method='ffill')
            elif self.config.gap_filling_method == 'mean':
                filled_data[col] = data[col].fillna(data[col].mean())
            else:
                self.logger.warning(f"Unknown gap filling method: {self.config.gap_filling_method}")

        return filled_data

    def _fill_grouped_gaps(self, data: pd.DataFrame, temporal_col: str,
                          value_cols: List[str], groupby_cols: List[str]) -> pd.DataFrame:
        """Fill gaps in grouped data."""
        filled_data = data.copy()

        grouped = data.groupby(groupby_cols)

        for col in value_cols:
            if col not in data.columns:
                continue

            filled_values = []
            for group_keys, group_data in grouped:
                if self.config.gap_filling_method == 'interpolation':
                    filled_col = self._interpolate_gaps(group_data[col])
                elif self.config.gap_filling_method == 'forward_fill':
                    filled_col = group_data[col].fillna(method='ffill')
                elif self.config.gap_filling_method == 'mean':
                    filled_col = group_data[col].fillna(group_data[col].mean())
                else:
                    filled_col = group_data[col]

                filled_values.append(filled_col)

            if filled_values:
                filled_data[col] = pd.concat(filled_values)

        return filled_data

    def _interpolate_gaps(self, series: pd.Series) -> pd.Series:
        """Interpolate gaps in time series."""
        # Linear interpolation
        interpolated = series.interpolate(method='linear')

        # Fill remaining gaps at boundaries with mean
        if interpolated.isna().sum() > 0:
            interpolated = interpolated.fillna(series.mean())

        return interpolated

    def compute_temporal_stability(self, data: pd.DataFrame,
                                  value_cols: Optional[List[str]] = None) -> Dict[str, float]:
        """
        Compute temporal stability metrics for smoothed data.

        Args:
            data: DataFrame with time series data
            value_cols: Columns to analyze (if None, infer from data)

        Returns:
            Dictionary of stability metrics by column
        """
        if value_cols is None:
            value_cols = [col for col in data.columns if data[col].dtype in ['float64', 'int64']]

        stability_metrics = {}

        for col in value_cols:
            if col not in data.columns:
                continue

            series = data[col].dropna()
            if len(series) < 3:
                stability_metrics[col] = 0.0
                continue

            # Calculate coefficient of variation
            cv = series.std() / series.mean() if series.mean() != 0 else float('inf')

            # Calculate autocorrelation (lag-1)
            autocorr = series.autocorr(lag=1) if len(series) > 1 else 0

            # Calculate trend stability (how much values change over time)
            first_half = series[:len(series)//2]
            second_half = series[len(series)//2:]
            trend_stability = 1 - abs(first_half.mean() - second_half.mean()) / series.mean() \
                            if series.mean() != 0 else 1

            # Combine metrics into overall stability score
            stability = (autocorr + max(0, trend_stability)) / 2
            stability_metrics[col] = max(0, min(1, stability))

        return stability_metrics

    def get_smoothing_summary(self) -> Dict:
        """Get summary of smoothing configuration and statistics."""
        return {
            'rolling_window': self.config.rolling_window,
            'trend_method': self.config.trend_method,
            'seasonal_periods': self.config.seasonal_periods,
            'gap_filling_method': self.config.gap_filling_method,
            'outlier_detection_method': self.config.outlier_detection_method,
            'outlier_threshold': self.config.outlier_threshold,
            'fitted_models_count': len(self._fitted_models)
        }