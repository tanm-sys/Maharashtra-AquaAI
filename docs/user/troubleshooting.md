# Troubleshooting Guide

A comprehensive guide to identify, diagnose, and resolve common issues with the Maharashtra Groundwater Monitoring System. This guide covers setup problems, data issues, performance problems, and system errors.

## 📋 Table of Contents

- [Setup Issues](#setup-issues)
- [Data Problems](#data-problems)
- [Performance Issues](#performance-issues)
- [System Errors](#system-errors)
- [Frontend Issues](#frontend-issues)
- [GEE Integration Issues](#gee-integration-issues)
- [Getting Help](#getting-help)

## 🔧 Setup Issues

### 1. Installation Problems

#### Python Environment Issues

**Problem**: `pip install -r requirements.txt` fails

**Symptoms**:
- Package installation errors
- Dependency conflicts
- Permission denied errors

**Solutions**:

```bash
# 1. Use virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt

# 2. Install packages individually if conflicts occur
pip install geopandas rasterio scikit-learn
pip install earthengine-api
pip install fastapi uvicorn

# 3. Clear pip cache
pip cache purge
rm -rf ~/.cache/pip

# 4. Use conda if pip fails
conda install -c conda-forge geopandas
conda install -c conda-forge earthengine-api
```

**Problem**: Virtual environment activation fails

**Solution**:
```bash
# Check Python path
which python
which pip

# Recreate virtual environment if corrupted
rm -rf venv
python -m venv venv
source venv/bin/activate

# Verify activation
python -c "import sys; print(sys.executable)"
```

#### Node.js Setup Issues

**Problem**: `npm install` fails

**Symptoms**:
- Permission errors
- Network timeouts
- Package conflicts

**Solutions**:

```bash
# 1. Clear npm cache
npm cache clean --force

# 2. Use different registry
npm install --registry https://registry.npmjs.org/

# 3. Install with legacy peer deps
npm install --legacy-peer-deps

# 4. Manual cleanup
rm -rf node_modules package-lock.json
npm install
```

### 2. Google Earth Engine Authentication

**Problem**: `earthengine authenticate` fails

**Symptoms**:
- Browser doesn't open
- Authentication timeout
- Invalid credentials

**Solutions**:

```bash
# 1. Manual authentication
earthengine authenticate --force

# 2. Check if browser opens
# If not, use quiet mode and copy URL manually
earthengine authenticate --quiet

# 3. Set project explicitly
earthengine set_project your-project-id

# 4. Test authentication
python -c "import ee; ee.Initialize(); print('✅ GEE authenticated')"
```

**Problem**: GEE initialization fails in Python

**Solution**:
```python
import ee

try:
    # Try user credentials
    ee.Initialize()
except:
    try:
        # Try service account
        ee.Initialize(credentials='path/to/credentials.json')
    except Exception as e:
        print(f"GEE Error: {e}")
        print("Run: earthengine authenticate")
```

## 📊 Data Problems

### 1. Missing Data Issues

**Problem**: No data available for district

**Symptoms**:
- Empty datasets
- API returns no results
- Map shows no data

**Diagnosis**:

```python
# Check data availability
from python_pipeline.src.core.pipeline import Pipeline

pipeline = Pipeline()

# Check specific district
availability = pipeline.check_data_availability(
    district_id="pune",
    date_range=["2023-01-01", "2023-12-31"]
)

print(f"Data availability: {availability}")

# Check data catalog
import json
with open("data/data_catalog.json") as f:
    catalog = json.load(f)

print(f"Available datasets: {list(catalog['datasets'].keys())}")
```

**Solutions**:

```bash
# 1. Run initial data import
python scripts/gee_initial_export.py

# 2. Check data directory structure
python scripts/verify_setup.py

# 3. Re-import historical data
python scripts/init_data.py
```

### 2. Data Quality Issues

**Problem**: Poor data quality or missing values

**Symptoms**:
- Many NaN values in datasets
- Inconsistent data formats
- Outlier values

**Solutions**:

```python
# 1. Run data validation
from python_pipeline.src.validation.data_validator import DataValidator

validator = DataValidator()
quality_report = validator.validate_dataset("pune_data")

print(f"Quality score: {quality_report['overall_score']}")
print(f"Issues found: {quality_report['issues']}")

# 2. Clean data
cleaned_data = validator.clean_data(
    data=raw_data,
    remove_outliers=True,
    fill_missing=True
)

# 3. Check for data gaps
gaps = validator.identify_gaps(cleaned_data)
print(f"Data gaps: {len(gaps)}")
```

### 3. Data Format Issues

**Problem**: Incompatible data formats

**Symptoms**:
- Import errors
- Encoding issues
- Column name mismatches

**Solutions**:

```python
# 1. Standardize column names
def standardize_columns(df):
    """Standardize DataFrame column names"""
    column_mapping = {
        'District': 'district_id',
        'Date': 'observation_date',
        'Water Level': 'water_level_m',
        'Rainfall': 'rainfall_mm'
    }

    df = df.rename(columns=column_mapping)
    return df

# 2. Fix encoding issues
df = pd.read_csv('data.csv', encoding='utf-8')
# or try different encodings
df = pd.read_csv('data.csv', encoding='latin1')

# 3. Validate data types
df['observation_date'] = pd.to_datetime(df['observation_date'])
df['water_level_m'] = pd.to_numeric(df['water_level_m'])
```

## ⚡ Performance Issues

### 1. Slow Data Loading

**Problem**: Data loading takes too long

**Symptoms**:
- Long wait times for data queries
- Memory usage spikes
- System becomes unresponsive

**Solutions**:

```python
# 1. Use chunked loading for large datasets
def load_large_dataset_chunked(file_path, chunk_size=10000):
    """Load large dataset in chunks"""
    chunks = []
    for chunk in pd.read_csv(file_path, chunksize=chunk_size):
        chunks.append(chunk)

    return pd.concat(chunks, ignore_index=True)

# 2. Optimize data types
def optimize_dtypes(df):
    """Optimize DataFrame memory usage"""
    # Convert to appropriate types
    df['district_id'] = df['district_id'].astype('category')
    df['observation_date'] = pd.to_datetime(df['observation_date'])

    # Downcast numeric types
    df['water_level_m'] = pd.to_numeric(df['water_level_m'], downcast='float')
    df['quality_score'] = pd.to_numeric(df['quality_score'], downcast='float')

    return df

# 3. Use Parquet format for faster loading
df.to_parquet('optimized_data.parquet')
fast_df = pd.read_parquet('optimized_data.parquet')
```

### 2. Memory Issues

**Problem**: Out of memory errors

**Symptoms**:
- System crashes during processing
- Memory usage >90%
- Slow performance

**Solutions**:

```python
# 1. Process data in chunks
def process_in_chunks(data, chunk_size=1000):
    """Process large dataset in chunks"""
    results = []

    for i in range(0, len(data), chunk_size):
        chunk = data.iloc[i:i+chunk_size]
        result = process_chunk(chunk)
        results.append(result)

    return pd.concat(results)

# 2. Use Dask for large datasets
import dask.dataframe as dd

# Load with Dask
ddf = dd.read_parquet('large_dataset.parquet')

# Process with Dask
result = ddf.groupby('district_id')['water_level_m'].mean().compute()

# 3. Monitor memory usage
import psutil
import gc

def check_memory_usage():
    """Check current memory usage"""
    memory = psutil.virtual_memory()
    print(f"Memory usage: {memory.percent}%")

    # Force garbage collection if needed
    if memory.percent > 80:
        gc.collect()
        print("Garbage collection performed")
```

### 3. Slow Model Training

**Problem**: ML model training takes too long

**Symptoms**:
- Training time > hours
- No progress updates
- System becomes unresponsive

**Solutions**:

```python
# 1. Optimize model parameters
from python_pipeline.src.models.hyperparameter_tuner import HyperparameterTuner

tuner = HyperparameterTuner()

# Find optimal parameters
best_params = tuner.tune_hyperparameters(
    model_type="xgboost",
    X_train=X_train,
    y_train=y_train,
    max_evaluations=50  # Limit tuning time
)

# 2. Use early stopping
model = trainer.train_model(
    model_type="xgboost",
    X_train=X_train,
    y_train=y_train,
    hyperparameters={
        'n_estimators': 1000,
        'early_stopping_rounds': 50,
        'verbose': True
    }
)

# 3. Train on subset for testing
sample_size = 10000
X_sample = X_train.sample(n=sample_size, random_state=42)
y_sample = y_train.sample(n=sample_size, random_state=42)

model = trainer.train_model("xgboost", X_sample, y_sample)
```

## 🖥️ Frontend Issues

### 1. Development Server Issues

**Problem**: `npm run dev` fails to start

**Symptoms**:
- Port already in use
- Build errors
- Hot reload not working

**Solutions**:

```bash
# 1. Check if port is in use
lsof -i :5173
# Kill process if needed
kill -9 <PID>

# 2. Clear cache and restart
rm -rf node_modules/.vite
npm run dev

# 3. Use different port
npm run dev -- --port 3000

# 4. Check for syntax errors
npm run lint
npm run type-check
```

### 2. Map Display Issues

**Problem**: Map not loading or displaying incorrectly

**Symptoms**:
- Blank map area
- Tile loading errors
- Incorrect colors or data

**Solutions**:

```javascript
// 1. Check MapLibre configuration
const mapConfig = {
  container: 'map',
  style: 'https://demotiles.maplibre.org/style.json',
  center: [76.0, 18.5],
  zoom: 7,
  maxBounds: [[73.0, 15.5], [80.5, 22.0]]
}

// 2. Verify data format
const validateMapData = (data) => {
  if (!data || !Array.isArray(data.features)) {
    console.error('Invalid map data format')
    return false
  }
  return true
}

// 3. Check coordinate system
// Ensure data is in EPSG:4326 (WGS84)
```

### 3. Chart Rendering Issues

**Problem**: Charts not displaying or showing errors

**Symptoms**:
- Blank chart areas
- JavaScript errors in console
- Incorrect data visualization

**Solutions**:

```javascript
// 1. Check Chart.js configuration
const chartConfig = {
  type: 'line',
  data: {
    labels: timeLabels,
    datasets: [{
      label: 'Groundwater Level',
      data: waterLevelData,
      borderColor: 'rgb(75, 192, 192)',
      tension: 0.1
    }]
  },
  options: {
    responsive: true,
    maintainAspectRatio: false
  }
}

// 2. Validate data format
const validateChartData = (data) => {
  if (!Array.isArray(data) || data.length === 0) {
    console.error('Invalid chart data')
    return false
  }
  return true
}
```

## 🌍 GEE Integration Issues

### 1. Export Task Failures

**Problem**: GEE export tasks fail

**Symptoms**:
- Export tasks stuck in "RUNNING" state
- "User memory limit exceeded" errors
- "Too many pixels" errors

**Solutions**:

```python
# 1. Check task status
import ee

tasks = ee.batch.Task.list()
for task in tasks[:5]:
    status = task.status()
    print(f"Task {task.id}: {status['state']}")

# 2. Optimize export parameters
def create_optimized_export(image, region, scale=500):
    """Create optimized export task"""

    # Reduce scale (lower resolution) if needed
    if scale < 30:
        scale = 30

    # Limit region size
    region_area = region.area().getInfo()
    if region_area > 1e12:  # Very large region
        print("Region too large, consider splitting")

    task = ee.batch.Export.image.toDrive(
        image=image,
        description=f'export_{int(time.time())}',
        scale=scale,
        region=region,
        maxPixels=1e12,  # Reduce if still failing
        fileFormat='GeoTIFF'
    )

    return task

# 3. Split large regions
def split_large_region(region, max_size=0.5):
    """Split large regions into smaller chunks"""
    # Implementation for region splitting
    return [region]  # Simplified
```

### 2. Rate Limiting Issues

**Problem**: GEE API rate limits exceeded

**Symptoms**:
- "Rate limit exceeded" errors
- Frequent authentication failures
- Slow API responses

**Solutions**:

```python
# 1. Implement retry logic with exponential backoff
import time

def retry_gee_operation(operation, max_retries=3):
    """Retry GEE operation with backoff"""

    for attempt in range(max_retries):
        try:
            return operation()
        except Exception as e:
            if "rate" in str(e).lower():
                wait_time = 2 ** attempt
                print(f"Rate limited, waiting {wait_time}s")
                time.sleep(wait_time)
            else:
                raise e

# 2. Batch operations
def batch_gee_operations(operations, batch_size=5):
    """Process operations in batches"""

    results = []
    for i in range(0, len(operations), batch_size):
        batch = operations[i:i+batch_size]

        for op in batch:
            result = retry_gee_operation(op)
            results.append(result)

        # Wait between batches
        time.sleep(1)

    return results
```

## 🐛 System Errors

### 1. Import Errors

**Problem**: Module import failures

**Symptoms**:
- `ModuleNotFoundError`
- `ImportError`
- DLL load failures

**Solutions**:

```python
# 1. Check Python path
import sys
print(sys.path)

# 2. Verify package installation
import subprocess
result = subprocess.run(['pip', 'list'], capture_output=True, text=True)
print("Installed packages:")
print(result.stdout)

# 3. Fix GDAL issues (common on Windows)
try:
    from osgeo import gdal
except ImportError:
    # Install GDAL wheels
    pip install --only-binary=gdal GDAL==3.4.3

# 4. Fix Earth Engine issues
try:
    import ee
except ImportError:
    pip install earthengine-api
    # Run authentication
    subprocess.run(['earthengine', 'authenticate'])
```

### 2. Configuration Errors

**Problem**: Configuration file issues

**Symptoms**:
- YAML parsing errors
- Missing configuration keys
- Invalid configuration values

**Solutions**:

```python
# 1. Validate YAML syntax
import yaml

def validate_config(file_path):
    """Validate YAML configuration file"""
    try:
        with open(file_path) as f:
            config = yaml.safe_load(f)
        print("✅ YAML syntax is valid")
        return config
    except yaml.YAMLError as e:
        print(f"❌ YAML error: {e}")
        return None

# 2. Check configuration completeness
def check_config_completeness(config):
    """Check if configuration is complete"""

    required_keys = [
        'system.name',
        'data.raw_data_path',
        'gee.export.scale',
        'ml.models'
    ]

    missing_keys = []
    for key in required_keys:
        value = get_nested_value(config, key)
        if value is None:
            missing_keys.append(key)

    if missing_keys:
        print(f"❌ Missing keys: {missing_keys}")
    else:
        print("✅ Configuration is complete")

    return len(missing_keys) == 0

def get_nested_value(d, keys):
    """Get nested dictionary value"""
    for key in keys.split('.'):
        if isinstance(d, dict) and key in d:
            d = d[key]
        else:
            return None
    return d
```

### 3. Database/File System Errors

**Problem**: File system or storage errors

**Symptoms**:
- Permission denied errors
- Disk space full
- File corruption

**Solutions**:

```python
# 1. Check disk space
import shutil

def check_disk_space():
    """Check available disk space"""
    total, used, free = shutil.disk_usage(".")
    free_gb = free / (1024**3)

    print(f"Free space: {free_gb".2f"} GB")

    if free_gb < 1:
        print("❌ Warning: Low disk space!")
        return False
    return True

# 2. Check file permissions
import os

def check_file_permissions(file_path):
    """Check file permissions"""
    if os.path.exists(file_path):
        if os.access(file_path, os.R_OK):
            print(f"✅ Read permission: {file_path}")
        else:
            print(f"❌ No read permission: {file_path}")

        if os.access(file_path, os.W_OK):
            print(f"✅ Write permission: {file_path}")
        else:
            print(f"❌ No write permission: {file_path}")
    else:
        print(f"❌ File not found: {file_path}")

# 3. Validate file integrity
import hashlib

def validate_file_integrity(file_path, expected_hash=None):
    """Validate file integrity"""
    if not os.path.exists(file_path):
        return False

    # Calculate SHA-256 hash
    sha256 = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for block in iter(lambda: f.read(4096), b""):
            sha256.update(block)

    calculated_hash = sha256.hexdigest()

    if expected_hash:
        if calculated_hash == expected_hash:
            print("✅ File integrity verified")
            return True
        else:
            print("❌ File corruption detected")
            return False
    else:
        print(f"File hash: {calculated_hash}")
        return True
```

## 🔍 Getting Help

### 1. Diagnostic Tools

#### System Health Check

```python
# Run comprehensive system health check
def run_system_health_check():
    """Run comprehensive system diagnostics"""

    checks = {
        'python_version': check_python_version(),
        'package_versions': check_package_versions(),
        'disk_space': check_disk_space(),
        'memory_usage': check_memory_usage(),
        'gee_connection': check_gee_connection(),
        'data_integrity': check_data_integrity(),
        'config_validation': validate_configuration()
    }

    # Print results
    print("🔍 System Health Check Results:")
    print("=" * 50)

    for check_name, result in checks.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{check_name"<20"} {status}")

    return all(checks.values())

# Run health check
health_status = run_system_health_check()
```

#### Log Analysis

```python
# Analyze log files for errors
import re
from collections import Counter

def analyze_logs(log_file_path):
    """Analyze log files for common errors"""

    error_patterns = {
        'memory_error': r'OutOfMemoryError|MemoryError',
        'timeout_error': r'Timeout|timeout',
        'auth_error': r'Authentication|auth',
        'data_error': r'DataError|data.*error',
        'import_error': r'ImportError|ModuleNotFoundError'
    }

    errors_found = Counter()

    try:
        with open(log_file_path, 'r') as f:
            for line_num, line in enumerate(f, 1):
                for error_type, pattern in error_patterns.items():
                    if re.search(pattern, line, re.IGNORECASE):
                        errors_found[error_type] += 1

        print(f"Log analysis for: {log_file_path}")
        print(f"Total errors found: {sum(errors_found.values())}")

        for error_type, count in errors_found.items():
            print(f"  {error_type}: {count}")

        return errors_found

    except FileNotFoundError:
        print(f"Log file not found: {log_file_path}")
        return Counter()

# Analyze logs
error_summary = analyze_logs('logs/monitor.log')
```

### 2. Common Error Messages

#### Error: "No module named 'geopandas'"

**Solution**:
```bash
pip install geopandas
# If still fails, install dependencies first
pip install pandas numpy shapely fiona pyproj
```

#### Error: "Earth Engine authentication failed"

**Solution**:
```bash
# Re-authenticate
earthengine authenticate --force

# Check credentials
python -c "import ee; print(ee.Authenticate())"
```

#### Error: "Memory limit exceeded"

**Solution**:
```python
# Reduce batch size
batch_size = 1000  # Reduce from 10000

# Use chunked processing
for chunk in pd.read_csv(file, chunksize=batch_size):
    process_chunk(chunk)
```

### 3. Performance Monitoring

#### Monitor System Resources

```python
# Monitor system performance during operation
import psutil
import time

def monitor_performance(duration_seconds=60):
    """Monitor system performance"""

    print("Monitoring system performance...")
    start_time = time.time()

    while time.time() - start_time < duration_seconds:
        # CPU usage
        cpu_percent = psutil.cpu_percent(interval=1)

        # Memory usage
        memory = psutil.virtual_memory()

        # Disk I/O
        disk_io = psutil.disk_io_counters()

        print(f"CPU: {cpu_percent}% | "
              f"Memory: {memory.percent}% | "
              f"Disk I/O: {disk_io.read_bytes / 1024 / 1024".2f"} MB read")

        time.sleep(5)

# Monitor for 1 minute
monitor_performance(60)
```

### 4. Recovery Procedures

#### Data Recovery

```python
# Recover from data corruption
def recover_corrupted_data(file_path, backup_path=None):
    """Attempt to recover corrupted data"""

    try:
        # Try to load original file
        df = pd.read_csv(file_path)
        print("✅ Data loaded successfully")
        return df

    except Exception as e:
        print(f"❌ Failed to load data: {e}")

        # Try backup if available
        if backup_path and os.path.exists(backup_path):
            try:
                df = pd.read_csv(backup_path)
                print("✅ Recovered from backup")
                return df
            except Exception as e2:
                print(f"❌ Backup also corrupted: {e2}")

        # Try to recover partial data
        try:
            # Read line by line to find good data
            good_lines = []
            with open(file_path, 'r') as f:
                for line_num, line in enumerate(f, 1):
                    try:
                        # Try to parse line
                        parts = line.strip().split(',')
                        float(parts[2])  # Test numeric field
                        good_lines.append(line)
                    except:
                        print(f"Skipping corrupted line {line_num}")
                        continue

            if good_lines:
                # Save recovered data
                recovered_file = file_path.replace('.csv', '_recovered.csv')
                with open(recovered_file, 'w') as f:
                    f.writelines(good_lines)
                print(f"✅ Recovered {len(good_lines)} lines to {recovered_file}")

        except Exception as e3:
            print(f"❌ Recovery failed: {e3}")

# Attempt recovery
recovered_data = recover_corrupted_data('corrupted_data.csv', 'backup_data.csv')
```

## 📞 Getting Additional Help

### 1. Community Resources

- **📖 Documentation**: Check this troubleshooting guide first
- **🔍 GitHub Issues**: Search for similar problems
- **💬 Discussions**: Ask questions in community forums
- **📧 Support Email**: Contact for complex issues

### 2. Reporting Issues

When reporting issues, please include:

1. **Description**: Clear description of the problem
2. **Steps to Reproduce**: Exact steps that cause the issue
3. **Expected Behavior**: What should happen
4. **Actual Behavior**: What actually happens
5. **Environment**: OS, Python/Node versions, system specs
6. **Error Messages**: Copy complete error messages
7. **Log Files**: Include relevant log excerpts

### 3. Emergency Contacts

For critical issues affecting system operation:

- **System Administrator**: For infrastructure issues
- **Development Team**: For code-related problems
- **Data Team**: For data quality issues

---

**Troubleshooting complete!** 🔧 Ready to resolve any system issues.