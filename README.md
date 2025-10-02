# Maharashtra Groundwater Monitoring System

A comprehensive, local-first groundwater monitoring system for Maharashtra using Google Earth Engine, Python ML pipelines, and React/MapLibre visualization.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Node.js Version](https://img.shields.io/badge/node-%3E%3D18.0.0-brightgreen.svg)](https://nodejs.org/)
[![Python Version](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

## 🌟 Key Features

- **Multi-Source Data Integration**: Satellite imagery, historical records, and real-time sensor data
- **Advanced ML Predictions**: XGBoost and LightGBM models for groundwater level forecasting
- **Interactive Visualizations**: MapLibre maps with time-series analysis and 3D terrain views
- **FRI Analysis**: Forest Resilience Index computation for vegetation stress monitoring
- **SHAP Explainability**: Model interpretability for prediction transparency
- **Local-First Architecture**: Privacy-focused with minimal external dependencies
- **Real-Time Monitoring**: Live data updates with historical trend analysis

## 📋 Table of Contents

- [Quick Start](#quick-start)
- [System Overview](#system-overview)
- [Architecture](#architecture)
- [Installation](#installation)
- [Usage](#usage)
- [Data Sources](#data-sources)
- [API Reference](#api-reference)
- [Contributing](#contributing)
- [Support](#support)

## 🚀 Quick Start

### Prerequisites

- **Node.js** >= 18.0.0
- **Python** >= 3.8
- **Google Earth Engine** account with API access
- **Git** for version control

### One-Command Setup

```bash
# Clone the repository
git clone https://github.com/maharashtra-groundwater/monitor.git
cd maharashtra-groundwater-monitor

# Install frontend dependencies
npm install

# Set up Python environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Configure Google Earth Engine
earthengine authenticate

# Start development servers
npm run dev          # Frontend (http://localhost:5173)
python -m uvicorn main:app --reload  # Backend API (http://localhost:8000)
```

**First run complete!** 🎉 Access the application at http://localhost:5173

## 📖 System Overview

This system provides comprehensive groundwater monitoring capabilities for all 36 districts of Maharashtra, focusing on:

- **Water Table Depth** monitoring and prediction
- **Quality Metrics** analysis and trend detection
- **Recharge Rates** calculation and forecasting
- **Vegetation Stress** indicators using NDVI/EVI
- **Risk Assessment** through FRI (Forest Resilience Index)

### Target Users

- **Researchers**: Academic institutions studying groundwater dynamics
- **Government Agencies**: Water resource management departments
- **Environmental Organizations**: NGOs monitoring water sustainability
- **Agricultural Planners**: Farmers and irrigation management

## 🏗️ Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Maharashtra Groundwater Monitor              │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Google    │  │   Python    │  │    React    │              │
│  │ Earth Engine│  │  Pipeline   │  │  Frontend   │              │
│  │             │  │             │  │             │              │
│  │ • Satellite │  │ • Data      │  │ • MapLibre  │              │
│  │   Imagery   │  │   Ingestion │  │ • Charts    │              │
│  │ • Remote    │  │ • FRI       │  │ • Exports   │              │
│  │   Sensing   │  │   Computation│  │ • Dashboard │              │
│  │ • Batch     │  │ • ML Models │  │ • 3D Views  │              │
│  │   Processing│  │ • Local     │  │             │              │
│  │             │  │   Storage   │  │             │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│           │              │                    │                 │
│           ▼              ▼                    ▼                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                 Local Data Storage                     │    │
│  │  • CSVs, GeoJSON, COGs (<1GB total)                    │    │
│  │  • Compressed and versioned                             │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### Core Architecture Principles

- **🔒 Local-First**: All data stored locally with <1GB footprint
- **⚡ Hybrid Processing**: GEE for heavy remote sensing, local Python for ML and analysis
- **🛡️ Privacy-Focused**: No external APIs beyond GEE, all sensitive data local
- **⚙️ Performance Optimized**: Batch processing and memory-efficient data structures

### Component Interactions

#### 1. Google Earth Engine Component
- **Input**: MODIS, Landsat, SRTM satellite data
- **Processing**: Batch remote sensing computations
- **Output**: Vegetation indices, temperature, elevation data
- **Frequency**: Monthly batch exports to local storage

#### 2. Python Pipeline Component
- **Input**: GEE exports, historical groundwater data
- **Processing**: Data ingestion, FRI computation, ML modeling
- **Output**: Predictions, trends, risk assessments
- **Storage**: Compressed local storage with validation

#### 3. React Frontend Component
- **Input**: Processed local data via API
- **Processing**: Interactive visualization, user queries
- **Output**: Maps, charts, exports, 3D terrain views
- **Interface**: MapLibre for geospatial visualization

## 📦 Installation

### Detailed Setup Instructions

#### 1. Environment Setup

**Node.js Requirements**
```bash
node --version  # Should be >= 18.0.0
npm --version   # Should be >= 9.0.0
```

**Python Requirements**
```bash
python --version  # Should be >= 3.8
pip --version     # Latest version recommended
```

#### 2. Repository Setup

```bash
# Clone repository
git clone https://github.com/maharashtra-groundwater/monitor.git
cd maharashtra-groundwater-monitor

# Verify project structure
ls -la
# Should show: frontend/, python-pipeline/, gee-scripts/, docs/, etc.
```

#### 3. Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Verify installation
npm list --depth=0
# Should show all dependencies installed successfully
```

#### 4. Python Environment Setup

```bash
# Create virtual environment
python -m venv venv

# Activate environment
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt

# Verify installation
pip list | grep -E "(geopandas|rasterio|scikit-learn|earthengine-api)"
```

#### 5. Google Earth Engine Authentication

```bash
# Authenticate with Google Earth Engine
earthengine authenticate

# Initialize Earth Engine
python -c "import ee; ee.Initialize()"

# Test GEE connection
python -c "import ee; print('GEE connected successfully!')"
```

## 🎯 Usage

### Basic Workflow

1. **Data Acquisition**: Run GEE scripts to fetch satellite data
2. **Data Processing**: Execute Python pipeline for analysis
3. **Model Training**: Train ML models on processed data
4. **Visualization**: Launch frontend for interactive exploration

### Development Workflow

```bash
# Terminal 1: Frontend development
npm run dev

# Terminal 2: Backend API
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Data processing pipeline
python python-pipeline/src/core/pipeline.py
```

### Production Deployment

```bash
# Build frontend for production
npm run build

# Deploy backend with production settings
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

## 📊 Data Sources

### Satellite Data (Google Earth Engine)
- **MODIS MOD13A2**: Vegetation indices (NDVI, EVI) - 500m resolution
- **MODIS MOD11A2**: Land surface temperature - 1km resolution
- **Landsat 8**: Multispectral imagery - 30m resolution
- **SRTM**: Digital elevation model - 30m resolution

### Ground Data
- **Historical Records**: CGWB groundwater level data (2000-present)
- **Weather Stations**: IMD rainfall and temperature data
- **Well Monitoring**: Real-time sensor data from observation wells

### Administrative Data
- **District Boundaries**: Maharashtra district polygons
- **Taluka Boundaries**: Sub-district administrative units
- **Watershed Data**: River basin and watershed delineations

## 🔧 Configuration

### Environment Variables

Create `.env` file in project root:

```env
# Google Earth Engine
GEE_CREDENTIALS_PATH=/path/to/credentials
GEE_PROJECT_ID=your-project-id

# API Configuration
API_HOST=localhost
API_PORT=8000
CORS_ORIGINS=["http://localhost:3000", "http://localhost:5173"]

# Data Paths
DATA_RAW_PATH=./data/raw
DATA_PROCESSED_PATH=./data/processed
MODEL_PATH=./data/models

# Logging
LOG_LEVEL=INFO
LOG_FILE=./logs/monitor.log
```

### Pipeline Configuration

Edit `python-pipeline/config/pipeline_config.yaml`:

```yaml
system:
  name: "maharashtra-groundwater-monitor"
  version: "1.0.0"
  environment: "development"

data:
  raw_data_path: "../../data/raw"
  processed_data_path: "../../data/processed"
  model_path: "../../data/models"

ml:
  models:
    - name: "xgboost"
      enabled: true
      params:
        n_estimators: 100
        max_depth: 6

    - name: "lightgbm"
      enabled: true
      params:
        n_estimators: 100
        max_depth: 6
```

## 📚 Documentation

Complete documentation available in [`docs/`](docs/) directory:

- **[Setup Guides](docs/setup/)**: Detailed installation and configuration
- **[User Manuals](docs/user/)**: Analyst and public user guides
- **[Technical Documentation](docs/technical/)**: Architecture and API reference
- **[Developer Guide](docs/developer/)**: Contributing and development workflow
- **[Tutorials](docs/tutorials/)**: Step-by-step examples and use cases

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](docs/developer/contributing.md) for details.

### Development Process

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for new functionality
5. Run the test suite (`npm test && python -m pytest`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

### Code Quality

- **Frontend**: ESLint, Prettier, TypeScript
- **Python**: Black, Flake8, isort, mypy
- **Tests**: Jest (frontend), pytest (Python)
- **Documentation**: Markdown with consistent formatting

## 🐛 Support

### Getting Help

- **📖 Documentation**: Check the [docs/](docs/) directory first
- **🔍 Issues**: Search existing [GitHub Issues](../../issues)
- **💬 Discussions**: Use [GitHub Discussions](../../discussions) for questions
- **📧 Email**: For sensitive issues, contact the development team

### Reporting Bugs

Please use the [GitHub Issue Tracker](../../issues) for bug reports. Include:

1. **Description**: Clear description of the issue
2. **Steps to Reproduce**: Step-by-step instructions
3. **Expected Behavior**: What should happen
4. **Actual Behavior**: What actually happens
5. **Environment**: OS, browser, Python/Node versions
6. **Screenshots**: If applicable

### Feature Requests

Feature requests are welcome! Please use [GitHub Discussions](../../discussions) to:

- Propose new features
- Discuss use cases
- Gather community feedback
- Plan implementation approaches

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Google Earth Engine**: Satellite data processing platform
- **Maharashtra Government**: Groundwater data and support
- **CGWB**: Historical groundwater level data
- **IMD**: Weather and climate data
- **Open Source Community**: Libraries and tools that make this possible

## 🔄 Version History

See [CHANGELOG.md](CHANGELOG.md) for a complete version history.

---

**Made with ❤️ for Maharashtra's water security**