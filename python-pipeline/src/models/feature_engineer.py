"""
Feature Engineer for Groundwater Downscaling

This module provides comprehensive feature engineering capabilities for environmental predictors
used in groundwater prediction models, including temporal, spatial, and statistical features.
"""

import logging
import warnings
from typing import Dict, List, Tuple, Optional, Union, Any
from datetime import datetime, timedelta
import json

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler
from sklearn.feature_selection import mutual_info_regression, f_regression
from sklearn.decomposition import PCA
import geopandas as gpd
from scipy import stats
from scipy.spatial.distance import cdist
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from ..utils.geospatial_utils import GeospatialUtils


class FeatureEngineer:
    """
    Comprehensive feature engineering for groundwater prediction.

    Features:
    - Temporal lag and rolling statistics
    - Spatial features and neighbor analysis
    - Statistical transformations and interactions
    - Domain-specific environmental features
    - Feature selection and dimensionality reduction
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize feature engineer.

        Args:
            config: Feature engineering configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('FeatureEngineer')
        self.storage_manager = StorageManager()
        self.geospatial_utils = GeospatialUtils()

        # Feature engineering configuration
        self.lag_periods = self.config.ml.features.lag_features.periods
        self.rolling_windows = self.config.ml.features.rolling_features.windows
        self.spatial_neighbors = self.config.ml.features.spatial_features.neighbors
        self.spatial_radius = self.config.ml.features.spatial_features.radius

        # Feature storage
        self.feature_metadata = {}
        self.scalers = {}

        self.logger.info("FeatureEngineer initialized with configuration")

    def create_temporal_features(
        self,
        df: pd.DataFrame,
        date_column: str = 'date',
        feature_columns: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        Create temporal lag and rolling features.

        Args:
            df: Input dataframe with time series data
            date_column: Name of date column
            feature_columns: Columns to create temporal features for (all numeric if None)

        Returns:
            DataFrame with temporal features added
        """
        self.logger.info("Creating temporal features...")

        # Ensure date column is datetime
        if not pd.api.types.is_datetime64_any_dtype(df[date_column]):
            df[date_column] = pd.to_datetime(df[date_column])

        # Sort by date
        df = df.sort_values(date_column).copy()

        # Identify feature columns
        if feature_columns is None:
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        # Remove date column from features
        feature_columns = [col for col in feature_columns if col != date_column]

        df_features = df.copy()

        # Create lag features
        for col in feature_columns:
            for lag in self.lag_periods:
                lag_col = f"{col}_lag_{lag}"
                df_features[lag_col] = df[col].shift(lag)

        # Create rolling statistics
        for col in feature_columns:
            for window in self.rolling_windows:
                # Rolling mean
                df_features[f"{col}_rolling_mean_{window}"] = df[col].rolling(
                    window=window, min_periods=1
                ).mean()

                # Rolling standard deviation
                df_features[f"{col}_rolling_std_{window}"] = df[col].rolling(
                    window=window, min_periods=1
                ).std()

                # Rolling min/max
                df_features[f"{col}_rolling_min_{window}"] = df[col].rolling(
                    window=window, min_periods=1
                ).min()

                df_features[f"{col}_rolling_max_{window}"] = df[col].rolling(
                    window=window, min_periods=1
                ).max()

        # Create seasonal features
        df_features = self._create_seasonal_features(df_features, date_column)

        # Create trend features
        df_features = self._create_trend_features(df_features, feature_columns)

        self.logger.info(f"Created {len(df_features.columns) - len(df.columns)} temporal features")

        return df_features

    def create_spatial_features(
        self,
        df: pd.DataFrame,
        geometry_column: str = 'geometry',
        taluka_column: str = 'taluka_name',
        feature_columns: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        Create spatial features including neighbor statistics.

        Args:
            df: Input dataframe with spatial data
            geometry_column: Name of geometry column
            taluka_column: Name of taluka identifier column
            feature_columns: Columns to create spatial features for

        Returns:
            DataFrame with spatial features added
        """
        self.logger.info("Creating spatial features...")

        if feature_columns is None:
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        df_features = df.copy()

        # Create neighbor-based features
        df_features = self._create_neighbor_features(
            df_features, geometry_column, taluka_column, feature_columns
        )

        # Create spatial statistics
        df_features = self._create_spatial_statistics(
            df_features, geometry_column, feature_columns
        )

        # Create distance-based features
        df_features = self._create_distance_features(
            df_features, geometry_column, feature_columns
        )

        self.logger.info(f"Created {len(df_features.columns) - len(df.columns)} spatial features")

        return df_features

    def create_environmental_features(
        self,
        df: pd.DataFrame,
        rainfall_col: str = 'rainfall',
        ndvi_col: str = 'ndvi',
        soil_moisture_col: str = 'soil_moisture',
        temperature_col: str = 'temperature'
    ) -> pd.DataFrame:
        """
        Create domain-specific environmental features.

        Args:
            df: Input dataframe with environmental data
            rainfall_col: Rainfall column name
            ndvi_col: NDVI column name
            soil_moisture_col: Soil moisture column name
            temperature_col: Temperature column name

        Returns:
            DataFrame with environmental features added
        """
        self.logger.info("Creating environmental features...")

        df_features = df.copy()

        # Water balance features
        if rainfall_col in df.columns and soil_moisture_col in df.columns:
            df_features['water_balance'] = df[rainfall_col] - df[soil_moisture_col]
            df_features['water_balance_ratio'] = df[rainfall_col] / (df[soil_moisture_col] + 1e-8)

        # Vegetation stress indicators
        if ndvi_col in df.columns:
            df_features['ndvi_anomaly'] = df[ndvi_col] - df[ndvi_col].rolling(window=12, min_periods=1).mean()
            df_features['vegetation_stress'] = (df[ndvi_col] < 0.2).astype(int)

        # Drought indicators
        if rainfall_col in df.columns:
            df_features['drought_index'] = self._calculate_drought_index(df[rainfall_col])
            df_features['consecutive_dry_days'] = self._calculate_dry_spell_length(df[rainfall_col])

        # Soil moisture dynamics
        if soil_moisture_col in df.columns:
            df_features['soil_moisture_change'] = df[soil_moisture_col].diff()
            df_features['soil_moisture_trend'] = df[soil_moisture_col].rolling(window=6, min_periods=1).apply(
                lambda x: stats.linregress(range(len(x)), x)[0] if len(x) > 1 else 0
            )

        # Temperature-vegetation interactions
        if temperature_col in df.columns and ndvi_col in df.columns:
            df_features['temp_ndvi_interaction'] = df[temperature_col] * df[ndvi_col]

        # Cumulative features
        df_features = self._create_cumulative_features(df_features, [rainfall_col, soil_moisture_col])

        self.logger.info(f"Created {len(df_features.columns) - len(df.columns)} environmental features")

        return df_features

    def create_statistical_features(
        self,
        df: pd.DataFrame,
        feature_columns: Optional[List[str]] = None
    ) -> pd.DataFrame:
        """
        Create statistical transformations and interactions.

        Args:
            df: Input dataframe
            feature_columns: Columns to create statistical features for

        Returns:
            DataFrame with statistical features added
        """
        self.logger.info("Creating statistical features...")

        if feature_columns is None:
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        df_features = df.copy()

        # Polynomial features (degree 2)
        df_features = self._create_polynomial_features(df_features, feature_columns, degree=2)

        # Statistical transformations
        for col in feature_columns:
            if col in df_features.columns:
                # Log transformation (for positive values)
                if (df_features[col] > 0).all():
                    df_features[f"{col}_log"] = np.log1p(df_features[col])

                # Square root transformation
                if (df_features[col] >= 0).all():
                    df_features[f"{col}_sqrt"] = np.sqrt(df_features[col])

                # Z-score normalization
                col_mean = df_features[col].mean()
                col_std = df_features[col].std()
                if col_std > 0:
                    df_features[f"{col}_zscore"] = (df_features[col] - col_mean) / col_std

        # Interaction features between highly correlated variables
        df_features = self._create_interaction_features(df_features, feature_columns)

        # Fourier transform features for periodic patterns
        df_features = self._create_fourier_features(df_features, feature_columns)

        self.logger.info(f"Created {len(df_features.columns) - len(df.columns)} statistical features")

        return df_features

    def select_features(
        self,
        df: pd.DataFrame,
        target_column: str,
        method: str = 'mutual_information',
        k: Optional[int] = None
    ) -> Tuple[pd.DataFrame, List[str]]:
        """
        Select most important features for modeling.

        Args:
            df: Input dataframe with features
            target_column: Target variable column name
            method: Feature selection method ('mutual_information', 'f_regression', 'combined')
            k: Number of top features to select (None for automatic)

        Returns:
            Tuple of (selected_features_dataframe, selected_feature_names)
        """
        self.logger.info(f"Selecting features using {method}...")

        # Separate features and target
        feature_cols = [col for col in df.columns if col != target_column]
        X = df[feature_cols]
        y = df[target_column]

        # Remove features with too many missing values
        missing_threshold = 0.3
        valid_features = []
        for col in feature_cols:
            missing_ratio = X[col].isnull().sum() / len(X)
            if missing_ratio < missing_threshold:
                valid_features.append(col)

        X_clean = X[valid_features]
        self.logger.info(f"Removed {len(feature_cols) - len(valid_features)} features with >{missing_threshold*100}% missing values")

        # Feature selection based on method
        if method == 'mutual_information':
            selected_features = self._select_by_mutual_information(X_clean, y, k)
        elif method == 'f_regression':
            selected_features = self._select_by_f_regression(X_clean, y, k)
        elif method == 'combined':
            selected_features = self._select_by_combined_method(X_clean, y, k)
        else:
            raise ValueError(f"Unknown feature selection method: {method}")

        # Create dataframe with selected features
        X_selected = X_clean[selected_features]

        # Store feature selection metadata
        self.feature_metadata['selection'] = {
            'method': method,
            'original_features': len(feature_cols),
            'selected_features': len(selected_features),
            'selection_ratio': len(selected_features) / len(feature_cols),
            'selected_feature_names': selected_features
        }

        self.logger.info(f"Selected {len(selected_features)} features from {len(feature_cols)}")

        return X_selected, selected_features

    def scale_features(
        self,
        df: pd.DataFrame,
        method: str = 'standard',
        feature_columns: Optional[List[str]] = None
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Scale features using specified method.

        Args:
            df: Input dataframe
            method: Scaling method ('standard', 'minmax', 'robust')
            feature_columns: Columns to scale (all numeric if None)

        Returns:
            Tuple of (scaled_dataframe, scaling_metadata)
        """
        self.logger.info(f"Scaling features using {method}...")

        if feature_columns is None:
            feature_columns = df.select_dtypes(include=[np.number]).columns.tolist()

        df_scaled = df.copy()

        # Choose scaler
        if method == 'standard':
            scaler = StandardScaler()
        elif method == 'minmax':
            scaler = MinMaxScaler()
        elif method == 'robust':
            scaler = RobustScaler()
        else:
            raise ValueError(f"Unknown scaling method: {method}")

        # Fit and transform
        scaled_data = scaler.fit_transform(df[feature_columns])
        df_scaled[feature_columns] = scaled_data

        # Store scaling metadata
        scaling_metadata = {
            'method': method,
            'scaler': scaler,
            'feature_columns': feature_columns,
            'scaling_stats': {
                col: {
                    'mean': df[col].mean(),
                    'std': df[col].std(),
                    'min': df[col].min(),
                    'max': df[col].max()
                } for col in feature_columns
            }
        }

        self.scalers[method] = scaling_metadata

        return df_scaled, scaling_metadata

    def _create_seasonal_features(self, df: pd.DataFrame, date_column: str) -> pd.DataFrame:
        """Create seasonal and cyclical features."""
        df_features = df.copy()

        # Month of year (cyclical)
        df_features['month_sin'] = np.sin(2 * np.pi * df_features[date_column].dt.month / 12)
        df_features['month_cos'] = np.cos(2 * np.pi * df_features[date_column].dt.month / 12)

        # Quarter of year
        df_features['quarter_sin'] = np.sin(2 * np.pi * df_features[date_column].dt.quarter / 4)
        df_features['quarter_cos'] = np.cos(2 * np.pi * df_features[date_column].dt.quarter / 4)

        # Day of year (cyclical)
        df_features['doy_sin'] = np.sin(2 * np.pi * df_features[date_column].dt.dayofyear / 365.25)
        df_features['doy_cos'] = np.cos(2 * np.pi * df_features[date_column].dt.dayofyear / 365.25)

        # Season indicators
        df_features['is_monsoon'] = df_features[date_column].dt.month.isin([6, 7, 8, 9]).astype(int)
        df_features['is_winter'] = df_features[date_column].dt.month.isin([12, 1, 2]).astype(int)
        df_features['is_summer'] = df_features[date_column].dt.month.isin([3, 4, 5]).astype(int)

        return df_features

    def _create_trend_features(self, df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
        """Create trend features using linear regression."""
        df_features = df.copy()

        for col in feature_columns:
            if col in df_features.columns:
                # Linear trend over expanding window
                df_features[f"{col}_trend"] = df_features[col].expanding().apply(
                    lambda x: stats.linregress(range(len(x)), x)[0] if len(x) > 1 else 0,
                    raw=False
                )

                # Detrended series
                df_features[f"{col}_detrended"] = df_features[col] - df_features[f"{col}_trend"]

        return df_features

    def _create_neighbor_features(
        self,
        df: pd.DataFrame,
        geometry_column: str,
        taluka_column: str,
        feature_columns: List[str]
    ) -> pd.DataFrame:
        """Create features based on neighboring talukas."""
        df_features = df.copy()

        # Calculate spatial distances between talukas
        centroids = df_features[geometry_column].centroid
        distances = cdist(
            np.array([(p.x, p.y) for p in centroids]),
            np.array([(p.x, p.y) for p in centroids])
        )

        # For each taluka, find nearest neighbors
        for i, row in df_features.iterrows():
            taluka_name = row[taluka_column]
            taluka_distances = distances[i]

            # Find indices of nearest neighbors (excluding self)
            neighbor_indices = np.argsort(taluka_distances)[1:self.spatial_neighbors + 1]

            for col in feature_columns:
                if col in df.columns:
                    # Mean of neighboring values
                    neighbor_values = df_features.iloc[neighbor_indices][col].mean()
                    df_features.loc[i, f"{col}_neighbor_mean"] = neighbor_values

                    # Standard deviation of neighboring values
                    neighbor_std = df_features.iloc[neighbor_indices][col].std()
                    df_features.loc[i, f"{col}_neighbor_std"] = neighbor_std

                    # Difference from neighbors
                    df_features.loc[i, f"{col}_diff_from_neighbors"] = row[col] - neighbor_values

        return df_features

    def _create_spatial_statistics(
        self,
        df: pd.DataFrame,
        geometry_column: str,
        feature_columns: List[str]
    ) -> pd.DataFrame:
        """Create spatial statistical features."""
        df_features = df.copy()

        # Create spatial grid features if coordinates are available
        if geometry_column in df.columns:
            # Extract coordinates
            coords = np.array([(p.x, p.y) for p in df_features[geometry_column]])

            for col in feature_columns:
                if col in df.columns:
                    # Spatial autocorrelation (simplified)
                    from sklearn.neighbors import NearestNeighbors
                    nn = NearestNeighbors(n_neighbors=min(8, len(df_features)))
                    nn.fit(coords)
                    distances, indices = nn.kneighbors(coords)

                    # Local spatial autocorrelation
                    local_moran = []
                    for i in range(len(df_features)):
                        neighbors = indices[i][1:]
                        neighbor_values = df_features.iloc[neighbors][col]
                        center_value = df_features.iloc[i][col]

                        # Simplified Moran's I calculation
                        if len(neighbors) > 0:
                            moran = np.corrcoef([center_value] + neighbor_values.tolist())[0, 1]
                            local_moran.append(moran)
                        else:
                            local_moran.append(0)

                    df_features[f"{col}_spatial_autocorr"] = local_moran

        return df_features

    def _create_distance_features(
        self,
        df: pd.DataFrame,
        geometry_column: str,
        feature_columns: List[str]
    ) -> pd.DataFrame:
        """Create distance-based features."""
        df_features = df.copy()

        if geometry_column in df.columns:
            # Calculate distance to nearest water body, major city, etc.
            # This would require additional geospatial data
            # For now, create simplified distance features

            coords = np.array([(p.x, p.y) for p in df_features[geometry_column]])

            # Distance to centroid (simplified)
            centroid = coords.mean(axis=0)
            distances_to_centroid = np.linalg.norm(coords - centroid, axis=1)

            for col in feature_columns:
                if col in df.columns:
                    # Distance-weighted features
                    df_features[f"{col}_dist_weighted"] = df_features[col] / (distances_to_centroid + 1)

        return df_features

    def _calculate_drought_index(self, rainfall_series: pd.Series) -> pd.Series:
        """Calculate drought index based on rainfall."""
        # Standardized Precipitation Index (simplified)
        rolling_mean = rainfall_series.rolling(window=3, min_periods=1).mean()
        rolling_std = rainfall_series.rolling(window=3, min_periods=1).std()

        # Avoid division by zero
        spi = (rainfall_series - rolling_mean) / (rolling_std + 1e-8)

        return spi

    def _calculate_dry_spell_length(self, rainfall_series: pd.Series) -> pd.Series:
        """Calculate length of consecutive dry days."""
        dry_spell = (rainfall_series < 2.5).astype(int)  # < 2.5mm is considered dry

        # Calculate consecutive dry days
        consecutive_dry = []
        current_streak = 0

        for is_dry in dry_spell:
            if is_dry:
                current_streak += 1
            else:
                current_streak = 0
            consecutive_dry.append(current_streak)

        return pd.Series(consecutive_dry, index=rainfall_series.index)

    def _create_cumulative_features(self, df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """Create cumulative features."""
        df_features = df.copy()

        for col in columns:
            if col in df.columns:
                # Cumulative sum over different windows
                for window in [3, 6, 12]:
                    df_features[f"{col}_cumsum_{window}m"] = df[col].rolling(
                        window=window, min_periods=1
                    ).sum()

                # Year-to-date cumulative (assuming monthly data)
                df_features[f"{col}_ytd_cumsum"] = df[col].expanding().sum()

        return df_features

    def _create_polynomial_features(self, df: pd.DataFrame, columns: List[str], degree: int = 2) -> pd.DataFrame:
        """Create polynomial features."""
        df_features = df.copy()

        for col in columns:
            if col in df.columns:
                for d in range(2, degree + 1):
                    df_features[f"{col}_pow_{d}"] = df[col] ** d

        return df_features

    def _create_interaction_features(self, df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """Create interaction features between correlated variables."""
        df_features = df.copy()

        # Calculate correlation matrix
        corr_matrix = df[columns].corr().abs()

        # Find highly correlated pairs
        correlated_pairs = []
        for i in range(len(columns)):
            for j in range(i + 1, len(columns)):
                if corr_matrix.iloc[i, j] > 0.7:  # High correlation threshold
                    correlated_pairs.append((columns[i], columns[j]))

        # Create interaction features
        for col1, col2 in correlated_pairs[:10]:  # Limit to top 10 pairs
            df_features[f"{col1}_{col2}_interaction"] = df[col1] * df[col2]
            df_features[f"{col1}_{col2}_ratio"] = df[col1] / (df[col2] + 1e-8)

        return df_features

    def _create_fourier_features(self, df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
        """Create Fourier transform features for periodic patterns."""
        df_features = df.copy()

        # Assuming monthly data, look for annual patterns
        for col in columns:
            if col in df.columns and len(df) >= 24:  # Need at least 2 years of data
                try:
                    # Simple Fourier transform (first few components)
                    series = df[col].fillna(df[col].mean())
                    fft = np.fft.fft(series)
                    fft_freq = np.fft.fftfreq(len(series))

                    # Get top frequency components (excluding DC component)
                    magnitude = np.abs(fft[1:len(fft)//2])
                    top_indices = np.argsort(magnitude)[-3:] + 1  # Top 3 components

                    for i, idx in enumerate(top_indices):
                        df_features[f"{col}_fft_{i+1}"] = np.real(fft[idx])

                except Exception as e:
                    self.logger.warning(f"Could not create Fourier features for {col}: {e}")

        return df_features

    def _select_by_mutual_information(self, X: pd.DataFrame, y: pd.Series, k: Optional[int]) -> List[str]:
        """Select features using mutual information."""
        # Handle missing values
        X_clean = X.fillna(X.mean())

        # Calculate mutual information scores
        mi_scores = mutual_info_regression(X_clean, y, random_state=42)

        # Create feature-score pairs
        feature_scores = list(zip(X_clean.columns, mi_scores))

        # Sort by score (descending)
        feature_scores.sort(key=lambda x: x[1], reverse=True)

        # Select top k features
        if k is None:
            # Automatic selection: features with MI > threshold
            threshold = np.percentile(mi_scores, 75)  # Top 25%
            selected = [feat for feat, score in feature_scores if score > threshold]
        else:
            selected = [feat for feat, _ in feature_scores[:k]]

        return selected

    def _select_by_f_regression(self, X: pd.DataFrame, y: pd.Series, k: Optional[int]) -> List[str]:
        """Select features using F-regression."""
        # Handle missing values
        X_clean = X.fillna(X.mean())

        # Calculate F-scores and p-values
        f_scores, p_values = f_regression(X_clean, y)

        # Create feature-score pairs
        feature_scores = list(zip(X_clean.columns, f_scores))

        # Sort by F-score (descending)
        feature_scores.sort(key=lambda x: x[1], reverse=True)

        # Select top k features
        if k is None:
            # Automatic selection: features with p-value < 0.05
            selected = [feat for feat, (_, p_val) in zip(X_clean.columns, zip(f_scores, p_values)) if p_val < 0.05]
        else:
            selected = [feat for feat, _ in feature_scores[:k]]

        return selected

    def _select_by_combined_method(self, X: pd.DataFrame, y: pd.Series, k: Optional[int]) -> List[str]:
        """Select features using combined mutual information and F-regression."""
        # Get features from both methods
        mi_features = set(self._select_by_mutual_information(X, y, k=None))
        f_features = set(self._select_by_f_regression(X, y, k=None))

        # Combine and rank features
        combined_features = list(mi_features.union(f_features))

        if not combined_features:
            return X.columns.tolist()

        # Create combined scores (simple average ranking)
        feature_scores = []
        for feat in combined_features:
            mi_score = 0
            f_score = 0

            # Find MI score
            if feat in X.columns:
                X_clean = X.fillna(X.mean())
                mi_scores = mutual_info_regression(X_clean, y, random_state=42)
                mi_dict = dict(zip(X_clean.columns, mi_scores))
                mi_score = mi_dict.get(feat, 0)

                # Find F score
                f_scores, _ = f_regression(X_clean, y)
                f_dict = dict(zip(X_clean.columns, f_scores))
                f_score = f_dict.get(feat, 0)

            # Combined score (weighted average)
            combined_score = 0.6 * mi_score + 0.4 * f_score
            feature_scores.append((feat, combined_score))

        # Sort by combined score
        feature_scores.sort(key=lambda x: x[1], reverse=True)

        # Select top k features
        if k is None:
            k = min(len(feature_scores) // 2, 50)  # Select top 50% or 50 features

        selected = [feat for feat, _ in feature_scores[:k]]

        return selected

    def save_feature_metadata(self, filepath: str) -> None:
        """Save feature engineering metadata to file."""
        metadata = {
            'created_at': datetime.now().isoformat(),
            'feature_metadata': self.feature_metadata,
            'scalers': {k: str(v) for k, v in self.scalers.items()},
            'config': {
                'lag_periods': self.lag_periods,
                'rolling_windows': self.rolling_windows,
                'spatial_neighbors': self.spatial_neighbors,
                'spatial_radius': self.spatial_radius
            }
        }

        with open(filepath, 'w') as f:
            json.dump(metadata, f, indent=2, default=str)

        self.logger.info(f"Feature metadata saved to {filepath}")

    def load_feature_metadata(self, filepath: str) -> None:
        """Load feature engineering metadata from file."""
        with open(filepath, 'r') as f:
            metadata = json.load(f)

        self.feature_metadata = metadata.get('feature_metadata', {})
        self.logger.info(f"Feature metadata loaded from {filepath}")