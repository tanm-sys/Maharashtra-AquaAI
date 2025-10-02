# Architecture Diagrams and Component Interface Specifications

## System Architecture Overview

### High-Level System Architecture

```mermaid
graph TB
    subgraph "External Systems"
        GEE[Google Earth Engine]
        Satellite[Satellite Data Sources]
        Historical[Historical Groundwater Data]
    end

    subgraph "Maharashtra Groundwater Monitor"
        subgraph "Data Layer"
            Raw[Raw Data Storage]
            Processed[Processed Data Storage]
            Models[ML Models Storage]
        end

        subgraph "Processing Layer"
            GEEProcessor[GEE Processing Module]
            Pipeline[Python Processing Pipeline]
            MLModels[ML Modeling Engine]
        end

        subgraph "Interface Layer"
            Frontend[React Frontend]
            API[FastAPI Backend]
        end
    end

    %% External connections
    Satellite --> GEE
    GEE --> GEEProcessor
    Historical --> Raw

    %% Internal data flow
    Raw --> GEEProcessor
    GEEProcessor --> Processed
    Processed --> Pipeline
    Pipeline --> MLModels
    MLModels --> Models
    Processed --> API
    Models --> API
    API --> Frontend

    %% Component interactions
    Frontend --> API
    API --> Processed
    API --> Models
    Pipeline --> Processed

    %% Styling
    classDef external fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    classDef dataLayer fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    classDef processingLayer fill:#e8f5e8,stroke:#1b5e20,stroke-width:2px
    classDef interfaceLayer fill:#fff3e0,stroke:#e65100,stroke-width:2px

    class GEE,Satellite,Historical external
    class Raw,Processed,Models dataLayer
    class GEEProcessor,Pipeline,MLModels processingLayer
    class Frontend,API interfaceLayer
```

## Component Interface Specifications

### 1. GEE Processing Module Interface

**Input Interface**
```typescript
interface GEEProcessingInput {
  // Temporal parameters
  startDate: string;      // ISO 8601 date string
  endDate: string;        // ISO 8601 date string

  // Geographic parameters
  districts: string[];    // Array of district names/codes
  boundary: GeoJSON;      // District boundary polygons

  // Data product parameters
  products: string[];     // ['NDVI', 'EVI', 'LST', 'Landsat']

  // Processing parameters
  scale?: number;         // Meters per pixel (default: 30)
  cloudCover?: number;    // Max cloud cover percentage (default: 20)

  // Output parameters
  outputFormat?: 'COG' | 'GeoTIFF';  // Cloud-Optimized GeoTIFF
  compression?: 'LZW' | 'DEFLATE' | 'JPEG';
}
```

**Output Interface**
```typescript
interface GEEProcessingOutput {
  // Processing metadata
  processingId: string;
  timestamp: string;
  version: string;

  // Output files
  files: {
    [district: string]: {
      [product: string]: {
        path: string;        // Local file path
        size: number;        // File size in bytes
        checksum: string;    // SHA-256 checksum
        metadata: {
          crs: string;       // Coordinate reference system
          bounds: number[];  // [minx, miny, maxx, maxy]
          resolution: number; // Spatial resolution in meters
          bands: string[];   // Band names and descriptions
        };
      };
    };
  };

  // Quality metrics
  quality: {
    totalPixels: number;
    validPixels: number;
    cloudCover: number;
    processingTime: number;  // Processing time in seconds
  };

  // Error information
  errors?: {
    district: string;
    product: string;
    error: string;
    severity: 'warning' | 'error';
  }[];
}
```

### 2. Python Pipeline Interface

**Data Ingestion Interface**
```typescript
interface DataIngestionConfig {
  // Input data sources
  geeExports: {
    path: string;          // Path to GEE export directory
    pattern?: string;      // File pattern to match
  };

  historicalData?: {
    path: string;          // Path to historical data files
    format: 'CSV' | 'GeoJSON' | 'Parquet';
    encoding?: string;     // File encoding
  };

  // Validation parameters
  validation: {
    strict: boolean;       // Strict validation mode
    qualityThreshold: number; // Minimum quality score (0-1)
    duplicateCheck: boolean;  // Check for duplicate records
  };

  // Output configuration
  output: {
    format: 'Parquet' | 'CSV' | 'GeoJSON';
    compression: 'ZSTD' | 'LZ4' | 'GZIP';
    partitioning: 'district' | 'temporal' | 'none';
  };
}
```

**ML Modeling Interface**
```typescript
interface MLModelingConfig {
  // Model configuration
  model: {
    type: 'xgboost' | 'lightgbm' | 'random_forest' | 'ensemble';
    version: string;
    parameters: Record<string, any>;
  };

  // Training configuration
  training: {
    features: string[];    // Feature column names
    target: string;        // Target variable name
    testSize: number;      // Test set proportion
    validationSize: number; // Validation set proportion
    crossValidation: {
      enabled: boolean;
      folds: number;
      strategy: 'temporal' | 'random';
    };
  };

  // Prediction configuration
  prediction: {
    horizon: number;       // Prediction horizon in months
    confidence: number;    // Confidence level (0.95)
    scenarios?: {
      name: string;
      parameters: Record<string, number>;
    }[];
  };
}
```

### 3. Frontend API Interface

**Data Query Interface**
```typescript
interface DataQueryRequest {
  // Query parameters
  query: {
    type: 'spatial' | 'temporal' | 'attribute';
    parameters: {
      districts?: string[];
      dateRange?: {
        start: string;
        end: string;
      };
      parameters?: string[];
      aggregation?: 'mean' | 'sum' | 'min' | 'max' | 'count';
    };
  };

  // Response format
  format: 'json' | 'geojson' | 'csv' | 'parquet';

  // Filtering options
  filters?: {
    quality?: number;      // Minimum quality threshold
    completeness?: number; // Minimum completeness threshold
    outliers?: boolean;    // Remove outliers
  };

  // Pagination
  pagination?: {
    limit?: number;
    offset?: number;
    sort?: {
      field: string;
      direction: 'asc' | 'desc';
    };
  };
}
```

**Visualization Interface**
```typescript
interface VisualizationConfig {
  // Map configuration
  map: {
    center: [number, number];  // [longitude, latitude]
    zoom: number;
    basemap: 'satellite' | 'terrain' | 'streets';
    layers: {
      name: string;
      type: 'raster' | 'vector' | 'point';
      visible: boolean;
      opacity: number;
      style?: Record<string, any>;
    }[];
  };

  // Chart configuration
  charts: {
    type: 'time_series' | 'scatter' | 'bar' | 'heatmap';
    data: {
      x: string;           // X-axis field
      y: string | string[]; // Y-axis field(s)
      groupBy?: string;    // Grouping field
    };
    style: {
      colors?: string[];
      width?: number;
      height?: number;
      margins?: Record<string, number>;
    };
  }[];

  // Export configuration
  export?: {
    format: 'png' | 'svg' | 'pdf' | 'csv' | 'geojson';
    quality?: 'low' | 'medium' | 'high';
    includeLegend?: boolean;
    includeMetadata?: boolean;
  };
}
```

## Data Flow Architecture

### Complete Data Processing Pipeline

```mermaid
graph LR
    %% Data Sources
    A[Satellite Data] --> B[GEE Raw Processing]
    C[Historical Data] --> D[Data Ingestion]
    E[Ground Truth Data] --> D

    %% GEE Processing
    B --> F[Image Composites]
    F --> G[Vegetation Indices]
    G --> H[Quality Filtering]
    H --> I[District Clipping]
    I --> J[COG Export]

    %% Local Processing Pipeline
    D --> K[Data Validation]
    J --> K
    K --> L[Feature Engineering]
    L --> M[FRI Computation]
    M --> N[ML Model Training]
    N --> O[Prediction Generation]
    O --> P[Result Validation]

    %% Storage
    J --> Q[Raw Data Storage]
    L --> R[Processed Data Storage]
    N --> S[Model Storage]
    P --> T[Output Storage]

    %% Frontend Access
    R --> U[API Layer]
    S --> U
    T --> U
    U --> V[React Frontend]
    V --> W[Interactive Visualization]

    %% Styling
    classDef source fill:#e3f2fd,stroke:#1976d2
    classDef processing fill:#f3e5f5,stroke:#7b1fa2
    classDef storage fill:#e8f5e8,stroke:#388e3c
    classDef interface fill:#fff3e0,stroke:#f57c00

    class A,C,E source
    class B,F,G,H,I,D,K,L,M,N,O,P processing
    class Q,R,S,T storage
    class U,V,W interface
```

## Component Interaction Patterns

### 1. Publisher-Subscriber Pattern for Real-time Updates

```mermaid
graph TD
    A[Processing Pipeline] --> B[Message Queue]
    B --> C[GEE Processor]
    B --> D[ML Training Service]
    B --> E[Data Validation Service]

    F[Frontend] --> G[WebSocket Client]
    G --> H[WebSocket Server]
    H --> B

    I[Status Updates] --> B
    J[Progress Notifications] --> B
    K[Error Alerts] --> B

    %% Styling
    classDef component fill:#bbdefb,stroke:#1565c0
    classDef communication fill:#c8e6c9,stroke:#2e7d32
    classDef notification fill:#ffcdd2,stroke:#c62828

    class A,C,D,E,F component
    class B,H communication
    class I,J,K notification
```

### 2. Adapter Pattern for Data Format Conversion

```mermaid
graph TD
    A[External Data Sources] --> B[Format Adapters]
    B --> C[Internal Data Format]

    D[COG Adapter] --> B
    E[CSV Adapter] --> B
    F[GeoJSON Adapter] --> B
    G[Parquet Adapter] --> B

    H[Standardization Layer] --> C
    I[Validation Layer] --> H
    J[Transformation Layer] --> I

    %% Styling
    classDef external fill:#ffebee,stroke:#d32f2f
    classDef adapter fill:#e1f5fe,stroke:#01579b
    classDef internal fill:#f1f8e9,stroke:#33691e

    class A external
    class D,E,F,G adapter
    class C,H,I,J internal
```

## Deployment Architecture

### Local-First Deployment Model

```mermaid
graph TB
    subgraph "User Laptop/System"
        subgraph "Application Layer"
            React[React Frontend]
            FastAPI[FastAPI Backend]
        end

        subgraph "Data Layer"
            LocalFS[Local File System]
            IndexedDB[Browser Storage]
        end

        subgraph "Processing Layer"
            Python[Python Pipeline]
            GEE[GEE Client]
        end

        %% Internal connections
        React --> FastAPI
        FastAPI --> LocalFS
        FastAPI --> Python
        Python --> LocalFS
        Python --> GEE

        %% External connections
        GEE -.->|API Calls| EarthEngine[Google Earth Engine Cloud]

        %% Data storage
        LocalFS --> Parquet[(Parquet Files)]
        LocalFS --> COG[(COG Files)]
        LocalFS --> Models[(ML Models)]
        IndexedDB --> Cache[(Cached Data)]

        %% Styling
        classDef appLayer fill:#fff3e0,stroke:#e65100
        classDef dataLayer fill:#e8f5e8,stroke:#1b5e20
        classDef processingLayer fill:#f3e5f5,stroke:#4a148c
        classDef external fill:#fce4ec,stroke:#880e4f

        class React,FastAPI appLayer
        class LocalFS,IndexedDB,Parquet,COG,Models,Cache dataLayer
        class Python,GEE processingLayer
        class EarthEngine external
    end
```

## Interface Contract Specifications

### 1. Error Handling Interface

**Standard Error Response Format**
```typescript
interface ErrorResponse {
  error: {
    code: string;          // Error code (e.g., 'VALIDATION_ERROR')
    message: string;       // Human-readable error message
    details?: Record<string, any>; // Additional error details
    timestamp: string;     // ISO 8601 timestamp
    requestId?: string;    // Request correlation ID
  };
  meta?: {
    version: string;       // API version
    documentation?: string; // Link to documentation
  };
}
```

### 2. Pagination Interface

**Paginated Response Format**
```typescript
interface PaginatedResponse<T> {
  data: T[];              // Array of result items
  pagination: {
    page: number;         // Current page number
    limit: number;        // Items per page
    total: number;        // Total number of items
    totalPages: number;   // Total number of pages
    hasNext: boolean;     // Whether there are more items
    hasPrev: boolean;     // Whether there are previous items
  };
  links?: {
    first?: string;       // URL to first page
    last?: string;        // URL to last page
    next?: string;        // URL to next page
    prev?: string;        // URL to previous page
  };
}
```

### 3. Async Operation Interface

**Asynchronous Operation Status**
```typescript
interface AsyncOperation {
  id: string;            // Operation ID for tracking
  type: string;          // Operation type (e.g., 'data_processing')
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress?: number;     // Progress percentage (0-100)
  message?: string;      // Current status message
  createdAt: string;     // Operation creation timestamp
  updatedAt: string;     // Last update timestamp
  completedAt?: string;  // Completion timestamp
  result?: {
    url?: string;        // URL to download results
    size?: number;       // Size of result data
    format?: string;     // Format of results
  };
  error?: {
    code: string;        // Error code
    message: string;     // Error message
    details?: any;       // Additional error details
  };
}
```

## Performance Monitoring Interfaces

### System Health Check Interface

```typescript
interface HealthCheckResponse {
  status: 'healthy' | 'degraded' | 'unhealthy';
  timestamp: string;
  version: string;
  uptime: number;        // System uptime in seconds
  checks: {
    [component: string]: {
      status: 'pass' | 'fail' | 'warn';
      message?: string;
      responseTime?: number;
      lastChecked: string;
    };
  };
  metrics?: {
    memory: {
      used: number;      // Used memory in MB
      total: number;     // Total memory in MB
      percentage: number; // Memory usage percentage
    };
    storage: {
      used: number;      // Used storage in MB
      total: number;     // Total storage in MB
      percentage: number; // Storage usage percentage
    };
    processing: {
      activeJobs: number; // Number of active processing jobs
      queueSize: number;  // Size of processing queue
      avgProcessingTime: number; // Average processing time in seconds
    };
  };
}
```

This comprehensive architecture documentation provides the foundation for implementing the Maharashtra groundwater monitoring system with clear interfaces, data flow specifications, and component interaction patterns.