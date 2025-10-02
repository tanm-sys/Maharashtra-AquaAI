"""
Data Preprocessing Module for Maharashtra Groundwater Monitoring Pipeline

This module handles missing data interpolation, temporal alignment, anomaly normalization,
standardization, and outlier detection and treatment for the pipeline.
"""

import pandas as pd
import geopandas as gpd
import numpy as np
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
from scipy import stats
from scipy.interpolate import interp1d
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
import warnings

from ..config.pipeline_config import get_config
from ..utils.geospatial_utils import GeospatialUtils


@dataclass
class PreprocessingResult:
    """Result of preprocessing operation."""

    operation: str
    original_shape: Tuple[int, int]
    processed_shape: Tuple[int, int]
    changes_made: Dict[str, Any]
    metadata: Dict[str, Any]


class MissingDataHandler:
    """Handle missing data using various strategies."""

    @staticmethod
    def interpolate_missing(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        method: str = 'linear',
        limit_direction: str = 'both',
        **kwargs
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Interpolate missing values in specified columns.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to interpolate (None for all numeric columns)
            method: Interpolation method ('linear', 'polynomial', 'spline', etc.)
            limit_direction: Direction for limiting interpolation
            **kwargs: Additional arguments for interpolation

        Returns:
            DataFrame with interpolated values
        """
        result = data.copy()

        if columns is None:
            # Auto-detect numeric columns
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        for col in columns:
            if col in result.columns:
                try:
                    if method == 'linear':
                        result[col] = result[col].interpolate(
                            method='linear',
                            limit_direction=limit_direction,
                            **kwargs
                        )
                    elif method == 'polynomial':
                        result[col] = result[col].interpolate(
                            method='polynomial',
                            order=kwargs.get('order', 3),
                            limit_direction=limit_direction,
                            **kwargs
                        )
                    elif method == 'spline':
                        result[col] = result[col].interpolate(
                            method='cubicspline',
                            limit_direction=limit_direction,
                            **kwargs
                        )
                    else:
                        result[col] = result[col].interpolate(
                            method=method,
                            limit_direction=limit_direction,
                            **kwargs
                        )
                except Exception as e:
                    logging.warning(f"Could not interpolate column {col}: {e}")

        return result

    @staticmethod
    def fill_missing_forward(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Fill missing values using forward fill.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to fill (None for all columns)
            limit: Maximum number of consecutive NaN to fill

        Returns:
            DataFrame with forward-filled values
        """
        result = data.copy()

        if columns is None:
            columns = data.columns

        for col in columns:
            if col in result.columns:
                result[col] = result[col].fillna(method='ffill', limit=limit)

        return result

    @staticmethod
    def fill_missing_backward(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        limit: Optional[int] = None
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Fill missing values using backward fill.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to fill (None for all columns)
            limit: Maximum number of consecutive NaN to fill

        Returns:
            DataFrame with backward-filled values
        """
        result = data.copy()

        if columns is None:
            columns = data.columns

        for col in columns:
            if col in result.columns:
                result[col] = result[col].fillna(method='bfill', limit=limit)

        return result

    @staticmethod
    def fill_with_seasonal_mean(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        time_column: str = 'date'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Fill missing values with seasonal means.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to fill (None for all numeric columns)
            time_column: Column containing datetime information

        Returns:
            DataFrame with seasonally-filled values
        """
        result = data.copy()

        if columns is None:
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        # Ensure time column is datetime
        if time_column in result.columns:
            result[time_column] = pd.to_datetime(result[time_column])

            for col in columns:
                if col in result.columns and col != time_column:
                    # Calculate seasonal means (by month)
                    seasonal_means = result.groupby(result[time_column].dt.month)[col].mean()

                    # Fill missing values with seasonal means
                    for month, mean_val in seasonal_means.items():
                        mask = (result[time_column].dt.month == month) & (result[col].isna())
                        result.loc[mask, col] = mean_val

        return result


class TemporalAligner:
    """Align temporal data across different datasets."""

    @staticmethod
    def align_to_regular_grid(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        time_column: str,
        frequency: str = 'M',
        method: str = 'interpolate'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Align data to regular temporal grid.

        Args:
            data: Input DataFrame or GeoDataFrame
            time_column: Column containing datetime information
            frequency: Frequency for regular grid ('D', 'M', 'Q', etc.)
            method: Method for filling gaps ('interpolate', 'forward_fill', etc.)

        Returns:
            DataFrame aligned to regular grid
        """
        if time_column not in data.columns:
            raise ValueError(f"Time column '{time_column}' not found in data")

        # Ensure time column is datetime
        data[time_column] = pd.to_datetime(data[time_column])

        # Create regular date range
        min_date = data[time_column].min()
        max_date = data[time_column].max()

        if frequency == 'M':
            # Monthly frequency - use end of month
            regular_dates = pd.date_range(
                start=min_date.replace(day=1),
                end=max_date,
                freq='M'
            )
        else:
            regular_dates = pd.date_range(
                start=min_date,
                end=max_date,
                freq=frequency
            )

        # Create result DataFrame with regular grid
        result_data = []

        for date in regular_dates:
            # Find closest original data point
            time_diff = abs(data[time_column] - date)
            closest_idx = time_diff.idxmin()

            row_data = data.loc[closest_idx].copy()
            row_data[time_column] = date
            result_data.append(row_data)

        result = pd.DataFrame(result_data).reset_index(drop=True)

        # Convert back to GeoDataFrame if input was geospatial
        if isinstance(data, gpd.GeoDataFrame):
            result = gpd.GeoDataFrame(result, geometry=data.geometry.name, crs=data.crs)

        return result

    @staticmethod
    def resample_temporal(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        time_column: str,
        frequency: str = 'M',
        aggregation: str = 'mean'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Resample temporal data to different frequency.

        Args:
            data: Input DataFrame or GeoDataFrame
            time_column: Column containing datetime information
            frequency: Target frequency ('D', 'M', 'Q', etc.)
            aggregation: Aggregation method for resampling

        Returns:
            Resampled DataFrame
        """
        if time_column not in data.columns:
            raise ValueError(f"Time column '{time_column}' not found in data")

        # Ensure time column is datetime and set as index
        data_copy = data.copy()
        data_copy[time_column] = pd.to_datetime(data_copy[time_column])
        data_copy = data_copy.set_index(time_column)

        # Resample and aggregate
        if aggregation == 'mean':
            resampled = data_copy.resample(frequency).mean()
        elif aggregation == 'sum':
            resampled = data_copy.resample(frequency).sum()
        elif aggregation == 'max':
            resampled = data_copy.resample(frequency).max()
        elif aggregation == 'min':
            resampled = data_copy.resample(frequency).min()
        elif aggregation == 'std':
            resampled = data_copy.resample(frequency).std()
        else:
            raise ValueError(f"Unknown aggregation method: {aggregation}")

        # Reset index
        resampled = resampled.reset_index()

        # Convert back to GeoDataFrame if input was geospatial
        if isinstance(data, gpd.GeoDataFrame):
            resampled = gpd.GeoDataFrame(resampled, geometry=data.geometry.name, crs=data.crs)

        return resampled


class AnomalyDetector:
    """Detect and handle anomalies in data."""

    @staticmethod
    def detect_outliers_iqr(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        multiplier: float = 1.5
    ) -> Dict[str, List[int]]:
        """
        Detect outliers using IQR method.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to check (None for all numeric columns)
            multiplier: IQR multiplier for outlier threshold

        Returns:
            Dictionary mapping column names to outlier indices
        """
        if columns is None:
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        outliers = {}

        for col in columns:
            if col in data.columns:
                values = data[col].dropna()

                if len(values) < 4:  # Need at least 4 values for IQR
                    continue

                Q1 = values.quantile(0.25)
                Q3 = values.quantile(0.75)
                IQR = Q3 - Q1

                lower_bound = Q1 - multiplier * IQR
                upper_bound = Q3 + multiplier * IQR

                outlier_mask = (values < lower_bound) | (values > upper_bound)
                outlier_indices = values[outlier_mask].index.tolist()

                if outlier_indices:
                    outliers[col] = outlier_indices

        return outliers

    @staticmethod
    def detect_outliers_zscore(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        threshold: float = 3.0
    ) -> Dict[str, List[int]]:
        """
        Detect outliers using Z-score method.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to check (None for all numeric columns)
            threshold: Z-score threshold for outliers

        Returns:
            Dictionary mapping column names to outlier indices
        """
        if columns is None:
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        outliers = {}

        for col in columns:
            if col in data.columns:
                values = data[col].dropna()

                if len(values) < 3:  # Need at least 3 values for Z-score
                    continue

                z_scores = np.abs(stats.zscore(values))
                outlier_mask = z_scores > threshold
                outlier_indices = values[outlier_mask].index.tolist()

                if outlier_indices:
                    outliers[col] = outlier_indices

        return outliers

    @staticmethod
    def remove_outliers(
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        outlier_indices: Dict[str, List[int]],
        method: str = 'drop'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Remove or handle outliers.

        Args:
            data: Input DataFrame or GeoDataFrame
            outlier_indices: Dictionary of outlier indices by column
            method: How to handle outliers ('drop', 'interpolate', 'median')

        Returns:
            DataFrame with outliers handled
        """
        result = data.copy()

        if method == 'drop':
            # Drop rows with any outlier
            all_outlier_indices = set()
            for indices in outlier_indices.values():
                all_outlier_indices.update(indices)

            result = result.drop(index=list(all_outlier_indices))

        elif method == 'interpolate':
            # Interpolate outlier values
            for col, indices in outlier_indices.items():
                if col in result.columns:
                    result.loc[indices, col] = np.nan
            result = MissingDataHandler.interpolate_missing(result)

        elif method == 'median':
            # Replace outliers with median
            for col, indices in outlier_indices.items():
                if col in result.columns:
                    median_val = result[col].median()
                    result.loc[indices, col] = median_val

        return result


class NormalizationHandler:
    """Handle data normalization and standardization."""

    def __init__(self):
        """Initialize normalization handler."""
        self.scalers = {}

    def standardize_data(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        method: str = 'standard'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Standardize/normalize data.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to standardize (None for all numeric columns)
            method: Standardization method ('standard', 'minmax', 'robust')

        Returns:
            Standardized DataFrame
        """
        if columns is None:
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        result = data.copy()
        numeric_data = result[columns]

        if method == 'standard':
            scaler = StandardScaler()
        elif method == 'minmax':
            scaler = MinMaxScaler()
        elif method == 'robust':
            scaler = RobustScaler()
        else:
            raise ValueError(f"Unknown standardization method: {method}")

        # Fit and transform
        scaled_data = scaler.fit_transform(numeric_data)
        result[columns] = scaled_data

        # Store scaler for later use
        self.scalers[method] = scaler

        return result

    def denormalize_data(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        columns: Optional[List[str]] = None,
        method: str = 'standard'
    ) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
        """
        Reverse standardization/normalization.

        Args:
            data: Input DataFrame or GeoDataFrame
            columns: Columns to denormalize (None for all numeric columns)
            method: Standardization method used

        Returns:
            Denormalized DataFrame
        """
        if method not in self.scalers:
            raise ValueError(f"No scaler found for method: {method}")

        if columns is None:
            columns = [col for col in data.columns if pd.api.types.is_numeric_dtype(data[col])]

        result = data.copy()
        scaler = self.scalers[method]

        # Reverse transform
        denormalized_data = scaler.inverse_transform(result[columns])
        result[columns] = denormalized_data

        return result


class DataPreprocessor:
    """
    Main data preprocessor class that coordinates all preprocessing operations.

    Handles missing data, temporal alignment, anomaly detection, and normalization.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the data preprocessor.

        Args:
            config: Configuration dictionary for preprocessing parameters
        """
        self.config = config or {}
        self.missing_handler = MissingDataHandler()
        self.temporal_aligner = TemporalAligner()
        self.anomaly_detector = AnomalyDetector()
        self.normalization_handler = NormalizationHandler()
        self.logger = logging.getLogger('DataPreprocessor')

    def preprocess_dataset(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        operations: Optional[List[str]] = None,
        **kwargs
    ) -> Tuple[Union[pd.DataFrame, gpd.GeoDataFrame], List[PreprocessingResult]]:
        """
        Apply preprocessing operations to dataset.

        Args:
            data: Input DataFrame or GeoDataFrame
            operations: List of operations to apply (None for all)
            **kwargs: Operation-specific parameters

        Returns:
            Tuple of (processed_data, preprocessing_results)
        """
        if operations is None:
            operations = [
                'handle_missing',
                'align_temporal',
                'detect_anomalies',
                'normalize'
            ]

        processed_data = data.copy()
        results = []
        original_shape = data.shape

        for operation in operations:
            try:
                if operation == 'handle_missing':
                    result = self._handle_missing_data(processed_data, **kwargs)
                    processed_data = result['data']
                    results.append(result['metadata'])

                elif operation == 'align_temporal':
                    result = self._align_temporal_data(processed_data, **kwargs)
                    processed_data = result['data']
                    results.append(result['metadata'])

                elif operation == 'detect_anomalies':
                    result = self._detect_and_handle_anomalies(processed_data, **kwargs)
                    processed_data = result['data']
                    results.append(result['metadata'])

                elif operation == 'normalize':
                    result = self._normalize_data(processed_data, **kwargs)
                    processed_data = result['data']
                    results.append(result['metadata'])

                else:
                    self.logger.warning(f"Unknown preprocessing operation: {operation}")

            except Exception as e:
                self.logger.error(f"Failed to apply operation {operation}: {e}")
                if not self.config.get('continue_on_error', False):
                    raise

        return processed_data, results

    def _handle_missing_data(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        **kwargs
    ) -> Dict[str, Any]:
        """Handle missing data in dataset."""
        original_shape = data.shape

        # Get missing data strategy from config or kwargs
        strategy = kwargs.get('missing_strategy', self.config.get('missing_strategy', 'interpolate'))

        if strategy == 'interpolate':
            processed_data = self.missing_handler.interpolate_missing(
                data,
                columns=kwargs.get('interpolate_columns'),
                method=kwargs.get('interpolation_method', 'linear')
            )
        elif strategy == 'forward_fill':
            processed_data = self.missing_handler.fill_missing_forward(
                data,
                columns=kwargs.get('fill_columns'),
                limit=kwargs.get('fill_limit')
            )
        elif strategy == 'backward_fill':
            processed_data = self.missing_handler.fill_missing_backward(
                data,
                columns=kwargs.get('fill_columns'),
                limit=kwargs.get('fill_limit')
            )
        elif strategy == 'seasonal_mean':
            processed_data = self.missing_handler.fill_with_seasonal_mean(
                data,
                columns=kwargs.get('seasonal_columns'),
                time_column=kwargs.get('time_column', 'date')
            )
        else:
            processed_data = data

        # Calculate changes
        missing_before = data.isna().sum().sum()
        missing_after = processed_data.isna().sum().sum()
        changes_made = {
            'missing_values_removed': missing_before - missing_after,
            'strategy_used': strategy
        }

        metadata = PreprocessingResult(
            operation='handle_missing',
            original_shape=original_shape,
            processed_shape=processed_data.shape,
            changes_made=changes_made,
            metadata={'strategy': strategy}
        )

        return {'data': processed_data, 'metadata': metadata}

    def _align_temporal_data(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        **kwargs
    ) -> Dict[str, Any]:
        """Align temporal data."""
        original_shape = data.shape

        time_column = kwargs.get('time_column', 'date')
        frequency = kwargs.get('frequency', 'M')
        method = kwargs.get('alignment_method', 'interpolate')

        if time_column in data.columns:
            if method == 'regular_grid':
                processed_data = self.temporal_aligner.align_to_regular_grid(
                    data, time_column, frequency
                )
            elif method == 'resample':
                processed_data = self.temporal_aligner.resample_temporal(
                    data, time_column, frequency,
                    aggregation=kwargs.get('aggregation', 'mean')
                )
            else:
                processed_data = data
        else:
            processed_data = data

        changes_made = {
            'temporal_alignment_applied': time_column in data.columns,
            'target_frequency': frequency if time_column in data.columns else None
        }

        metadata = PreprocessingResult(
            operation='align_temporal',
            original_shape=original_shape,
            processed_shape=processed_data.shape,
            changes_made=changes_made,
            metadata={'time_column': time_column, 'frequency': frequency}
        )

        return {'data': processed_data, 'metadata': metadata}

    def _detect_and_handle_anomalies(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        **kwargs
    ) -> Dict[str, Any]:
        """Detect and handle anomalies."""
        original_shape = data.shape

        # Detect outliers
        outlier_method = kwargs.get('outlier_method', 'iqr')
        if outlier_method == 'iqr':
            outliers = self.anomaly_detector.detect_outliers_iqr(
                data,
                columns=kwargs.get('outlier_columns'),
                multiplier=kwargs.get('outlier_multiplier', 1.5)
            )
        elif outlier_method == 'zscore':
            outliers = self.anomaly_detector.detect_outliers_zscore(
                data,
                columns=kwargs.get('outlier_columns'),
                threshold=kwargs.get('outlier_threshold', 3.0)
            )
        else:
            outliers = {}

        # Handle outliers
        outlier_handling = kwargs.get('outlier_handling', 'interpolate')
        if outliers:
            processed_data = self.anomaly_detector.remove_outliers(
                data, outliers, method=outlier_handling
            )
        else:
            processed_data = data

        changes_made = {
            'outliers_detected': sum(len(indices) for indices in outliers.values()),
            'outlier_columns': list(outliers.keys()),
            'handling_method': outlier_handling
        }

        metadata = PreprocessingResult(
            operation='detect_anomalies',
            original_shape=original_shape,
            processed_shape=processed_data.shape,
            changes_made=changes_made,
            metadata={'outliers': outliers, 'method': outlier_method}
        )

        return {'data': processed_data, 'metadata': metadata}

    def _normalize_data(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        **kwargs
    ) -> Dict[str, Any]:
        """Normalize/standardize data."""
        original_shape = data.shape

        normalization_method = kwargs.get('normalization_method', 'standard')
        columns = kwargs.get('normalization_columns')

        processed_data = self.normalization_handler.standardize_data(
            data, columns=columns, method=normalization_method
        )

        changes_made = {
            'normalization_applied': True,
            'method': normalization_method,
            'columns_normalized': columns or 'all_numeric'
        }

        metadata = PreprocessingResult(
            operation='normalize',
            original_shape=original_shape,
            processed_shape=processed_data.shape,
            changes_made=changes_made,
            metadata={'method': normalization_method}
        )

        return {'data': processed_data, 'metadata': metadata}


# Convenience functions
def preprocess_data(
    data: Union[pd.DataFrame, gpd.GeoDataFrame],
    **kwargs
) -> Tuple[Union[pd.DataFrame, gpd.GeoDataFrame], List[PreprocessingResult]]:
    """Convenience function to preprocess data with default settings."""
    preprocessor = DataPreprocessor()
    return preprocessor.preprocess_dataset(data, **kwargs)


def handle_missing_data(
    data: Union[pd.DataFrame, gpd.GeoDataFrame],
    strategy: str = 'interpolate',
    **kwargs
) -> Union[pd.DataFrame, gpd.GeoDataFrame]:
    """Convenience function to handle missing data."""
    handler = MissingDataHandler()

    if strategy == 'interpolate':
        return handler.interpolate_missing(data, **kwargs)
    elif strategy == 'forward_fill':
        return handler.fill_missing_forward(data, **kwargs)
    elif strategy == 'backward_fill':
        return handler.fill_missing_backward(data, **kwargs)
    elif strategy == 'seasonal_mean':
        return handler.fill_with_seasonal_mean(data, **kwargs)
    else:
        return data