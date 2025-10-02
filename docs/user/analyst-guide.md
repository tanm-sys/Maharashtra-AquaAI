# Data Analyst User Guide

A comprehensive guide for data analysts, researchers, and technical users working with the Maharashtra Groundwater Monitoring System. This guide covers advanced features, data analysis workflows, and technical capabilities.

## 🎯 Who This Guide Is For

- **Groundwater Researchers**: Academic researchers studying aquifer dynamics
- **Data Scientists**: ML model development and statistical analysis
- **Environmental Analysts**: Water resource assessment and planning
- **Government Technical Staff**: Detailed monitoring and reporting
- **Academic Institutions**: Research and educational use

## 📋 Table of Contents

- [Getting Started](#getting-started)
- [Data Access and Query](#data-access-and-query)
- [Advanced Analysis Features](#advanced-analysis-features)
- [Model Interpretation](#model-interpretation)
- [Export and Reporting](#export-and-reporting)
- [Custom Analysis Workflows](#custom-analysis-workflows)
- [Best Practices](#best-practices)

## 🚀 Getting Started

### Prerequisites

- ✅ Complete system setup (GEE, Python, React)
- 🔐 Google Earth Engine authentication
- 📊 Basic understanding of groundwater concepts
- 💻 Familiarity with Python/pandas for data analysis

### Quick Access Checklist

```bash
# 1. Verify system status
python scripts/verify_setup.py

# 2. Check data availability
python -c "from python_pipeline.src.core.pipeline import Pipeline; p = Pipeline(); print(p.get_status())"

# 3. Launch analyst interface
cd frontend && npm run dev
# Navigate to: http://localhost:5173/analyst
```

## 📊 Data Access and Query

### 1. Data Overview

The system provides access to multiple data sources:

| Data Type | Source | Resolution | Coverage | Update Frequency |
|-----------|--------|------------|----------|------------------|
| **Satellite Data** | MODIS/Landsat | 30m-1km | Maharashtra | Monthly |
| **Groundwater Levels** | CGWB/States | Point data | All districts | Monthly |
| **Weather Data** | IMD | Station data | All districts | Daily |
| **Administrative** | State GIS | Vector | All districts | Static |

### 2. Basic Data Query

#### Query by District

```python
# Python API for data access
from python_pipeline.src.core.pipeline import Pipeline

# Initialize pipeline
pipeline = Pipeline()

# Get data for specific district
district_data = pipeline.get_district_data(
    district_id="pune",
    start_date="2023-01-01",
    end_date="2023-12-31"
)

# Display basic statistics
print(district_data.describe())
```

#### Query by Time Period

```python
# Get time series data
time_series = pipeline.get_time_series(
    district_id="pune",
    parameters=["water_level", "rainfall", "temperature"],
    frequency="monthly"  # daily, weekly, monthly
)

# Plot time series
import matplotlib.pyplot as plt

time_series.plot(figsize=(12, 6))
plt.title("Pune District - Monthly Trends")
plt.show()
```

#### Query by Geographic Region

```python
# Define custom region
from shapely.geometry import Polygon

region = Polygon([
    [74.0, 18.0], [75.0, 18.0],
    [75.0, 19.0], [74.0, 19.0]
])

# Get data for custom region
regional_data = pipeline.get_regional_data(
    geometry=region,
    data_types=["groundwater", "satellite"],
    start_date="2023-01-01"
)
```

### 3. Data Quality Assessment

```python
# Check data quality scores
quality_report = pipeline.assess_data_quality(
    district_id="pune",
    time_period="2023-01-01 to 2023-12-31"
)

print(f"Overall Quality Score: {quality_report['overall_score']}")
print(f"Completeness: {quality_report['completeness']}")
print(f"Accuracy: {quality_report['accuracy']}")

# Identify data gaps
gaps = pipeline.identify_data_gaps(district_data)
print(f"Data gaps identified: {len(gaps)}")
```

## 🔬 Advanced Analysis Features

### 1. Trend Analysis

#### Seasonal Trend Decomposition

```python
# Decompose time series into trend, seasonal, and residual components
from statsmodels.tsa.seasonal import seasonal_decompose

# Get monthly groundwater levels
monthly_levels = district_data.resample('M')['water_level_m'].mean()

# Perform decomposition
decomposition = seasonal_decompose(
    monthly_levels,
    model='additive',
    period=12  # Annual seasonality
)

# Plot components
decomposition.plot()
plt.suptitle("Seasonal Decomposition - Pune District")
plt.show()

# Extract trend component
trend = decomposition.trend
print(f"Trend slope: {trend.dropna().diff().mean()}")
```

#### Mann-Kendall Trend Test

```python
# Statistical trend analysis
from pymannkendall import original_test

# Test for monotonic trend
trend_test = original_test(district_data['water_level_m'])

print(f"Mann-Kendall Test Results:")
print(f"Trend: {trend_test.trend}")
print(f"p-value: {trend_test.p_value}")
print(f"Slope: {trend_test.slope}")
```

### 2. Spatial Analysis

#### Kriging Interpolation

```python
# Create spatial interpolation of groundwater levels
from pykrige.ok import OrdinaryKriging

# Prepare data for kriging
coordinates = district_data[['longitude', 'latitude']].values
values = district_data['water_level_m'].values

# Define grid for interpolation
grid_lon = np.linspace(min_lon, max_lon, 100)
grid_lat = np.linspace(min_lat, max_lat, 100)

# Perform kriging
ok = OrdinaryKriging(
    coordinates[:, 0], coordinates[:, 1], values,
    variogram_model='spherical'
)

# Interpolate
z_interp, ss_interp = ok.execute('grid', grid_lon, grid_lat)

# Visualize interpolated surface
plt.contourf(grid_lon, grid_lat, z_interp)
plt.colorbar(label='Groundwater Level (m)')
plt.title("Kriging Interpolation - Pune District")
plt.show()
```

#### Hotspot Analysis (Getis-Ord Gi*)

```python
# Identify spatial hotspots and coldspots
from esda.getisord import G_Local
from libpysal.weights import DistanceBand

# Create spatial weights
weights = DistanceBand.from_dataframe(
    district_data,
    threshold=0.1,  # 100km threshold
    binary=True
)

# Calculate Gi* statistic
gi_star = G_Local(district_data['water_level_m'].values, weights)

# Identify significant hotspots (z-score > 1.96)
hotspots = district_data[gi_star.Zs > 1.96]
coldspots = district_data[gi_star.Zs < -1.96]

print(f"Hotspots: {len(hotspots)}")
print(f"Coldspots: {len(coldspots)}")
```

### 3. Correlation Analysis

#### Cross-Variable Correlation

```python
# Analyze relationships between variables
variables = ['water_level_m', 'rainfall_mm', 'temperature_max', 'ndvi']

# Calculate correlation matrix
correlation_matrix = district_data[variables].corr()

# Visualize correlation heatmap
import seaborn as sns

plt.figure(figsize=(10, 8))
sns.heatmap(correlation_matrix, annot=True, cmap='coolwarm', center=0)
plt.title("Variable Correlation Matrix")
plt.tight_layout()
plt.show()

# Granger causality test
from statsmodels.tsa.stattools import grangercausalitytests

# Test if rainfall Granger-causes groundwater levels
granger_test = grangercausalitytests(
    district_data[['water_level_m', 'rainfall_mm']],
    maxlag=12,
    verbose=True
)
```

## 🤖 Model Interpretation

### 1. SHAP Analysis

#### Global Feature Importance

```python
# Load trained model and calculate SHAP values
import shap
from python_pipeline.src.models.model_predictor import ModelPredictor

# Initialize model predictor
predictor = ModelPredictor()

# Load latest model
model = predictor.load_model('xgboost_latest')

# Calculate SHAP values for test dataset
explainer = shap.TreeExplainer(model)
shap_values = explainer.shap_values(X_test)

# Plot global feature importance
shap.summary_plot(shap_values, X_test, plot_type="bar")
plt.title("Global Feature Importance")
plt.show()

# Summary plot (beeswarm)
shap.summary_plot(shap_values, X_test)
plt.title("SHAP Summary Plot")
plt.show()
```

#### Local Explanation

```python
# Explain individual prediction
sample_index = 0
sample_data = X_test.iloc[sample_index]

# Calculate SHAP values for single prediction
sample_shap = explainer.shap_values(sample_data.values.reshape(1, -1))

# Waterfall plot for individual explanation
shap.waterfall_plot(
    shap.Explanation(
        values=sample_shap[0],
        base_values=explainer.expected_value,
        data=sample_data,
        feature_names=sample_data.index
    )
)
plt.title(f"Individual Prediction Explanation - Sample {sample_index}")
plt.show()
```

### 2. Partial Dependence Plots

```python
# Analyze feature effects on predictions
from sklearn.inspection import partial_dependence

# Calculate partial dependence for key features
features = ['rainfall_mm', 'temperature_max', 'ndvi']
pdp_results = partial_dependence(
    model, X_train, features=features,
    kind='average'
)

# Plot partial dependence
fig, axes = plt.subplots(1, len(features), figsize=(15, 5))

for i, feature in enumerate(features):
    axes[i].plot(pdp_results['values'][i], pdp_results['average'][i])
    axes[i].set_xlabel(feature)
    axes[i].set_ylabel('Partial dependence')
    axes[i].set_title(f'Partial Dependence - {feature}')

plt.tight_layout()
plt.show()
```

### 3. Model Performance Analysis

#### Cross-Validation Results

```python
# Analyze model performance across districts
from python_pipeline.src.models.model_validator import ModelValidator

validator = ModelValidator()

# Get cross-validation results
cv_results = validator.cross_validate_by_district(
    model_type='xgboost',
    districts=['pune', 'mumbai', 'nagpur', 'aurangabad']
)

# Plot performance by district
districts = list(cv_results.keys())
r2_scores = [results['r2_score'] for results in cv_results.values()]

plt.figure(figsize=(12, 6))
plt.bar(districts, r2_scores)
plt.title("Model Performance by District (R² Score)")
plt.xlabel("District")
plt.ylabel("R² Score")
plt.ylim(0, 1)
plt.show()
```

## 📈 Export and Reporting

### 1. Data Export Options

#### Export Formats

```python
# Export analysis results in multiple formats
from python_pipeline.src.storage.storage_manager import StorageManager

storage = StorageManager()

# Export as CSV
storage.export_csv(
    data=district_analysis,
    filename="pune_analysis_2023.csv",
    compression="gzip"
)

# Export as GeoJSON for mapping
storage.export_geojson(
    data=spatial_analysis,
    filename="pune_spatial_analysis.geojson"
)

# Export as Parquet (recommended for large datasets)
storage.export_parquet(
    data=large_dataset,
    filename="maharashtra_complete_analysis.parquet",
    compression="zstd"
)
```

#### Batch Export

```python
# Export multiple districts at once
districts = ['pune', 'mumbai', 'nagpur', 'aurangabad', 'nashik']

for district in districts:
    # Get district data
    data = pipeline.get_district_data(district, "2023-01-01", "2023-12-31")

    # Perform analysis
    analysis = perform_comprehensive_analysis(data)

    # Export results
    storage.export_csv(
        data=analysis,
        filename=f"{district}_analysis_2023.csv"
    )

    print(f"✅ Exported analysis for {district}")
```

### 2. Automated Report Generation

#### HTML Report

```python
# Generate comprehensive HTML report
from python_pipeline.src.utils.report_generator import ReportGenerator

report_gen = ReportGenerator()

# Generate district report
report = report_gen.generate_district_report(
    district_id="pune",
    time_period="2023-01-01 to 2023-12-31",
    include_maps=True,
    include_charts=True,
    include_shap=True
)

# Save report
with open("outputs/reports/pune_2023_report.html", 'w') as f:
    f.write(report)

print("✅ Generated HTML report: pune_2023_report.html")
```

#### PDF Report

```python
# Generate PDF report
pdf_report = report_gen.generate_pdf_report(
    district_id="pune",
    template="comprehensive",
    output_path="outputs/reports/pune_2023_report.pdf"
)

print(f"✅ Generated PDF report: {pdf_report}")
```

### 3. Interactive Dashboard Export

```python
# Export interactive visualizations
from python_pipeline.src.utils.dashboard_exporter import DashboardExporter

dashboard = DashboardExporter()

# Export district dashboard
dashboard.export_district_dashboard(
    district_id="pune",
    components=['map', 'time_series', 'correlation', 'shap'],
    output_dir="outputs/dashboards/pune_2023/"
)

print("✅ Exported interactive dashboard")
```

## 🔧 Custom Analysis Workflows

### 1. Custom Feature Engineering

```python
# Create custom features for analysis
def create_custom_features(data):
    """Create domain-specific features"""

    # Temporal features
    data['month'] = data.index.month
    data['quarter'] = data.index.quarter
    data['water_year'] = data.index.year.where(data.index.month >= 10,
                                               data.index.year - 1)

    # Lag features
    for lag in [1, 3, 6, 12]:
        data[f'water_level_lag_{lag}'] = data['water_level_m'].shift(lag)

    # Rolling statistics
    data['water_level_rolling_mean_3'] = data['water_level_m'].rolling(3).mean()
    data['water_level_rolling_std_3'] = data['water_level_m'].rolling(3).std()

    # Seasonal decomposition features
    decomposition = seasonal_decompose(data['water_level_m'], period=12)
    data['trend_component'] = decomposition.trend
    data['seasonal_component'] = decomposition.seasonal
    data['residual_component'] = decomposition.resid

    return data

# Apply custom features
enhanced_data = create_custom_features(district_data)
```

### 2. Custom ML Models

```python
# Train custom model for specific district
from sklearn.ensemble import StackingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.svm import SVR

def train_custom_model(X_train, y_train):
    """Train ensemble model with custom architecture"""

    # Base models
    base_models = [
        ('xgboost', XGBRegressor(n_estimators=100)),
        ('lightgbm', LGBMRegressor(n_estimators=100)),
        ('svr', SVR(kernel='rbf', C=1.0))
    ]

    # Meta model
    meta_model = LinearRegression()

    # Create stacking ensemble
    ensemble = StackingRegressor(
        estimators=base_models,
        final_estimator=meta_model,
        cv=5
    )

    # Train ensemble
    ensemble.fit(X_train, y_train)

    return ensemble

# Train and evaluate custom model
custom_model = train_custom_model(X_train, y_train)
predictions = custom_model.predict(X_test)

# Evaluate performance
mae = mean_absolute_error(y_test, predictions)
r2 = r2_score(y_test, predictions)

print(f"Custom Model - MAE: {mae".3f"}, R²: {r2:".3f"")
```

### 3. Anomaly Detection

```python
# Implement anomaly detection for groundwater levels
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

def detect_anomalies(data, contamination=0.1):
    """Detect anomalous groundwater observations"""

    # Prepare features for anomaly detection
    feature_cols = ['water_level_m', 'rainfall_mm', 'temperature_max']
    features = data[feature_cols].fillna(method='ffill')

    # Scale features
    scaler = StandardScaler()
    scaled_features = scaler.fit_transform(features)

    # Train isolation forest
    iso_forest = IsolationForest(
        contamination=contamination,
        random_state=42
    )

    # Predict anomalies (-1 for anomaly, 1 for normal)
    anomaly_predictions = iso_forest.fit_predict(scaled_features)

    # Add anomaly flags to data
    data['is_anomaly'] = anomaly_predictions == -1
    data['anomaly_score'] = iso_forest.decision_function(scaled_features)

    return data

# Apply anomaly detection
data_with_anomalies = detect_anomalies(district_data)

# Analyze detected anomalies
anomalies = data_with_anomalies[data_with_anomalies['is_anomaly']]
print(f"Detected {len(anomalies)} anomalies out of {len(data_with_anomalies)} observations")
```

## 📚 Best Practices

### 1. Data Quality Management

```python
# Implement comprehensive data quality checks
def comprehensive_quality_check(data):
    """Perform comprehensive data quality assessment"""

    quality_checks = {
        'completeness': check_completeness(data),
        'accuracy': check_accuracy(data),
        'consistency': check_consistency(data),
        'validity': check_validity(data),
        'timeliness': check_timeliness(data)
    }

    # Calculate overall quality score
    weights = {'completeness': 0.3, 'accuracy': 0.25, 'consistency': 0.2,
               'validity': 0.15, 'timeliness': 0.1}

    overall_score = sum(
        quality_checks[check_type] * weight
        for check_type, weight in weights.items()
    )

    return quality_checks, overall_score

# Apply quality checks
quality_results, overall_score = comprehensive_quality_check(district_data)
print(f"Overall Data Quality Score: {overall_score".3f"}")
```

### 2. Reproducible Analysis

```python
# Create reproducible analysis pipeline
import json
from datetime import datetime

def create_analysis_logbook():
    """Create logbook for reproducible research"""

    logbook = {
        'analysis_id': f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        'analyst': 'your_name',
        'timestamp': datetime.now().isoformat(),
        'parameters': {
            'district': 'pune',
            'time_period': '2023-01-01 to 2023-12-31',
            'model_type': 'xgboost',
            'features': ['rainfall', 'temperature', 'ndvi']
        },
        'data_versions': {
            'satellite_data': 'v1.2.3',
            'groundwater_data': 'v2.1.0',
            'weather_data': 'v1.5.1'
        },
        'results': {},
        'conclusions': []
    }

    return logbook

# Use logbook throughout analysis
logbook = create_analysis_logbook()

# Log each step
logbook['results']['data_quality'] = overall_score
logbook['results']['model_performance'] = {'mae': mae, 'r2': r2}

# Save logbook
with open(f"analysis_logbook_{logbook['analysis_id']}.json", 'w') as f:
    json.dump(logbook, f, indent=2)
```

### 3. Performance Optimization

```python
# Optimize analysis for large datasets
import dask.dataframe as dd
from dask.distributed import Client

def optimize_large_dataset_analysis(data_path, chunk_size='100MB'):
    """Optimize analysis for large datasets"""

    # Use Dask for parallel processing
    client = Client(n_workers=4, threads_per_worker=2)

    # Load data with chunking
    ddf = dd.read_parquet(data_path, blocksize=chunk_size)

    # Perform analysis in parallel
    results = ddf.groupby('district_id').agg({
        'water_level_m': ['mean', 'std', 'min', 'max'],
        'quality_score': 'mean'
    }).compute()

    client.close()
    return results

# Apply optimization
large_dataset_results = optimize_large_dataset_analysis('data/processed/parquet/maharashtra_complete.parquet')
```

## 🔍 Troubleshooting

### Common Issues and Solutions

#### Data Access Issues

**Problem**: "No data available for district"

**Solution**:
```python
# Check data availability
availability = pipeline.check_data_availability(
    district_id="pune",
    date_range=["2023-01-01", "2023-12-31"]
)

print(f"Data availability: {availability}")

# Check for data gaps
gaps = pipeline.identify_data_gaps(district_data)
if gaps:
    print("Data gaps found - consider interpolation or alternative sources")
```

#### Model Performance Issues

**Problem**: Poor model performance

**Solution**:
```python
# Diagnose model issues
diagnosis = validator.diagnose_model_performance(model, X_test, y_test)

print(f"Feature importance: {diagnosis['feature_importance']}")
print(f"Residual analysis: {diagnosis['residual_analysis']}")
print(f"Overfitting check: {diagnosis['overfitting_check']}")

# Retrain with improved parameters
improved_model = retrain_model_with_diagnosis(diagnosis)
```

#### Export Issues

**Problem**: Export fails with memory error

**Solution**:
```python
# Use chunked export for large datasets
def chunked_export(data, chunk_size=10000):
    """Export large datasets in chunks"""

    total_rows = len(data)
    for i in range(0, total_rows, chunk_size):
        chunk = data.iloc[i:i+chunk_size]
        chunk.to_csv(f'output_chunk_{i//chunk_size}.csv', index=False)

# Apply chunked export
chunked_export(large_dataset)
```

## 📞 Support and Resources

### Getting Help

1. **📖 Documentation**: Check this guide and technical documentation
2. **🔍 Search Issues**: Look for similar problems in GitHub Issues
3. **💬 Community**: Ask questions in GitHub Discussions
4. **📧 Technical Support**: Contact the development team

### Additional Resources

- **📊 Data Dictionary**: Complete field descriptions and metadata
- **🔬 Research Papers**: Academic publications using this system
- **🎓 Training Materials**: Workshops and tutorial videos
- **🔧 Code Examples**: Sample scripts and notebooks

### Advanced Features Access

For access to advanced features:

1. **Beta Features**: Request access through project maintainers
2. **Custom Integrations**: Contact development team for API extensions
3. **Training**: Schedule training sessions for your organization

---

**Happy analyzing!** 🔬📊

*This guide will help you unlock the full potential of the Maharashtra Groundwater Monitoring System for your research and analysis needs.*