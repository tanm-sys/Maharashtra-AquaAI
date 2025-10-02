# Data Setup and Directory Structure Guide

This comprehensive guide covers setting up the data directory structure, initializing data storage, and configuring data management for the Maharashtra Groundwater Monitoring System.

## Prerequisites

- **Project Setup**: Complete GEE, Python, and React setup
- **Storage Space**: At least 2GB free space for data
- **Permissions**: Write access to project directory
- **Google Earth Engine**: Authenticated and initialized

## Step 1: Directory Structure Creation

### 1.1 Create Data Directories

```bash
# Navigate to project root
cd maharashtra-groundwater-monitor

# Create main data directory structure
mkdir -p data/{raw,processed,outputs,models,temp,archive}
mkdir -p data/raw/{gee_exports,historical,validation}
mkdir -p data/processed/{parquet,csv,geojson,cog}
mkdir -p data/outputs/{reports,maps,charts,export}
mkdir -p data/models/{xgboost,lightgbm,random_forest,ensemble}
mkdir -p data/temp/{processing,cache,scratch}
mkdir -p data/archive/{old,yearly,monthly}

# Create logs directory
mkdir -p logs

# Create credentials directory
mkdir -p credentials
```

### 1.2 Set Directory Permissions

```bash
# Set appropriate permissions
chmod 755 data/
chmod 755 data/*/
chmod 777 data/temp/
chmod 700 credentials/

# Verify structure
tree data/ -a -I '.gitkeep'
```

### 1.3 Create Placeholder Files

```bash
# Create .gitkeep files to preserve empty directories in Git
find data/ -type d -empty -exec touch {}/.gitkeep \;

# Create logs directory with initial files
touch logs/monitor.log
touch logs/gee_exports.log
touch logs/pipeline.log
```

## Step 2: Data Configuration

### 2.1 Create Data Configuration File

Create `data_config.yaml`:

```yaml
# Data Management Configuration
data:
  # Base paths
  base_path: "./data"
  raw_path: "./data/raw"
  processed_path: "./data/processed"
  outputs_path: "./data/outputs"
  models_path: "./data/models"
  temp_path: "./data/temp"
  archive_path: "./data/archive"

  # Data retention policies (days)
  retention:
    raw_data: 30
    processed_data: 365
    temp_files: 7
    logs: 90

  # Compression settings
  compression:
    enabled: true
    algorithm: "zstd"  # zstd, lz4, gzip
    level: 6
    min_file_size: 1024  # bytes

  # Validation settings
  validation:
    strict_mode: false
    quality_threshold: 0.8
    duplicate_check: true

  # Backup settings
  backup:
    enabled: true
    frequency: "weekly"  # daily, weekly, monthly
    destination: "./backups"
    retention: 30  # days
```

### 2.2 Create Environment Configuration

Create `.env` file in project root:

```env
# Data Configuration
DATA_RAW_PATH=./data/raw
DATA_PROCESSED_PATH=./data/processed
DATA_OUTPUTS_PATH=./data/outputs
DATA_MODELS_PATH=./data/models
DATA_TEMP_PATH=./data/temp

# Data Processing Settings
MAX_FILE_SIZE=100MB
COMPRESSION_ENABLED=true
VALIDATION_STRICT=false

# GEE Export Settings
GEE_EXPORT_PATH=./data/raw/gee_exports
GEE_EXPORT_SCALE=30
GEE_MAX_PIXELS=1000000000000

# Logging
LOG_DATA_OPERATIONS=true
LOG_PATH=./logs/data_operations.log
```

## Step 3: Initial Data Setup

### 3.1 Download Base Datasets

```bash
# Create data initialization script
cat > scripts/init_data.py << 'EOF'
#!/usr/bin/env python3
"""
Data initialization script for Maharashtra Groundwater Monitor
"""

import os
import json
import requests
from pathlib import Path

def create_directories():
    """Create required directory structure"""
    directories = [
        "data/raw/gee_exports",
        "data/raw/historical",
        "data/processed/parquet",
        "data/processed/csv",
        "data/outputs/reports",
        "data/models/xgboost",
        "data/temp/processing"
    ]

    for dir_path in directories:
        Path(dir_path).mkdir(parents=True, exist_ok=True)
        print(f"Created directory: {dir_path}")

def download_base_boundaries():
    """Download Maharashtra administrative boundaries"""
    boundaries_url = "https://raw.githubusercontent.com/maharashtra-gis/boundaries/main/maharashtra_districts.geojson"

    try:
        response = requests.get(boundaries_url)
        response.raise_for_status()

        with open("data/raw/maharashtra_boundaries.geojson", 'w') as f:
            f.write(response.text)
        print("Downloaded Maharashtra boundaries")

    except requests.RequestException as e:
        print(f"Failed to download boundaries: {e}")
        print("Creating placeholder boundaries file...")
        create_placeholder_boundaries()

def create_placeholder_boundaries():
    """Create placeholder boundaries file"""
    placeholder = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "name": "Maharashtra",
                    "districts": 36
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[73.0, 15.5], [80.5, 15.5], [80.5, 22.0], [73.0, 22.0], [73.0, 15.5]]]
                }
            }
        ]
    }

    with open("data/raw/maharashtra_boundaries.geojson", 'w') as f:
        json.dump(placeholder, f, indent=2)
    print("Created placeholder boundaries file")

def create_metadata():
    """Create data metadata file"""
    metadata = {
        "project": "Maharashtra Groundwater Monitor",
        "version": "1.0.0",
        "created_date": "2024-01-01",
        "data_sources": {
            "satellite": ["MODIS", "Landsat", "SRTM"],
            "groundwater": ["CGWB", "State Records"],
            "weather": ["IMD"],
            "administrative": ["Maharashtra GIS"]
        },
        "coordinate_system": "EPSG:4326",
        "geographic_bounds": {
            "north": 22.0,
            "south": 15.5,
            "east": 80.5,
            "west": 73.0
        }
    }

    with open("data/metadata.json", 'w') as f:
        json.dump(metadata, f, indent=2)
    print("Created metadata file")

if __name__ == "__main__":
    print("Initializing data directories and base datasets...")
    create_directories()
    download_base_boundaries()
    create_metadata()
    print("Data initialization complete!")
EOF

# Make script executable and run
chmod +x scripts/init_data.py
python scripts/init_data.py
```

### 3.2 Initialize Data Catalog

```python
# Create data catalog initialization
cat > scripts/init_catalog.py << 'EOF'
#!/usr/bin/env python3
"""
Initialize data catalog for tracking datasets
"""

import json
import pandas as pd
from pathlib import Path
from datetime import datetime

def create_data_catalog():
    """Create initial data catalog"""

    catalog = {
        "metadata": {
            "version": "1.0.0",
            "created": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat()
        },
        "datasets": {
            "boundaries": {
                "id": "maharashtra_boundaries",
                "name": "Maharashtra Administrative Boundaries",
                "type": "vector",
                "format": "GeoJSON",
                "path": "data/raw/maharashtra_boundaries.geojson",
                "size_mb": 0,
                "record_count": 36,
                "source": "Maharashtra GIS",
                "license": "Open Data",
                "quality_score": 1.0,
                "last_updated": datetime.now().isoformat()
            }
        },
        "processing_status": {
            "gee_exports": "pending",
            "data_ingestion": "pending",
            "feature_engineering": "pending",
            "model_training": "pending"
        }
    }

    # Write catalog
    with open("data/data_catalog.json", 'w') as f:
        json.dump(catalog, f, indent=2)

    print("Created data catalog")

def create_validation_schemas():
    """Create data validation schemas"""

    schemas = {
        "groundwater_observations": {
            "district_id": "string",
            "observation_date": "datetime64[ns]",
            "water_level_m": "float64",
            "quality_score": "float64",
            "measurement_method": "category",
            "latitude": "float64",
            "longitude": "float64"
        },
        "satellite_data": {
            "product_id": "string",
            "acquisition_date": "datetime64[ns]",
            "ndvi": "float32",
            "evi": "float32",
            "lst": "float32",
            "pixel_qa": "uint16",
            "district_id": "string"
        }
    }

    # Save schemas as JSON
    with open("data/validation_schemas.json", 'w') as f:
        json.dump(schemas, f, indent=2)

    print("Created validation schemas")

if __name__ == "__main__":
    create_data_catalog()
    create_validation_schemas()
    print("Catalog initialization complete!")
EOF

# Run catalog initialization
python scripts/init_catalog.py
```

## Step 4: GEE Data Export Setup

### 4.1 Configure Export Parameters

Create `gee_export_config.yaml`:

```yaml
# GEE Export Configuration
gee_exports:
  # Export settings
  export:
    scale: 30  # meters per pixel
    max_pixels: 1000000000000
    timeout: 3600  # seconds
    retry_attempts: 3

  # Data products to export
  products:
    modis_ndvi:
      collection: "MODIS/006/MOD13A2"
      bands: ["NDVI", "EVI", "pixel_qa"]
      temporal_resolution: "16-day"
      start_date: "2020-01-01"
      end_date: "2024-12-31"

    modis_lst:
      collection: "MODIS/006/MOD11A2"
      bands: ["LST_Day_1km", "LST_Night_1km"]
      temporal_resolution: "8-day"
      start_date: "2020-01-01"
      end_date: "2024-12-31"

    landsat:
      collection: "LANDSAT/LC08/C02/T1_L2"
      bands: ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]
      temporal_resolution: "16-day"
      start_date: "2020-01-01"
      end_date: "2024-12-31"

    elevation:
      collection: "USGS/SRTMGL1_003"
      bands: ["elevation"]
      temporal_resolution: "static"
      start_date: "2020-01-01"
      end_date: "2020-01-01"

  # Geographic regions
  regions:
    maharashtra:
      bounds: [73.0, 15.5, 80.5, 22.0]
      districts: 36
      area_km2: 307713

    # Individual districts (subset for testing)
    pune_district:
      bounds: [73.5, 18.0, 74.5, 19.0]
      area_km2: 15643
```

### 4.2 Create Export Script

```python
# Create GEE export script
cat > scripts/gee_initial_export.py << 'EOF'
#!/usr/bin/env python3
"""
Initial GEE data export script
"""

import ee
import json
from datetime import datetime
from pathlib import Path

def initialize_gee():
    """Initialize Google Earth Engine"""
    try:
        ee.Initialize()
        print("✅ Earth Engine initialized successfully")
        return True
    except Exception as e:
        print(f"❌ Earth Engine initialization failed: {e}")
        return False

def create_maarashtra_region():
    """Create Maharashtra region geometry"""
    return ee.Geometry.Rectangle([73.0, 15.5, 80.5, 22.0])

def export_modis_data():
    """Export MODIS NDVI and LST data"""

    region = create_maarashtra_region()

    # MODIS NDVI
    modis_ndvi = ee.ImageCollection('MODIS/006/MOD13A2') \
        .filterDate('2023-01-01', '2024-01-01') \
        .filterBounds(region) \
        .select(['NDVI', 'EVI', 'pixel_qa'])

    # Export NDVI composite
    ndvi_composite = modis_ndvi.select('NDVI').mean()

    task_ndvi = ee.batch.Export.image.toDrive(
        image=ndvi_composite,
        description='maharashtra_ndvi_2023',
        folder='maharashtra_gwm_exports',
        fileNamePrefix='maharashtra_ndvi_2023',
        scale=500,
        region=region,
        maxPixels=1e12,
        fileFormat='GeoTIFF'
    )

    task_ndvi.start()
    print(f"✅ MODIS NDVI export started: {task_ndvi.id}")

    # MODIS LST
    modis_lst = ee.ImageCollection('MODIS/006/MOD11A2') \
        .filterDate('2023-01-01', '2024-01-01') \
        .filterBounds(region) \
        .select(['LST_Day_1km', 'LST_Night_1km'])

    lst_composite = modis_lst.select('LST_Day_1km').mean()

    task_lst = ee.batch.Export.image.toDrive(
        image=lst_composite,
        description='maharashtra_lst_2023',
        folder='maharashtra_gwm_exports',
        fileNamePrefix='maharashtra_lst_2023',
        scale=1000,
        region=region,
        maxPixels=1e12,
        fileFormat='GeoTIFF'
    )

    task_lst.start()
    print(f"✅ MODIS LST export started: {task_lst.id}")

def export_elevation_data():
    """Export SRTM elevation data"""

    region = create_maarashtra_region()

    elevation = ee.Image('USGS/SRTMGL1_003').clip(region)

    task = ee.batch.Export.image.toDrive(
        image=elevation,
        description='maharashtra_elevation',
        folder='maharashtra_gwm_exports',
        fileNamePrefix='maharashtra_elevation',
        scale=30,
        region=region,
        maxPixels=1e12,
        fileFormat='GeoTIFF'
    )

    task.start()
    print(f"✅ Elevation export started: {task.id}")

def main():
    """Main export function"""
    print("🚀 Starting initial GEE data exports...")

    if not initialize_gee():
        return

    try:
        export_modis_data()
        export_elevation_data()
        print("✅ All exports started successfully!")
        print("📋 Check export status with: earthengine task list")

    except Exception as e:
        print(f"❌ Export failed: {e}")

if __name__ == "__main__":
    main()
EOF

# Make script executable
chmod +x scripts/gee_initial_export.py
```

## Step 5: Historical Data Setup

### 5.1 Create Historical Data Structure

```bash
# Create historical data directories
mkdir -p data/raw/historical/{cgwb,imd,state_records,validation}

# Create sample historical data files
cat > data/raw/historical/cgwb_sample.csv << 'EOF'
district_id,district_name,observation_date,water_level_m,quality_score,latitude,longitude
1,Ahmednagar,2023-01-15,12.5,0.95,19.0948,74.7384
1,Ahmednagar,2023-02-15,12.8,0.92,19.0948,74.7384
1,Ahmednagar,2023-03-15,13.2,0.94,19.0948,74.7384
2,Akola,2023-01-15,8.7,0.88,20.7059,77.0219
2,Akola,2023-02-15,8.9,0.91,20.7059,77.0219
2,Akola,2023-03-15,9.1,0.89,20.7059,77.0219
EOF

# Create IMD weather data sample
cat > data/raw/historical/imd_sample.csv << 'EOF'
district_id,date,rainfall_mm,temperature_max,temperature_min,humidity
1,2023-01-15,0.0,28.5,15.2,65
1,2023-02-15,2.5,31.2,17.8,58
1,2023-03-15,0.0,34.1,20.5,52
2,2023-01-15,0.0,29.8,16.1,62
2,2023-02-15,1.2,32.5,18.9,55
2,2023-03-15,0.0,35.2,21.3,48
EOF
```

### 5.2 Create Data Validation Rules

```python
# Create validation rules script
cat > scripts/setup_validation.py << 'EOF'
#!/usr/bin/env python3
"""
Setup data validation rules and schemas
"""

import json
import pandas as pd
from pathlib import Path

def create_validation_rules():
    """Create comprehensive validation rules"""

    rules = {
        "groundwater_levels": {
            "required_columns": [
                "district_id", "observation_date", "water_level_m",
                "latitude", "longitude", "quality_score"
            ],
            "data_types": {
                "district_id": "int64",
                "observation_date": "datetime64[ns]",
                "water_level_m": "float64",
                "latitude": "float64",
                "longitude": "float64",
                "quality_score": "float64"
            },
            "value_ranges": {
                "water_level_m": {"min": 0, "max": 300},
                "latitude": {"min": 15.5, "max": 22.0},
                "longitude": {"min": 73.0, "max": 80.5},
                "quality_score": {"min": 0.0, "max": 1.0}
            }
        },
        "satellite_data": {
            "required_columns": [
                "product_id", "acquisition_date", "district_id",
                "ndvi", "evi", "lst", "pixel_qa"
            ],
            "data_types": {
                "product_id": "string",
                "acquisition_date": "datetime64[ns]",
                "district_id": "string",
                "ndvi": "float32",
                "evi": "float32",
                "lst": "float32",
                "pixel_qa": "uint16"
            },
            "value_ranges": {
                "ndvi": {"min": -1.0, "max": 1.0},
                "evi": {"min": -1.0, "max": 1.0},
                "lst": {"min": 12000, "max": 16000}  # Kelvin * 100
            }
        }
    }

    # Save validation rules
    with open("data/validation_rules.json", 'w') as f:
        json.dump(rules, f, indent=2)

    print("✅ Created validation rules")

def create_quality_framework():
    """Create data quality assessment framework"""

    quality_framework = {
        "completeness": {
            "threshold": 0.95,
            "weight": 0.3,
            "description": "Percentage of non-missing values"
        },
        "accuracy": {
            "threshold": 0.85,
            "weight": 0.25,
            "description": "Agreement with reference data"
        },
        "consistency": {
            "threshold": 0.90,
            "weight": 0.2,
            "description": "Internal consistency checks"
        },
        "timeliness": {
            "threshold": 0.80,
            "weight": 0.15,
            "description": "Data currency and update frequency"
        },
        "validity": {
            "threshold": 0.95,
            "weight": 0.1,
            "description": "Data format and range validity"
        }
    }

    with open("data/quality_framework.json", 'w') as f:
        json.dump(quality_framework, f, indent=2)

    print("✅ Created quality framework")

if __name__ == "__main__":
    create_validation_rules()
    create_quality_framework()
    print("Validation setup complete!")
EOF

# Run validation setup
python scripts/setup_validation.py
```

## Step 6: Data Processing Pipeline Setup

### 6.1 Create Processing Configuration

```yaml
# data/processing_config.yaml
processing:
  # Pipeline stages
  stages:
    - name: "data_ingestion"
      enabled: true
      priority: 1
      max_workers: 2

    - name: "data_validation"
      enabled: true
      priority: 2
      strict_mode: false

    - name: "feature_engineering"
      enabled: true
      priority: 3
      chunk_size: 1000

    - name: "model_training"
      enabled: true
      priority: 4
      cross_validation_folds: 5

  # Output formats
  outputs:
    parquet:
      enabled: true
      compression: "zstd"
      row_group_size: 100000

    csv:
      enabled: true
      compression: "gzip"

    geojson:
      enabled: true
      simplify_tolerance: 0.001

  # Performance settings
  performance:
    max_memory_gb: 8
    temp_directory: "./data/temp"
    cleanup_temp: true
```

### 6.2 Create Initial Processing Script

```python
# Create initial processing script
cat > scripts/initial_processing.py << 'EOF'
#!/usr/bin/env python3
"""
Initial data processing script
"""

import pandas as pd
import geopandas as gpd
from pathlib import Path
import json
import logging

def setup_logging():
    """Setup logging configuration"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('logs/initial_processing.log'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def load_historical_data():
    """Load and validate historical groundwater data"""

    logger = logging.getLogger(__name__)

    try:
        # Load CGWB data
        cgwb_df = pd.read_csv('data/raw/historical/cgwb_sample.csv')
        logger.info(f"Loaded CGWB data: {cgwb_df.shape}")

        # Load IMD weather data
        imd_df = pd.read_csv('data/raw/historical/imd_sample.csv')
        logger.info(f"Loaded IMD data: {imd_df.shape}")

        # Basic validation
        assert not cgwb_df.empty, "CGWB data is empty"
        assert not imd_df.empty, "IMD data is empty"

        return cgwb_df, imd_df

    except Exception as e:
        logger.error(f"Failed to load historical data: {e}")
        raise

def process_groundwater_data(cgwb_df):
    """Process and clean groundwater data"""

    logger = logging.getLogger(__name__)

    # Convert date column
    cgwb_df['observation_date'] = pd.to_datetime(cgwb_df['observation_date'])

    # Sort by district and date
    cgwb_df = cgwb_df.sort_values(['district_id', 'observation_date'])

    # Remove duplicates
    cgwb_df = cgwb_df.drop_duplicates()

    # Add calculated fields
    cgwb_df['water_level_category'] = pd.cut(
        cgwb_df['water_level_m'],
        bins=[0, 5, 10, 20, 50, 300],
        labels=['very_shallow', 'shallow', 'moderate', 'deep', 'very_deep']
    )

    logger.info(f"Processed groundwater data: {cgwb_df.shape}")
    return cgwb_df

def create_district_summary(cgwb_df):
    """Create district-level summary statistics"""

    logger = logging.getLogger(__name__)

    # Group by district
    district_summary = cgwb_df.groupby('district_id').agg({
        'water_level_m': ['mean', 'std', 'min', 'max', 'count'],
        'quality_score': 'mean'
    }).round(3)

    # Flatten column names
    district_summary.columns = ['_'.join(col).strip() for col in district_summary.columns.values]
    district_summary = district_summary.reset_index()

    # Add district names
    district_names = {
        1: 'Ahmednagar',
        2: 'Akola',
        # Add more districts as needed
    }

    district_summary['district_name'] = district_summary['district_id'].map(district_names)

    logger.info(f"Created district summary: {district_summary.shape}")
    return district_summary

def save_processed_data(cgwb_df, district_summary):
    """Save processed data to appropriate formats"""

    logger = logging.getLogger(__name__)

    # Create processed directory if it doesn't exist
    Path('data/processed/csv').mkdir(parents=True, exist_ok=True)
    Path('data/processed/parquet').mkdir(parents=True, exist_ok=True)

    # Save as CSV
    cgwb_df.to_csv('data/processed/csv/groundwater_processed.csv', index=False)
    district_summary.to_csv('data/processed/csv/district_summary.csv', index=False)

    # Save as Parquet (more efficient)
    cgwb_df.to_parquet('data/processed/parquet/groundwater_processed.parquet', index=False)
    district_summary.to_parquet('data/processed/parquet/district_summary.parquet', index=False)

    logger.info("✅ Saved processed data")

def update_data_catalog():
    """Update data catalog with new datasets"""

    logger = logging.getLogger(__name__)

    # Load existing catalog
    with open('data/data_catalog.json', 'r') as f:
        catalog = json.load(f)

    # Add new datasets
    catalog['datasets']['groundwater_processed'] = {
        'id': 'groundwater_processed',
        'name': 'Processed Groundwater Observations',
        'type': 'tabular',
        'format': 'Parquet',
        'path': 'data/processed/parquet/groundwater_processed.parquet',
        'record_count': len(pd.read_parquet('data/processed/parquet/groundwater_processed.parquet')),
        'quality_score': 0.95,
        'last_updated': pd.Timestamp.now().isoformat()
    }

    # Save updated catalog
    with open('data/data_catalog.json', 'w') as f:
        json.dump(catalog, f, indent=2)

    logger.info("✅ Updated data catalog")

def main():
    """Main processing function"""
    logger = setup_logging()
    logger.info("🚀 Starting initial data processing...")

    try:
        # Load data
        cgwb_df, imd_df = load_historical_data()

        # Process groundwater data
        processed_df = process_groundwater_data(cgwb_df)

        # Create summaries
        district_summary = create_district_summary(processed_df)

        # Save results
        save_processed_data(processed_df, district_summary)

        # Update catalog
        update_data_catalog()

        logger.info("✅ Initial data processing completed successfully!")

    except Exception as e:
        logger.error(f"❌ Processing failed: {e}")
        raise

if __name__ == "__main__":
    main()
EOF

# Make script executable
chmod +x scripts/initial_processing.py
```

## Step 7: Data Management Tools

### 7.1 Create Data Management Script

```python
# Create data management utilities
cat > scripts/data_manager.py << 'EOF'
#!/usr/bin/env python3
"""
Data management utilities for the Maharashtra Groundwater Monitor
"""

import shutil
import json
from pathlib import Path
from datetime import datetime, timedelta
import logging

class DataManager:
    """Data management utilities"""

    def __init__(self, base_path="./data"):
        self.base_path = Path(base_path)
        self.logger = self._setup_logging()

    def _setup_logging(self):
        """Setup logging"""
        logging.basicConfig(level=logging.INFO)
        return logging.getLogger(__name__)

    def cleanup_temp_files(self, max_age_hours=24):
        """Clean up temporary files older than max_age_hours"""

        temp_dir = self.base_path / "temp"
        if not temp_dir.exists():
            return

        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)

        for file_path in temp_dir.rglob("*"):
            if file_path.is_file():
                file_mtime = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_mtime < cutoff_time:
                    file_path.unlink()
                    self.logger.info(f"Removed temp file: {file_path}")

    def archive_old_data(self, retention_days=365):
        """Archive data older than retention_days"""

        cutoff_date = datetime.now() - timedelta(days=retention_days)

        # Archive processed data
        processed_dir = self.base_path / "processed"
        archive_dir = self.base_path / "archive" / f"processed_{datetime.now().strftime('%Y%m%d')}"

        for file_path in processed_dir.rglob("*.csv"):
            # Check if file should be archived (simplified logic)
            if "old" in file_path.name:
                archive_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(file_path), str(archive_dir))
                self.logger.info(f"Archived file: {file_path}")

    def get_storage_stats(self):
        """Get storage statistics"""

        stats = {}

        for dir_path in self.base_path.rglob("*"):
            if dir_path.is_dir():
                dir_size = sum(f.stat().st_size for f in dir_path.rglob("*") if f.is_file())
                stats[str(dir_path.relative_to(self.base_path))] = {
                    "size_mb": dir_size / (1024 * 1024),
                    "file_count": len(list(dir_path.rglob("*")))
                }

        return stats

    def validate_data_integrity(self):
        """Validate data integrity across all datasets"""

        issues = []

        # Check for missing critical files
        critical_files = [
            "data/raw/maharashtra_boundaries.geojson",
            "data/data_catalog.json",
            "data/validation_rules.json"
        ]

        for file_path in critical_files:
            if not Path(file_path).exists():
                issues.append(f"Missing critical file: {file_path}")

        # Check data catalog consistency
        catalog_path = self.base_path / "data_catalog.json"
        if catalog_path.exists():
            try:
                with open(catalog_path) as f:
                    catalog = json.load(f)

                # Validate catalog structure
                if "datasets" not in catalog:
                    issues.append("Data catalog missing 'datasets' section")

            except json.JSONDecodeError:
                issues.append("Data catalog is not valid JSON")

        return issues

def main():
    """Main data management function"""

    manager = DataManager()

    print("🧹 Cleaning up temporary files...")
    manager.cleanup_temp_files()

    print("📊 Getting storage statistics...")
    stats = manager.get_storage_stats()
    for path, info in stats.items():
        if info["size_mb"] > 0:
            print(f"  {path}: {info['size_mb']".2f"} MB, {info['file_count']} files")

    print("🔍 Validating data integrity...")
    issues = manager.validate_data_integrity()
    if issues:
        print("❌ Issues found:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print("✅ Data integrity validation passed")

if __name__ == "__main__":
    main()
EOF

# Make script executable
chmod +x scripts/data_manager.py
```

## Step 8: Testing and Verification

### 8.1 Create Data Verification Script

```python
# Create data verification script
cat > scripts/verify_setup.py << 'EOF'
#!/usr/bin/env python3
"""
Verify data setup and configuration
"""

import json
from pathlib import Path
import pandas as pd

def verify_directory_structure():
    """Verify directory structure exists"""
    required_dirs = [
        "data/raw",
        "data/processed",
        "data/outputs",
        "data/models",
        "data/temp",
        "logs"
    ]

    missing_dirs = []
    for dir_path in required_dirs:
        if not Path(dir_path).exists():
            missing_dirs.append(dir_path)

    return missing_dirs

def verify_critical_files():
    """Verify critical files exist and are valid"""
    critical_files = [
        "data/raw/maharashtra_boundaries.geojson",
        "data/data_catalog.json",
        "data/validation_rules.json",
        "data/quality_framework.json"
    ]

    missing_files = []
    invalid_files = []

    for file_path in critical_files:
        path = Path(file_path)
        if not path.exists():
            missing_files.append(file_path)
        else:
            # Try to parse as JSON if it's a JSON file
            if file_path.endswith('.json'):
                try:
                    with open(path) as f:
                        json.load(f)
                except json.JSONDecodeError:
                    invalid_files.append(file_path)

    return missing_files, invalid_files

def verify_sample_data():
    """Verify sample data is present and valid"""
    sample_files = [
        "data/raw/historical/cgwb_sample.csv",
        "data/raw/historical/imd_sample.csv"
    ]

    for file_path in sample_files:
        path = Path(file_path)
        if path.exists():
            try:
                df = pd.read_csv(path)
                print(f"  ✅ {file_path}: {df.shape[0]} rows, {df.shape[1]} columns")
            except Exception as e:
                print(f"  ❌ {file_path}: Invalid CSV - {e}")
        else:
            print(f"  ⚠️  {file_path}: Not found")

def main():
    """Main verification function"""
    print("🔍 Verifying data setup...\n")

    # Check directory structure
    missing_dirs = verify_directory_structure()
    if missing_dirs:
        print("❌ Missing directories:")
        for dir_path in missing_dirs:
            print(f"  - {dir_path}")
    else:
        print("✅ Directory structure is complete")

    # Check critical files
    missing_files, invalid_files = verify_critical_files()
    if missing_files or invalid_files:
        if missing_files:
            print("❌ Missing files:")
            for file_path in missing_files:
                print(f"  - {file_path}")
        if invalid_files:
            print("❌ Invalid JSON files:")
            for file_path in invalid_files:
                print(f"  - {file_path}")
    else:
        print("✅ All critical files are present and valid")

    # Check sample data
    print("\n📊 Sample data verification:")
    verify_sample_data()

    print("\n✅ Data setup verification complete!")

if __name__ == "__main__":
    main()
EOF

# Make script executable and run verification
chmod +x scripts/verify_setup.py
python scripts/verify_setup.py
```

## Step 9: Automation Setup

### 9.1 Create Data Pipeline Scheduler

```python
# Create pipeline scheduler
cat > scripts/schedule_pipeline.py << 'EOF'
#!/usr/bin/env python3
"""
Automated pipeline scheduler
"""

import schedule
import time
import subprocess
from datetime import datetime
import logging

def run_daily_processing():
    """Run daily data processing tasks"""
    print(f"🕐 Running daily processing at {datetime.now()}")

    try:
        # Run data processing
        subprocess.run(['python', 'scripts/initial_processing.py'], check=True)

        # Run data management
        subprocess.run(['python', 'scripts/data_manager.py'], check=True)

        print("✅ Daily processing completed successfully")

    except subprocess.CalledProcessError as e:
        print(f"❌ Daily processing failed: {e}")

def run_weekly_maintenance():
    """Run weekly maintenance tasks"""
    print(f"🕐 Running weekly maintenance at {datetime.now()}")

    try:
        # Archive old data
        subprocess.run(['python', '-c', 'from scripts.data_manager import DataManager; dm = DataManager(); dm.archive_old_data()'], check=True)

        print("✅ Weekly maintenance completed successfully")

    except subprocess.CalledProcessError as e:
        print(f"❌ Weekly maintenance failed: {e}")

def setup_schedule():
    """Setup automated schedule"""

    # Daily tasks at 2 AM
    schedule.every().day.at("02:00").do(run_daily_processing)

    # Weekly tasks on Sunday at 3 AM
    schedule.every().sunday.at("03:00").do(run_weekly_maintenance)

    print("📅 Scheduler setup complete")
    print("📋 Scheduled tasks:")
    print("  - Daily processing: 02:00")
    print("  - Weekly maintenance: Sunday 03:00")

def run_scheduler():
    """Run the scheduler"""
    setup_schedule()

    print("🚀 Starting data pipeline scheduler...")
    print("Press Ctrl+C to stop")

    try:
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute

    except KeyboardInterrupt:
        print("\n🛑 Scheduler stopped by user")

if __name__ == "__main__":
    run_scheduler()
EOF

# Make script executable
chmod +x scripts/schedule_pipeline.py
```

## Step 10: Documentation and Help

### 10.1 Create Data Setup Documentation

```bash
# Create data setup README
cat > data/README.md << 'EOF'
# Data Directory Structure

This directory contains all data files for the Maharashtra Groundwater Monitoring System.

## Directory Structure

```
data/
├── raw/                          # Raw input data
│   ├── gee_exports/             # Google Earth Engine exports
│   ├── historical/              # Historical groundwater and weather data
│   │   ├── cgwb_sample.csv      # CGWB groundwater observations
│   │   ├── imd_sample.csv       # IMD weather data
│   │   └── validation/          # Validation datasets
│   └── maharashtra_boundaries.geojson  # Administrative boundaries
├── processed/                   # Processed and cleaned data
│   ├── csv/                     # CSV format outputs
│   ├── parquet/                 # Parquet format (recommended)
│   └── geojson/                 # GeoJSON format outputs
├── outputs/                     # Analysis results and reports
│   ├── reports/                 # Generated reports
│   ├── maps/                    # Map exports
│   └── charts/                  # Chart exports
├── models/                      # Trained ML models
│   ├── xgboost/                 # XGBoost models
│   ├── lightgbm/                # LightGBM models
│   └── random_forest/           # Random Forest models
├── temp/                        # Temporary processing files
│   ├── processing/               # Processing intermediates
│   ├── cache/                   # Cache files
│   └── scratch/                 # Scratch space
├── archive/                     # Archived old data
└── metadata.json                # Data catalog and metadata
```

## Data Files

### Critical Files
- `maharashtra_boundaries.geojson` - Administrative boundaries
- `data_catalog.json` - Dataset catalog and metadata
- `validation_rules.json` - Data validation rules
- `quality_framework.json` - Data quality assessment framework

### Data Formats
- **Parquet**: Primary format for tabular data (recommended)
- **CSV**: Human-readable format for small datasets
- **GeoJSON**: Geographic vector data format
- **GeoTIFF**: Raster data format (from GEE exports)

## Usage

### Loading Data in Python
```python
import pandas as pd
import geopandas as gpd

# Load processed groundwater data
gw_data = pd.read_parquet('data/processed/parquet/groundwater_processed.parquet')

# Load boundaries
boundaries = gpd.read_file('data/raw/maharashtra_boundaries.geojson')

# Load data catalog
import json
with open('data/data_catalog.json') as f:
    catalog = json.load(f)
```

### Adding New Data
1. Place raw data in appropriate `data/raw/` subdirectory
2. Update `data_catalog.json` with new dataset metadata
3. Run validation scripts to ensure data quality
4. Process data using pipeline scripts

## Maintenance

### Regular Tasks
- Run `python scripts/data_manager.py` for cleanup
- Monitor storage usage in `logs/data_operations.log`
- Archive old data using `python scripts/data_manager.py`

### Troubleshooting
- Check `logs/initial_processing.log` for processing errors
- Verify data integrity with `python scripts/verify_setup.py`
- Review validation rules in `validation_rules.json`

## Data Sources

- **CGWB**: Central Ground Water Board historical data
- **IMD**: India Meteorological Department weather data
- **GEE**: Google Earth Engine satellite data
- **Maharashtra GIS**: Administrative boundaries

## Security Note

Ensure sensitive data is properly secured:
- Groundwater well locations may be sensitive
- Historical monitoring data should be protected
- Access controls should be implemented for production use
EOF
```

## Summary

You have successfully set up the complete data directory structure and initial configuration for the Maharashtra Groundwater Monitoring System. The setup includes:

✅ **Directory Structure**: Organized data storage with proper permissions
✅ **Configuration Files**: YAML and JSON configuration for data management
✅ **Initial Data**: Sample datasets and boundary files
✅ **Processing Scripts**: Automated data processing and validation
✅ **Management Tools**: Scripts for maintenance and monitoring
✅ **Documentation**: Comprehensive documentation for data management

## Next Steps

1. **Run Initial Export**: Execute `python scripts/gee_initial_export.py` to get satellite data
2. **Process Data**: Run `python scripts/initial_processing.py` to process sample data
3. **Verify Setup**: Run `python scripts/verify_setup.py` to verify everything works
4. **Schedule Automation**: Set up automated processing with `python scripts/schedule_pipeline.py`

---

**Data setup complete!** 📊 Ready for groundwater monitoring operations.