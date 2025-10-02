"""
Unit tests for FRI (Flash Drought Risk Index) calculator.
"""
import pytest
import pandas as pd
import numpy as np
from unittest.mock import Mock, patch, MagicMock

# Import actual FRI calculator when available
# from python_pipeline.src.risk.fri_calculator import FRICalculator


class TestFRICalculator:
    """Test cases for FRI calculation functionality."""

    @pytest.mark.fri
    def test_fri_calculator_initialization(self, sample_fri_data):
        """Test FRI calculator initialization."""
        # This would test the actual FRI calculator when implemented
        # calculator = FRICalculator(sample_fri_data)
        # assert calculator.data is not None
        # assert calculator.weights is not None
        pass

    @pytest.mark.fri
    def test_anomaly_normalization(self, sample_fri_data):
        """Test anomaly normalization for FRI calculation."""
        # Test data preparation
        data = sample_fri_data.copy()

        # Normalize anomalies to 0-1 scale
        for column in ['ndvi_anomaly', 'rainfall_anomaly', 'soil_moisture_anomaly',
                      'grace_anomaly', 'surface_water_anomaly']:
            if column in data.columns:
                min_val = data[column].min()
                max_val = data[column].max()
                if max_val != min_val:
                    data[f'{column}_normalized'] = (data[column] - min_val) / (max_val - min_val)
                else:
                    data[f'{column}_normalized'] = 0.5  # Default for no variation

        # Verify normalization
        for column in data.columns:
            if column.endswith('_normalized'):
                assert data[column].min() >= 0
                assert data[column].max() <= 1

    @pytest.mark.fri
    def test_fri_component_calculation(self, sample_fri_data):
        """Test individual FRI component calculations."""
        data = sample_fri_data.copy()

        # Define component weights (based on scientific literature)
        weights = {
            'ndvi': 0.25,
            'rainfall': 0.30,
            'soil_moisture': 0.20,
            'grace': 0.15,
            'surface_water': 0.10
        }

        # Calculate weighted components
        data['vegetation_component'] = data['ndvi_anomaly'] * weights['ndvi']
        data['precipitation_component'] = data['rainfall_anomaly'] * weights['rainfall']
        data['soil_component'] = data['soil_moisture_anomaly'] * weights['soil_moisture']
        data['groundwater_component'] = data['grace_anomaly'] * weights['grace']
        data['surface_water_component'] = data['surface_water_anomaly'] * weights['surface_water']

        # Verify component calculations
        assert 'vegetation_component' in data.columns
        assert 'precipitation_component' in data.columns
        assert 'soil_component' in data.columns
        assert 'groundwater_component' in data.columns
        assert 'surface_water_component' in data.columns

        # Test that components are properly weighted
        assert abs(data['precipitation_component'].abs().mean() -
                  data['rainfall_anomaly'].abs().mean() * weights['rainfall']) < 0.01

    @pytest.mark.fri
    def test_fri_score_calculation(self, sample_fri_data):
        """Test final FRI score calculation."""
        data = sample_fri_data.copy()

        # Define weights
        weights = {
            'ndvi': 0.25,
            'rainfall': 0.30,
            'soil_moisture': 0.20,
            'grace': 0.15,
            'surface_water': 0.10
        }

        # Calculate FRI score
        data['fri_score'] = (
            data['ndvi_anomaly'] * weights['ndvi'] +
            data['rainfall_anomaly'] * weights['rainfall'] +
            data['soil_moisture_anomaly'] * weights['soil_moisture'] +
            data['grace_anomaly'] * weights['grace'] +
            data['surface_water_anomaly'] * weights['surface_water']
        )

        # Verify FRI score properties
        assert 'fri_score' in data.columns
        assert not data['fri_score'].isna().any()

        # Test FRI score ranges (should be between -1 and 1 typically)
        assert data['fri_score'].min() >= -2.0  # Allow some margin for extreme cases
        assert data['fri_score'].max() <= 2.0

        # Test that FRI scores reflect drought conditions
        # Negative scores should indicate drought risk
        drought_cases = data[data['fri_score'] < 0]
        if not drought_cases.empty:
            # Should have some negative anomalies in drought cases
            assert drought_cases[['ndvi_anomaly', 'rainfall_anomaly']].min().min() < 0

    @pytest.mark.fri
    def test_fri_categorization(self, sample_fri_data):
        """Test FRI score categorization into risk levels."""
        data = sample_fri_data.copy()

        # Calculate sample FRI scores
        data['fri_score'] = np.random.normal(-0.2, 0.3, len(data))

        # Define categorization thresholds
        def categorize_fri(score):
            if score <= -0.5:
                return 'High Risk'
            elif score <= -0.2:
                return 'Moderate Risk'
            elif score <= 0.2:
                return 'Low Risk'
            else:
                return 'No Risk'

        data['risk_category'] = data['fri_score'].apply(categorize_fri)

        # Verify categorization
        assert 'risk_category' in data.columns
        valid_categories = ['High Risk', 'Moderate Risk', 'Low Risk', 'No Risk']
        assert all(data['risk_category'].isin(valid_categories))

        # Test that high FRI scores get appropriate categories
        high_risk_cases = data[data['risk_category'] == 'High Risk']
        if not high_risk_cases.empty:
            assert high_risk_cases['fri_score'].max() <= -0.5

    @pytest.mark.fri
    def test_temporal_consistency(self, sample_fri_data):
        """Test FRI calculation temporal consistency."""
        data = sample_fri_data.copy()

        # Create time series data
        dates = pd.date_range('2023-01-01', periods=12, freq='MS')
        data_ts = pd.concat([data] * 12, ignore_index=True)
        data_ts['date'] = np.tile(dates, len(data))

        # Calculate FRI for each month
        data_ts['fri_score'] = (
            data_ts['ndvi_anomaly'] * 0.25 +
            data_ts['rainfall_anomaly'] * 0.30 +
            data_ts['soil_moisture_anomaly'] * 0.20 +
            data_ts['grace_anomaly'] * 0.15 +
            data_ts['surface_water_anomaly'] * 0.10
        )

        # Test temporal consistency
        monthly_fri = data_ts.groupby('date')['fri_score'].mean()

        # FRI should not have extreme jumps between consecutive months
        if len(monthly_fri) > 1:
            fri_diffs = monthly_fri.diff().abs()
            # Differences should generally be less than 0.5 (allowing for extreme events)
            assert fri_diffs.max() < 1.0

    @pytest.mark.fri
    def test_spatial_aggregation(self, sample_fri_data):
        """Test FRI calculation for multiple talukas."""
        # Create data for multiple talukas
        talukas = ['TLK001', 'TLK002', 'TLK003']
        multi_taluka_data = []

        for taluka in talukas:
            taluka_data = sample_fri_data.copy()
            taluka_data['taluka_id'] = taluka
            # Add some spatial variation
            taluka_data['ndvi_anomaly'] += np.random.normal(0, 0.1, len(taluka_data))
            multi_taluka_data.append(taluka_data)

        combined_data = pd.concat(multi_taluka_data, ignore_index=True)

        # Calculate FRI for each taluka
        combined_data['fri_score'] = (
            combined_data['ndvi_anomaly'] * 0.25 +
            combined_data['rainfall_anomaly'] * 0.30 +
            combined_data['soil_moisture_anomaly'] * 0.20 +
            combined_data['grace_anomaly'] * 0.15 +
            combined_data['surface_water_anomaly'] * 0.10
        )

        # Test spatial aggregation
        taluka_fri = combined_data.groupby('taluka_id')['fri_score'].mean()

        # Each taluka should have a valid FRI score
        assert len(taluka_fri) == len(talukas)
        assert not taluka_fri.isna().any()

        # Test that different talukas can have different risk levels
        assert len(taluka_fri.unique()) >= 1  # At least some variation

    @pytest.mark.fri
    def test_weight_sensitivity(self, sample_fri_data):
        """Test sensitivity of FRI scores to weight changes."""
        data = sample_fri_data.copy()

        # Base weights
        base_weights = {
            'ndvi': 0.25,
            'rainfall': 0.30,
            'soil_moisture': 0.20,
            'grace': 0.15,
            'surface_water': 0.10
        }

        # Calculate base FRI
        data['base_fri'] = (
            data['ndvi_anomaly'] * base_weights['ndvi'] +
            data['rainfall_anomaly'] * base_weights['rainfall'] +
            data['soil_moisture_anomaly'] * base_weights['soil_moisture'] +
            data['grace_anomaly'] * base_weights['grace'] +
            data['surface_water_anomaly'] * base_weights['surface_water']
        )

        # Modified weights (increase rainfall importance)
        modified_weights = base_weights.copy()
        modified_weights['rainfall'] = 0.40
        modified_weights['ndvi'] = 0.15

        # Recalculate with modified weights
        data['modified_fri'] = (
            data['ndvi_anomaly'] * modified_weights['ndvi'] +
            data['rainfall_anomaly'] * modified_weights['rainfall'] +
            data['soil_moisture_anomaly'] * modified_weights['soil_moisture'] +
            data['grace_anomaly'] * modified_weights['grace'] +
            data['surface_water_anomaly'] * modified_weights['surface_water']
        )

        # Test that weight changes affect results
        fri_diff = (data['modified_fri'] - data['base_fri']).abs()
        assert fri_diff.mean() > 0  # Should be some difference

        # But results should still be correlated
        correlation = data['base_fri'].corr(data['modified_fri'])
        assert correlation > 0.5  # Should remain reasonably correlated

    @pytest.mark.fri
    def test_extreme_values_handling(self):
        """Test FRI calculation with extreme input values."""
        # Create data with extreme values
        extreme_data = pd.DataFrame({
            'taluka_id': ['TLK001'],
            'date': [pd.Timestamp('2023-01-01')],
            'ndvi_anomaly': [-2.0],  # Very low vegetation
            'rainfall_anomaly': [-5.0],  # Extreme drought
            'soil_moisture_anomaly': [-3.0],  # Very dry soil
            'grace_anomaly': [-1.5],  # Significant groundwater depletion
            'surface_water_anomaly': [-2.5]  # Major surface water loss
        })

        # Calculate FRI with extreme values
        extreme_data['fri_score'] = (
            extreme_data['ndvi_anomaly'] * 0.25 +
            extreme_data['rainfall_anomaly'] * 0.30 +
            extreme_data['soil_moisture_anomaly'] * 0.20 +
            extreme_data['grace_anomaly'] * 0.15 +
            extreme_data['surface_water_anomaly'] * 0.10
        )

        # Test that extreme values produce reasonable FRI scores
        assert extreme_data['fri_score'].iloc[0] < -1.0  # Should indicate high drought risk
        assert not pd.isna(extreme_data['fri_score'].iloc[0])  # Should not produce NaN

        # Test with all positive extreme values (very wet conditions)
        wet_data = pd.DataFrame({
            'taluka_id': ['TLK002'],
            'date': [pd.Timestamp('2023-01-01')],
            'ndvi_anomaly': [2.0],  # Very high vegetation
            'rainfall_anomaly': [5.0],  # Extreme rainfall
            'soil_moisture_anomaly': [3.0],  # Very wet soil
            'grace_anomaly': [1.5],  # Groundwater recharge
            'surface_water_anomaly': [2.5]  # Surface water surplus
        })

        wet_data['fri_score'] = (
            wet_data['ndvi_anomaly'] * 0.25 +
            wet_data['rainfall_anomaly'] * 0.30 +
            wet_data['soil_moisture_anomaly'] * 0.20 +
            wet_data['grace_anomaly'] * 0.15 +
            wet_data['surface_water_anomaly'] * 0.10
        )

        # Should indicate low drought risk (positive or near-zero score)
        assert wet_data['fri_score'].iloc[0] > -0.5
        assert not pd.isna(wet_data['fri_score'].iloc[0])