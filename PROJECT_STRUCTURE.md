# Project Structure Documentation

## Overview

```
maharashtra-groundwater-monitor/
├── gee-scripts/                    # Google Earth Engine processing scripts
│   ├── batch/                     # Batch processing workflows
│   │   ├── monthly_composites.js  # Monthly satellite data composites
│   │   ├── vegetation_indices.js  # NDVI, EVI, NDWI calculations
│   │   └── water_stress.js        # Water stress indicators
│   ├── export/                    # Data export configurations
│   │   ├── district_exports.js    # District-wise data exports
│   │   ├── cog_export.js          # Cloud-Optimized GeoTIFF exports
│   │   └── metadata_export.js     # Processing metadata exports
│   └── analysis/                  # Analysis and validation scripts
│       ├── accuracy_assessment.js # Validation against ground truth
│       ├── trend_analysis.js      # Temporal trend analysis
│       └── anomaly_detection.js   # Anomaly detection algorithms
│
├── python-pipeline/               # Core data processing and ML pipeline
│   ├── core/                      # Core processing modules
│   │   ├── data_ingestion.py      # GEE data ingestion and validation
│   │   ├── fri_computation.py     # Forest Resilience Index calculation
│   │   ├── feature_engineering.py # Feature creation for ML models
│   │   └── spatial_analysis.py    # Spatial analysis and interpolation
│   ├── ml/                        # Machine learning components
│   │   ├── model_training.py      # Model training and validation
│   │   ├── prediction.py          # Groundwater prediction models
│   │   ├── explainability.py      # Model interpretability tools
│   │   └── ensemble_methods.py    # Ensemble modeling approaches
│   ├── utils/                     # Utility functions and helpers
│   │   ├── geospatial_utils.py    # Geospatial data utilities
│   │   ├── data_compression.py    # Data compression and optimization
│   │   ├── validation_utils.py    # Data validation utilities
│   │   └── logging_config.py      # Logging configuration
│   └── config/                    # Configuration management
│       ├── pipeline_config.yaml   # Main pipeline configuration
│       ├── ml_config.yaml         # ML model configuration
│       └── gee_config.yaml        # GEE API configuration
│
├── frontend/                      # React + MapLibre frontend application
│   ├── src/                       # Source code
│   │   ├── components/            # React components
│   │   │   ├── MapView.jsx        # Main map visualization component
│   │   │   ├── TimeSeriesChart.jsx # Temporal data visualization
│   │   │   ├── DistrictSelector.jsx # District selection interface
│   │   │   ├── DataExport.jsx     # Data export functionality
│   │   │   └── Legend.jsx         # Map legend component
│   │   ├── hooks/                 # Custom React hooks
│   │   │   ├── useGroundwaterData.js # Data fetching hook
│   │   │   ├── useMapInteraction.js  # Map interaction hook
│   │   │   └── useExport.js       # Data export hook
│   │   ├── services/              # API and data services
│   │   │   ├── dataService.js     # Local data access service
│   │   │   ├── exportService.js   # Data export service
│   │   │   └── cacheService.js    # Caching service
│   │   ├── styles/                # CSS and styling
│   │   │   ├── main.css           # Main application styles
│   │   │   ├── map.css            # Map-specific styles
│   │   │   └── components.css     # Component styles
│   │   ├── utils/                 # Frontend utilities
│   │   │   ├── constants.js       # Application constants
│   │   │   ├── helpers.js         # Helper functions
│   │   │   └── formatters.js      # Data formatting utilities
│   │   └── App.jsx                # Main application component
│   ├── public/                    # Static assets
│   │   ├── index.html             # Main HTML file
│   │   ├── favicon.ico            # Application favicon
│   │   └── assets/                # Static assets (images, icons)
│   └── tests/                     # Frontend tests
│       ├── components/            # Component tests
│       ├── integration/           # Integration tests
│       └── e2e/                   # End-to-end tests
│
├── data/                          # Local data storage
│   ├── raw/                       # Raw input data
│   │   ├── gee_exports/           # Raw GEE exports
│   │   ├── historical_data/       # Historical groundwater data
│   │   └── reference_data/        # Ground truth and reference data
│   ├── processed/                 # Processed and cleaned data
│   │   ├── district_data/         # District-wise processed data
│   │   ├── time_series/           # Temporal data series
│   │   └── features/              # Engineered features for ML
│   ├── models/                    # Trained ML models and artifacts
│   │   ├── groundwater_models/    # Groundwater prediction models
│   │   ├── ensemble_models/       # Ensemble model combinations
│   │   └── model_metadata/        # Model performance and metadata
│   └── outputs/                   # Analysis outputs and exports
│       ├── visualizations/        # Generated charts and maps
│       ├── reports/               # Analysis reports
│       └── exports/               # User-exported data
│
├── docs/                          # Documentation
│   ├── api/                       # API documentation
│   │   ├── python_api.md          # Python pipeline API docs
│   │   ├── gee_api.md             # GEE scripts documentation
│   │   └── frontend_api.md        # Frontend API documentation
│   ├── guides/                    # User and developer guides
│   │   ├── setup_guide.md         # System setup and installation
│   │   ├── user_guide.md          # End-user guide
│   │   └── developer_guide.md     # Developer documentation
│   └── research/                  # Research and methodology
│       ├── methodology.md         # Research methodology
│       ├── validation_study.md    # Model validation studies
│       └── performance_report.md  # System performance analysis
│
├── tests/                         # Integration and system tests
│   ├── unit/                      # Unit tests for all components
│   │   ├── python_tests/          # Python pipeline unit tests
│   │   ├── gee_tests/             # GEE scripts unit tests
│   │   └── frontend_tests/        # Frontend component tests
│   ├── integration/               # Integration tests
│   │   ├── pipeline_integration/  # Pipeline integration tests
│   │   └── system_integration/    # Full system integration tests
│   └── performance/               # Performance and load tests
│       ├── load_tests.py          # Load testing scripts
│       └── benchmark_tests.py     # Benchmarking tests
│
├── .gitignore                     # Git ignore patterns
├── README.md                      # Main project documentation
├── requirements.txt               # Python dependencies
├── package.json                   # Node.js dependencies
├── docker-compose.yml             # Docker configuration (optional)
└── LICENSE                        # Project license
```

## Directory Purposes and Responsibilities

### gee-scripts/
- **Purpose**: Google Earth Engine JavaScript/Python processing scripts
- **Responsibility**: Satellite data processing, remote sensing computations
- **Key Files**: Batch processing workflows, export configurations, analysis scripts

### python-pipeline/
- **Purpose**: Core data processing, ML modeling, and analysis pipeline
- **Responsibility**: Data ingestion, FRI computation, ML training, predictions
- **Key Files**: Modular processing components, ML models, configuration files

### frontend/
- **Purpose**: Interactive web application for data visualization
- **Responsibility**: User interface, map visualization, data export
- **Key Files**: React components, MapLibre integration, styling

### data/
- **Purpose**: Local data storage with organized structure
- **Responsibility**: Data management, compression, versioning
- **Key Files**: Raw data, processed datasets, model artifacts, outputs

### docs/
- **Purpose**: Comprehensive documentation for all system aspects
- **Responsibility**: User guidance, API documentation, research methodology
- **Key Files**: Setup guides, API docs, research papers

### tests/
- **Purpose**: Comprehensive testing across all system components
- **Responsibility**: Quality assurance, validation, performance testing
- **Key Files**: Unit tests, integration tests, performance benchmarks

## Data Flow Between Directories

1. **GEE Processing**: `gee-scripts/` → Raw data exports → `data/raw/gee_exports/`
2. **Python Processing**: `data/raw/` → `python-pipeline/` → `data/processed/`
3. **ML Training**: `data/processed/` → `python-pipeline/ml/` → `data/models/`
4. **Frontend Access**: `data/processed/` + `data/models/` → `frontend/src/services/`
5. **User Interaction**: `frontend/` → Data visualization and export → `data/outputs/`

## File Naming Conventions

- **Python**: `snake_case.py` (e.g., `data_ingestion.py`)
- **JavaScript**: `camelCase.js` (e.g., `monthlyComposites.js`)
- **React Components**: `PascalCase.jsx` (e.g., `MapView.jsx`)
- **Configuration**: `kebab-case.yaml` (e.g., `pipeline-config.yaml`)
- **Documentation**: `kebab-case.md` (e.g., `setup-guide.md`)

## Size Constraints

- **Total Storage**: <1GB for entire system
- **Data Compression**: All raster data stored as COGs
- **Model Optimization**: Compressed ML models using joblib compression
- **Frontend Bundle**: Optimized for fast loading on standard laptops