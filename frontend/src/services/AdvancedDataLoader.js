// Advanced Data Loader for geospatial data with Web Workers and progressive loading
class AdvancedDataLoader {
  constructor() {
    this.workers = new Map()
    this.cache = new Map()
    this.activeRequests = new Set()
    this.maxConcurrentRequests = 4
    this.cacheSize = 100 * 1024 * 1024 // 100MB cache limit
    this.currentCacheSize = 0

    this.initWebWorkers()
  }

  // Initialize Web Workers for different tasks
  initWebWorkers() {
    // GeoTIFF processing worker
    this.createWorker('geotiff', `
      self.onmessage = function(e) {
        const { id, action, data } = e.data

        if (action === 'loadGeoTIFF') {
          // Simulate GeoTIFF loading and processing
          setTimeout(() => {
            const processedData = {
              width: data.width || 512,
              height: data.height || 512,
              bands: data.bands || 1,
              dataType: data.dataType || 'Float32',
              noDataValue: data.noDataValue || -9999,
              transform: data.transform || [0, 1, 0, 0, 0, 1],
              crs: data.crs || 'EPSG:4326'
            }

            self.postMessage({ id, success: true, data: processedData })
          }, 100)
        }
      }
    `)

    // Data resampling worker
    this.createWorker('resample', `
      self.onmessage = function(e) {
        const { id, action, data } = e.data

        if (action === 'resample') {
          const { array, fromShape, toShape, method = 'bilinear' } = data

          // Simulate resampling operation
          setTimeout(() => {
            const resampledArray = new Float32Array(toShape[0] * toShape[1])
            resampledArray.fill(0.5) // Placeholder

            self.postMessage({
              id,
              success: true,
              data: {
                array: resampledArray,
                shape: toShape,
                method
              }
            })
          }, 50)
        }
      }
    `)

    // Geometry processing worker
    this.createWorker('geometry', `
      self.onmessage = function(e) {
        const { id, action, data } = e.data

        if (action === 'processGeometry') {
          const { geometry, operation } = data

          // Simulate geometry processing
          setTimeout(() => {
            const result = {
              type: geometry.type,
              coordinates: geometry.coordinates,
              processed: true
            }

            self.postMessage({ id, success: true, data: result })
          }, 30)
        }
      }
    `)
  }

  // Create and register a web worker
  createWorker(name, code) {
    const blob = new Blob([code], { type: 'application/javascript' })
    const worker = new Worker(URL.createObjectURL(blob))
    this.workers.set(name, worker)
    return worker
  }

  // Load GeoTIFF data with progressive loading
  async loadGeoTIFF(url, options = {}) {
    const cacheKey = `geotiff_${url}_${JSON.stringify(options)}`

    // Check cache first
    if (this.cache.has(cacheKey)) {
      return this.cache.get(cacheKey)
    }

    // Check if request is already active
    if (this.activeRequests.has(cacheKey)) {
      return new Promise((resolve, reject) => {
        const checkActive = () => {
          if (this.activeRequests.has(cacheKey)) {
            setTimeout(checkActive, 10)
          } else {
            const result = this.cache.get(cacheKey)
            if (result) {
              resolve(result)
            } else {
              reject(new Error('Request failed'))
            }
          }
        }
        checkActive()
      })
    }

    this.activeRequests.add(cacheKey)

    try {
      const worker = this.workers.get('geotiff')

      const result = await new Promise((resolve, reject) => {
        const timeout = setTimeout(() => {
          reject(new Error('GeoTIFF loading timeout'))
        }, 30000)

        worker.onmessage = (e) => {
          clearTimeout(timeout)
          if (e.data.success) {
            resolve(e.data.data)
          } else {
            reject(new Error(e.data.error || 'Unknown error'))
          }
        }

        worker.onerror = (error) => {
          clearTimeout(timeout)
          reject(error)
        }

        worker.postMessage({
          id: cacheKey,
          action: 'loadGeoTIFF',
          data: { url, ...options }
        })
      })

      // Cache the result
      this.cache.set(cacheKey, result)
      this.currentCacheSize += JSON.stringify(result).length

      // Manage cache size
      this.evictCacheIfNeeded()

      return result
    } finally {
      this.activeRequests.delete(cacheKey)
    }
  }

  // Resample data using Web Worker
  async resampleData(array, fromShape, toShape, method = 'bilinear') {
    const cacheKey = `resample_${array.length}_${fromShape.join('_')}_${toShape.join('_')}_${method}`

    if (this.cache.has(cacheKey)) {
      return this.cache.get(cacheKey)
    }

    const worker = this.workers.get('resample')

    const result = await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        reject(new Error('Resampling timeout'))
      }, 10000)

      worker.onmessage = (e) => {
        clearTimeout(timeout)
        if (e.data.success) {
          resolve(e.data.data)
        } else {
          reject(new Error(e.data.error || 'Resampling failed'))
        }
      }

      worker.onerror = (error) => {
        clearTimeout(timeout)
        reject(error)
      }

      worker.postMessage({
        id: cacheKey,
        action: 'resample',
        data: { array, fromShape, toShape, method }
      })
    })

    this.cache.set(cacheKey, result)
    return result
  }

  // Process geometry data
  async processGeometry(geometry, operation = 'simplify') {
    const cacheKey = `geometry_${JSON.stringify(geometry).length}_${operation}`

    if (this.cache.has(cacheKey)) {
      return this.cache.get(cacheKey)
    }

    const worker = this.workers.get('geometry')

    const result = await new Promise((resolve, reject) => {
      const timeout = setTimeout(() => {
        reject(new Error('Geometry processing timeout'))
      }, 5000)

      worker.onmessage = (e) => {
        clearTimeout(timeout)
        if (e.data.success) {
          resolve(e.data.data)
        } else {
          reject(new Error(e.data.error || 'Geometry processing failed'))
        }
      }

      worker.onerror = (error) => {
        clearTimeout(timeout)
        reject(error)
      }

      worker.postMessage({
        id: cacheKey,
        action: 'processGeometry',
        data: { geometry, operation }
      })
    })

    this.cache.set(cacheKey, result)
    return result
  }

  // Progressive data loading with quality scaling
  async loadProgressive(url, options = {}) {
    const {
      maxZoom = 12,
      qualityLevels = [0.25, 0.5, 1.0],
      onProgress = () => {}
    } = options

    const results = []

    for (let i = 0; i < qualityLevels.length; i++) {
      const quality = qualityLevels[i]
      const zoom = Math.max(0, maxZoom - (qualityLevels.length - 1 - i))

      try {
        const data = await this.loadGeoTIFF(url, {
          ...options,
          quality,
          zoom
        })

        results.push({
          quality,
          zoom,
          data
        })

        onProgress({
          loaded: i + 1,
          total: qualityLevels.length,
          currentQuality: quality,
          data
        })

        // Small delay between quality levels
        await new Promise(resolve => setTimeout(resolve, 100))
      } catch (error) {
        console.warn(`Failed to load quality level ${quality}:`, error)
      }
    }

    return results
  }

  // Batch data loading with concurrency control
  async loadBatch(urls, options = {}) {
    const {
      concurrency = this.maxConcurrentRequests,
      onProgress = () => {}
    } = options

    const results = []
    const batches = []

    // Split URLs into batches
    for (let i = 0; i < urls.length; i += concurrency) {
      batches.push(urls.slice(i, i + concurrency))
    }

    for (const batch of batches) {
      const batchPromises = batch.map(async (url, index) => {
        try {
          const data = await this.loadGeoTIFF(url, options)
          return { url, data, success: true }
        } catch (error) {
          return { url, error, success: false }
        }
      })

      const batchResults = await Promise.all(batchPromises)
      results.push(...batchResults)

      onProgress({
        loaded: results.filter(r => r.success).length,
        total: urls.length,
        batchResults
      })
    }

    return results
  }

  // Memory-efficient texture creation
  createTexture(data, width, height, options = {}) {
    const {
      format = THREE.RedFormat,
      type = THREE.FloatType,
      minFilter = THREE.LinearFilter,
      magFilter = THREE.LinearFilter,
      wrapS = THREE.ClampToEdgeWrapping,
      wrapT = THREE.ClampToEdgeWrapping
    } = options

    const texture = new THREE.DataTexture(
      data,
      width,
      height,
      format,
      type,
      THREE.UVMapping,
      wrapS,
      wrapT,
      minFilter,
      magFilter
    )

    texture.needsUpdate = true
    return texture
  }

  // Geometry creation with LOD (Level of Detail)
  createGeometry(data, lodLevel = 0) {
    const { positions, indices, normals } = data

    // Simplify geometry based on LOD level
    const simplificationFactor = Math.pow(2, lodLevel)
    const simplifiedPositions = positions.filter((_, index) => index % simplificationFactor === 0)
    const simplifiedIndices = indices?.filter((_, index) => index % simplificationFactor === 0)
    const simplifiedNormals = normals?.filter((_, index) => index % simplificationFactor === 0)

    const geometry = new THREE.BufferGeometry()

    geometry.setAttribute('position', new THREE.BufferAttribute(
      new Float32Array(simplifiedPositions),
      3
    ))

    if (simplifiedNormals) {
      geometry.setAttribute('normal', new THREE.BufferAttribute(
        new Float32Array(simplifiedNormals),
        3
      ))
    }

    if (simplifiedIndices) {
      geometry.setIndex(simplifiedIndices)
    }

    geometry.computeVertexNormals()
    return geometry
  }

  // Cache management
  evictCacheIfNeeded() {
    if (this.currentCacheSize > this.cacheSize) {
      // Remove oldest entries first
      const entries = Array.from(this.cache.entries())
      entries.sort((a, b) => a[1].timestamp - b[1].timestamp)

      let freedSize = 0
      const toRemove = []

      for (const [key, value] of entries) {
        if (freedSize + JSON.stringify(value).length > this.cacheSize * 0.2) {
          toRemove.push(key)
          freedSize += JSON.stringify(value).length
        } else {
          break
        }
      }

      toRemove.forEach(key => {
        this.cache.delete(key)
      })

      this.currentCacheSize -= freedSize
    }
  }

  // Cleanup method
  cleanup() {
    this.workers.forEach(worker => worker.terminate())
    this.workers.clear()
    this.cache.clear()
    this.activeRequests.clear()
  }

  // Get cache statistics
  getCacheStats() {
    return {
      size: this.currentCacheSize,
      maxSize: this.cacheSize,
      entryCount: this.cache.size,
      activeRequests: this.activeRequests.size
    }
  }
}

// Singleton instance
const advancedDataLoader = new AdvancedDataLoader()

export default advancedDataLoader

// React hook for using the advanced data loader
export const useAdvancedDataLoader = () => {
  const [loading, setLoading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState(null)

  const loadGeoTIFF = useCallback(async (url, options = {}) => {
    setLoading(true)
    setError(null)
    setProgress(0)

    try {
      const result = await advancedDataLoader.loadGeoTIFF(url, {
        ...options,
        onProgress: (prog) => setProgress(prog.loaded / prog.total * 100)
      })
      return result
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  const loadProgressive = useCallback(async (url, options = {}) => {
    setLoading(true)
    setError(null)
    setProgress(0)

    try {
      const results = await advancedDataLoader.loadProgressive(url, {
        ...options,
        onProgress: (prog) => setProgress(prog.loaded / prog.total * 100)
      })
      return results
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  const loadBatch = useCallback(async (urls, options = {}) => {
    setLoading(true)
    setError(null)
    setProgress(0)

    try {
      const results = await advancedDataLoader.loadBatch(urls, {
        ...options,
        onProgress: (prog) => setProgress(prog.loaded / prog.total * 100)
      })
      return results
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoading(false)
    }
  }, [])

  return {
    loading,
    progress,
    error,
    loadGeoTIFF,
    loadProgressive,
    loadBatch,
    cacheStats: advancedDataLoader.getCacheStats()
  }
}