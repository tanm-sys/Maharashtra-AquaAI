# Google Earth Engine Setup Guide

This guide provides comprehensive instructions for setting up Google Earth Engine (GEE) authentication and configuration for the Maharashtra Groundwater Monitoring System.

## Prerequisites

- **Google Account** with access to Google Earth Engine
- **Python** >= 3.8 installed
- **Earth Engine Python API** installed (`pip install earthengine-api`)

## Step 1: Google Earth Engine Account Setup

### 1.1 Request Access to Google Earth Engine

1. **Visit Google Earth Engine Registration**
   - Navigate to: https://earthengine.google.com/signup/
   - Sign in with your Google account

2. **Complete Registration Form**
   - Select your organization type (Academic, Government, NGO, etc.)
   - Provide justification for groundwater monitoring research
   - Submit the form for review

3. **Wait for Approval**
   - Approval typically takes 1-3 business days
   - Check your email for confirmation

### 1.2 Verify Account Access

```bash
# Test if you have access to Earth Engine
python -c "import ee; print('Earth Engine access granted!')"
```

If you get an authentication error, your account is still pending approval.

## Step 2: Authentication Setup

### 2.1 Command Line Authentication

```bash
# Authenticate with Earth Engine (recommended for development)
earthengine authenticate

# This will open a browser window for OAuth authentication
# Follow the prompts to authorize your application
```

### 2.2 Service Account Authentication (Production)

For production deployments, use service account authentication:

1. **Create Service Account**
   ```bash
   # In Google Cloud Console
   gcloud iam service-accounts create gee-service-account
   gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
     --member="serviceAccount:gee-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
     --role="roles/earthengine.writer"
   ```

2. **Generate Key File**
   ```bash
   gcloud iam service-accounts keys create credentials.json \
     --iam-account=gee-service-account@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```

3. **Set Environment Variable**
   ```bash
   export GOOGLE_APPLICATION_CREDENTIALS="credentials.json"
   ```

## Step 3: Initialize Earth Engine

### 3.1 Basic Initialization

```python
import ee

# Initialize with user credentials (development)
ee.Initialize()

# Or initialize with service account (production)
# ee.Initialize(credentials='credentials.json')
```

### 3.2 Verify Initialization

```python
import ee

# Initialize Earth Engine
ee.Initialize()

# Test basic functionality
image = ee.Image('USGS/SRTMGL1_003')
print('Earth Engine initialized successfully!')
print(f'Elevation image: {image.getInfo()}')
```

## Step 4: Configure Project Settings

### 4.1 Set Default Project

```python
import ee

ee.Initialize(project='your-project-id')

# Verify project
print(f"Active project: {ee.data.getAssetRoots()}")
```

### 4.2 Configure Asset Access

```python
# List available assets
assets = ee.data.getAssetRoots()
print("Available assets:")
for asset in assets:
    print(f"- {asset['id']}")

# Set asset root for your project
ee.data.setAssetRoot('projects/your-project-id/assets/')
```

## Step 5: Test Data Access

### 5.1 Test Image Collections

```python
import ee

ee.Initialize()

# Test MODIS data access
modis = ee.ImageCollection('MODIS/006/MOD13A2')
print(f"MODIS collection: {modis.size().getInfo()} images")

# Test Landsat data access
landsat = ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')
print(f"Landsat collection: {landsat.size().getInfo()} images")

# Test SRTM elevation data
elevation = ee.Image('USGS/SRTMGL1_003')
print(f"Elevation data: {elevation.getInfo()['bands']}")
```

### 5.2 Test Export Functionality

```python
import ee

ee.Initialize()

# Create a simple export task
region = ee.Geometry.Rectangle([73.0, 15.5, 80.5, 22.0])  # Maharashtra bounds
image = ee.Image('USGS/SRTMGL1_003').clip(region)

# Configure export
task = ee.batch.Export.image.toDrive(
    image=image,
    description='test_export',
    folder='gee_exports',
    fileNamePrefix='maharashtra_elevation',
    scale=30,
    region=region,
    maxPixels=1e13
)

# Start export
task.start()
print(f"Export task started: {task.id}")
```

## Step 6: Troubleshooting

### 6.1 Common Authentication Issues

**Issue**: `ee.Initialize()` fails with authentication error

**Solution**:
```bash
# Re-authenticate
earthengine authenticate --force

# Clear cached credentials
earthengine set_project YOUR_PROJECT_ID
```

**Issue**: Service account authentication fails

**Solution**:
```bash
# Check credentials file
ls -la credentials.json

# Verify project permissions
gcloud projects get-iam-policy YOUR_PROJECT_ID \
  --filter="bindings.role:roles/earthengine.writer"
```

### 6.2 Common Data Access Issues

**Issue**: Image collection returns 0 images

**Solution**:
```python
# Check date range and filters
collection = ee.ImageCollection('MODIS/006/MOD13A2') \
    .filterDate('2023-01-01', '2023-12-31') \
    .filterBounds(ee.Geometry.Rectangle([73, 15, 81, 22]))

print(f"Filtered collection size: {collection.size().getInfo()}")
```

**Issue**: Export fails with "User memory limit exceeded"

**Solution**:
```python
# Reduce export scale or region size
task = ee.batch.Export.image.toDrive(
    image=image,
    scale=1000,  # Increase scale (lower resolution)
    region=region,
    maxPixels=1e12  # Reduce max pixels
)
```

### 6.3 Performance Optimization

```python
# Use batch processing for large areas
def batch_export(image_collection, region, scale=30):
    """Export image collection in batches"""

    # Split region into smaller tiles
    tiles = split_region(region, tile_size=0.5)  # degrees

    for i, tile in enumerate(tiles):
        filtered = image_collection.filterBounds(tile)

        task = ee.batch.Export.image.toDrive(
            image=filtered.median(),
            description=f'batch_export_{i}',
            scale=scale,
            region=tile,
            maxPixels=1e12
        )
        task.start()
        print(f"Started export task {i}: {task.id}")

# Helper function to split regions
def split_region(region, tile_size):
    """Split large region into smaller tiles"""
    bounds = region.bounds().getInfo()['coordinates'][0]
    # Implementation for region splitting
    return [region]  # Simplified for example
```

## Step 7: Production Configuration

### 7.1 Environment Variables

Create `.env` file:

```env
# Google Earth Engine Configuration
GEE_PROJECT_ID=your-project-id
GEE_CREDENTIALS_PATH=/path/to/credentials.json
GEE_EXPORT_FOLDER=maharashtra-groundwater-exports

# Export Settings
GEE_EXPORT_SCALE=30
GEE_MAX_PIXELS=1000000000000
GEE_EXPORT_TIMEOUT=3600
```

### 7.2 Configuration File

Create `gee_config.yaml`:

```yaml
# GEE Processing Configuration
gee:
  # Authentication
  authentication:
    method: "service_account"  # user_credentials or service_account
    credentials_path: "/path/to/credentials.json"
    project_id: "your-project-id"

  # Export settings
  export:
    folder: "maharashtra-groundwater-exports"
    scale: 30
    max_pixels: 1e12
    timeout: 3600

  # Data products
  products:
    - name: "MODIS_MOD13A2"
      enabled: true
      temporal_resolution: "16-day"
      bands: ["NDVI", "EVI", "pixel_qa"]

    - name: "MODIS_MOD11A2"
      enabled: true
      temporal_resolution: "8-day"
      bands: ["LST_Day_1km", "LST_Night_1km"]

    - name: "LANDSAT_LC08_C02_T1_L2"
      enabled: true
      temporal_resolution: "16-day"
      bands: ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]

  # Processing regions
  regions:
    maharashtra:
      bounds: [73.0, 15.5, 80.5, 22.0]
      districts: 36
      area_km2: 307713
```

## Step 8: Integration with Python Pipeline

### 8.1 GEE Module Integration

```python
# python-pipeline/src/utils/gee_utils.py
import ee
from typing import Dict, List, Optional
import logging

class GEEClient:
    """Google Earth Engine client wrapper"""

    def __init__(self, config: Dict):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self._initialize_gee()

    def _initialize_gee(self):
        """Initialize Earth Engine with proper authentication"""
        try:
            if self.config['authentication']['method'] == 'service_account':
                credentials = self.config['authentication']['credentials_path']
                ee.Initialize(credentials=credentials)
            else:
                ee.Initialize()

            self.logger.info("Earth Engine initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize Earth Engine: {e}")
            raise

    def get_image_collection(self, product_name: str, date_range: List[str],
                           region: Optional[ee.Geometry] = None) -> ee.ImageCollection:
        """Get filtered image collection"""
        collection = ee.ImageCollection(product_name) \
            .filterDate(date_range[0], date_range[1])

        if region:
            collection = collection.filterBounds(region)

        return collection

    def export_image(self, image: ee.Image, description: str,
                    region: ee.Geometry, **kwargs) -> str:
        """Export image and return task ID"""
        # Merge with default export parameters
        export_params = {
            'scale': self.config['export']['scale'],
            'maxPixels': self.config['export']['max_pixels'],
            'region': region,
            **kwargs
        }

        task = ee.batch.Export.image.toDrive(
            image=image,
            description=description,
            folder=self.config['export']['folder'],
            **export_params
        )

        task.start()
        return task.id
```

### 8.2 Usage Example

```python
# Example usage in pipeline
from gee_utils import GEEClient

# Load configuration
config = load_config('gee_config.yaml')
gee_client = GEEClient(config)

# Define region (Maharashtra)
maharashtra = ee.Geometry.Rectangle([73.0, 15.5, 80.5, 22.0])

# Get MODIS NDVI data
modis = gee_client.get_image_collection(
    'MODIS/006/MOD13A2',
    ['2023-01-01', '2023-12-31'],
    maharashtra
)

# Process and export
ndvi = modis.select('NDVI').median()
task_id = gee_client.export_image(
    ndvi,
    'maharashtra_ndvi_2023',
    maharashtra,
    fileNamePrefix='maharashtra_ndvi_2023'
)

print(f"Export task started: {task_id}")
```

## Step 9: Monitoring and Maintenance

### 9.1 Check Export Status

```python
import ee

# List all tasks
tasks = ee.batch.Task.list()
for task in tasks[:5]:  # Show first 5 tasks
    print(f"Task: {task.id}")
    print(f"Status: {task.status()['state']}")
    print(f"Description: {task.description}")
    print("---")
```

### 9.2 Cancel Failed Tasks

```python
# Cancel a specific task
task = ee.batch.Task.from_id('your_task_id')
if task.status()['state'] in ['FAILED', 'CANCELLED']:
    task.cancel()
    print("Task cancelled")
```

### 9.3 Clean Up Old Exports

```bash
# List files in export folder
earthengine ls projects/your-project-id/assets/maharashtra-groundwater-exports

# Remove old exports (be careful!)
# earthengine rm projects/your-project-id/assets/maharashtra-groundwater-exports/old_file
```

## Step 10: Best Practices

### 10.1 Efficient Data Access

```python
# Use appropriate scales for different data types
def get_optimal_scale(product_name: str) -> int:
    """Get optimal scale for different products"""
    scales = {
        'MODIS': 500,
        'LANDSAT': 30,
        'SRTM': 30,
        'Sentinel': 10
    }

    for key, scale in scales.items():
        if key in product_name:
            return scale

    return 30  # Default scale
```

### 10.2 Memory Management

```python
# Process large areas in chunks
def process_in_chunks(collection: ee.ImageCollection,
                     region: ee.Geometry,
                     chunk_size: float = 1.0) -> List[ee.Image]:
    """Process large regions in smaller chunks"""
    bounds = region.bounds().getInfo()['coordinates'][0]

    # Calculate chunk coordinates
    # Implementation for chunk processing

    return processed_chunks
```

### 10.3 Error Handling

```python
def robust_gee_operation(operation_func, max_retries: int = 3):
    """Robust GEE operation with retry logic"""
    for attempt in range(max_retries):
        try:
            return operation_func()
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            print(f"Attempt {attempt + 1} failed, retrying...")
            time.sleep(2 ** attempt)  # Exponential backoff
```

## Support

For additional help:

- **Google Earth Engine Documentation**: https://developers.google.com/earth-engine
- **GEE Community Forum**: https://groups.google.com/forum/#!forum/google-earth-engine-developers
- **Stack Overflow**: Tag questions with `google-earth-engine`

## Next Steps

After completing GEE setup:

1. ✅ Proceed to [Python Environment Setup](python-setup.md)
2. 📊 Test data export functionality
3. 🔧 Configure automated export scripts
4. 📈 Set up monitoring for export tasks

---

**Happy Earth Engine coding!** 🌍