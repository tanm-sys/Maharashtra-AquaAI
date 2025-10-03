import { useState, useEffect, useCallback, useRef } from 'react'
import dataLoader from '../services/DataLoader'

/**
 * Optimized Data Loading Hook
 * Provides intelligent data loading with prefetching, batching, and performance monitoring
 */
export const useOptimizedDataLoader = (datasets = [], options = {}) => {
  const {
    enablePrefetching = true,
    batchRequests = true,
    priority = 'normal',
    cacheTimeout = 30 * 60 * 1000 // 30 minutes
  } = options

  const [data, setData] = useState({})
  const [loading, setLoading] = useState({})
  const [errors, setErrors] = useState({})
  const [cacheStats, setCacheStats] = useState({})

  const mountedRef = useRef(true)
  const prefetchTimerRef = useRef(null)

  // Update cache statistics
  useEffect(() => {
    const updateStats = () => {
      if (mountedRef.current) {
        setCacheStats(dataLoader.getCacheStats())
      }
    }

    updateStats()
    const interval = setInterval(updateStats, 5000) // Update every 5 seconds

    return () => clearInterval(interval)
  }, [])

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      mountedRef.current = false
      if (prefetchTimerRef.current) {
        clearTimeout(prefetchTimerRef.current)
      }
    }
  }, [])

  // Intelligent prefetching based on user behavior patterns
  const setupPrefetching = useCallback(() => {
    if (!enablePrefetching || datasets.length === 0) return

    // Prefetch related datasets that user might need next
    const prefetchDatasets = []

    datasets.forEach(dataset => {
      switch (dataset) {
        case 'talukaBoundaries':
          // Prefetch recent FRI data when taluka boundaries are loaded
          prefetchDatasets.push('recentFRIData')
          break
        case 'recentFRIData':
          // Prefetch adjacent time periods
          const currentDate = new Date()
          const prevDate = new Date(currentDate)
          prevDate.setMonth(prevDate.getMonth() - 1)
          prefetchDatasets.push(`friData_${prevDate.toISOString().split('T')[0]}`)
          break
      }
    })

    // Debounce prefetching to avoid excessive requests
    if (prefetchTimerRef.current) {
      clearTimeout(prefetchTimerRef.current)
    }

    prefetchTimerRef.current = setTimeout(() => {
      dataLoader.prefetchData(prefetchDatasets.filter(d => d !== dataset))
    }, 2000)
  }, [datasets, enablePrefetching])

  // Load single dataset with error handling and loading states
  const loadDataset = useCallback(async (dataset, date = null) => {
    const datasetKey = date ? `${dataset}_${date.toISOString().split('T')[0]}` : dataset

    // Set loading state
    setLoading(prev => ({ ...prev, [datasetKey]: true }))
    setErrors(prev => ({ ...prev, [datasetKey]: null }))

    try {
      let result

      if (batchRequests && date && (dataset.includes('Tiles') || dataset.includes('COG'))) {
        // Use batch loading for tile data
        const dataTypes = ['ndvi', 'rainfall', 'groundwater']
        result = await dataLoader.batchLoadDataTypes(dataTypes, date)
      } else {
        // Load individual dataset
        if (dataset === 'talukaBoundaries') {
          result = await dataLoader.loadTalukaBoundaries({ priority })
        } else if (dataset === 'recentFRIData') {
          result = await dataLoader.loadFRIData(new Date(), { priority })
        } else if (dataset.includes('friData_')) {
          const dateStr = dataset.replace('friData_', '')
          const dateObj = new Date(dateStr)
          result = await dataLoader.loadFRIData(dateObj, { priority })
        } else {
          // Generic data loading
          result = await dataLoader.loadData(
            { cacheKey: dataset, filename: `${dataset}.geojson`, type: 'geojson' },
            dataset,
            { priority }
          )
        }
      }

      if (mountedRef.current) {
        setData(prev => ({ ...prev, [datasetKey]: result }))
        setupPrefetching()
      }

      return result
    } catch (error) {
      console.error(`Failed to load ${datasetKey}:`, error)
      if (mountedRef.current) {
        setErrors(prev => ({ ...prev, [datasetKey]: error.message }))
      }
      throw error
    } finally {
      if (mountedRef.current) {
        setLoading(prev => ({ ...prev, [datasetKey]: false }))
      }
    }
  }, [batchRequests, priority, setupPrefetching])

  // Load multiple datasets
  const loadDatasets = useCallback(async (datasetsToLoad, date = null) => {
    const promises = datasetsToLoad.map(dataset => loadDataset(dataset, date))
    return Promise.allSettled(promises)
  }, [loadDataset])

  // Clear specific dataset from cache
  const clearDataset = useCallback((datasetKey) => {
    dataLoader.cache.cache.delete(datasetKey)
    setData(prev => {
      const newData = { ...prev }
      delete newData[datasetKey]
      return newData
    })
  }, [])

  // Clear all cached data
  const clearAllCache = useCallback(() => {
    dataLoader.clearCache()
    setData({})
    setErrors({})
  }, [])

  // Preload critical data for offline use
  const preloadCriticalData = useCallback(async () => {
    try {
      await dataLoader.preloadCriticalData()
      console.log('Critical data preloaded for offline use')
    } catch (error) {
      console.error('Failed to preload critical data:', error)
    }
  }, [])

  // Check if dataset is available for specific date
  const isDatasetAvailable = useCallback(async (dataset, date) => {
    try {
      if (dataset === 'friData') {
        return await dataLoader.isDataAvailable(date)
      }
      return true // Assume other datasets are available
    } catch (error) {
      console.error(`Failed to check availability for ${dataset}:`, error)
      return false
    }
  }, [])

  return {
    // Data state
    data,
    loading,
    errors,
    cacheStats,

    // Actions
    loadDataset,
    loadDatasets,
    clearDataset,
    clearAllCache,
    preloadCriticalData,
    isDatasetAvailable,

    // Utilities
    isOnline: navigator.onLine,
    cacheHitRate: cacheStats.hitRate || 0,
    totalRequests: cacheStats.totalRequests || 0
  }
}

export default useOptimizedDataLoader