/**
 * DataLoader Service
 * Handles loading of local GeoJSON and COG files with caching and offline support
 */

// Enhanced data cache for performance optimization
const dataCache = new Map()
const CACHE_DURATION = 1000 * 60 * 30 // 30 minutes

// Cache statistics for monitoring
let cacheStats = {
  hits: 0,
  misses: 0,
  evictions: 0,
  totalRequests: 0
}

// LRU cache implementation for better memory management
class LRUCache {
  constructor(maxSize = 100) {
    this.maxSize = maxSize
    this.cache = new Map()
    this.accessOrder = new Set()
  }

  get(key) {
    if (this.cache.has(key)) {
      // Update access order
      this.accessOrder.delete(key)
      this.accessOrder.add(key)
      cacheStats.hits++
      return this.cache.get(key)
    }
    cacheStats.misses++
    return null
  }

  set(key, value) {
    if (this.cache.has(key)) {
      this.accessOrder.delete(key)
    } else if (this.cache.size >= this.maxSize) {
      // Evict least recently used
      const lruKey = this.accessOrder.values().next().value
      this.cache.delete(lruKey)
      this.accessOrder.delete(lruKey)
      cacheStats.evictions++
    }

    this.cache.set(key, {
      data: value,
      timestamp: Date.now()
    })
    this.accessOrder.add(key)
  }

  clear() {
    this.cache.clear()
    this.accessOrder.clear()
  }

  size() {
    return this.cache.size
  }

  getStats() {
    return {
      size: this.size(),
      maxSize: this.maxSize,
      hitRate: cacheStats.totalRequests > 0 ? cacheStats.hits / cacheStats.totalRequests : 0
    }
  }
}

// Configuration for data sources
const DATA_SOURCES = {
  talukaBoundaries: {
    filename: 'maharashtra_talukas.geojson',
    type: 'geojson',
    required: true,
    cacheKey: 'taluka_boundaries'
  },
  friData: {
    filename: 'fri_scores_{date}.geojson', // Template for date-specific files
    type: 'geojson',
    required: true,
    cacheKey: 'fri_data'
  },
  ndviTiles: {
    filename: 'ndvi_{date}.tif',
    type: 'cog',
    required: false,
    cacheKey: 'ndvi_tiles'
  },
  rainfallTiles: {
    filename: 'rainfall_{date}.tif',
    type: 'cog',
    required: false,
    cacheKey: 'rainfall_tiles'
  },
  groundwaterTiles: {
    filename: 'groundwater_{date}.tif',
    type: 'cog',
    required: false,
    cacheKey: 'groundwater_tiles'
  }
}

// Base URL for data files (can be configured)
const DATA_BASE_URL = './data'

/**
 * Main DataLoader class
 */
class DataLoader {
  constructor() {
    this.isOnline = navigator.onLine
    this.cache = new LRUCache(150) // Increased cache size for better performance
    this.loadingPromises = new Map()
    this.prefetchQueue = new Set()
    this.batchRequests = new Map()

    // Listen for online/offline events
    window.addEventListener('online', this.handleOnline.bind(this))
    window.addEventListener('offline', this.handleOffline.bind(this))

    // Memory pressure detection
    if ('memory' in performance) {
      this.memoryCheckInterval = setInterval(() => {
        this.handleMemoryPressure()
      }, 10000)
    }
  }

  /**
   * Handle going online
   */
  handleOnline() {
    this.isOnline = true
    console.log('DataLoader: Now online, refreshing cached data')
    this.refreshCachedData()
  }

  /**
   * Handle going offline
   */
  handleOffline() {
    this.isOnline = false
    console.log('DataLoader: Now offline, using cached data')
  }

  /**
   * Handle memory pressure by clearing cache if needed
   */
  handleMemoryPressure() {
    if (!performance.memory) return

    const memoryUsage = performance.memory.usedJSHeapSize / performance.memory.jsHeapSizeLimit

    if (memoryUsage > 0.8) { // Over 80% memory usage
      console.log('DataLoader: High memory usage detected, clearing cache')
      this.cache.clear()
      // Force garbage collection if available
      if (window.gc) {
        window.gc()
      }
    }
  }

  /**
   * Prefetch data for likely-to-be-needed datasets
   */
  async prefetchData(datasets = ['talukaBoundaries', 'recentFRIData']) {
    const prefetchPromises = datasets.map(dataset => {
      if (this.prefetchQueue.has(dataset)) return Promise.resolve()

      this.prefetchQueue.add(dataset)
      return this.loadData(DATA_SOURCES[dataset], null, { priority: 'low' })
        .catch(error => {
          console.warn(`Failed to prefetch ${dataset}:`, error)
        })
        .finally(() => {
          this.prefetchQueue.delete(dataset)
        })
    })

    await Promise.allSettled(prefetchPromises)
  }

  /**
   * Batch multiple requests for the same time period
   */
  async batchLoadDataTypes(dataTypes, date) {
    const batchKey = `batch_${date.toISOString().split('T')[0]}_${dataTypes.sort().join('_')}`

    if (this.batchRequests.has(batchKey)) {
      return this.batchRequests.get(batchKey)
    }

    const batchPromise = Promise.all(
      dataTypes.map(dataType => this.loadCOGTiles(dataType, date))
    ).then(results => {
      const resultMap = {}
      dataTypes.forEach((dataType, index) => {
        resultMap[dataType] = results[index]
      })
      return resultMap
    }).finally(() => {
      this.batchRequests.delete(batchKey)
    })

    this.batchRequests.set(batchKey, batchPromise)
    return batchPromise
  }

  /**
   * Refresh cached data when coming back online
   */
  async refreshCachedData() {
    try {
      // Refresh critical data
      await Promise.all([
        this.loadTalukaBoundaries({ forceRefresh: true }),
        this.loadFRIData(new Date(), { forceRefresh: true })
      ])
      console.log('DataLoader: Cached data refreshed')
    } catch (error) {
      console.error('DataLoader: Failed to refresh cached data:', error)
    }
  }

  /**
   * Load taluka boundaries data
   * @param {Object} options - Loading options
   * @returns {Promise<Object>} - GeoJSON data
   */
  async loadTalukaBoundaries(options = {}) {
    const source = DATA_SOURCES.talukaBoundaries
    return this.loadData(source, null, options)
  }

  /**
   * Load FRI data for a specific date
   * @param {Date} date - Date for data
   * @param {Object} options - Loading options
   * @returns {Promise<Object>} - GeoJSON data
   */
  async loadFRIData(date, options = {}) {
    const source = DATA_SOURCES.friData
    const filename = source.filename.replace('{date}', this.formatDateForFilename(date))
    return this.loadData({ ...source, filename }, null, options)
  }

  /**
   * Load COG tile data for a specific date and data type
   * @param {string} dataType - Type of data (ndvi, rainfall, groundwater)
   * @param {Date} date - Date for data
   * @param {Object} options - Loading options
   * @returns {Promise<Object>} - Tile configuration
   */
  async loadCOGTiles(dataType, date, options = {}) {
    const source = DATA_SOURCES[`${dataType}Tiles`]
    if (!source) {
      throw new Error(`Unknown data type: ${dataType}`)
    }

    const filename = source.filename.replace('{date}', this.formatDateForFilename(date))
    return this.loadData({ ...source, filename }, null, options)
  }

  /**
   * Generic data loading method with caching
   * @param {Object} source - Data source configuration
   * @param {string} customCacheKey - Custom cache key
   * @param {Object} options - Loading options
   * @returns {Promise<any>} - Loaded data
   */
  async loadData(source, customCacheKey = null, options = {}) {
    const { forceRefresh = false, timeout = 10000, priority = 'normal' } = options
    const cacheKey = customCacheKey || source.cacheKey

    cacheStats.totalRequests++

    // Check cache first (unless force refresh)
    if (!forceRefresh) {
      const cached = this.cache.get(cacheKey)
      if (cached && (Date.now() - cached.timestamp < CACHE_DURATION)) {
        console.log(`DataLoader: Cache hit for ${cacheKey} (priority: ${priority})`)
        return cached.data
      }
    }

    // Prevent duplicate requests
    if (this.loadingPromises.has(cacheKey)) {
      console.log(`DataLoader: Waiting for existing request for ${cacheKey}`)
      return this.loadingPromises.get(cacheKey)
    }

    // Create loading promise
    const loadingPromise = this.performLoad(source, timeout)
      .then(data => {
        // Cache the result with metadata
        this.cache.set(cacheKey, {
          data,
          timestamp: Date.now(),
          size: this.estimateDataSize(data),
          priority,
          source: source.type
        })
        return data
      })
      .catch(error => {
        // Remove from loading promises on error
        this.loadingPromises.delete(cacheKey)
        throw error
      })
      .finally(() => {
        // Remove from loading promises when done
        this.loadingPromises.delete(cacheKey)
      })

    this.loadingPromises.set(cacheKey, loadingPromise)
    return loadingPromise
  }

  /**
   * Perform the actual data loading
   * @param {Object} source - Data source configuration
   * @param {number} timeout - Request timeout
   * @returns {Promise<any>} - Loaded data
   */
  async performLoad(source, timeout) {
    const url = `${DATA_BASE_URL}/${source.filename}`

    console.log(`DataLoader: Loading ${source.type} from ${url}`)

    try {
      // Create abort controller for timeout
      const controller = new AbortController()
      const timeoutId = setTimeout(() => controller.abort(), timeout)

      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          'Accept': this.getAcceptHeader(source.type),
          'Cache-Control': 'no-cache'
        }
      })

      clearTimeout(timeoutId)

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`)
      }

      const data = await this.parseResponse(response, source.type)
      return this.validateData(data, source)

    } catch (error) {
      if (error.name === 'AbortError') {
        throw new Error(`Timeout loading ${source.filename}`)
      }

      // Try to load from cache if offline
      if (!this.isOnline) {
        console.log(`DataLoader: Offline, attempting to use cached data for ${source.cacheKey}`)
        return this.getCachedData(source.cacheKey)
      }

      throw new Error(`Failed to load ${source.filename}: ${error.message}`)
    }
  }

  /**
   * Parse response based on data type
   * @param {Response} response - Fetch response
   * @param {string} type - Data type
   * @returns {Promise<any>} - Parsed data
   */
  async parseResponse(response, type) {
    switch (type) {
      case 'geojson':
        return response.json()

      case 'cog':
        // For COG files, return tile configuration
        return {
          type: 'cog',
          url: response.url,
          bounds: await this.extractCOGBounds(response),
          metadata: await this.extractCOGMetadata(response)
        }

      default:
        throw new Error(`Unknown data type: ${type}`)
    }
  }

  /**
   * Validate loaded data
   * @param {any} data - Data to validate
   * @param {Object} source - Source configuration
   * @returns {any} - Validated data
   */
  validateData(data, source) {
    switch (source.type) {
      case 'geojson':
        if (!data.type || data.type !== 'FeatureCollection') {
          throw new Error('Invalid GeoJSON: missing or incorrect type')
        }
        if (!data.features || !Array.isArray(data.features)) {
          throw new Error('Invalid GeoJSON: missing or incorrect features')
        }
        break

      case 'cog':
        if (!data.url) {
          throw new Error('Invalid COG data: missing URL')
        }
        break
    }

    return data
  }

  /**
   * Get cached data if available
   * @param {string} cacheKey - Cache key
   * @returns {any} - Cached data or throws error
   */
  getCachedData(cacheKey) {
    const cached = this.cache.get(cacheKey)
    if (cached && Date.now() - cached.timestamp < CACHE_DURATION) {
      return cached.data
    }
    throw new Error(`No cached data available for ${cacheKey}`)
  }

  /**
   * Get accept header for data type
   * @param {string} type - Data type
   * @returns {string} - Accept header value
   */
  getAcceptHeader(type) {
    switch (type) {
      case 'geojson':
        return 'application/geo+json, application/json'
      case 'cog':
        return 'image/tiff'
      default:
        return '*/*'
    }
  }

  /**
   * Format date for filename
   * @param {Date} date - Date to format
   * @returns {string} - Formatted date string
   */
  formatDateForFilename(date) {
    return date.toISOString().split('T')[0] // YYYY-MM-DD format
  }

  /**
   * Extract COG bounds (mock implementation)
   * @param {Response} response - COG file response
   * @returns {Promise<Array>} - Bounds array
   */
  async extractCOGBounds(response) {
    // In a real implementation, this would parse COG metadata
    return [
      [73.0, 15.5], // Southwest coordinates
      [80.5, 22.0]  // Northeast coordinates
    ]
  }

  /**
   * Extract COG metadata (mock implementation)
   * @param {Response} response - COG file response
   * @returns {Promise<Object>} - Metadata object
   */
  async extractCOGMetadata(response) {
    // In a real implementation, this would parse COG metadata
    return {
      width: 1000,
      height: 1000,
      bands: 1,
      dtype: 'Float32',
      crs: 'EPSG:4326',
      transform: [0.01, 0, 73.0, 0, -0.01, 22.0]
    }
  }

  /**
   * Preload critical data for offline use
   * @returns {Promise<void>}
   */
  async preloadCriticalData() {
    console.log('DataLoader: Preloading critical data for offline use')

    try {
      await Promise.all([
        this.loadTalukaBoundaries(),
        this.loadFRIData(new Date())
      ])
      console.log('DataLoader: Critical data preloaded successfully')
    } catch (error) {
      console.error('DataLoader: Failed to preload critical data:', error)
    }
  }

  /**
   * Clear all cached data
   */
  clearCache() {
    this.cache.clear()
    console.log('DataLoader: Cache cleared')
  }

  /**
   * Estimate data size for memory management
   * @param {any} data - Data to estimate size for
   * @returns {number} - Estimated size in bytes
   */
  estimateDataSize(data) {
    try {
      return new Blob([JSON.stringify(data)]).size
    } catch (error) {
      // Fallback estimation
      return 1024 * 100 // Assume 100KB if estimation fails
    }
  }

  /**
   * Get enhanced cache statistics
   * @returns {Object} - Cache statistics
   */
  getCacheStats() {
    const now = Date.now()
    let validEntries = 0
    let expiredEntries = 0
    let totalSize = 0

    for (const [key, value] of this.cache.cache.entries()) {
      if (now - value.timestamp < CACHE_DURATION) {
        validEntries++
        totalSize += value.size || 0
      } else {
        expiredEntries++
      }
    }

    return {
      totalEntries: this.cache.size(),
      validEntries,
      expiredEntries,
      totalSize,
      hitRate: this.cache.getStats().hitRate,
      isOnline: this.isOnline,
      memoryUsage: totalSize / (1024 * 1024), // MB
      ...cacheStats
    }
  }

  /**
   * Check if data is available for a specific date
   * @param {Date} date - Date to check
   * @returns {Promise<boolean>} - Availability status
   */
  async isDataAvailable(date) {
    try {
      // Try to load FRI data for the date
      await this.loadFRIData(date, { timeout: 3000 })
      return true
    } catch (error) {
      return false
    }
  }

  /**
   * Get available date range for data
   * @returns {Promise<Object>} - Date range object
   */
  async getAvailableDateRange() {
    // In a real implementation, this would check available files
    const startDate = new Date('2019-01-01')
    const endDate = new Date()

    return {
      start: startDate,
      end: endDate,
      months: Math.ceil((endDate - startDate) / (1000 * 60 * 60 * 24 * 30))
    }
  }
}

// Create singleton instance
const dataLoader = new DataLoader()

// Export utility functions and instance
export { DataLoader }
export default dataLoader

// Utility functions for external use
export const loadTalukaBoundaries = () => dataLoader.loadTalukaBoundaries()
export const loadFRIData = (date) => dataLoader.loadFRIData(date)
export const loadCOGTiles = (dataType, date) => dataLoader.loadCOGTiles(dataType, date)
export const preloadCriticalData = () => dataLoader.preloadCriticalData()
export const clearCache = () => dataLoader.clearCache()
export const getCacheStats = () => dataLoader.getCacheStats()
export const isDataAvailable = (date) => dataLoader.isDataAvailable(date)
export const getAvailableDateRange = () => dataLoader.getAvailableDateRange()