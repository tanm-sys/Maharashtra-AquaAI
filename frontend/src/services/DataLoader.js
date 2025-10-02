/**
 * DataLoader Service
 * Handles loading of local GeoJSON and COG files with caching and offline support
 */

// Data cache for performance optimization
const dataCache = new Map()
const CACHE_DURATION = 1000 * 60 * 30 // 30 minutes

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
    this.cache = new Map()
    this.loadingPromises = new Map()

    // Listen for online/offline events
    window.addEventListener('online', this.handleOnline.bind(this))
    window.addEventListener('offline', this.handleOffline.bind(this))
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
    const { forceRefresh = false, timeout = 10000 } = options
    const cacheKey = customCacheKey || source.cacheKey

    // Check cache first (unless force refresh)
    if (!forceRefresh && this.cache.has(cacheKey)) {
      const cached = this.cache.get(cacheKey)
      if (Date.now() - cached.timestamp < CACHE_DURATION) {
        console.log(`DataLoader: Returning cached data for ${cacheKey}`)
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
        // Cache the result
        this.cache.set(cacheKey, {
          data,
          timestamp: Date.now()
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
   * Get cache statistics
   * @returns {Object} - Cache statistics
   */
  getCacheStats() {
    const now = Date.now()
    let validEntries = 0
    let expiredEntries = 0

    for (const [key, value] of this.cache.entries()) {
      if (now - value.timestamp < CACHE_DURATION) {
        validEntries++
      } else {
        expiredEntries++
      }
    }

    return {
      totalEntries: this.cache.size,
      validEntries,
      expiredEntries,
      isOnline: this.isOnline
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