# System Architecture Guide

Detailed technical architecture documentation for the Maharashtra Groundwater Monitoring System, including system design decisions, component interactions, data flow patterns, and scalability considerations.

## 🔗 Documentation Navigation

This technical architecture guide is part of the comprehensive Maharashtra-AquaAI documentation suite:

- **[📚 Complete Documentation Hub](DOCS.md)** - Main documentation index and navigation
- **[🎓 Academic Citation Guide](CITATION.md)** - Research citation formats and academic recognition
- **[📰 Press Kit](PRESS-KIT.md)** - Media resources and technical background materials
- **[🌟 Innovation Showcase](SHOWCASE.md)** - Technical breakthroughs highlighted in this architecture
- **[🗺️ Development Roadmap](ROADMAP.md)** - Future architectural evolution and scaling plans

**Related Technical Documentation:**
- **[🏗️ Architecture Diagrams](docs/guides/ARCHITECTURE_DIAGRAMS.md)** - Visual architecture representations
- **[⚡ Performance Optimization](docs/guides/PERFORMANCE_OPTIMIZATION_STRATEGY.md)** - Performance architecture details
- **[🔒 Security Framework](docs/guides/SECURITY_PRIVACY_CONSIDERATIONS.md)** - Security architecture implementation
- **[📊 Data Storage Strategy](docs/guides/DATA_STORAGE_STRATEGY.md)** - Data architecture deep-dive

## 📋 Table of Contents

- [System Overview](#system-overview)
- [Architectural Principles](#architectural-principles)
- [Component Architecture](#component-architecture)
- [Data Architecture](#data-architecture)
- [Deployment Architecture](#deployment-architecture)
- [Security Architecture](#security-architecture)
- [Performance Architecture](#performance-architecture)
- [Scalability Considerations](#scalability-considerations)

## 🌟 System Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│              Maharashtra Groundwater Monitoring System          │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   Google    │  │   Python    │  │    React    │              │
│  │ Earth Engine│  │  Pipeline   │  │  Frontend   │              │
│  │             │  │             │  │             │              │
│  │ • MODIS     │  │ • Data      │  │ • MapLibre  │              │
│  │ • Landsat   │  │   Ingestion │  │ • Charts    │              │
│  │ • SRTM      │  │ • FRI       │  │ • 3D Views  │              │
│  │ • Batch     │  │   Computation│  │ • Exports   │              │
│  │   Processing│  │ • ML Models │  │ • Dashboard │              │
│  │             │  │ • Local     │  │             │              │
│  │             │  │   Storage   │  │             │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│           │              │                    │                 │
│           ▼              ▼                    ▼                 │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                 Local Data Storage                     │    │
│  │  • Parquet, CSV, GeoJSON, COG (<1GB total)            │    │
│  │  • Compressed and versioned                             │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### System Characteristics

| Characteristic | Value | Rationale |
|---------------|-------|-----------|
| **Architecture Style** | Local-First Hybrid | Privacy and performance requirements |
| **Data Storage** | < 1GB total | Resource-constrained environments |
| **Processing Model** | Batch + Real-time | Balance between efficiency and responsiveness |
| **External Dependencies** | GEE only | Minimize external dependencies |
| **Target Platforms** | Laptops, desktops | Academic and research use |

## 🏛️ Architectural Principles

### 1. Local-First Design

**Principle**: All sensitive data and processing occurs locally, with external APIs used only for satellite data acquisition.

**Rationale**:
- Privacy protection for groundwater data
- Reduced bandwidth requirements
- Improved performance and reliability
- Compliance with data governance policies

**Implementation**:
```python
# Local data storage strategy
class LocalFirstStorage:
    def __init__(self, base_path="./data"):
        self.base_path = Path(base_path)
        self.max_size_gb = 1.0  # 1GB limit

    def store_data(self, data, dataset_name):
        """Store data locally with size constraints"""
        # Compress data before storage
        compressed_data = self._compress_data(data)

        # Check size constraints
        if self._get_total_size() + len(compressed_data) > self.max_size_gb * 1024**3:
            self._cleanup_old_data()

        # Store locally
        self._save_to_disk(compressed_data, dataset_name)

    def _compress_data(self, data):
        """Compress data for efficient storage"""
        # Implementation using ZSTD compression
        return compressed_bytes
```

### 2. Hybrid Processing Model

**Principle**: Combine cloud-based remote sensing (GEE) with local ML processing for optimal performance.

**Rationale**:
- Leverage GEE's computational power for satellite processing
- Maintain local control over sensitive ML models and predictions
- Balance computational requirements with privacy needs

**Implementation**:
```python
# Hybrid processing workflow
class HybridProcessor:
    def __init__(self):
        self.gee_client = GEEClient()
        self.local_processor = LocalMLProcessor()

    def process_groundwater_data(self, region, time_period):
        """Hybrid processing workflow"""

        # Step 1: Cloud-based satellite processing
        satellite_data = self.gee_client.process_satellite_data(
            region=region,
            time_period=time_period,
            products=['MODIS', 'Landsat', 'SRTM']
        )

        # Step 2: Export to local storage
        local_satellite_data = self.gee_client.export_to_local(satellite_data)

        # Step 3: Local ML processing
        groundwater_predictions = self.local_processor.predict_groundwater(
            satellite_data=local_satellite_data,
            historical_data=self._load_historical_data(),
            models=['xgboost', 'lightgbm']
        )

        return groundwater_predictions
```

### 3. Privacy-by-Design

**Principle**: Privacy considerations are built into the system architecture from the ground up.

**Rationale**:
- Groundwater data is sensitive and location-specific
- Minimize external data transmission
- Enable compliance with data protection regulations

**Implementation**:
```python
# Privacy-preserving data handling
class PrivacyPreservingProcessor:
    def __init__(self):
        self.allowed_external_apis = ['earthengine.googleapis.com']
        self.data_retention_policy = {
            'raw_data': 30,  # days
            'processed_data': 365,  # days
            'temp_files': 7  # days
        }

    def validate_external_request(self, api_endpoint):
        """Validate external API requests"""
        if api_endpoint not in self.allowed_external_apis:
            raise SecurityError(f"Unauthorized external API: {api_endpoint}")
        return True

    def anonymize_location_data(self, data, precision_km=1):
        """Anonymize location data while preserving utility"""
        # Reduce coordinate precision
        data['latitude'] = (data['latitude'] // precision_km) * precision_km
        data['longitude'] = (data['longitude'] // precision_km) * precision_km
        return data
```

## 🧩 Component Architecture

### 1. Google Earth Engine Component

#### Architecture
```
GEE Component
├── Authentication Layer
│   ├── OAuth (development)
│   └── Service Account (production)
├── Processing Layer
│   ├── Image Collections
│   ├── Batch Processing
│   └── Export Management
├── Data Layer
│   ├── MODIS Products
│   ├── Landsat Products
│   └── SRTM Products
└── Export Layer
    ├── Drive Export
    ├── Cloud Storage
    └── Local Export
```

#### Key Interfaces

```typescript
interface GEEProcessingEngine {
  // Authentication
  authenticate(credentials: Credentials): Promise<boolean>
  initialize(config: GEEConfig): Promise<void>

  // Data Access
  getImageCollection(product: string, params: QueryParams): ImageCollection
  getTimeSeries(region: Geometry, product: string, dates: DateRange): TimeSeries

  // Processing
  processVegetationIndices(images: ImageCollection): ImageCollection
  processThermalData(images: ImageCollection): ImageCollection
  calculateComposites(images: ImageCollection, method: string): Image

  // Export
  exportToDrive(image: Image, config: ExportConfig): ExportTask
  exportToLocal(image: Image, path: string, format: string): Promise<File>
}
```

### 2. Python Pipeline Component

#### Architecture
```
Python Pipeline Component
├── Ingestion Layer
│   ├── GEE Data Loader
│   ├── Historical Data Loader
│   └── Validation Framework
├── Processing Layer
│   ├── Data Preprocessor
│   ├── Feature Engineer
│   ├── FRI Calculator
│   └── ML Models
├── Storage Layer
│   ├── Parquet Storage
│   ├── CSV Storage
│   └── GeoJSON Storage
└── API Layer
    ├── FastAPI Backend
    ├── Data Endpoints
    └── Export Endpoints
```

#### Core Classes

```python
# Core pipeline architecture
class ProcessingPipeline:
    """Main processing pipeline"""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.stages = self._initialize_stages()
        self.storage = StorageManager(config.storage_config)

    async def run_pipeline(self, input_data: Dict) -> Dict:
        """Execute complete processing pipeline"""

        # Stage 1: Data Ingestion
        ingested_data = await self.stages['ingestion'].process(input_data)

        # Stage 2: Validation
        validated_data = await self.stages['validation'].process(ingested_data)

        # Stage 3: Feature Engineering
        features = await self.stages['feature_engineering'].process(validated_data)

        # Stage 4: Model Prediction
        predictions = await self.stages['prediction'].process(features)

        # Stage 5: Storage
        await self.stages['storage'].process(predictions)

        return {
            'status': 'completed',
            'outputs': predictions,
            'metadata': self._generate_metadata()
        }
```

### 3. React Frontend Component

#### Architecture
```
React Frontend Component
├── Presentation Layer
│   ├── Map Components (MapLibre)
│   ├── Chart Components (Chart.js)
│   ├── 3D Visualization (Three.js)
│   └── Export Components
├── Application Layer
│   ├── State Management (Zustand)
│   ├── Data Loading (React Query)
│   ├── Routing (React Router)
│   └── Error Boundaries
├── Service Layer
│   ├── API Client
│   ├── Data Transformers
│   ├── Export Services
│   └── Cache Management
└── Infrastructure Layer
    ├── Configuration
    ├── Logging
    ├── Performance Monitoring
    └── Offline Support
```

#### Component Hierarchy

```jsx
// Top-level application structure
<App>
  <ErrorBoundary>
    <QueryClient>
      <Router>
        <Layout>
          <Header />
          <Sidebar>
            <DataSelector />
            <LayerControls />
            <ExportPanel />
          </Sidebar>
          <MainContent>
            <MapContainer>
              <MapLibreMap />
              <OverlayManager />
              <Legend />
            </MapContainer>
            <ChartContainer>
              <TimeSeriesChart />
              <ComparisonChart />
              <SHAPChart />
            </ChartContainer>
            <InfoPanel>
              <DistrictInfo />
              <TrendAnalysis />
              <Recommendations />
            </InfoPanel>
          </MainContent>
        </Layout>
      </Router>
    </QueryClient>
  </ErrorBoundary>
</App>
```

## 💾 Data Architecture

### 1. Data Storage Strategy

#### Storage Hierarchy
```
Data Storage
├── Raw Data (./data/raw/)
│   ├── GEE Exports (COG, GeoTIFF)
│   ├── Historical Data (CSV, JSON)
│   └── Validation Data (CSV)
├── Processed Data (./data/processed/)
│   ├── Parquet (primary format)
│   ├── CSV (human readable)
│   └── GeoJSON (spatial data)
├── Model Data (./data/models/)
│   ├── XGBoost Models (JSON)
│   ├── LightGBM Models (TXT)
│   └── Ensemble Models (PKL)
├── Output Data (./data/outputs/)
│   ├── Reports (HTML, PDF)
│   ├── Maps (PNG, SVG)
│   └── Charts (PNG, SVG)
└── Temporary Data (./data/temp/)
    ├── Processing (intermediates)
    ├── Cache (query results)
    └── Scratch (working files)
```

#### Data Format Strategy

```python
# Multi-format storage strategy
class MultiFormatStorage:
    """Store data in multiple formats for different use cases"""

    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        self.formats = {
            'parquet': ParquetStorage(),
            'csv': CSVStorage(),
            'geojson': GeoJSONStorage(),
            'cog': COGStorage()
        }

    def store_dataframe(self, df: pd.DataFrame, name: str,
                       formats: List[str] = None) -> Dict[str, str]:
        """Store DataFrame in multiple formats"""

        if formats is None:
            formats = ['parquet', 'csv']

        stored_paths = {}

        for format_name in formats:
            if format_name in self.formats:
                path = self.formats[format_name].store(df, name)
                stored_paths[format_name] = path

        return stored_paths

    def load_dataframe(self, name: str, format_type: str = 'parquet') -> pd.DataFrame:
        """Load DataFrame from specified format"""

        if format_type in self.formats:
            return self.formats[format_type].load(name)

        raise ValueError(f"Unsupported format: {format_type}")
```

### 2. Data Flow Architecture

#### Batch Processing Flow

```mermaid
graph TD
    A[Satellite Data] --> B[GEE Processing]
    C[Historical Data] --> D[Data Ingestion]
    E[Weather Data] --> D

    B --> F[Export to Local]
    D --> G[Data Validation]
    F --> G

    G --> H[Feature Engineering]
    H --> I[FRI Calculation]
    I --> J[ML Model Training]
    J --> K[Prediction Generation]

    K --> L[Result Validation]
    L --> M[Storage]
    M --> N[Frontend API]

    N --> O[React Frontend]
    O --> P[Interactive Visualization]
```

#### Real-Time Processing Flow

```mermaid
graph TD
    A[User Query] --> B[API Endpoint]
    B --> C[Cache Check]

    C -->|Cache Hit| D[Return Cached Data]
    C -->|Cache Miss| E[Query Local Storage]

    E --> F[Data Processing]
    F --> G[Format Response]
    G --> H[Update Cache]
    H --> I[Return to User]

    D --> J[Frontend Display]
    I --> J
```

### 3. Data Versioning Strategy

#### Version Management

```python
# Data versioning system
class DataVersionManager:
    """Manage data versions and lineage"""

    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.version_log = self._load_version_log()

    def create_version(self, dataset_name: str, data: Any,
                      metadata: Dict = None) -> str:
        """Create new version of dataset"""

        # Generate version ID
        version_id = self._generate_version_id(dataset_name)

        # Store data with version
        version_path = self.storage_path / dataset_name / version_id
        version_path.mkdir(parents=True, exist_ok=True)

        # Save data
        self._save_version_data(version_path, data)

        # Update version log
        self.version_log[dataset_name] = {
            'latest_version': version_id,
            'created_at': datetime.now().isoformat(),
            'metadata': metadata or {}
        }

        self._save_version_log()

        return version_id

    def get_version(self, dataset_name: str, version_id: str = None) -> Any:
        """Retrieve specific version of dataset"""

        if version_id is None:
            version_id = self.version_log[dataset_name]['latest_version']

        version_path = self.storage_path / dataset_name / version_id
        return self._load_version_data(version_path)
```

## 🚀 Deployment Architecture

### 1. Local Deployment Model

#### Single-Machine Deployment

```
User Laptop/Desktop
┌─────────────────────────────────────────────────────────┐
│                    Application Layer                    │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │   React     │  │   FastAPI   │  │   Python    │    │
│  │  Frontend   │  │   Backend   │  │  Pipeline   │    │
│  │             │  │             │  │             │    │
│  │ Port 5173   │  │ Port 8000   │  │ Background  │    │
│  └─────────────┘  └─────────────┘  └─────────────┘    │
├─────────────────────────────────────────────────────────┤
│                    Data Layer                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐    │
│  │   Local     │  │   Browser   │  │   Memory    │    │
│  │   Files     │  │   Storage   │  │   Cache     │    │
│  │             │  │             │  │             │    │
│  │ Parquet/CSV │  │ IndexedDB   │  │ Redis       │    │
│  └─────────────┘  └─────────────┘  └─────────────┘    │
├─────────────────────────────────────────────────────────┤
│                External Dependencies                   │
│  ┌─────────────┐                                        │
│  │   Google    │                                        │
│  │ Earth Engine│                                        │
│  │             │                                        │
│  │ API Calls   │                                        │
│  └─────────────┘                                        │
└─────────────────────────────────────────────────────────┘
```

#### Deployment Configuration

```yaml
# deployment/local-deployment.yaml
deployment:
  mode: "local"
  components:
    frontend:
      framework: "react"
      port: 5173
      build_tool: "vite"
      dependencies:
        - "maplibre-gl"
        - "chart.js"
        - "react-query"

    backend:
      framework: "fastapi"
      port: 8000
      workers: 1
      dependencies:
        - "uvicorn"
        - "python-multipart"

    pipeline:
      framework: "python"
      execution: "background"
      dependencies:
        - "geopandas"
        - "scikit-learn"
        - "earthengine-api"

  data:
    storage_type: "local"
    max_size_gb: 1
    formats: ["parquet", "csv", "geojson"]

  external_services:
    google_earth_engine:
      authentication: "service_account"
      rate_limits:
        requests_per_minute: 100
        concurrent_exports: 3
```

### 2. Container Deployment

#### Docker Architecture

```dockerfile
# Multi-stage build for optimal image size
FROM python:3.9-slim AS python-base
# Python dependencies installation

FROM node:18-alpine AS node-base
# Node.js dependencies installation

FROM python-base AS python-runtime
# Copy Python application

FROM node-base AS node-runtime
# Copy Node.js application

FROM nginx:alpine AS nginx-runtime
# Copy built frontend

FROM python-runtime AS final
# Final production image
COPY --from=node-runtime /app/dist /usr/share/nginx/html
COPY --from=nginx-runtime /etc/nginx/nginx.conf /etc/nginx/nginx.conf
```

## 🔒 Security Architecture

### 1. Authentication and Authorization

#### Multi-Layer Security

```python
# Security layer architecture
class SecurityManager:
    """Multi-layer security management"""

    def __init__(self):
        self.auth_layer = AuthenticationLayer()
        self.authz_layer = AuthorizationLayer()
        self.audit_layer = AuditLayer()

    def validate_request(self, request: Request) -> bool:
        """Validate request through all security layers"""

        # Layer 1: Authentication
        user = self.auth_layer.authenticate(request)
        if not user:
            return False

        # Layer 2: Authorization
        authorized = self.authz_layer.authorize(user, request.resource)
        if not authorized:
            return False

        # Layer 3: Audit logging
        self.audit_layer.log_request(user, request)

        return True
```

### 2. Data Protection

#### Encryption Strategy

```python
# Data encryption at rest and in transit
class DataProtectionManager:
    """Manage data protection across all layers"""

    def __init__(self):
        self.at_rest_encryption = AtRestEncryption()
        self.in_transit_encryption = InTransitEncryption()

    def protect_sensitive_data(self, data: Dict) -> Dict:
        """Apply appropriate protection to sensitive data"""

        protected_data = {}

        for key, value in data.items():
            if self._is_sensitive_field(key):
                # Encrypt sensitive fields
                protected_data[key] = self.at_rest_encryption.encrypt(value)
            else:
                protected_data[key] = value

        return protected_data

    def _is_sensitive_field(self, field_name: str) -> bool:
        """Determine if field contains sensitive data"""
        sensitive_fields = [
            'location_coordinates',
            'well_identifiers',
            'personal_information'
        ]
        return field_name in sensitive_fields
```

## ⚡ Performance Architecture

### 1. Caching Strategy

#### Multi-Level Caching

```python
# Multi-level caching architecture
class MultiLevelCache:
    """Implement multi-level caching strategy"""

    def __init__(self):
        self.l1_cache = InMemoryCache()  # Fastest, smallest
        self.l2_cache = RedisCache()     # Fast, larger
        self.l3_cache = DiskCache()      # Slower, largest

    def get(self, key: str) -> Any:
        """Retrieve data from cache hierarchy"""

        # Check L1 cache first
        value = self.l1_cache.get(key)
        if value:
            return value

        # Check L2 cache
        value = self.l2_cache.get(key)
        if value:
            # Promote to L1
            self.l1_cache.set(key, value)
            return value

        # Check L3 cache
        value = self.l3_cache.get(key)
        if value:
            # Promote to L2 and L1
            self.l2_cache.set(key, value)
            self.l1_cache.set(key, value)
            return value

        return None

    def set(self, key: str, value: Any, ttl: int = 3600) -> None:
        """Store data in all cache levels"""

        self.l1_cache.set(key, value, ttl)
        self.l2_cache.set(key, value, ttl)
        self.l3_cache.set(key, value, ttl)
```

### 2. Parallel Processing

#### Batch Processing Architecture

```python
# Parallel processing for large datasets
class ParallelProcessor:
    """Handle parallel processing of large datasets"""

    def __init__(self, max_workers: int = 4):
        self.max_workers = max_workers
        self.executor = ThreadPoolExecutor(max_workers=max_workers)

    async def process_districts_parallel(self, districts: List[str]) -> Dict:
        """Process multiple districts in parallel"""

        # Create processing tasks
        tasks = [
            self._process_single_district(district)
            for district in districts
        ]

        # Execute tasks in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle results and exceptions
        processed_results = {}
        for district, result in zip(districts, results):
            if isinstance(result, Exception):
                print(f"Error processing {district}: {result}")
            else:
                processed_results[district] = result

        return processed_results

    async def _process_single_district(self, district: str) -> Dict:
        """Process single district (can be I/O or CPU intensive)"""

        # Load district data
        data = await self._load_district_data(district)

        # Process data (CPU intensive)
        processed_data = await self._process_data(data)

        # Save results (I/O intensive)
        await self._save_results(district, processed_data)

        return {
            'district': district,
            'status': 'completed',
            'records_processed': len(processed_data)
        }
```

## 📈 Scalability Considerations

### 1. Horizontal Scaling

#### Stateless Design

```python
# Stateless component design for horizontal scaling
class StatelessProcessor:
    """Stateless processor that can be scaled horizontally"""

    def __init__(self, config: Dict):
        # No instance state - all configuration from parameters
        self.config = config

    def process_request(self, request_data: Dict) -> Dict:
        """Process request without maintaining state"""

        # Load required data for this request
        data = self._load_data_for_request(request_data)

        # Process request
        result = self._process_data(data, request_data['parameters'])

        # Return result (no state stored)
        return result

    def _load_data_for_request(self, request_data: Dict) -> Any:
        """Load only the data needed for this specific request"""
        # Implementation loads minimal required data
        return required_data

    def _process_data(self, data: Any, parameters: Dict) -> Dict:
        """Process data based on request parameters"""
        # Pure function - same input always produces same output
        return processed_result
```

### 2. Load Balancing

#### Intelligent Load Distribution

```python
# Load balancing for processing tasks
class IntelligentLoadBalancer:
    """Distribute processing tasks based on system load"""

    def __init__(self):
        self.worker_pool = WorkerPool()
        self.load_monitor = LoadMonitor()

    def distribute_task(self, task: ProcessingTask) -> str:
        """Distribute task to optimal worker"""

        # Get current system load
        system_load = self.load_monitor.get_system_load()

        # Find best worker for task
        best_worker = self._find_best_worker(task, system_load)

        # Assign task
        self.worker_pool.assign_task(best_worker, task)

        return best_worker.id

    def _find_best_worker(self, task: ProcessingTask,
                         system_load: Dict) -> Worker:
        """Find optimal worker for given task"""

        # Consider factors:
        # - CPU load
        # - Memory availability
        # - Task type compatibility
        # - Geographic data locality

        best_worker = None
        best_score = float('-inf')

        for worker in self.worker_pool.get_available_workers():
            score = self._calculate_worker_score(worker, task, system_load)

            if score > best_score:
                best_score = score
                best_worker = worker

        return best_worker

    def _calculate_worker_score(self, worker: Worker, task: ProcessingTask,
                              system_load: Dict) -> float:
        """Calculate suitability score for worker-task assignment"""

        # Weighted scoring based on multiple factors
        cpu_score = 1 - worker.cpu_usage
        memory_score = 1 - worker.memory_usage
        task_compatibility = self._get_task_compatibility(worker, task)

        return (cpu_score * 0.4 + memory_score * 0.3 +
                task_compatibility * 0.3)
```

---

**Architecture documentation complete!** 🏗️ Ready for system design and implementation.