import React, { useState, useEffect, useContext } from 'react'
import { AppContext } from '../../context/AppContext'
import toast from 'react-hot-toast'

// Available overlay layers configuration
const OVERLAY_LAYERS = {
  ndvi: {
    id: 'ndvi',
    name: 'NDVI (Vegetation)',
    description: 'Normalized Difference Vegetation Index',
    colorRamp: 'viridis',
    unit: 'Index',
    range: [-1, 1],
    opacity: 0.7
  },
  rainfall: {
    id: 'rainfall',
    name: 'Rainfall',
    description: 'Monthly precipitation (CHIRPS)',
    colorRamp: 'blues',
    unit: 'mm',
    range: [0, 500],
    opacity: 0.6
  },
  groundwater: {
    id: 'groundwater',
    name: 'Groundwater Levels',
    description: 'Groundwater depth and availability',
    colorRamp: 'RdYlBu',
    unit: 'meters',
    range: [0, 100],
    opacity: 0.7
  },
  soil_moisture: {
    id: 'soil_moisture',
    name: 'Soil Moisture',
    description: 'Surface soil moisture (SMAP)',
    colorRamp: 'greens',
    unit: '%',
    range: [0, 100],
    opacity: 0.6
  },
  temperature: {
    id: 'temperature',
    name: 'Temperature',
    description: 'Land surface temperature',
    colorRamp: 'inferno',
    unit: '°C',
    range: [15, 45],
    opacity: 0.6
  }
}

// Color ramps for different data types
const COLOR_RAMP_PRESETS = {
  viridis: [
    [0, '#440154'], [0.25, '#31688e'], [0.5, '#35b779'],
    [0.75, '#fde725'], [1, '#ffff00']
  ],
  blues: [
    [0, '#f7fbff'], [0.25, '#deebf7'], [0.5, '#9ecae1'],
    [0.75, '#3182bd'], [1, '#08519c']
  ],
  greens: [
    [0, '#f7fcf5'], [0.25, '#e5f5e0'], [0.5, '#c7e9c0'],
    [0.75, '#74c476'], [1, '#238b45']
  ],
  inferno: [
    [0, '#000004'], [0.25, '#57106e'], [0.5, '#bc3754'],
    [0.75, '#f1605d'], [1, '#fcfdbf']
  ],
  RdYlBu: [
    [0, '#d73027'], [0.25, '#fc8d59'], [0.5, '#fee090'],
    [0.75, '#e0f3f8'], [1, '#4575b4']
  ]
}

const OverlayManager = ({ map }) => {
  const { visibleLayers, setVisibleLayers, isAnalystMode } = useContext(AppContext)
  const [layerOpacities, setLayerOpacities] = useState({
    ndvi: 0.7,
    rainfall: 0.6,
    groundwater: 0.7,
    soil_moisture: 0.6,
    temperature: 0.6
  })
  const [activeLayers, setActiveLayers] = useState(new Set(['ndvi']))

  // Handle layer visibility toggle
  const handleLayerToggle = (layerId) => {
    const newVisibleLayers = {
      ...visibleLayers,
      [layerId]: !visibleLayers[layerId]
    }
    setVisibleLayers(newVisibleLayers)

    if (newVisibleLayers[layerId]) {
      setActiveLayers(prev => new Set([...prev, layerId]))
      toast.success(`${OVERLAY_LAYERS[layerId].name} layer enabled`)
    } else {
      setActiveLayers(prev => {
        const newSet = new Set(prev)
        newSet.delete(layerId)
        return newSet
      })
      toast.info(`${OVERLAY_LAYERS[layerId].name} layer disabled`)
    }
  }

  // Handle opacity change
  const handleOpacityChange = (layerId, opacity) => {
    setLayerOpacities(prev => ({
      ...prev,
      [layerId]: opacity
    }))

    // Update map layer opacity if layer is active
    if (map && map.getLayer(`${layerId}-overlay`)) {
      map.setPaintProperty(`${layerId}-overlay`, 'raster-opacity', opacity)
    }
  }

  // Add/remove overlay layers on map
  useEffect(() => {
    if (!map) return

    const mapInstance = map

    // Clean up existing overlay layers
    Object.keys(OVERLAY_LAYERS).forEach(layerId => {
      const layerName = `${layerId}-overlay`
      if (mapInstance.getLayer(layerName)) {
        mapInstance.removeLayer(layerName)
      }
      if (mapInstance.getSource(`${layerId}-source`)) {
        mapInstance.removeSource(`${layerId}-source`)
      }
    })

    // Add active overlay layers
    activeLayers.forEach(layerId => {
      const layerConfig = OVERLAY_LAYERS[layerId]

      // In a real application, this would load actual COG tiles
      // For now, we'll use placeholder tile URLs
      const tileUrl = getTileUrlForLayer(layerId)

      if (tileUrl) {
        mapInstance.addSource(`${layerId}-source`, {
          type: 'raster',
          tiles: [tileUrl],
          tileSize: 256,
          minzoom: 6,
          maxzoom: 14
        })

        mapInstance.addLayer({
          id: `${layerId}-overlay`,
          type: 'raster',
          source: `${layerId}-source`,
          paint: {
            'raster-opacity': layerOpacities[layerId] || layerConfig.opacity,
            'raster-contrast': 0,
            'raster-brightness-min': 0,
            'raster-brightness-max': 1,
            'raster-saturation': 0,
            'raster-hue-rotate': 0
          }
        })
      }
    })

    // Cleanup function
    return () => {
      Object.keys(OVERLAY_LAYERS).forEach(layerId => {
        const layerName = `${layerId}-overlay`
        if (mapInstance.getLayer(layerName)) {
          mapInstance.removeLayer(layerName)
        }
        if (mapInstance.getSource(`${layerId}-source`)) {
          mapInstance.removeSource(`${layerId}-source`)
        }
      })
    }
  }, [map, activeLayers, layerOpacities])

  // Don't render if not in analyst mode
  if (!isAnalystMode) {
    return null
  }

  return (
    <div className="bg-white rounded-lg shadow-sm p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Data Overlays</h3>
        <div className="text-xs text-gray-500">
          {activeLayers.size} active
        </div>
      </div>

      {/* Layer controls */}
      <div className="space-y-3">
        {Object.entries(OVERLAY_LAYERS).map(([layerId, layerConfig]) => (
          <div key={layerId} className="border border-gray-200 rounded-md p-3">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  id={`layer-${layerId}`}
                  checked={visibleLayers[layerId] || false}
                  onChange={() => handleLayerToggle(layerId)}
                  className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
                />
                <label htmlFor={`layer-${layerId}`} className="text-sm font-medium text-gray-900">
                  {layerConfig.name}
                </label>
              </div>
              <div className="text-xs text-gray-500">
                {layerConfig.unit}
              </div>
            </div>

            {/* Layer description */}
            <p className="text-xs text-gray-600 mb-3">
              {layerConfig.description}
            </p>

            {/* Opacity control */}
            {visibleLayers[layerId] && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs text-gray-600">Opacity</label>
                  <span className="text-xs text-gray-500">
                    {Math.round((layerOpacities[layerId] || layerConfig.opacity) * 100)}%
                  </span>
                </div>
                <input
                  type="range"
                  min="0.1"
                  max="1"
                  step="0.1"
                  value={layerOpacities[layerId] || layerConfig.opacity}
                  onChange={(e) => handleOpacityChange(layerId, parseFloat(e.target.value))}
                  className="w-full h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer"
                />
              </div>
            )}

            {/* Color ramp preview */}
            {visibleLayers[layerId] && (
              <div className="mt-2">
                <p className="text-xs text-gray-600 mb-1">Color Scale</p>
                <div className="flex h-4 rounded overflow-hidden">
                  {COLOR_RAMP_PRESETS[layerConfig.colorRamp].map((color, index) => (
                    <div
                      key={index}
                      className="flex-1"
                      style={{ backgroundColor: color[1] }}
                    />
                  ))}
                </div>
                <div className="flex justify-between text-xs text-gray-500 mt-1">
                  <span>{layerConfig.range[0]}</span>
                  <span>{layerConfig.range[1]}</span>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Layer management actions */}
      <div className="pt-3 border-t border-gray-200 space-y-2">
        <button
          onClick={() => {
            // Toggle all layers
            const allVisible = Object.keys(OVERLAY_LAYERS).every(id => visibleLayers[id])
            const newVisibleLayers = {}
            Object.keys(OVERLAY_LAYERS).forEach(id => {
              newVisibleLayers[id] = !allVisible
            })
            setVisibleLayers(newVisibleLayers)

            if (allVisible) {
              setActiveLayers(new Set())
              toast.info('All overlays disabled')
            } else {
              setActiveLayers(new Set(Object.keys(OVERLAY_LAYERS)))
              toast.success('All overlays enabled')
            }
          }}
          className="w-full text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 py-2 px-3 rounded-md transition-colors"
        >
          {Object.keys(OVERLAY_LAYERS).every(id => visibleLayers[id]) ? 'Disable All' : 'Enable All'}
        </button>

        <button
          onClick={() => {
            // Reset opacities to default
            const defaultOpacities = {}
            Object.keys(OVERLAY_LAYERS).forEach(id => {
              defaultOpacities[id] = OVERLAY_LAYERS[id].opacity
            })
            setLayerOpacities(defaultOpacities)
            toast.info('Opacities reset to default')
          }}
          className="w-full text-sm bg-blue-50 hover:bg-blue-100 text-blue-700 py-2 px-3 rounded-md transition-colors"
        >
          Reset Opacities
        </button>
      </div>
    </div>
  )
}

/**
 * Get tile URL for a specific layer
 * In a real application, this would return actual COG tile URLs
 */
function getTileUrlForLayer(layerId) {
  // Placeholder URLs - in reality these would be actual COG tile services
  const placeholderUrls = {
    ndvi: 'https://example.com/ndvi-tiles/{z}/{x}/{y}.png',
    rainfall: 'https://example.com/rainfall-tiles/{z}/{x}/{y}.png',
    groundwater: 'https://example.com/groundwater-tiles/{z}/{x}/{y}.png',
    soil_moisture: 'https://example.com/soil-moisture-tiles/{z}/{x}/{y}.png',
    temperature: 'https://example.com/temperature-tiles/{z}/{x}/{y}.png'
  }

  return placeholderUrls[layerId] || null
}

export default OverlayManager