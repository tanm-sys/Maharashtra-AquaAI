import React, { useState, useRef, useCallback, useEffect } from 'react'
import { useThree } from '@react-three/fiber'
import * as THREE from 'three'
import JSZip from 'jszip'
import { saveAs } from 'file-saver'

// Export format configurations
const EXPORT_FORMATS = {
  image: {
    png: { extension: 'png', mimeType: 'image/png' },
    jpeg: { extension: 'jpg', mimeType: 'image/jpeg' },
    webp: { extension: 'webp', mimeType: 'image/webp' }
  },
  video: {
    webm: { extension: 'webm', mimeType: 'video/webm' },
    mp4: { extension: 'mp4', mimeType: 'video/mp4' }
  },
  document: {
    pdf: { extension: 'pdf', mimeType: 'application/pdf' },
    html: { extension: 'html', mimeType: 'text/html' }
  }
}

// Quality presets for different use cases
const QUALITY_PRESETS = {
  draft: {
    resolution: [1280, 720],
    frameRate: 15,
    quality: 0.6,
    samples: 1
  },
  standard: {
    resolution: [1920, 1080],
    frameRate: 30,
    quality: 0.8,
    samples: 2
  },
  high: {
    resolution: [2560, 1440],
    frameRate: 30,
    quality: 0.9,
    samples: 4
  },
  ultra: {
    resolution: [3840, 2160],
    frameRate: 60,
    quality: 1.0,
    samples: 8
  }
}

// 3D Scene capture utility
class SceneCapture {
  constructor(renderer, scene, camera) {
    this.renderer = renderer
    this.scene = scene
    this.camera = camera
    this.captures = []
  }

  // Capture single frame
  captureFrame(options = {}) {
    const {
      width = 1920,
      height = 1080,
      format = 'image/png',
      quality = 1.0
    } = options

    // Temporarily set size
    const originalSize = {
      width: this.renderer.getSize(new THREE.Vector2()).width,
      height: this.renderer.getSize(new THREE.Vector2()).height
    }

    this.renderer.setSize(width, height)

    // Render scene
    this.renderer.render(this.scene, this.camera)

    // Get image data
    const dataURL = this.renderer.domElement.toDataURL(format, quality)

    // Restore original size
    this.renderer.setSize(originalSize.width, originalSize.height)

    return dataURL
  }

  // Capture animation sequence
  async captureAnimation(options = {}) {
    const {
      duration = 5,
      frameRate = 30,
      width = 1920,
      height = 1080,
      format = 'image/png',
      quality = 1.0,
      onProgress = () => {}
    } = options

    const totalFrames = Math.floor(duration * frameRate)
    const frames = []

    for (let i = 0; i < totalFrames; i++) {
      const time = (i / frameRate)

      // Update scene for this frame (e.g., animate camera)
      this.updateSceneForFrame(time, duration)

      // Capture frame
      const frameData = this.captureFrame({ width, height, format, quality })
      frames.push({
        index: i,
        time,
        data: frameData
      })

      onProgress({
        current: i + 1,
        total: totalFrames,
        percentage: ((i + 1) / totalFrames) * 100
      })

      // Small delay to prevent blocking
      await new Promise(resolve => setTimeout(resolve, 1000 / frameRate))
    }

    return frames
  }

  // Update scene for animation frame
  updateSceneForFrame(time, duration) {
    // Animate camera position for turntable effect
    const angle = (time / duration) * Math.PI * 2
    const radius = 10

    this.camera.position.x = Math.cos(angle) * radius
    this.camera.position.z = Math.sin(angle) * radius
    this.camera.position.y = 5
    this.camera.lookAt(0, 0, 0)
  }
}

// Export manager class
class ExportManager {
  constructor() {
    this.zip = new JSZip()
    this.exports = []
  }

  // Export single image
  async exportImage(capture, format = 'png', filename = 'export') {
    const formatConfig = EXPORT_FORMATS.image[format]
    if (!formatConfig) throw new Error(`Unsupported format: ${format}`)

    const dataURL = capture.captureFrame({
      format: formatConfig.mimeType,
      quality: 1.0
    })

    // Convert data URL to blob
    const response = await fetch(dataURL)
    const blob = await response.blob()

    return {
      filename: `${filename}.${formatConfig.extension}`,
      blob,
      url: dataURL
    }
  }

  // Export animation as image sequence
  async exportImageSequence(capture, options = {}) {
    const {
      duration = 5,
      frameRate = 30,
      format = 'png',
      quality = 1.0,
      filename = 'animation'
    } = options

    const frames = await capture.captureAnimation({
      duration,
      frameRate,
      format: EXPORT_FORMATS.image[format].mimeType,
      quality,
      onProgress: (progress) => {
        console.log(`Frame ${progress.current}/${progress.total} (${progress.percentage.toFixed(1)}%)`)
      }
    })

    const exportData = []

    for (const frame of frames) {
      const response = await fetch(frame.data)
      const blob = await response.blob()

      exportData.push({
        filename: `${filename}_frame_${frame.index.toString().padStart(4, '0')}.${format}`,
        blob,
        frameIndex: frame.index,
        time: frame.time
      })
    }

    return exportData
  }

  // Export as ZIP archive
  async exportAsZip(files, filename = 'export') {
    const zip = new JSZip()

    for (const file of files) {
      zip.file(file.filename, file.blob)
    }

    const zipBlob = await zip.generateAsync({ type: 'blob' })
    return {
      filename: `${filename}.zip`,
      blob: zipBlob
    }
  }

  // Generate interactive HTML with embedded 3D scene
  generateInteractiveHTML(sceneData, options = {}) {
    const {
      title = '3D Visualization',
      width = 800,
      height = 600
    } = options

    return `
<!DOCTYPE html>
<html>
<head>
    <title>${title}</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
    <style>
        body { margin: 0; font-family: Arial, sans-serif; }
        .container { width: ${width}px; height: ${height}px; position: relative; }
        .overlay { position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.7); color: white; padding: 10px; border-radius: 5px; }
    </style>
</head>
<body>
    <div class="container">
        <canvas id="canvas"></canvas>
        <div class="overlay">
            <h3>${title}</h3>
            <p>Interactive 3D Visualization</p>
        </div>
    </div>

    <script>
        // Basic Three.js scene setup
        const scene = new THREE.Scene()
        const camera = new THREE.PerspectiveCamera(75, ${width}/${height}, 0.1, 1000)
        const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById('canvas') })

        renderer.setSize(${width}, ${height})

        // Add basic geometry (placeholder)
        const geometry = new THREE.BoxGeometry()
        const material = new THREE.MeshBasicMaterial({ color: 0x00ff00 })
        const cube = new THREE.Mesh(geometry, material)
        scene.add(cube)

        camera.position.z = 5

        function animate() {
            requestAnimationFrame(animate)
            cube.rotation.x += 0.01
            cube.rotation.y += 0.01
            renderer.render(scene, camera)
        }
        animate()
    </script>
</body>
</html>`
  }
}

// Main export panel component
const AdvancedExportPanel = ({
  className = "",
  sceneRef,
  cameraRef,
  ...props
}) => {
  const [isExporting, setIsExporting] = useState(false)
  const [exportProgress, setExportProgress] = useState(0)
  const [exportOptions, setExportOptions] = useState({
    format: 'png',
    type: 'image',
    quality: 'standard',
    duration: 5,
    frameRate: 30,
    includeAnimation: false
  })

  const [exportHistory, setExportHistory] = useState([])
  const captureRef = useRef()
  const exportManagerRef = useRef(new ExportManager())

  // Initialize capture utility
  useEffect(() => {
    if (sceneRef?.current && cameraRef?.current) {
      const renderer = sceneRef.current
      const scene = renderer.scene || new THREE.Scene()
      const camera = cameraRef.current

      captureRef.current = new SceneCapture(renderer, scene, camera)
    }
  }, [sceneRef, cameraRef])

  // Handle export option changes
  const handleOptionChange = useCallback((key, value) => {
    setExportOptions(prev => ({
      ...prev,
      [key]: value
    }))
  }, [])

  // Single image export
  const exportImage = useCallback(async () => {
    if (!captureRef.current) return

    setIsExporting(true)
    setExportProgress(0)

    try {
      const preset = QUALITY_PRESETS[exportOptions.quality]
      const result = await exportManagerRef.current.exportImage(
        captureRef.current,
        exportOptions.format,
        `maharashtra_groundwater_${Date.now()}`
      )

      // Download file
      saveAs(result.blob, result.filename)

      // Add to history
      setExportHistory(prev => [{
        id: Date.now(),
        type: 'image',
        format: exportOptions.format,
        filename: result.filename,
        timestamp: new Date().toISOString()
      }, ...prev.slice(0, 9)]) // Keep last 10

      setExportProgress(100)
    } catch (error) {
      console.error('Export failed:', error)
      alert('Export failed: ' + error.message)
    } finally {
      setIsExporting(false)
      setTimeout(() => setExportProgress(0), 1000)
    }
  }, [exportOptions])

  // Animation export
  const exportAnimation = useCallback(async () => {
    if (!captureRef.current) return

    setIsExporting(true)
    setExportProgress(0)

    try {
      const preset = QUALITY_PRESETS[exportOptions.quality]

      // Export as image sequence first
      const frames = await exportManagerRef.current.exportImageSequence(
        captureRef.current,
        {
          duration: exportOptions.duration,
          frameRate: preset.frameRate,
          format: exportOptions.format,
          quality: preset.quality,
          onProgress: setExportProgress
        }
      )

      // Create ZIP archive
      const zipResult = await exportManagerRef.current.exportAsZip(
        frames,
        `animation_${Date.now()}`
      )

      // Download ZIP
      saveAs(zipResult.blob, zipResult.filename)

      // Add to history
      setExportHistory(prev => [{
        id: Date.now(),
        type: 'animation',
        format: exportOptions.format,
        frameCount: frames.length,
        filename: zipResult.filename,
        timestamp: new Date().toISOString()
      }, ...prev.slice(0, 9)])

    } catch (error) {
      console.error('Animation export failed:', error)
      alert('Animation export failed: ' + error.message)
    } finally {
      setIsExporting(false)
      setTimeout(() => setExportProgress(0), 1000)
    }
  }, [exportOptions])

  // Interactive HTML export
  const exportInteractiveHTML = useCallback(async () => {
    const htmlContent = exportManagerRef.current.generateInteractiveHTML({
      title: 'Maharashtra Groundwater 3D Visualization',
      width: 1200,
      height: 800
    })

    const blob = new Blob([htmlContent], { type: 'text/html' })
    saveAs(blob, `groundwater_3d_${Date.now()}.html`)

    // Add to history
    setExportHistory(prev => [{
      id: Date.now(),
      type: 'html',
      filename: `groundwater_3d_${Date.now()}.html`,
      timestamp: new Date().toISOString()
    }, ...prev.slice(0, 9)])
  }, [])

  return (
    <div className={`bg-white rounded-lg shadow-lg p-6 ${className}`} {...props}>
      <h3 className="text-lg font-semibold text-gray-900 mb-4">Advanced Export Tools</h3>

      {/* Export type selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Export Type
        </label>
        <div className="grid grid-cols-2 gap-2">
          <button
            onClick={() => handleOptionChange('type', 'image')}
            className={`px-3 py-2 text-sm rounded-md transition-colors ${
              exportOptions.type === 'image'
                ? 'bg-blue-600 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            Single Image
          </button>
          <button
            onClick={() => handleOptionChange('type', 'animation')}
            className={`px-3 py-2 text-sm rounded-md transition-colors ${
              exportOptions.type === 'animation'
                ? 'bg-blue-600 text-white'
                : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
            }`}
          >
            Animation
          </button>
        </div>
      </div>

      {/* Quality preset selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Quality Preset
        </label>
        <select
          value={exportOptions.quality}
          onChange={(e) => handleOptionChange('quality', e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {Object.keys(QUALITY_PRESETS).map(preset => (
            <option key={preset} value={preset} className="capitalize">
              {preset} ({QUALITY_PRESETS[preset].resolution[0]}x{QUALITY_PRESETS[preset].resolution[1]})
            </option>
          ))}
        </select>
      </div>

      {/* Format selection */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Format
        </label>
        <select
          value={exportOptions.format}
          onChange={(e) => handleOptionChange('format', e.target.value)}
          className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {exportOptions.type === 'image' ? (
            <>
              <option value="png">PNG (Lossless)</option>
              <option value="jpeg">JPEG (Compressed)</option>
              <option value="webp">WebP (Modern)</option>
            </>
          ) : (
            <>
              <option value="png">PNG Sequence</option>
              <option value="jpeg">JPEG Sequence</option>
              <option value="webp">WebP Sequence</option>
            </>
          )}
        </select>
      </div>

      {/* Animation settings */}
      {exportOptions.type === 'animation' && (
        <div className="mb-6 space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Duration (seconds)
            </label>
            <input
              type="number"
              min="1"
              max="30"
              value={exportOptions.duration}
              onChange={(e) => handleOptionChange('duration', Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Frame Rate
            </label>
            <select
              value={exportOptions.frameRate}
              onChange={(e) => handleOptionChange('frameRate', Number(e.target.value))}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value={15}>15 FPS</option>
              <option value={30}>30 FPS</option>
              <option value={60}>60 FPS</option>
            </select>
          </div>
        </div>
      )}

      {/* Progress indicator */}
      {isExporting && (
        <div className="mb-6">
          <div className="flex justify-between text-sm text-gray-600 mb-2">
            <span>Exporting...</span>
            <span>{Math.round(exportProgress)}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div
              className="bg-blue-600 h-2 rounded-full transition-all duration-300"
              style={{ width: `${exportProgress}%` }}
            />
          </div>
        </div>
      )}

      {/* Export buttons */}
      <div className="space-y-3">
        <button
          onClick={exportOptions.type === 'image' ? exportImage : exportAnimation}
          disabled={isExporting}
          className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white py-3 px-4 rounded-md transition-colors font-medium"
        >
          {isExporting ? 'Exporting...' : `Export ${exportOptions.type === 'image' ? 'Image' : 'Animation'}`}
        </button>

        <button
          onClick={exportInteractiveHTML}
          disabled={isExporting}
          className="w-full bg-green-600 hover:bg-green-700 disabled:bg-gray-400 text-white py-3 px-4 rounded-md transition-colors font-medium"
        >
          Export Interactive HTML
        </button>
      </div>

      {/* Export history */}
      {exportHistory.length > 0 && (
        <div className="mt-6">
          <h4 className="text-sm font-medium text-gray-700 mb-2">Recent Exports</h4>
          <div className="space-y-2 max-h-32 overflow-y-auto">
            {exportHistory.map((item) => (
              <div key={item.id} className="flex items-center justify-between text-xs text-gray-600 bg-gray-50 rounded p-2">
                <div>
                  <div className="font-medium">{item.filename}</div>
                  <div className="text-gray-500">
                    {new Date(item.timestamp).toLocaleTimeString()} • {item.type}
                  </div>
                </div>
                <button
                  onClick={() => {
                    // Could implement re-download functionality
                    console.log('Re-download:', item)
                  }}
                  className="text-blue-600 hover:text-blue-800"
                >
                  ↓
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default AdvancedExportPanel