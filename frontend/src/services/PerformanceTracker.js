/**
 * Comprehensive Performance Tracking System
 * Monitors frontend, backend, and data processing performance
 */

class PerformanceTracker {
  constructor() {
    this.metrics = {
      frontend: {},
      backend: {},
      dataProcessing: {},
      memory: {},
      network: {}
    }

    this.baselines = {
      frontend: { renderTime: 16.67, memoryUsage: 50 }, // Target 60fps, 50MB
      backend: { processingTime: 300, memoryUsage: 1000 }, // 5min, 1GB
      dataProcessing: { loadTime: 2000, throughput: 1000 } // 2s, 1000 records/s
    }

    this.alerts = []
    this.isMonitoring = false
    this.updateInterval = 5000 // 5 seconds

    // Initialize performance observers
    this.initializeObservers()
  }

  /**
   * Initialize performance observers
   */
  initializeObservers() {
    // Web Vitals observer
    if ('PerformanceObserver' in window) {
      try {
        // Largest Contentful Paint
        const lcpObserver = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            this.recordMetric('frontend', 'lcp', entry.startTime)
          }
        })
        lcpObserver.observe({ entryTypes: ['largest-contentful-paint'] })

        // First Input Delay
        const fidObserver = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            this.recordMetric('frontend', 'fid', entry.processingStart - entry.startTime)
          }
        })
        fidObserver.observe({ entryTypes: ['first-input'] })

        // Cumulative Layout Shift
        const clsObserver = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            this.recordMetric('frontend', 'cls', entry.value)
          }
        })
        clsObserver.observe({ entryTypes: ['layout-shift'] })

      } catch (error) {
        console.warn('Performance observers not fully supported:', error)
      }
    }

    // Memory monitoring
    this.startMemoryMonitoring()

    // Network monitoring
    this.startNetworkMonitoring()
  }

  /**
   * Start memory usage monitoring
   */
  startMemoryMonitoring() {
    const updateMemoryMetrics = () => {
      if (performance.memory) {
        const memoryUsage = performance.memory.usedJSHeapSize / 1024 / 1024 // MB
        this.recordMetric('memory', 'heapUsed', memoryUsage)

        // Check for memory leaks
        if (this.metrics.memory.heapUsed && this.metrics.memory.heapUsed.length > 10) {
          const recent = this.metrics.memory.heapUsed.slice(-10)
          const trend = recent[recent.length - 1] - recent[0]

          if (trend > 50) { // Memory increasing by more than 50MB
            this.createAlert('warning', 'Memory Usage', 'Potential memory leak detected')
          }
        }
      }
    }

    setInterval(updateMemoryMetrics, 10000) // Every 10 seconds
  }

  /**
   * Start network request monitoring
   */
  startNetworkMonitoring() {
    const originalFetch = window.fetch
    window.fetch = async (...args) => {
      const startTime = performance.now()
      const url = args[0] instanceof Request ? args[0].url : args[0]

      try {
        const response = await originalFetch(...args)
        const endTime = performance.now()
        const duration = endTime - startTime

        this.recordMetric('network', 'requestTime', duration)
        this.recordMetric('network', 'requestSize', this.estimateResponseSize(response))

        // Check for slow requests
        if (duration > 3000) { // Slower than 3 seconds
          this.createAlert('warning', 'Network Performance', `Slow request detected: ${url} (${duration.toFixed(0)}ms)`)
        }

        return response
      } catch (error) {
        const endTime = performance.now()
        const duration = endTime - startTime

        this.recordMetric('network', 'requestError', duration)
        this.createAlert('error', 'Network Error', `Request failed: ${url}`)

        throw error
      }
    }
  }

  /**
   * Record a performance metric
   */
  recordMetric(category, metric, value, metadata = {}) {
    if (!this.metrics[category][metric]) {
      this.metrics[category][metric] = []
    }

    this.metrics[category][metric].push({
      value,
      timestamp: Date.now(),
      ...metadata
    })

    // Keep only last 100 measurements per metric
    if (this.metrics[category][metric].length > 100) {
      this.metrics[category][metric] = this.metrics[category][metric].slice(-100)
    }

    // Check against baselines
    this.checkBaselines(category, metric, value)
  }

  /**
   * Check metrics against performance baselines
   */
  checkBaselines(category, metric, value) {
    if (!this.baselines[category] || !this.baselines[category][metric]) return

    const baseline = this.baselines[category][metric]
    const threshold = baseline * 1.5 // 50% over baseline

    if (value > threshold) {
      this.createAlert('warning', 'Performance Baseline',
        `${category}.${metric} exceeded baseline: ${value.toFixed(2)} > ${threshold.toFixed(2)}`)
    }
  }

  /**
   * Create performance alert
   */
  createAlert(level, category, message) {
    const alert = {
      id: Date.now() + Math.random(),
      level, // 'info', 'warning', 'error'
      category,
      message,
      timestamp: Date.now()
    }

    this.alerts.push(alert)

    // Keep only last 50 alerts
    if (this.alerts.length > 50) {
      this.alerts = this.alerts.slice(-50)
    }

    // Log to console based on level
    const logMethod = level === 'error' ? 'error' : level === 'warning' ? 'warn' : 'info'
    console[logMethod](`Performance Alert [${category}]: ${message}`)

    // Dispatch custom event for UI components
    window.dispatchEvent(new CustomEvent('performanceAlert', { detail: alert }))
  }

  /**
   * Get performance summary
   */
  getPerformanceSummary() {
    const summary = {}

    for (const [category, metrics] of Object.entries(this.metrics)) {
      summary[category] = {}

      for (const [metric, values] of Object.entries(metrics)) {
        if (values.length === 0) continue

        const recentValues = values.slice(-10) // Last 10 measurements
        const avg = recentValues.reduce((sum, m) => sum + m.value, 0) / recentValues.length
        const max = Math.max(...recentValues.map(m => m.value))
        const min = Math.min(...recentValues.map(m => m.value))

        summary[category][metric] = {
          current: values[values.length - 1].value,
          average: avg,
          max,
          min,
          trend: this.calculateTrend(values.slice(-10)),
          unit: this.getMetricUnit(metric)
        }
      }
    }

    return summary
  }

  /**
   * Calculate trend for a metric
   */
  calculateTrend(values) {
    if (values.length < 2) return 'stable'

    const recent = values.slice(-5)
    const older = values.slice(-10, -5)

    if (recent.length === 0 || older.length === 0) return 'stable'

    const recentAvg = recent.reduce((sum, m) => sum + m.value, 0) / recent.length
    const olderAvg = older.reduce((sum, m) => sum + m.value, 0) / older.length

    const change = ((recentAvg - olderAvg) / olderAvg) * 100

    if (change > 10) return 'increasing'
    if (change < -10) return 'decreasing'
    return 'stable'
  }

  /**
   * Get appropriate unit for metric
   */
  getMetricUnit(metric) {
    const unitMap = {
      renderTime: 'ms',
      memoryUsage: 'MB',
      heapUsed: 'MB',
      requestTime: 'ms',
      requestSize: 'KB',
      lcp: 'ms',
      fid: 'ms',
      cls: 'score',
      processingTime: 's',
      loadTime: 'ms',
      throughput: 'records/s'
    }

    return unitMap[metric] || ''
  }

  /**
   * Estimate response size
   */
  estimateResponseSize(response) {
    const contentLength = response.headers.get('content-length')
    if (contentLength) {
      return parseInt(contentLength) / 1024 // KB
    }
    return 0
  }

  /**
   * Start continuous monitoring
   */
  startMonitoring() {
    this.isMonitoring = true

    const monitoringLoop = () => {
      if (!this.isMonitoring) return

      // Record current performance metrics
      this.recordCurrentMetrics()

      setTimeout(monitoringLoop, this.updateInterval)
    }

    monitoringLoop()
  }

  /**
   * Stop monitoring
   */
  stopMonitoring() {
    this.isMonitoring = false
  }

  /**
   * Record current system metrics
   */
  recordCurrentMetrics() {
    // Record memory usage
    if (performance.memory) {
      this.recordMetric('memory', 'heapUsed', performance.memory.usedJSHeapSize / 1024 / 1024)
      this.recordMetric('memory', 'heapTotal', performance.memory.totalJSHeapSize / 1024 / 1024)
    }

    // Record navigation timing
    if (performance.timing) {
      const timing = performance.timing
      const loadTime = timing.loadEventEnd - timing.navigationStart
      this.recordMetric('frontend', 'loadTime', loadTime)
    }

    // Record React performance (if available)
    if (window.reactPerf) {
      this.recordMetric('frontend', 'reactRenderTime', window.reactPerf.renderTime)
    }
  }

  /**
   * Get recent alerts
   */
  getRecentAlerts(count = 10) {
    return this.alerts.slice(-count).reverse()
  }

  /**
   * Clear old metrics
   */
  clearOldMetrics(daysToKeep = 7) {
    const cutoffTime = Date.now() - (daysToKeep * 24 * 60 * 60 * 1000)

    for (const category of Object.keys(this.metrics)) {
      for (const metric of Object.keys(this.metrics[category])) {
        this.metrics[category][metric] = this.metrics[category][metric].filter(
          m => m.timestamp > cutoffTime
        )
      }
    }

    this.alerts = this.alerts.filter(alert => alert.timestamp > cutoffTime)
  }

  /**
   * Export metrics for analysis
   */
  exportMetrics() {
    return {
      timestamp: Date.now(),
      metrics: this.metrics,
      alerts: this.alerts,
      baselines: this.baselines,
      summary: this.getPerformanceSummary()
    }
  }

  /**
   * Import metrics from external source
   */
  importMetrics(data) {
    if (data.metrics) {
      this.metrics = { ...this.metrics, ...data.metrics }
    }
    if (data.alerts) {
      this.alerts = [...this.alerts, ...data.alerts]
    }
  }
}

// Create global instance
const performanceTracker = new PerformanceTracker()

// Export for use in components
export { PerformanceTracker }
export default performanceTracker