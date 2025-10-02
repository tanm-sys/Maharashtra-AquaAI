# Data Formats Specification

Comprehensive specification of all data formats used in the Maharashtra Groundwater Monitoring System, including structure, validation rules, examples, and conversion utilities.

## 📋 Table of Contents

- [Overview](#overview)
- [Geospatial Data Formats](#geospatial-data-formats)
- [Tabular Data Formats](#tabular-data-formats)
- [Time Series Formats](#time-series-formats)
- [Model Data Formats](#model-data-formats)
- [Configuration Formats](#configuration-formats)
- [Export Formats](#export-formats)
- [Validation Rules](#validation-rules)

## 🌟 Overview

### Data Format Strategy

The system uses multiple data formats optimized for different use cases:

| Format | Use Case | Advantages | Disadvantages |
|--------|----------|------------|---------------|
| **Parquet** | Primary storage, analytics | Fast, compressed, columnar | Binary format |
| **CSV** | Human readable, interchange | Universal, text-based | Large size, slow |
| **GeoJSON** | Geographic data | Standard, spatial operations | Verbose for large datasets |
| **COG** | Raster data | Cloud-optimized, HTTP range requests | Complex for simple use |
| **YAML** | Configuration | Human readable, hierarchical | Slower to parse |
| **JSON** | APIs, metadata | Universal, structured | Verbose |

### Data Organization Principles

1. **Separation of Concerns**: Raw, processed, and output data in separate directories
2. **Format Optimization**: Use best format for each data type and use case
3. **Version Management**: Track data versions and lineage
4. **Compression**: Apply appropriate compression to reduce storage footprint
5. **Validation**: Validate all data against schemas before processing

## 🗺️ Geospatial Data Formats

### 1. GeoJSON Format

#### Administrative Boundaries

**File**: `data/raw/maharashtra_boundaries.geojson`

```json
{
  "type": "FeatureCollection",
  "name": "maharashtra_districts",
  "crs": {
    "type": "name",
    "properties": {
      "name": "urn:ogc:def:crs:EPSG::4326"
    }
  },
  "features": [
    {
      "type": "Feature",
      "properties": {
        "district_id": "pune",
        "district_name": "Pune",
        "area_km2": 15643,
        "population": 9429408,
        "state": "Maharashtra",
        "created_date": "2023-01-01",
        "source": "Maharashtra GIS"
      },
      "geometry": {
        "type": "Polygon",
        "coordinates": [[
          [74.0, 18.0],
          [75.0, 18.0],
          [75.0, 19.0],
          [74.0, 19.0],
          [74.0, 18.0]
        ]]
      }
    }
  ]
}
```

#### Groundwater Observations

**File**: `data/processed/geojson/groundwater_observations.geojson`

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "observation_id": "obs_001",
        "district_id": "pune",
        "station_id": "PUNE_001",
        "observation_date": "2023-01-15",
        "water_level_m": 12.5,
        "quality_score": 0.95,
        "measurement_method": "automatic",
        "units": "meters_below_surface",
        "metadata": {
          "instrument_id": "WL_001",
          "calibration_date": "2023-01-01",
          "accuracy_class": "A"
        }
      },
      "geometry": {
        "type": "Point",
        "coordinates": [74.7384, 19.0948]
      }
    }
  ]
}
```

### 2. Cloud-Optimized GeoTIFF (COG)

#### MODIS NDVI Data

**File Pattern**: `data/processed/cog/modis_ndvi/modis_ndvi_2023_01.tif`

**Format Specification**:
- **Compression**: LZW or DEFLATE
- **Tiling**: 256x256 or 512x512 pixels
- **Overviews**: Generated at 2x, 4x, 8x, 16x resolutions
- **NoData Value**: -9999
- **Data Type**: Float32
- **Coordinate System**: EPSG:4326 (WGS84)

**Metadata**:
```xml
<TIFFTAG_DATETIME>2023-01-15T00:00:00Z</TIFFTAG_DATETIME>
<TIFFTAG_DOCUMENTNAME>MODIS NDVI Composite - January 2023</TIFFTAG_DOCUMENTNAME>
<TIFFTAG_IMAGEDESCRIPTION>NDVI values ranging from -1 to 1</TIFFTAG_IMAGEDESCRIPTION>
```

#### Elevation Data (SRTM)

**File**: `data/processed/cog/elevation/maharashtra_elevation.tif`

**Format Specification**:
- **Resolution**: 30 meters
- **Units**: Meters above sea level
- **NoData Value**: -32768
- **Data Type**: Int16

## 📊 Tabular Data Formats

### 1. Parquet Format (Primary)

#### Groundwater Observations

**File**: `data/processed/parquet/groundwater_observations.parquet`

**Schema**:
```python
{
  "observation_id": "string",
  "district_id": "string",
  "station_id": "string",
  "observation_date": "datetime64[ns]",
  "water_level_m": "float32",
  "quality_score": "float32",
  "latitude": "float32",
  "longitude": "float32",
  "measurement_method": "category",
  "instrument_id": "string",
  "metadata": "string"  # JSON string
}
```

**Partitioning Strategy**:
```
groundwater_observations/
├── district_id=pune/
│   ├── observation_date=2023-01-01.parquet
│   ├── observation_date=2023-01-15.parquet
│   └── ...
├── district_id=mumbai/
│   ├── observation_date=2023-01-01.parquet
│   └── ...
└── ...
```

#### Satellite Data

**File**: `data/processed/parquet/satellite_data.parquet`

**Schema**:
```python
{
  "pixel_id": "string",           # Unique pixel identifier
  "district_id": "string",
  "acquisition_date": "datetime64[ns]",
  "longitude": "float32",
  "latitude": "float32",
  "ndvi": "float32",              # Normalized Difference Vegetation Index
  "evi": "float32",               # Enhanced Vegetation Index
  "lst_day": "float32",           # Daytime Land Surface Temperature (K)
  "lst_night": "float32",        # Nighttime Land Surface Temperature (K)
  "pixel_qa": "uint16",           # Quality assessment flags
  "cloud_cover": "float32",       # Cloud cover percentage
  "data_source": "string",        # "MODIS", "Landsat", etc.
  "processing_level": "string"    # "L1", "L2", etc.
}
```

### 2. CSV Format (Secondary)

#### Historical Groundwater Data

**File**: `data/raw/historical/cgwb_data.csv`

**Header Row**:
```csv
district_id,district_name,observation_date,water_level_m,quality_score,latitude,longitude,measurement_method,instrument_id,metadata
```

**Sample Data**:
```csv
pune,Pune,2023-01-15,12.5,0.95,19.0948,74.7384,automatic,WL_001,"{"calibration_date":"2023-01-01","accuracy":"A"}"
pune,Pune,2023-02-15,12.8,0.92,19.0948,74.7384,automatic,WL_001,"{"calibration_date":"2023-01-01","accuracy":"A"}"
mumbai,Mumbai,2023-01-15,8.7,0.88,19.0760,72.8777,automatic,WL_002,"{"calibration_date":"2023-01-01","accuracy":"A"}"
```

#### Weather Data

**File**: `data/raw/historical/imd_weather.csv`

**Header Row**:
```csv
station_id,district_id,date,rainfall_mm,temperature_max,temperature_min,humidity,wind_speed
```

**Sample Data**:
```csv
PUNE_001,pune,2023-01-15,0.0,28.5,15.2,65,12.5
PUNE_001,pune,2023-02-15,2.5,31.2,17.8,58,15.2
MUMBAI_001,mumbai,2023-01-15,0.0,29.8,16.1,62,8.7
```

## ⏰ Time Series Formats

### 1. Processed Time Series

#### Monthly Aggregated Data

**File**: `data/processed/parquet/monthly_aggregated.parquet`

**Schema**:
```python
{
  "district_id": "string",
  "year_month": "string",         # "2023-01", "2023-02", etc.
  "water_level_mean": "float32",
  "water_level_median": "float32",
  "water_level_std": "float32",
  "water_level_min": "float32",
  "water_level_max": "float32",
  "observation_count": "int32",
  "quality_score_mean": "float32",
  "rainfall_total_mm": "float32",
  "temperature_max_mean": "float32",
  "ndvi_mean": "float32",
  "fri_score": "float32",         # Forest Resilience Index
  "risk_category": "category"     # "very_low", "low", "medium", "high", "very_high"
}
```

### 2. Model Predictions

#### Prediction Results

**File**: `data/processed/parquet/predictions.parquet`

**Schema**:
```python
{
  "prediction_id": "string",
  "district_id": "string",
  "prediction_date": "datetime64[ns]",
  "horizon_months": "int32",      # 1, 3, 6, 12 months ahead
  "predicted_level": "float32",
  "confidence_lower": "float32",  # 95% confidence interval
  "confidence_upper": "float32",
  "model_version": "string",
  "input_features": "string",     # JSON string of input features
  "shap_values": "string",        # JSON string of SHAP values
  "created_at": "datetime64[ns]"
}
```

## 🤖 Model Data Formats

### 1. XGBoost Models

#### Binary Format

**File Pattern**: `data/models/xgboost/model_*.json`

**Format**: XGBoost JSON format

```json
{
  "learner": {
    "feature_names": ["rainfall_mm", "temperature_max", "ndvi", "water_level_lag_1"],
    "feature_types": ["float", "float", "float", "float"],
    "gradient_booster": {
      "model": {
        "iteration": 0,
        "base_prediction": 0.5,
        "trees": [...]
      }
    }
  },
  "version": "1.0.0"
}
```

#### Metadata Format

**File**: `data/models/xgboost/model_metadata.json`

```json
{
  "model_id": "xgb_20231201_001",
  "model_type": "xgboost",
  "version": "1.0.0",
  "created_date": "2023-12-01T10:30:00Z",
  "training_data": {
    "start_date": "2010-01-01",
    "end_date": "2023-01-01",
    "districts": ["pune", "mumbai", "nagpur"],
    "features": ["rainfall_mm", "temperature_max", "ndvi"],
    "target": "water_level_m",
    "samples": 150000
  },
  "performance": {
    "cv_r2_mean": 0.85,
    "cv_r2_std": 0.03,
    "test_mae": 1.2,
    "test_rmse": 1.8
  },
  "hyperparameters": {
    "n_estimators": 100,
    "max_depth": 6,
    "learning_rate": 0.1,
    "subsample": 0.8
  }
}
```

### 2. LightGBM Models

#### Text Format

**File Pattern**: `data/models/lightgbm/model_*.txt`

```
[LightGBM Model Text Format]
version=v3
num_class=1
num_tree=100
max_depth=6
...

tree
version=v3
num_leaves=31
num_cat=0
split_feature=2 1 0
split_gain=10.5 8.2 6.1
...
```

## ⚙️ Configuration Formats

### 1. YAML Configuration

#### Pipeline Configuration

**File**: `python-pipeline/config/pipeline_config.yaml`

```yaml
# System Configuration
system:
  name: "maharashtra-groundwater-monitor"
  version: "1.0.0"
  environment: "development"
  debug: true

# Data Configuration
data:
  raw_data_path: "../../data/raw"
  processed_data_path: "../../data/processed"
  model_path: "../../data/models"
  output_path: "../../data/outputs"

  # Retention policies (days)
  retention:
    raw_data: 30
    processed_data: 365
    model_data: 730

  # Compression settings
  compression:
    enabled: true
    algorithm: "zstd"
    level: 6

# GEE Configuration
gee:
  authentication:
    method: "service_account"
    credentials_path: "../../credentials/gee_credentials.json"

  export:
    scale: 30
    max_pixels: 1000000000000
    timeout: 3600

  products:
    - name: "MODIS_MOD13A2"
      enabled: true
      temporal_resolution: "16-day"
      bands: ["NDVI", "EVI", "pixel_qa"]

# ML Configuration
ml:
  training:
    test_size: 0.2
    validation_size: 0.1
    cross_validation_folds: 5

  models:
    xgboost:
      enabled: true
      parameters:
        n_estimators: 100
        max_depth: 6
        learning_rate: 0.1

    lightgbm:
      enabled: true
      parameters:
        n_estimators: 100
        max_depth: 6
        learning_rate: 0.1
```

### 2. JSON Configuration

#### Frontend Configuration

**File**: `frontend/src/config/appConfig.js`

```javascript
const APP_CONFIG = {
  app: {
    name: 'Maharashtra Groundwater Monitor',
    version: '1.0.0',
    mode: 'analyst'
  },

  map: {
    defaultCenter: [76.0, 18.5],
    defaultZoom: 7,
    styles: {
      satellite: {
        name: 'Satellite',
        attribution: '&copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
      }
    }
  },

  colorSchemes: {
    fri: {
      veryLow: '#15803d',
      low: '#16a34a',
      medium: '#ca8a04',
      high: '#ea580c',
      critical: '#dc2626'
    }
  }
}
```

## 📤 Export Formats

### 1. Report Formats

#### HTML Report

**Structure**:
```html
<!DOCTYPE html>
<html>
<head>
    <title>District Groundwater Report - Pune</title>
    <meta charset="UTF-8">
    <style>
        /* CSS styles for report formatting */
    </style>
</head>
<body>
    <div class="report-container">
        <header>
            <h1>District Groundwater Report</h1>
            <p>District: Pune | Period: January 2023 - December 2023</p>
        </header>

        <section class="summary">
            <h2>Executive Summary</h2>
            <!-- Summary content -->
        </section>

        <section class="charts">
            <h2>Trend Analysis</h2>
            <!-- Chart images and descriptions -->
        </section>

        <section class="maps">
            <h2>Spatial Analysis</h2>
            <!-- Map images -->
        </section>

        <section class="recommendations">
            <h2>Recommendations</h2>
            <!-- Action items and suggestions -->
        </section>
    </div>
</body>
</html>
```

#### PDF Report

**Structure**:
- **Page 1**: Title page with metadata
- **Page 2-3**: Executive summary and key findings
- **Page 4-6**: Trend analysis with charts
- **Page 7-8**: Spatial analysis with maps
- **Page 9-10**: Detailed statistics and methodology
- **Page 11+**: Appendices and data sources

### 2. Data Export Formats

#### CSV Export

**Header Structure**:
```csv
district_id,district_name,observation_date,water_level_m,quality_score,rainfall_mm,temperature_max,ndvi,fri_score,risk_category
```

**Sample Data**:
```csv
pune,Pune,2023-01-15,12.5,0.95,0.0,28.5,0.65,0.78,medium
pune,Pune,2023-02-15,12.8,0.92,2.5,31.2,0.62,0.75,medium
mumbai,Mumbai,2023-01-15,8.7,0.88,0.0,29.8,0.58,0.82,low
```

#### GeoJSON Export

**Structure**:
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "district_id": "pune",
        "water_level_mean": 12.5,
        "risk_category": "medium",
        "report_date": "2023-12-01"
      },
      "geometry": {
        "type": "Polygon",
        "coordinates": [...]
      }
    }
  ]
}
```

## ✅ Validation Rules

### 1. Data Type Validation

#### Groundwater Observations

```python
# Pandera schema for groundwater data
import pandera as pa

groundwater_schema = pa.DataFrameSchema({
    "district_id": pa.Column(str, nullable=False),
    "observation_date": pa.Column("datetime64[ns]", nullable=False),
    "water_level_m": pa.Column("float32", nullable=False,
                              checks=[pa.Check.ge(0), pa.Check.le(300)]),
    "quality_score": pa.Column("float32", nullable=False,
                              checks=[pa.Check.ge(0), pa.Check.le(1)]),
    "latitude": pa.Column("float32", nullable=False,
                         checks=[pa.Check.ge(15.5), pa.Check.le(22.0)]),
    "longitude": pa.Column("float32", nullable=False,
                          checks=[pa.Check.ge(73.0), pa.Check.le(80.5)]),
    "measurement_method": pa.Column(str, nullable=False,
                                   checks=[pa.Check.isin([
                                       "manual", "automatic", "remote"
                                   ])])
})
```

### 2. Data Quality Validation

#### Completeness Checks

```python
def validate_completeness(data, threshold=0.95):
    """Validate data completeness"""

    total_values = data.size
    missing_values = data.isnull().sum().sum()
    completeness = 1 - (missing_values / total_values)

    if completeness < threshold:
        raise ValueError(f"Data completeness {completeness".2%"} below threshold {threshold".2%"}")

    return completeness
```

#### Range Validation

```python
def validate_value_ranges(data):
    """Validate data value ranges"""

    validation_rules = {
        'water_level_m': {'min': 0, 'max': 300},
        'quality_score': {'min': 0, 'max': 1},
        'rainfall_mm': {'min': 0, 'max': 1000},
        'temperature_max': {'min': -10, 'max': 60},
        'ndvi': {'min': -1, 'max': 1},
        'latitude': {'min': 15.5, 'max': 22.0},
        'longitude': {'min': 73.0, 'max': 80.5}
    }

    for column, rules in validation_rules.items():
        if column in data.columns:
            if data[column].min() < rules['min']:
                raise ValueError(f"{column} below minimum value")
            if data[column].max() > rules['max']:
                raise ValueError(f"{column} above maximum value")

    return True
```

### 3. Spatial Validation

#### Coordinate System Validation

```python
def validate_coordinate_system(gdf):
    """Validate coordinate reference system"""

    if gdf.crs is None:
        raise ValueError("No coordinate system defined")

    if gdf.crs.to_string() != 'EPSG:4326':
        print("Reprojecting to EPSG:4326")
        gdf = gdf.to_crs('EPSG:4326')

    return gdf
```

#### Geometry Validation

```python
def validate_geometries(gdf):
    """Validate geometry data"""

    # Check for invalid geometries
    invalid_geoms = gdf[~gdf.is_valid]
    if len(invalid_geoms) > 0:
        print(f"Found {len(invalid_geoms)} invalid geometries")
        gdf = gdf[gdf.is_valid]

    # Check for empty geometries
    empty_geoms = gdf[gdf.is_empty]
    if len(empty_geoms) > 0:
        print(f"Found {len(empty_geoms)} empty geometries")
        gdf = gdf[~gdf.is_empty]

    return gdf
```

## 🔧 Conversion Utilities

### 1. Format Converters

#### Parquet to CSV Converter

```python
def parquet_to_csv(parquet_path, csv_path):
    """Convert Parquet file to CSV"""

    # Read Parquet
    df = pd.read_parquet(parquet_path)

    # Convert datetime columns to string
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = df[col].dt.strftime('%Y-%m-%d')

    # Save as CSV
    df.to_csv(csv_path, index=False)
    print(f"Converted {parquet_path} to {csv_path}")
```

#### CSV to GeoJSON Converter

```python
def csv_to_geojson(csv_path, geojson_path, lat_col='latitude', lon_col='longitude'):
    """Convert CSV with coordinates to GeoJSON"""

    # Read CSV
    df = pd.read_csv(csv_path)

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
        crs='EPSG:4326'
    )

    # Save as GeoJSON
    gdf.to_file(geojson_path, driver='GeoJSON')
    print(f"Converted {csv_path} to {geojson_path}")
```

### 2. Data Validators

#### Comprehensive Data Validator

```python
class DataFormatValidator:
    """Comprehensive data format validation"""

    def __init__(self):
        self.schemas = self._load_schemas()

    def validate_file(self, file_path, format_type=None):
        """Validate file format and content"""

        # Detect format if not specified
        if format_type is None:
            format_type = self._detect_format(file_path)

        # Load data based on format
        data = self._load_data(file_path, format_type)

        # Apply validation rules
        validation_result = self._validate_data(data, format_type)

        return validation_result

    def _detect_format(self, file_path):
        """Detect file format from extension"""
        extension = Path(file_path).suffix.lower()

        format_map = {
            '.parquet': 'parquet',
            '.csv': 'csv',
            '.geojson': 'geojson',
            '.json': 'json',
            '.tif': 'geotiff',
            '.tiff': 'geotiff'
        }

        return format_map.get(extension, 'unknown')

    def _load_data(self, file_path, format_type):
        """Load data based on format"""

        if format_type == 'parquet':
            return pd.read_parquet(file_path)
        elif format_type == 'csv':
            return pd.read_csv(file_path)
        elif format_type == 'geojson':
            return gpd.read_file(file_path)
        elif format_type == 'json':
            with open(file_path) as f:
                return json.load(f)
        else:
            raise ValueError(f"Unsupported format: {format_type}")

    def _validate_data(self, data, format_type):
        """Apply format-specific validation"""

        if format_type == 'parquet':
            return self._validate_parquet(data)
        elif format_type == 'csv':
            return self._validate_csv(data)
        elif format_type == 'geojson':
            return self._validate_geojson(data)
        else:
            return {'valid': False, 'errors': ['Unsupported format']}
```

---

**Data format specifications complete!** 📋 Ready for implementation and validation.