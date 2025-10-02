# API Reference Guide

Comprehensive documentation for the Maharashtra Groundwater Monitoring System Python API. This guide covers all available modules, classes, methods, and their usage for data analysis and processing.

## 📋 Table of Contents

- [Core Pipeline API](#core-pipeline-api)
- [Data Ingestion](#data-ingestion)
- [Data Processing](#data-processing)
- [Machine Learning](#machine-learning)
- [Risk Assessment](#risk-assessment)
- [Storage and Export](#storage-and-export)
- [Utilities](#utilities)
- [Error Handling](#error-handling)

## 🏗️ Core Pipeline API

### Pipeline Class

Main interface for groundwater data processing pipeline.

```python
from python_pipeline.src.core.pipeline import Pipeline

# Initialize pipeline
pipeline = Pipeline(config_path="config/pipeline_config.yaml")

# Or use default configuration
pipeline = Pipeline()
```

### Key Methods

#### `get_district_data()`

Retrieve groundwater data for specific district(s).

```python
# Get data for single district
data = pipeline.get_district_data(
    district_id="pune",
    start_date="2023-01-01",
    end_date="2023-12-31",
    data_types=["groundwater", "weather", "satellite"]
)

# Get data for multiple districts
districts_data = pipeline.get_district_data(
    district_id=["pune", "mumbai", "nagpur"],
    start_date="2023-01-01",
    end_date="2023-12-31"
)

# Parameters:
# - district_id (str or list): District name(s) or ID(s)
# - start_date (str): Start date in YYYY-MM-DD format
# - end_date (str): End date in YYYY-MM-DD format
# - data_types (list): Types of data to include
# - quality_threshold (float): Minimum quality score (0-1)
# - include_anomalies (bool): Include detected anomalies
```

#### `get_time_series()`

Get time series data with specified frequency.

```python
# Get monthly time series
monthly_ts = pipeline.get_time_series(
    district_id="pune",
    parameters=["water_level", "rainfall", "temperature"],
    frequency="monthly",
    start_date="2020-01-01",
    end_date="2023-12-31"
)

# Get daily time series
daily_ts = pipeline.get_time_series(
    district_id="pune",
    parameters=["water_level"],
    frequency="daily",
    start_date="2023-06-01",
    end_date="2023-08-31"
)

# Parameters:
# - district_id (str): District name or ID
# - parameters (list): Variables to include
# - frequency (str): 'daily', 'weekly', 'monthly', 'quarterly'
# - aggregation (str): 'mean', 'sum', 'min', 'max' for downsampling
```

#### `get_regional_data()`

Get data for custom geographic regions.

```python
from shapely.geometry import Polygon

# Define custom region
region = Polygon([
    [74.0, 18.0], [75.0, 18.0],
    [75.0, 19.0], [74.0, 19.0]
])

# Get regional data
regional_data = pipeline.get_regional_data(
    geometry=region,
    data_types=["groundwater", "satellite"],
    start_date="2023-01-01",
    end_date="2023-12-31",
    aggregation="mean"
)

# Parameters:
# - geometry: Shapely geometry object (Point, Polygon, etc.)
# - data_types (list): Types of data to include
# - aggregation (str): How to aggregate point data within region
```

## 📥 Data Ingestion

### DataLoader Class

Handle data ingestion from various sources.

```python
from python_pipeline.src.ingestion.data_loader import DataLoader

loader = DataLoader()
```

### Methods

#### `load_gee_data()`

Load data from Google Earth Engine exports.

```python
# Load MODIS NDVI data
modis_data = loader.load_gee_data(
    product="MODIS_MOD13A2",
    start_date="2023-01-01",
    end_date="2023-12-31",
    region="maharashtra",
    bands=["NDVI", "EVI"]
)

# Load Landsat data
landsat_data = loader.load_gee_data(
    product="LANDSAT_LC08_C02_T1_L2",
    start_date="2023-01-01",
    end_date="2023-12-31",
    bands=["SR_B4", "SR_B5"]  # NIR and SWIR bands
)
```

#### `load_historical_data()`

Load historical groundwater and weather data.

```python
# Load CGWB groundwater data
cgwb_data = loader.load_historical_data(
    source="cgwb",
    districts=["pune", "mumbai"],
    start_date="2020-01-01"
)

# Load IMD weather data
weather_data = loader.load_historical_data(
    source="imd",
    parameters=["rainfall", "temperature"],
    frequency="daily"
)
```

#### `load_validation_data()`

Load ground truth data for validation.

```python
# Load validation dataset
validation_data = loader.load_validation_data(
    dataset_type="ground_truth",
    districts=["pune", "nagpur"],
    time_period="2023-01-01 to 2023-12-31"
)
```

## 🔄 Data Processing

### Data Preprocessing

#### `preprocess_groundwater_data()`

Clean and preprocess groundwater observations.

```python
from python_pipeline.src.preprocessing.data_preprocessor import DataPreprocessor

preprocessor = DataPreprocessor()

# Preprocess raw groundwater data
cleaned_data = preprocessor.preprocess_groundwater_data(
    raw_data=cgwb_data,
    remove_outliers=True,
    fill_missing=True,
    validate_ranges=True
)

# Parameters:
# - raw_data (DataFrame): Raw groundwater observations
# - remove_outliers (bool): Remove statistical outliers
# - fill_missing (bool): Interpolate missing values
# - validate_ranges (bool): Check value ranges and constraints
```

#### `preprocess_satellite_data()`

Process and clean satellite data.

```python
# Preprocess MODIS data
processed_modis = preprocessor.preprocess_satellite_data(
    satellite_data=modis_data,
    cloud_mask=True,
    scale_to_common_grid=True,
    temporal_interpolation=True
)

# Parameters:
# - satellite_data (DataFrame): Raw satellite observations
# - cloud_mask (bool): Remove cloud-contaminated pixels
# - scale_to_common_grid (bool): Resample to common resolution
# - temporal_interpolation (bool): Fill temporal gaps
```

## 🤖 Machine Learning

### Model Training

#### `ModelTrainer` Class

Train machine learning models for groundwater prediction.

```python
from python_pipeline.src.models.model_trainer import ModelTrainer

trainer = ModelTrainer()
```

#### `train_model()`

Train a single model.

```python
# Train XGBoost model
xgb_model = trainer.train_model(
    model_type="xgboost",
    X_train=features_train,
    y_train=targets_train,
    hyperparameters={
        'n_estimators': 100,
        'max_depth': 6,
        'learning_rate': 0.1
    }
)

# Train LightGBM model
lgb_model = trainer.train_model(
    model_type="lightgbm",
    X_train=features_train,
    y_train=targets_train,
    hyperparameters={
        'n_estimators': 100,
        'max_depth': 6,
        'learning_rate': 0.1
    }
)
```

#### `train_ensemble()`

Train ensemble of multiple models.

```python
# Train ensemble model
ensemble_model = trainer.train_ensemble(
    base_models=["xgboost", "lightgbm", "random_forest"],
    X_train=features_train,
    y_train=targets_train,
    ensemble_method="stacking",  # 'voting', 'stacking', 'bagging'
    meta_model="linear"  # Meta-model for stacking
)
```

### Model Prediction

#### `ModelPredictor` Class

Make predictions using trained models.

```python
from python_pipeline.src.models.model_predictor import ModelPredictor

predictor = ModelPredictor()
```

#### `predict()`

Generate predictions for new data.

```python
# Make predictions
predictions = predictor.predict(
    model=trained_model,
    X_new=features_new,
    prediction_horizon=6,  # months ahead
    return_confidence=True
)

# Results include:
# - predictions: Predicted groundwater levels
# - confidence_intervals: Uncertainty estimates
# - prediction_metadata: Model and prediction info
```

#### `predict_scenarios()`

Generate predictions for different scenarios.

```python
# Define scenarios
scenarios = [
    {
        'name': 'drought_scenario',
        'rainfall_multiplier': 0.5,  # 50% less rainfall
        'temperature_increase': 2.0  # 2°C increase
    },
    {
        'name': 'normal_scenario',
        'rainfall_multiplier': 1.0,
        'temperature_increase': 0.0
    }
]

# Generate scenario predictions
scenario_predictions = predictor.predict_scenarios(
    model=trained_model,
    base_data=current_features,
    scenarios=scenarios,
    horizon=12  # 12 months
)
```

### Model Validation

#### `ModelValidator` Class

Validate model performance and reliability.

```python
from python_pipeline.src.models.model_validator import ModelValidator

validator = ModelValidator()
```

#### `cross_validate()`

Perform cross-validation.

```python
# Cross-validate model
cv_results = validator.cross_validate(
    model=trained_model,
    X=features_all,
    y=targets_all,
    cv_folds=5,
    scoring_metrics=['r2', 'mae', 'rmse']
)

print(f"CV R² Score: {cv_results['r2_mean']".3f"} ± {cv_results['r2_std']".3f"}")
```

#### `validate_temporal()`

Validate model performance over time.

```python
# Temporal validation
temporal_results = validator.validate_temporal(
    model=trained_model,
    X_temporal=features_temporal,
    y_temporal=targets_temporal,
    validation_periods=['2020-2021', '2021-2022', '2022-2023']
)

# Plot temporal performance
validator.plot_temporal_validation(temporal_results)
```

## ⚠️ Risk Assessment

### FRI Calculator

#### `FRICalculator` Class

Calculate Forest Resilience Index (FRI) for vegetation stress.

```python
from python_pipeline.src.risk.fri_calculator import FRICalculator

fri_calc = FRICalculator()
```

#### `calculate_fri()`

Calculate FRI for given area and time period.

```python
# Calculate FRI for district
fri_result = fri_calc.calculate_fri(
    district_id="pune",
    start_date="2023-01-01",
    end_date="2023-12-31",
    vegetation_index="ndvi",  # 'ndvi', 'evi', 'ndwi'
    method="temporal"  # 'temporal', 'spatial', 'combined'
)

# Results include:
# - fri_score: FRI value (0-1, higher = more resilient)
# - trend: Trend direction and significance
# - components: Individual FRI components
```

#### `calculate_fri_batch()`

Calculate FRI for multiple districts.

```python
# Batch FRI calculation
batch_fri = fri_calc.calculate_fri_batch(
    districts=["pune", "mumbai", "nagpur", "aurangabad"],
    time_period="2023-01-01 to 2023-12-31",
    output_format="dataframe"
)

# Export results
batch_fri.to_csv("outputs/fri/maharashtra_fri_2023.csv")
```

### Risk Categorization

#### `RiskCategorizer` Class

Categorize groundwater risk levels.

```python
from python_pipeline.src.risk.risk_categorizer import RiskCategorizer

categorizer = RiskCategorizer()
```

#### `categorize_risk()`

Assign risk categories based on multiple factors.

```python
# Categorize district risk
risk_assessment = categorizer.categorize_risk(
    district_id="pune",
    include_factors=[
        'groundwater_trend',
        'fri_score',
        'rainfall_anomaly',
        'land_use_change'
    ],
    time_period="2023-01-01 to 2023-12-31"
)

# Results include:
# - overall_risk: 'very_low', 'low', 'medium', 'high', 'very_high'
# - risk_factors: Individual factor contributions
# - confidence: Confidence level in assessment
```

## 💾 Storage and Export

### Storage Manager

#### `StorageManager` Class

Handle data storage and retrieval.

```python
from python_pipeline.src.storage.storage_manager import StorageManager

storage = StorageManager()
```

#### `save_processed_data()`

Save processed data in various formats.

```python
# Save as Parquet (recommended)
storage.save_processed_data(
    data=processed_dataframe,
    filename="pune_processed_2023",
    format="parquet",
    compression="zstd",
    partition_by="month"
)

# Save as CSV
storage.save_processed_data(
    data=analysis_results,
    filename="district_analysis",
    format="csv",
    compression="gzip"
)

# Save as GeoJSON
storage.save_processed_data(
    data=spatial_data,
    filename="maharashtra_spatial",
    format="geojson"
)
```

#### `load_processed_data()`

Load previously saved data.

```python
# Load Parquet data
data = storage.load_processed_data(
    filename="pune_processed_2023",
    format="parquet"
)

# Load with specific columns
subset_data = storage.load_processed_data(
    filename="district_analysis",
    format="csv",
    columns=["district_id", "water_level_m", "risk_category"]
)
```

### Export Manager

#### `ExportManager` Class

Export data and results in various formats.

```python
from python_pipeline.src.utils.export_manager import ExportManager

exporter = ExportManager()
```

#### `export_report()`

Generate comprehensive reports.

```python
# Generate district report
report = exporter.export_report(
    district_id="pune",
    report_type="comprehensive",
    time_period="2023-01-01 to 2023-12-31",
    include_sections=[
        'summary',
        'trends',
        'risk_assessment',
        'recommendations',
        'methodology'
    ],
    output_format="html"
)

# Save report
with open("outputs/reports/pune_2023_report.html", 'w') as f:
    f.write(report)
```

#### `export_visualization()`

Export charts and maps.

```python
# Export time series chart
chart_path = exporter.export_visualization(
    data=time_series_data,
    chart_type="time_series",
    title="Groundwater Levels - Pune District",
    output_format="png",
    output_path="outputs/charts/"
)

# Export map
map_path = exporter.export_visualization(
    data=spatial_data,
    chart_type="choropleth_map",
    output_format="png",
    output_path="outputs/maps/"
)
```

## 🛠️ Utilities

### Geospatial Utils

#### `GeospatialUtils` Class

Geographic operations and transformations.

```python
from python_pipeline.src.utils.geospatial_utils import GeospatialUtils

geo_utils = GeospatialUtils()
```

#### `reproject_coordinates()`

Reproject coordinate systems.

```python
# Reproject coordinates
reprojected = geo_utils.reproject_coordinates(
    longitude=74.0,
    latitude=18.5,
    from_crs="EPSG:4326",
    to_crs="EPSG:32643"  # UTM Zone 43N
)
```

#### `calculate_distances()`

Calculate distances between points.

```python
# Calculate distance matrix
distances = geo_utils.calculate_distances(
    points_gdf=observation_points,
    method="haversine"  # 'haversine', 'euclidean', 'geodesic'
)
```

### Data Utils

#### `DataUtils` Class

Data manipulation and analysis utilities.

```python
from python_pipeline.src.utils.data_utils import DataUtils

data_utils = DataUtils()
```

#### `interpolate_missing()`

Interpolate missing values.

```python
# Interpolate time series
interpolated = data_utils.interpolate_missing(
    time_series=monthly_data,
    method="linear",  # 'linear', 'polynomial', 'spline'
    limit_direction="both"  # 'forward', 'backward', 'both'
)
```

#### `detect_outliers()`

Detect statistical outliers.

```python
# Detect outliers using multiple methods
outliers = data_utils.detect_outliers(
    data=groundwater_levels,
    methods=["iqr", "zscore", "isolation_forest"],
    contamination=0.1
)
```

## 🚨 Error Handling

### Exception Types

#### `PipelineError`

Base exception for pipeline errors.

```python
from python_pipeline.src.core.exceptions import PipelineError

try:
    data = pipeline.get_district_data("invalid_district")
except PipelineError as e:
    print(f"Pipeline error: {e}")
```

#### `DataValidationError`

Data validation failures.

```python
from python_pipeline.src.validation.exceptions import DataValidationError

try:
    validated_data = validator.validate_data(raw_data)
except DataValidationError as e:
    print(f"Validation error: {e}")
```

#### `ModelTrainingError`

Model training failures.

```python
from python_pipeline.src.models.exceptions import ModelTrainingError

try:
    model = trainer.train_model(model_type="invalid_model")
except ModelTrainingError as e:
    print(f"Training error: {e}")
```

### Error Handling Best Practices

```python
# Comprehensive error handling
def robust_pipeline_operation():
    """Example of robust error handling"""

    try:
        # Step 1: Load data
        data = pipeline.get_district_data("pune", "2023-01-01", "2023-12-31")

        # Step 2: Validate data
        validated_data = validator.validate_data(data)

        # Step 3: Train model
        model = trainer.train_model("xgboost", features, targets)

        # Step 4: Make predictions
        predictions = predictor.predict(model, new_features)

        return predictions

    except PipelineError as e:
        logger.error(f"Pipeline error: {e}")
        # Attempt recovery or use fallback method
        return fallback_prediction()

    except DataValidationError as e:
        logger.error(f"Data validation error: {e}")
        # Clean data and retry
        cleaned_data = clean_data(data)
        return robust_pipeline_operation()

    except ModelTrainingError as e:
        logger.error(f"Model training error: {e}")
        # Use pre-trained model as fallback
        return use_pretrained_model()

    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        # Graceful degradation
        return default_result()
```

## 📊 Complete Example

### End-to-End Analysis Workflow

```python
#!/usr/bin/env python3
"""
Complete groundwater analysis example
"""

from python_pipeline.src.core.pipeline import Pipeline
from python_pipeline.src.models.model_trainer import ModelTrainer
from python_pipeline.src.models.model_predictor import ModelPredictor
from python_pipeline.src.risk.fri_calculator import FRICalculator
from python_pipeline.src.storage.storage_manager import StorageManager
import logging

def complete_groundwater_analysis():
    """Complete analysis workflow"""

    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)

    try:
        # 1. Initialize components
        logger.info("Initializing pipeline components...")
        pipeline = Pipeline()
        trainer = ModelTrainer()
        predictor = ModelPredictor()
        fri_calc = FRICalculator()
        storage = StorageManager()

        # 2. Load and prepare data
        logger.info("Loading district data...")
        raw_data = pipeline.get_district_data(
            district_id="pune",
            start_date="2020-01-01",
            end_date="2023-12-31"
        )

        # 3. Feature engineering
        logger.info("Engineering features...")
        features = create_features(raw_data)
        targets = raw_data['water_level_m']

        # 4. Train model
        logger.info("Training prediction model...")
        model = trainer.train_model(
            model_type="xgboost",
            X_train=features,
            y_train=targets,
            hyperparameters={'n_estimators': 100, 'max_depth': 6}
        )

        # 5. Make predictions
        logger.info("Generating predictions...")
        predictions = predictor.predict(
            model=model,
            X_new=current_features,
            prediction_horizon=12,
            return_confidence=True
        )

        # 6. Calculate FRI
        logger.info("Calculating FRI...")
        fri_result = fri_calc.calculate_fri(
            district_id="pune",
            start_date="2023-01-01",
            end_date="2023-12-31"
        )

        # 7. Save results
        logger.info("Saving results...")
        results = {
            'predictions': predictions,
            'fri_score': fri_result['fri_score'],
            'model_performance': model.get_performance_metrics()
        }

        storage.save_processed_data(
            data=pd.DataFrame(results),
            filename="pune_analysis_2023",
            format="parquet"
        )

        logger.info("✅ Analysis completed successfully!")
        return results

    except Exception as e:
        logger.error(f"❌ Analysis failed: {e}")
        raise

def create_features(data):
    """Create features for modeling"""
    # Implementation of feature engineering
    features = data.copy()

    # Add lag features
    for lag in [1, 3, 6, 12]:
        features[f'water_level_lag_{lag}'] = features['water_level_m'].shift(lag)

    # Add rolling statistics
    features['rolling_mean_3'] = features['water_level_m'].rolling(3).mean()
    features['rolling_std_3'] = features['water_level_m'].rolling(3).std()

    return features.dropna()

if __name__ == "__main__":
    results = complete_groundwater_analysis()
    print("Analysis Results:")
    print(f"Predictions shape: {results['predictions']['predictions'].shape}")
    print(f"FRI Score: {results['fri_score']}")
```

## 🔍 API Reference Summary

### Core Classes

| Class | Module | Purpose |
|-------|--------|---------|
| `Pipeline` | `core.pipeline` | Main data processing interface |
| `DataLoader` | `ingestion.data_loader` | Data loading from various sources |
| `DataPreprocessor` | `preprocessing.data_preprocessor` | Data cleaning and preprocessing |
| `ModelTrainer` | `models.model_trainer` | ML model training |
| `ModelPredictor` | `models.model_predictor` | Model predictions and forecasting |
| `FRICalculator` | `risk.fri_calculator` | FRI calculation and analysis |
| `StorageManager` | `storage.storage_manager` | Data storage and retrieval |

### Key Data Types

| Type | Description | Example |
|------|-------------|---------|
| `district_id` | District name or code | "pune", "mumbai" |
| `geometry` | Shapely geometry object | `Polygon([...])` |
| `time_series` | Pandas DataFrame with datetime index | Monthly groundwater levels |
| `spatial_data` | GeoPandas GeoDataFrame | District boundaries with data |
| `model` | Trained ML model object | XGBoost or LightGBM model |

### Common Patterns

```python
# 1. Initialize component
component = ComponentClass()

# 2. Configure parameters
config = {"param1": "value1", "param2": "value2"}

# 3. Execute operation
result = component.operation(data, **config)

# 4. Handle results
if isinstance(result, pd.DataFrame):
    result.to_csv("output.csv")
```

---

**API documentation complete!** 📚 Ready for development and analysis.