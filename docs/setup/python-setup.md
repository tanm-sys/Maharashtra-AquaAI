# Python Environment Setup Guide

This comprehensive guide covers setting up the Python environment for the Maharashtra Groundwater Monitoring System, including dependency management, virtual environments, and development configuration.

## Prerequisites

- **Python** >= 3.8, < 3.12 (recommended: 3.9 or 3.10)
- **pip** (Python package manager)
- **Git** for version control
- **curl** or **wget** for downloading files

## Step 1: Python Installation

### 1.1 Verify Python Installation

```bash
# Check Python version
python --version
# Should output: Python 3.8.0 or higher

# Check pip version
pip --version
# Should output: pip 20.0.0 or higher
```

### 1.2 Install Python (if not installed)

**Ubuntu/Debian:**
```bash
sudo apt update
sudo apt install python3 python3-pip python3-venv
```

**macOS (with Homebrew):**
```bash
brew install python@3.9
```

**Windows:**
- Download from: https://python.org/downloads/
- Ensure "Add Python to PATH" is checked during installation

## Step 2: Virtual Environment Setup

### 2.1 Create Virtual Environment

```bash
# Navigate to project root
cd maharashtra-groundwater-monitor

# Create virtual environment
python -m venv venv

# Alternative: Create with specific Python version
python3.9 -m venv venv
```

### 2.2 Activate Virtual Environment

```bash
# On Linux/macOS
source venv/bin/activate

# On Windows
venv\Scripts\activate

# Verify activation
which python  # Should point to venv/bin/python
pip --version  # Should show updated version
```

### 2.3 Deactivate Environment

```bash
# When done working
deactivate
```

## Step 3: Dependencies Installation

### 3.1 Install Core Dependencies

```bash
# Ensure virtual environment is activated
source venv/bin/activate

# Install from requirements.txt
pip install -r requirements.txt

# Verify installation
pip list | grep -E "(geopandas|rasterio|scikit-learn|earthengine-api)"
```

### 3.2 Manual Installation (if needed)

```bash
# Core geospatial libraries
pip install geopandas>=0.14.0
pip install rasterio>=1.3.0
pip install shapely>=2.0.0
pip install fiona>=1.9.0
pip install pyproj>=3.6.0

# Machine learning and scientific computing
pip install scikit-learn>=1.3.0
pip install xgboost>=2.0.0
pip install lightgbm>=4.0.0
pip install pandas>=2.0.0
pip install numpy>=1.24.0
pip install scipy>=1.11.0

# Google Earth Engine
pip install earthengine-api>=0.1.350

# Data validation
pip install pandera>=0.15.0
pip install great-expectations>=0.17.0

# Web framework
pip install fastapi>=0.104.0
pip install uvicorn>=0.24.0

# Utilities
pip install python-dotenv>=1.0.0
pip install pyyaml>=6.0.0
pip install tqdm>=4.65.0
```

## Step 4: System Dependencies

### 4.1 GDAL and GEOS (Ubuntu/Debian)

```bash
# Install system dependencies for geospatial libraries
sudo apt install gdal-bin libgdal-dev
sudo apt install libgeos-dev libproj-dev

# Install build tools
sudo apt install build-essential python3-dev
```

### 4.2 GDAL and GEOS (macOS)

```bash
# Using Homebrew
brew install gdal geos proj

# Install build tools
brew install gcc
```

### 4.3 GDAL and GEOS (Windows)

Install from: https://trac.osgeo.org/osgeo4w/

## Step 5: Development Tools Setup

### 5.1 Code Quality Tools

```bash
# Install development dependencies
pip install black>=23.0.0
pip install flake8>=6.0.0
pip install isort>=5.12.0
pip install mypy>=1.0.0

# Install testing tools
pip install pytest>=7.4.0
pip install pytest-cov>=4.1.0
```

### 5.2 Jupyter Environment

```bash
# Install Jupyter for analysis
pip install jupyter>=1.0.0
pip install ipykernel>=6.25.0
pip install nbconvert>=7.8.0

# Install visualization libraries
pip install matplotlib>=3.7.0
pip install seaborn>=0.12.0
pip install plotly>=5.15.0
```

## Step 6: Configuration Files

### 6.1 Create Environment File

Create `.env` file in project root:

```env
# Environment Configuration
ENVIRONMENT=development
DEBUG=true
LOG_LEVEL=INFO

# Data Paths
DATA_RAW_PATH=./data/raw
DATA_PROCESSED_PATH=./data/processed
DATA_OUTPUT_PATH=./data/outputs
MODEL_PATH=./data/models

# API Configuration
API_HOST=localhost
API_PORT=8000
API_RELOAD=true

# GEE Configuration
GEE_PROJECT_ID=your-project-id
GEE_CREDENTIALS_PATH=./credentials.json

# Logging
LOG_FILE=./logs/monitor.log
LOG_MAX_SIZE=10485760
LOG_BACKUP_COUNT=5
```

### 6.2 Create Logging Configuration

Create `logging.yaml`:

```yaml
version: 1
disable_existing_loggers: false

formatters:
  standard:
    format: "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
  detailed:
    format: "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"

handlers:
  console:
    class: logging.StreamHandler
    level: INFO
    formatter: standard
    stream: ext://sys.stdout

  file:
    class: logging.handlers.RotatingFileHandler
    level: DEBUG
    formatter: detailed
    filename: logs/monitor.log
    maxBytes: 10485760
    backupCount: 5

loggers:
  maharashtra_monitor:
    level: DEBUG
    handlers: [console, file]
    propagate: false

  earthengine:
    level: WARNING
    handlers: [console, file]
    propagate: false

root:
  level: INFO
  handlers: [console, file]
```

## Step 7: Verify Installation

### 7.1 Test Core Functionality

```bash
# Activate environment
source venv/bin/activate

# Test Python imports
python -c "
import geopandas as gpd
import rasterio
import ee
import pandas as pd
import numpy as np
print('✅ All core libraries imported successfully!')
"

# Test GEE initialization (after authentication)
python -c "
import ee
ee.Initialize()
print('✅ Google Earth Engine initialized successfully!')
"
```

### 7.2 Test Pipeline Components

```bash
# Test pipeline imports
python -c "
from python_pipeline.src.core.pipeline import Pipeline
from python_pipeline.src.ingestion.data_loader import DataLoader
from python_pipeline.src.models.model_trainer import ModelTrainer
print('✅ All pipeline components imported successfully!')
"
```

### 7.3 Run Tests

```bash
# Run test suite
python -m pytest tests/python/ -v

# Run specific test categories
python -m pytest tests/python/unit/ -v
python -m pytest tests/python/test_fri/ -v
python -m pytest tests/python/test_models/ -v
```

## Step 8: IDE Configuration

### 8.1 VS Code Setup

1. **Install Python Extension**
   - Open VS Code in project directory
   - Install "Python" extension from Microsoft

2. **Configure Python Interpreter**
   ```json
   // .vscode/settings.json
   {
     "python.pythonPath": "./venv/bin/python",
     "python.defaultInterpreterPath": "./venv/bin/python",
     "python.linting.enabled": true,
     "python.linting.flake8Enabled": true,
     "python.linting.blackEnabled": true,
     "python.formatting.provider": "black",
     "python.testing.pytestEnabled": true,
     "python.testing.pytestArgs": [
       "tests"
     ]
   }
   ```

3. **Create Launch Configuration**
   ```json
   // .vscode/launch.json
   {
     "version": "0.2.0",
     "configurations": [
       {
         "name": "Python: Current File",
         "type": "python",
         "request": "launch",
         "program": "${file}",
         "console": "integratedTerminal",
         "cwd": "${workspaceFolder}",
         "python": "./venv/bin/python"
       },
       {
         "name": "Python: Pipeline",
         "type": "python",
         "request": "launch",
         "program": "python-pipeline/src/core/pipeline.py",
         "console": "integratedTerminal",
         "cwd": "${workspaceFolder}",
         "python": "./venv/bin/python"
       }
     ]
   }
   ```

### 8.2 PyCharm Setup

1. **Configure Project Interpreter**
   - File → Settings → Project → Python Interpreter
   - Add local interpreter pointing to `./venv/bin/python`

2. **Enable Code Quality Tools**
   - Install and configure Black, Flake8, mypy plugins
   - Set up run configurations for tests and pipeline

## Step 9: Troubleshooting

### 9.1 Common Installation Issues

**Issue**: `pip install` fails with permission error

**Solution**:
```bash
# Use user flag
pip install --user package_name

# Or use virtual environment (recommended)
python -m venv venv
source venv/bin/activate
pip install package_name
```

**Issue**: GDAL installation fails

**Solution**:
```bash
# Install system dependencies first
sudo apt install libgdal-dev libgeos-dev

# Then install Python package
pip install gdal
```

**Issue**: Earth Engine API authentication fails

**Solution**:
```bash
# Re-authenticate
earthengine authenticate --force

# Check credentials
python -c "import ee; ee.Authenticate()"
```

### 9.2 Dependency Conflicts

**Issue**: Version conflicts between packages

**Solution**:
```bash
# Check for conflicts
pip check

# Resolve conflicts
pip install --upgrade --force-reinstall conflicting_package

# Use dependency resolver
pip install --upgrade --use-deprecated=legacy-resolver package_name
```

### 9.3 Memory Issues

**Issue**: Out of memory during package installation

**Solution**:
```bash
# Increase memory limit
export PIP_NO_CACHE_DIR=1

# Install packages one by one
pip install geopandas
pip install rasterio
# ... continue with other packages
```

## Step 10: Production Setup

### 10.1 Docker Configuration

Create `Dockerfile.python`:

```dockerfile
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gdal-bin libgdal-dev \
    libgeos-dev libproj-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create non-root user
RUN useradd --create-home --shell /bin/bash app
USER app

# Set environment variables
ENV PYTHONPATH=/app
ENV ENVIRONMENT=production

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 10.2 Production Environment Variables

```env
# Production Environment
ENVIRONMENT=production
DEBUG=false
LOG_LEVEL=WARNING

# Security
SECRET_KEY=your-secret-key-here
API_HOST=0.0.0.0
API_PORT=8000

# Performance
API_WORKERS=4
API_TIMEOUT=300

# Monitoring
SENTRY_DSN=your-sentry-dsn
LOG_AGGREGATION=true
```

## Step 11: Maintenance

### 11.1 Update Dependencies

```bash
# Check for outdated packages
pip list --outdated

# Update specific package
pip install --upgrade package_name

# Update all packages
pip-review --auto  # Requires pip-review package

# Update requirements.txt with new versions
pip freeze > requirements.txt
```

### 11.2 Clean Up Environment

```bash
# Remove cache files
find . -type d -name __pycache__ -delete
find . -type f -name "*.pyc" -delete

# Clear pip cache
pip cache purge

# Remove unused packages
pip-autoremove unused_package_name
```

### 11.3 Backup Environment

```bash
# Export environment specification
pip freeze > requirements.txt

# Export with versions and hashes (more secure)
pip freeze | sha256sum > requirements.sha256

# Create conda environment file (if using conda)
conda env export > environment.yml
```

## Step 12: Performance Optimization

### 12.1 Parallel Installation

```bash
# Install multiple packages in parallel
pip install package1 package2 package3

# Use multiple threads (experimental)
pip install --use-feature=fast-deps package_name
```

### 12.2 Caching and Mirrors

```bash
# Use pip cache
pip install --cache-dir=/tmp/pip-cache package_name

# Use faster mirror
pip install -i https://pypi.douban.com/simple package_name
```

### 12.3 Pre-compiled Packages

```bash
# Use pre-compiled wheels where possible
pip install --only-binary=all package_name

# Avoid compiling from source
pip install --no-build-isolation package_name
```

## Support

For additional help:

- **Python Documentation**: https://docs.python.org/3/
- **Pip Documentation**: https://pip.pypa.io/en/stable/
- **Virtual Environment Guide**: https://docs.python.org/3/library/venv.html
- **Geospatial Libraries**: https://geopandas.org/en/stable/

## Next Steps

After completing Python setup:

1. ✅ Proceed to [React Development Setup](frontend-setup.md)
2. 🔧 Set up development tools and IDE
3. 🧪 Run the test suite to verify installation
4. 📊 Test data processing pipeline
5. 🚀 Deploy to production environment

---

**Happy Python coding!** 🐍