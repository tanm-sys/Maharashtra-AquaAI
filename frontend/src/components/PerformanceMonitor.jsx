import React, { useEffect, useState, useRef, useCallback } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { useSpring, animated } from '@react-spring/web'

// Performance metrics collector
class PerformanceMetrics {
  constructor() {
    this.metrics = {
      fps: 0,
      frameTime: 0,
      memoryUsage: 0,
      drawCalls: 0,
      triangles: 0,
      geometries: 0,
      textures: 0,
      shaders: 0
    }

    this.frameHistory = []
    this.maxHistorySize = 60 // 60 frames of history
    this.lastTime = performance.now()
    this.frameCount = 0
  }

  // Update metrics on each frame
  update(renderer, scene, camera) {
    const now = performance.now()
    const deltaTime = now - this.lastTime

    this.frameCount++

    // Calculate FPS
    if (deltaTime >= 1000) {
      this.metrics.fps = Math.round((this.frameCount * 1000) / deltaTime)
      this.frameCount = 0
      this.lastTime = now
    }

    // Frame time
    this.metrics.frameTime = deltaTime

    // Memory usage (if available)
    if (performance.memory) {
      this.metrics.memoryUsage = performance.memory.usedJSHeapSize / 1024 / 1024 // MB
    }

    // Three.js info
    const info = renderer.info
    this.metrics.drawCalls = info.render.calls
    this.metrics.triangles = info.render.triangles
    this.metrics.geometries = info.memory.geometries
    this.metrics.textures = info.memory.textures
    this.metrics.shaders = info.programs?.length || 0

    // Store frame history
    this.frameHistory.push({
      timestamp: now,
      fps: this.metrics.fps,
      frameTime: this.metrics.frameTime,
      memoryUsage: this.metrics.memoryUsage
    })

    // Limit history size
    if (this.frameHistory.length > this.maxHistorySize) {
      this.frameHistory.shift()
    }
  }

  // Get average metrics over time window
  getAverageMetrics(windowMs = 1000) {
    const now = performance.now()
    const windowStart = now - windowMs

    const recentFrames = this.frameHistory.filter(frame => frame.timestamp > windowStart)

    if (recentFrames.length === 0) return this.metrics

    return {
      fps: recentFrames.reduce((sum, frame) => sum + frame.fps, 0) / recentFrames.length,
      frameTime: recentFrames.reduce((sum, frame) => sum + frame.frameTime, 0) / recentFrames.length,
      memoryUsage: recentFrames.reduce((sum, frame) => sum + frame.memoryUsage, 0) / recentFrames.length
    }
  }

  // Get performance grade
  getPerformanceGrade() {
    const avg = this.getAverageMetrics()

    if (avg.fps >= 55) return { grade: 'A', color: '#10B981', description: 'Excellent' }
    if (avg.fps >= 45) return { grade: 'B', color: '#3B82F6', description: 'Good' }
    if (avg.fps >= 30) return { grade: 'C', color: '#F59E0B', description: 'Fair' }
    if (avg.fps >= 15) return { grade: 'D', color: '#EF4444', description: 'Poor' }
    return { grade: 'F', color: '#7C2D12', description: 'Critical' }
  }

  // Get optimization suggestions
  getOptimizationSuggestions() {
    const suggestions = []
    const avg = this.getAverageMetrics()

    if (avg.fps < 30) {
      suggestions.push({
        type: 'critical',
        message: 'Consider reducing particle count or geometry complexity',
        action: 'reduce_quality'
      })
    }

    if (avg.memoryUsage > 100) {
      suggestions.push({
        type: 'warning',
        message: 'High memory usage detected',
        action: 'clear_cache'
      })
    }

    if (this.metrics.drawCalls > 100) {
      suggestions.push({
        type: 'info',
        message: 'High number of draw calls - consider instancing',
        action: 'optimize_draw_calls'
      })
    }

    return suggestions
  }
}

// Performance monitor component for Three.js
function ThreePerformanceMonitor({ onMetricsUpdate }) {
  const { gl, scene, camera } = useThree()
  const metricsRef = useRef(new PerformanceMetrics())

  useFrame(() => {
    const metrics = metricsRef.current
    metrics.update(gl, scene, camera)
    onMetricsUpdate?.(metrics.metrics)
  })

  return null
}

// Quality adjustment manager
class QualityManager {
  constructor() {
    this.currentQuality = 1.0
    this.targetQuality = 1.0
    this.adjustmentInProgress = false

    // Quality presets
    this.qualityPresets = {
      ultra: { particleCount: 1.0, geometryLOD: 0, shadowQuality: 2, antialias: true },
      high: { particleCount: 0.8, geometryLOD: 0, shadowQuality: 1, antialias: true },
      medium: { particleCount: 0.6, geometryLOD: 1, shadowQuality: 1, antialias: false },
      low: { particleCount: 0.4, geometryLOD: 2, shadowQuality: 0, antialias: false },
      potato: { particleCount: 0.2, geometryLOD: 3, shadowQuality: 0, antialias: false }
    }
  }

  // Automatically adjust quality based on performance
  adjustQuality(targetFPS = 45) {
    if (this.adjustmentInProgress) return

    this.adjustmentInProgress = true

    const metrics = performanceMetrics.getAverageMetrics()
    const currentFPS = metrics.fps

    let newQuality = this.currentQuality

    if (currentFPS < targetFPS - 5) {
      // Performance is poor, reduce quality
      newQuality = Math.max(0.2, this.currentQuality - 0.1)
    } else if (currentFPS > targetFPS + 10) {
      // Performance is good, can increase quality
      newQuality = Math.min(1.0, this.currentQuality + 0.05)
    }

    if (Math.abs(newQuality - this.currentQuality) > 0.01) {
      this.currentQuality = newQuality
      this.targetQuality = newQuality

      // Apply quality settings
      this.applyQualitySettings()
    }

    this.adjustmentInProgress = false
  }

  // Apply quality settings to the scene
  applyQualitySettings() {
    const settings = this.getCurrentQualitySettings()

    // Emit event for components to listen to
    window.dispatchEvent(new CustomEvent('qualityChanged', {
      detail: settings
    }))
  }

  // Get current quality settings
  getCurrentQualitySettings() {
    const presetKeys = Object.keys(this.qualityPresets)
    const presetIndex = Math.round((1 - this.currentQuality) * (presetKeys.length - 1))
    const presetKey = presetKeys[Math.min(presetIndex, presetKeys.length - 1)]

    return {
      ...this.qualityPresets[presetKey],
      quality: this.currentQuality,
      preset: presetKey
    }
  }
}

// Global instances
const performanceMetrics = new PerformanceMetrics()
const qualityManager = new QualityManager()

// Metric display component
function MetricDisplay({ label, value, unit = '', color = '#ffffff', trend = 0 }) {
  const formatValue = (val) => {
    if (typeof val === 'number') {
      return val.toFixed(1)
    }
    return val
  }

  return (
    <div className="flex items-center justify-between text-xs">
      <span className="text-gray-300">{label}:</span>
      <div className="flex items-center space-x-1">
        {trend !== 0 && (
          <span className={`text-xs ${trend > 0 ? 'text-green-400' : 'text-red-400'}`}>
            {trend > 0 ? '↗' : '↘'}
          </span>
        )}
        <span style={{ color }} className="font-mono">
          {formatValue(value)}{unit}
        </span>
      </div>
    </div>
  )
}

// Mini chart component for metrics history
function MiniChart({ data, color = '#3B82F6', height = 30 }) {
  const canvasRef = useRef()

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || data.length === 0) return

    const ctx = canvas.getContext('2d')
    const { width } = canvas.getBoundingClientRect()

    canvas.width = width * window.devicePixelRatio
    canvas.height = height * window.devicePixelRatio
    ctx.scale(window.devicePixelRatio, window.devicePixelRatio)

    ctx.clearRect(0, 0, width, height)

    // Draw grid lines
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)'
    ctx.lineWidth = 0.5
    for (let i = 0; i <= 4; i++) {
      const y = (height / 4) * i
      ctx.beginPath()
      ctx.moveTo(0, y)
      ctx.lineTo(width, y)
      ctx.stroke()
    }

    // Draw data line
    ctx.strokeStyle = color
    ctx.lineWidth = 1.5
    ctx.beginPath()

    const maxValue = Math.max(...data)
    const minValue = Math.min(...data)

    data.forEach((value, index) => {
      const x = (index / (data.length - 1)) * width
      const y = height - ((value - minValue) / (maxValue - minValue)) * height

      if (index === 0) {
        ctx.moveTo(x, y)
      } else {
        ctx.lineTo(x, y)
      }
    })

    ctx.stroke()

    // Draw current value point
    if (data.length > 0) {
      const currentValue = data[data.length - 1]
      const x = width - 1
      const y = height - ((currentValue - minValue) / (maxValue - minValue)) * height

      ctx.fillStyle = color
      ctx.beginPath()
      ctx.arc(x, y, 2, 0, Math.PI * 2)
      ctx.fill()
    }
  }, [data, color, height])

  return (
    <canvas
      ref={canvasRef}
      className="w-full"
      style={{ height }}
    />
  )
}

// Main Performance Monitor component
const PerformanceMonitor = ({
  position = 'top-right',
  className = "",
  showDetails = true,
  autoAdjustQuality = true,
  targetFPS = 45,
  ...props
}) => {
  const [metrics, setMetrics] = useState(performanceMetrics.metrics)
  const [isVisible, setIsVisible] = useState(false)
  const [qualitySettings, setQualitySettings] = useState(qualityManager.getCurrentQualitySettings())
  const [suggestions, setSuggestions] = useState([])
  const [fpsHistory, setFpsHistory] = useState([])

  // Position styles
  const positionStyles = {
    'top-left': 'top-4 left-4',
    'top-right': 'top-4 right-4',
    'bottom-left': 'bottom-4 left-4',
    'bottom-right': 'bottom-4 right-4'
  }

  // Handle metrics updates from Three.js
  const handleMetricsUpdate = useCallback((newMetrics) => {
    setMetrics(newMetrics)
    setFpsHistory(prev => [...prev.slice(-59), newMetrics.fps].filter(Boolean))

    // Auto-adjust quality if enabled
    if (autoAdjustQuality) {
      qualityManager.adjustQuality(targetFPS)
      setQualitySettings(qualityManager.getCurrentQualitySettings())
    }

    // Update suggestions
    setSuggestions(performanceMetrics.getOptimizationSuggestions())
  }, [autoAdjustQuality, targetFPS])

  // Listen for quality changes
  useEffect(() => {
    const handleQualityChange = (event) => {
      setQualitySettings(event.detail)
    }

    window.addEventListener('qualityChanged', handleQualityChange)
    return () => window.removeEventListener('qualityChanged', handleQualityChange)
  }, [])

  const performanceGrade = performanceMetrics.getPerformanceGrade()

  return (
    <>
      {/* Three.js performance monitor */}
      <ThreePerformanceMonitor onMetricsUpdate={handleMetricsUpdate} />

      {/* UI overlay */}
      <div className={`fixed ${positionStyles[position]} ${className}`} {...props}>
        {/* Toggle button */}
        <button
          onClick={() => setIsVisible(!isVisible)}
          className="bg-black/70 hover:bg-black/90 text-white px-3 py-2 rounded-lg text-sm transition-colors mb-2"
        >
          Performance {isVisible ? '▼' : '▶'}
        </button>

        {/* Performance panel */}
        {isVisible && (
          <div className="bg-black/80 backdrop-blur-sm text-white rounded-lg p-4 min-w-64">
            {/* Performance grade */}
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm font-medium">Performance</span>
              <div
                className="px-2 py-1 rounded text-xs font-bold"
                style={{
                  backgroundColor: performanceGrade.color + '20',
                  color: performanceGrade.color
                }}
              >
                {performanceGrade.grade} - {performanceGrade.description}
              </div>
            </div>

            {/* Key metrics */}
            <div className="space-y-2 mb-4">
              <MetricDisplay
                label="FPS"
                value={metrics.fps}
                unit=""
                color={metrics.fps >= 45 ? '#10B981' : metrics.fps >= 30 ? '#F59E0B' : '#EF4444'}
              />
              <MetricDisplay
                label="Frame Time"
                value={metrics.frameTime}
                unit="ms"
                color={metrics.frameTime <= 16.67 ? '#10B981' : metrics.frameTime <= 33.33 ? '#F59E0B' : '#EF4444'}
              />
              <MetricDisplay
                label="Memory"
                value={metrics.memoryUsage}
                unit="MB"
                color={metrics.memoryUsage <= 50 ? '#10B981' : metrics.memoryUsage <= 100 ? '#F59E0B' : '#EF4444'}
              />
            </div>

            {/* FPS chart */}
            {showDetails && fpsHistory.length > 0 && (
              <div className="mb-4">
                <div className="text-xs text-gray-400 mb-1">FPS History</div>
                <MiniChart data={fpsHistory} color="#3B82F6" height={25} />
              </div>
            )}

            {/* Quality settings */}
            {showDetails && (
              <div className="mb-4">
                <div className="text-xs text-gray-400 mb-2">Quality Settings</div>
                <div className="text-xs space-y-1">
                  <div className="flex justify-between">
                    <span>Level:</span>
                    <span className="text-blue-400 capitalize">{qualitySettings.preset}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Particles:</span>
                    <span className="text-green-400">{Math.round(qualitySettings.particleCount * 100)}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span>LOD:</span>
                    <span className="text-yellow-400">{qualitySettings.geometryLOD}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Optimization suggestions */}
            {suggestions.length > 0 && (
              <div className="mb-4">
                <div className="text-xs text-gray-400 mb-2">Suggestions</div>
                <div className="space-y-1">
                  {suggestions.slice(0, 3).map((suggestion, index) => (
                    <div
                      key={index}
                      className={`text-xs p-2 rounded ${
                        suggestion.type === 'critical' ? 'bg-red-900/50 text-red-300' :
                        suggestion.type === 'warning' ? 'bg-yellow-900/50 text-yellow-300' :
                        'bg-blue-900/50 text-blue-300'
                      }`}
                    >
                      {suggestion.message}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Controls */}
            <div className="flex space-x-2">
              <button
                onClick={() => {
                  qualityManager.currentQuality = Math.max(0.2, qualityManager.currentQuality - 0.1)
                  qualityManager.applyQualitySettings()
                }}
                className="flex-1 bg-red-600 hover:bg-red-700 text-white text-xs py-1 px-2 rounded transition-colors"
              >
                Lower Quality
              </button>
              <button
                onClick={() => {
                  qualityManager.currentQuality = Math.min(1.0, qualityManager.currentQuality + 0.1)
                  qualityManager.applyQualitySettings()
                }}
                className="flex-1 bg-green-600 hover:bg-green-700 text-white text-xs py-1 px-2 rounded transition-colors"
              >
                Higher Quality
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  )
}

export default PerformanceMonitor