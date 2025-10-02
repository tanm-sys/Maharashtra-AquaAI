/**
 * Application Configuration
 * Centralized configuration for the Maharashtra Groundwater Monitor frontend
 */

// Environment detection
const isDevelopment = import.meta.env.DEV
const isProduction = import.meta.env.PROD

// Base configuration
const BASE_CONFIG = {
  // Application metadata
  app: {
    name: 'Maharashtra Groundwater Monitor',
    version: '1.0.0',
    description: 'Interactive groundwater monitoring system for Maharashtra',
    author: 'Maharashtra Groundwater Monitoring Team'
  },

  // Environment settings
  environment: {
    isDevelopment,
    isProduction,
    debug: isDevelopment,
    logLevel: isDevelopment ? 'debug' : 'warn'
  },

  // API and data configuration
  data: {
    baseUrl: isDevelopment ? './data' : '/data',
    cacheDuration: 1000 * 60 * 30, // 30 minutes
    maxRetries: 3,
    timeout: 10000, // 10 seconds
    preloadOnStartup: true
  },

  // Map configuration
  map: {
    defaultStyle: 'satellite',
    defaultCenter: [76.0, 18.5],
    defaultZoom: 7,
    minZoom: 6,
    maxZoom: 14,
    maxBounds: [
      [73.0, 15.5], // Southwest coordinates
      [80.5, 22.0]  // Northeast coordinates
    ],

    // Map styles configuration
    styles: {
      satellite: {
        name: 'Satellite',
        attribution: '&copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
      },
      street: {
        name: 'Street Map',
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      }
    },

    // Layer configuration
    layers: {
      talukaBoundaries: {
        opacity: 0.8,
        lineColor: '#ffffff',
        lineWidth: 1,
        fillOpacity: 0.0
      },
      friChoropleth: {
        opacity: 0.7,
        strokeColor: '#ffffff',
        strokeWidth: 0.5
      }
    }
  },

  // Chart configuration
  charts: {
    defaultHeight: 300,
    animationDuration: 750,
    colors: {
      primary: '#3b82f6',
      secondary: '#10b981',
      danger: '#ef4444',
      warning: '#f59e0b',
      info: '#06b6d4'
    },

    // Chart styling presets
    styling: {
      fontFamily: 'Inter, system-ui, sans-serif',
      fontSize: {
        small: 11,
        medium: 12,
        large: 14
      },
      gridColor: 'rgba(0, 0, 0, 0.1)',
      borderColor: 'rgba(0, 0, 0, 0.2)'
    },

    // Responsive breakpoints
    breakpoints: {
      mobile: 640,
      tablet: 768,
      desktop: 1024
    }
  },

  // Color schemes for different data types
  colorSchemes: {
    fri: {
      veryLow: '#15803d',   // Green 800
      low: '#16a34a',       // Green 600
      medium: '#ca8a04',    // Yellow 600
      high: '#ea580c',      // Orange 600
      critical: '#dc2626'   // Red 600
    },

    anomalies: {
      deficit: '#ef4444',   // Red 500
      surplus: '#10b981'    // Green 500
    },

    overlays: {
      ndvi: 'viridis',
      rainfall: 'blues',
      groundwater: 'RdYlBu',
      soil_moisture: 'greens',
      temperature: 'inferno'
    }
  },

  // Export configuration
  export: {
    // Supported formats
    formats: {
      csv: {
        mimeType: 'text/csv',
        extension: '.csv',
        maxSize: '10MB'
      },
      geojson: {
        mimeType: 'application/geo+json',
        extension: '.geojson',
        maxSize: '50MB'
      },
      pdf: {
        mimeType: 'application/pdf',
        extension: '.pdf',
        maxSize: '20MB'
      },
      png: {
        mimeType: 'image/png',
        extension: '.png',
        maxSize: '5MB'
      }
    },

    // Default export settings
    defaults: {
      includeCharts: true,
      includeMapSnapshot: true,
      compressionLevel: 'medium',
      resolution: 'high'
    },

    // Export templates
    templates: {
      brief: {
        name: 'Brief Report',
        description: 'Short summary with key metrics',
        sections: ['summary', 'current_status', 'map']
      },
      detailed: {
        name: 'Detailed Analysis',
        description: 'Comprehensive report with all data',
        sections: ['summary', 'trends', 'anomalies', 'shap', 'map', 'recommendations']
      },
      technical: {
        name: 'Technical Report',
        description: 'Technical details for experts',
        sections: ['methodology', 'data_sources', 'model_details', 'validation']
      }
    }
  },

  // UI configuration
  ui: {
    // Animation settings
    animations: {
      enabled: !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
      duration: {
        fast: 150,
        normal: 300,
        slow: 500
      },
      easing: 'ease-in-out'
    },

    // Layout settings
    layout: {
      sidebarWidth: 320,
      headerHeight: 64,
      footerHeight: 0,
      padding: {
        small: 8,
        medium: 16,
        large: 24
      }
    },

    // Theme settings
    theme: {
      mode: 'light', // 'light' or 'dark'
      primaryColor: '#3b82f6',
      borderRadius: '0.5rem',
      shadow: '0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px 0 rgba(0, 0, 0, 0.06)'
    }
  },

  // Performance configuration
  performance: {
    // Lazy loading settings
    lazyLoading: {
      enabled: true,
      threshold: 0.1,
      rootMargin: '50px'
    },

    // Virtualization settings
    virtualization: {
      enabled: true,
      itemHeight: 50,
      containerHeight: 400,
      overscan: 5
    },

    // Image optimization
    images: {
      quality: 80,
      formats: ['webp', 'avif', 'png'],
      sizes: [320, 640, 1024, 1280]
    }
  },

  // Accessibility configuration
  accessibility: {
    // WCAG compliance level
    wcagLevel: 'AA',

    // Keyboard navigation
    keyboardNavigation: {
      enabled: true,
      focusVisible: true,
      skipLinks: true
    },

    // Screen reader support
    screenReader: {
      enabled: true,
      announceChanges: true,
      describeCharts: true
    },

    // High contrast support
    highContrast: {
      enabled: true,
      enhanceColors: true,
      increaseBorders: true
    }
  },

  // Offline configuration
  offline: {
    enabled: true,
    cacheStrategy: 'networkFirst', // 'cacheFirst', 'networkFirst', 'cacheOnly'
    criticalResources: [
      'taluka_boundaries.geojson',
      'fri_scores_latest.geojson'
    ],
    maxCacheSize: 100 * 1024 * 1024 // 100MB
  },

  // Logging configuration
  logging: {
    enabled: isDevelopment,
    level: isDevelopment ? 'debug' : 'error',
    remoteLogging: isProduction,
    logEndpoint: '/api/logs'
  }
}

// Mode-specific configurations
const MODE_CONFIGS = {
  public: {
    ui: {
      showAdvancedFeatures: false,
      showRawData: false,
      showModelDetails: false
    },
    export: {
      availableFormats: ['png', 'pdf'],
      maxDataPoints: 1000
    }
  },

  analyst: {
    ui: {
      showAdvancedFeatures: true,
      showRawData: true,
      showModelDetails: true
    },
    export: {
      availableFormats: ['csv', 'geojson', 'pdf', 'png'],
      maxDataPoints: 100000
    }
  }
}

// Feature flags for gradual rollout
const FEATURE_FLAGS = {
  enableSHAPAnalysis: true,
  enableAdvancedCharts: true,
  enableBulkExport: true,
  enableOfflineMode: true,
  enableRealTimeUpdates: false
}

/**
 * Get configuration value with optional mode override
 * @param {string} path - Dot notation path to config value
 * @param {string} mode - Mode override (public/analyst)
 * @returns {any} - Configuration value
 */
export function getConfig(path, mode = null) {
  const keys = path.split('.')
  let config = { ...BASE_CONFIG }

  // Apply mode-specific configuration
  if (mode && MODE_CONFIGS[mode]) {
    config = this.deepMerge(config, MODE_CONFIGS[mode])
  }

  // Navigate to the requested path
  for (const key of keys) {
    if (config && typeof config === 'object' && key in config) {
      config = config[key]
    } else {
      return undefined
    }
  }

  return config
}

/**
 * Check if a feature flag is enabled
 * @param {string} feature - Feature flag name
 * @returns {boolean} - Whether feature is enabled
 */
export function isFeatureEnabled(feature) {
  return FEATURE_FLAGS[feature] === true
}

/**
 * Get map style configuration
 * @param {string} styleName - Style name
 * @returns {Object} - Style configuration
 */
export function getMapStyle(styleName) {
  return BASE_CONFIG.map.styles[styleName] || BASE_CONFIG.map.styles[BASE_CONFIG.map.defaultStyle]
}

/**
 * Get color scheme for data type
 * @param {string} dataType - Type of data
 * @returns {Object} - Color scheme object
 */
export function getColorScheme(dataType) {
  return BASE_CONFIG.colorSchemes[dataType] || {}
}

/**
 * Get chart configuration
 * @param {string} chartType - Type of chart
 * @returns {Object} - Chart configuration
 */
export function getChartConfig(chartType) {
  const baseConfig = { ...BASE_CONFIG.charts }
  // Add chart-specific configurations here
  return baseConfig
}

/**
 * Deep merge utility function
 * @param {Object} target - Target object
 * @param {Object} source - Source object
 * @returns {Object} - Merged object
 */
function deepMerge(target, source) {
  const result = { ...target }

  for (const key in source) {
    if (source[key] && typeof source[key] === 'object' && !Array.isArray(source[key])) {
      result[key] = deepMerge(target[key] || {}, source[key])
    } else {
      result[key] = source[key]
    }
  }

  return result
}

/**
 * Validate configuration integrity
 * @returns {Object} - Validation result
 */
export function validateConfig() {
  const errors = []
  const warnings = []

  // Check required configuration
  if (!BASE_CONFIG.app.name) {
    errors.push('App name is required')
  }

  if (!BASE_CONFIG.map.defaultCenter) {
    errors.push('Map default center is required')
  }

  if (!BASE_CONFIG.data.baseUrl) {
    warnings.push('Data base URL not configured')
  }

  // Check color schemes
  Object.entries(BASE_CONFIG.colorSchemes).forEach(([schemeName, scheme]) => {
    if (typeof scheme !== 'object') {
      errors.push(`Invalid color scheme: ${schemeName}`)
    }
  })

  return {
    isValid: errors.length === 0,
    errors,
    warnings
  }
}

/**
 * Get environment-specific configuration
 * @returns {Object} - Environment configuration
 */
export function getEnvironmentConfig() {
  return {
    isDevelopment: BASE_CONFIG.environment.isDevelopment,
    isProduction: BASE_CONFIG.environment.isProduction,
    debug: BASE_CONFIG.environment.debug,
    logLevel: BASE_CONFIG.environment.logLevel,
    features: FEATURE_FLAGS
  }
}

// Export the complete configuration
export default BASE_CONFIG