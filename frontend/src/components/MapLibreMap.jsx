import React, { useRef, useEffect, useState, useCallback, useContext } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import * as THREE from 'three'
import { AppContext } from '../context/AppContext'
import { useMapData } from '../hooks/useMapData'
import { useSpring, animated } from '@react-spring/web'
import toast from 'react-hot-toast'
import Terrain3DLayer from './layers/Terrain3DLayer'
import ParticleSystem from './effects/ParticleSystem'
import FRI3DLayer from './layers/FRI3DLayer'

// Map style configurations
const MAP_STYLES = {
  satellite: {
    version: 8,
    sources: {
      'satellite': {
        type: 'raster',
        tiles: [
          'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
        ],
        tileSize: 256,
        attribution: '&copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community'
      }
    },
    layers: [
      {
        id: 'satellite-layer',
        type: 'raster',
        source: 'satellite',
        minzoom: 0,
        maxzoom: 22
      }
    ]
  },
  street: {
    version: 8,
    sources: {
      'osm': {
        type: 'raster',
        tiles: [
          'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
        ],
        tileSize: 256,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      }
    },
    layers: [
      {
        id: 'osm-layer',
        type: 'raster',
        source: 'osm',
        minzoom: 0,
        maxzoom: 19
      }
    ]
  }
}

// Maharashtra bounds for initial map view
const MAHARASHTRA_BOUNDS = [
  [73.0, 15.5], // Southwest coordinates
  [80.5, 22.0]  // Northeast coordinates
]

const MapLibreMap = () => {
  const mapContainer = useRef(null)
  const map = useRef(null)
  const threeContainer = useRef(null)
  const [isLoading, setIsLoading] = useState(true)
  const [mapError, setMapError] = useState(null)
  const [is3DMode, setIs3DMode] = useState(false)
  const [terrainExaggeration, setTerrainExaggeration] = useState(1.0)
  const [showParticles, setShowParticles] = useState(true)

  const {
    mapStyle,
    selectedTaluka,
    setSelectedTaluka,
    currentDate,
    visibleLayers,
    isAnalystMode
  } = useContext(AppContext)

  // Load map data
  const { talukaData, friData, isLoading: dataLoading } = useMapData(currentDate)

  // Initialize map
  useEffect(() => {
    if (!mapContainer.current || map.current) return

    try {
      const mapInstance = new maplibregl.Map({
        container: mapContainer.current,
        style: MAP_STYLES[mapStyle] || MAP_STYLES.satellite,
        center: [76.0, 18.5], // Center of Maharashtra
        zoom: 7,
        maxBounds: MAHARASHTRA_BOUNDS,
        attributionControl: true,
        logoPosition: 'bottom-right'
      })

      map.current = mapInstance

      // Add navigation controls
      mapInstance.addControl(new maplibregl.NavigationControl(), 'top-right')
      mapInstance.addControl(new maplibregl.FullscreenControl(), 'top-right')

      // Add scale control
      mapInstance.addControl(new maplibregl.ScaleControl({
        maxWidth: 100,
        unit: 'metric'
      }), 'bottom-left')

      // Handle map load
      mapInstance.on('load', () => {
        setIsLoading(false)
        console.log('Map loaded successfully')
      })

      // Handle map errors
      mapInstance.on('error', (e) => {
        console.error('Map error:', e)
        setMapError('Failed to load map')
        toast.error('Failed to load map')
      })

      // Handle click events for taluka selection
      mapInstance.on('click', handleMapClick)

      return () => {
        if (map.current) {
          map.current.remove()
          map.current = null
        }
      }
    } catch (error) {
      console.error('Error initializing map:', error)
      setMapError('Failed to initialize map')
      toast.error('Failed to initialize map')
    }
  }, [mapStyle])

  // Handle map click events
  const handleMapClick = useCallback((e) => {
    if (!map.current || !talukaData) return

    const features = map.current.queryRenderedFeatures(e.point, {
      layers: ['taluka-fill', 'taluka-boundaries']
    })

    if (features.length > 0) {
      const feature = features[0]
      const talukaId = feature.properties.TALUKA_ID || feature.properties.taluka_id

      if (talukaId) {
        const taluka = talukaData.features.find(
          f => f.properties.TALUKA_ID === talukaId || f.properties.taluka_id === talukaId
        )

        if (taluka) {
          setSelectedTaluka(taluka)
          toast.success(`Selected: ${taluka.properties.TALUKA_NAME || taluka.properties.taluka_name}`)
        }
      }
    } else {
      // Clear selection if clicking on empty area
      setSelectedTaluka(null)
    }
  }, [talukaData, setSelectedTaluka])

  // Update map style when it changes
  useEffect(() => {
    if (!map.current || !map.current.isStyleLoaded()) return

    try {
      map.current.setStyle(MAP_STYLES[mapStyle] || MAP_STYLES.satellite)
    } catch (error) {
      console.error('Error updating map style:', error)
    }
  }, [mapStyle])

  // Optimized layer management with diff-based updates
  useEffect(() => {
    if (!map.current || !map.current.isStyleLoaded()) return

    const mapInstance = map.current

    // Check if taluka source exists
    const existingSource = mapInstance.getSource('taluka-data')

    if (existingSource && talukaData) {
      // Update existing source data instead of recreating
      existingSource.setData(talukaData)
      console.log('MapLibreMap: Updated taluka data in existing source')
    } else if (talukaData) {
      // Create new source and layers only if they don't exist
      if (mapInstance.getSource('taluka-data')) {
        mapInstance.removeSource('taluka-data')
      }

      // Remove existing taluka layers if any
      const layersToRemove = ['taluka-boundaries', 'taluka-fill']
      layersToRemove.forEach(layerId => {
        if (mapInstance.getLayer(layerId)) {
          mapInstance.removeLayer(layerId)
        }
      })

      // Add taluka boundaries source
      mapInstance.addSource('taluka-data', {
        type: 'geojson',
        data: talukaData
      })

      // Add taluka boundaries layer
      mapInstance.addLayer({
        id: 'taluka-boundaries',
        type: 'line',
        source: 'taluka-data',
        paint: {
          'line-color': '#ffffff',
          'line-width': 1,
          'line-opacity': 0.8
        }
      })

      // Add taluka fill layer for hover effects
      mapInstance.addLayer({
        id: 'taluka-fill',
        type: 'fill',
        source: 'taluka-data',
        paint: {
          'fill-opacity': 0
        }
      })

      // Add hover effects (only add listeners once)
      if (!mapInstance._talukaHoverListeners) {
        mapInstance.on('mouseenter', 'taluka-fill', () => {
          mapInstance.getCanvas().style.cursor = 'pointer'
        })

        mapInstance.on('mouseleave', 'taluka-fill', () => {
          mapInstance.getCanvas().style.cursor = ''
        })

        mapInstance._talukaHoverListeners = true
      }

      console.log('MapLibreMap: Created new taluka layers')
    }
  }, [talukaData])

  // 3D Mode toggle handler
  const toggle3DMode = useCallback(() => {
    setIs3DMode(prev => !prev)
    toast.success(`Switched to ${!is3DMode ? '3D' : '2D'} mode`)
  }, [is3DMode])

  // Handle loading states
  if (isLoading || dataLoading) {
    return (
      <div className="w-full h-96 bg-gray-100 rounded-lg flex items-center justify-center">
        <div className="text-center">
          <div className="spinner mx-auto mb-2"></div>
          <p className="text-gray-600">Loading map...</p>
        </div>
      </div>
    )
  }

  // Handle error states
  if (mapError) {
    return (
      <div className="w-full h-96 bg-red-50 border border-red-200 rounded-lg flex items-center justify-center">
        <div className="text-center">
          <p className="text-red-600 mb-2">⚠️ {mapError}</p>
          <button
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="relative w-full h-96 bg-gray-100 rounded-lg overflow-hidden">
      {/* 2D Map Mode */}
      {!is3DMode && (
        <div ref={mapContainer} className="w-full h-full" />
      )}

      {/* 3D Visualization Mode */}
      {is3DMode && (
        <div ref={threeContainer} className="w-full h-full">
          {/* Integrated 3D Components */}
          <Terrain3DLayer
            elevationData={null} // Would be loaded from SRTM data
            groundwaterData={null} // Would be loaded from processed data
            exaggeration={terrainExaggeration}
            waterLevel={0.5}
          />

          {/* Particle System Overlay */}
          {showParticles && (
            <div className="absolute inset-0 pointer-events-none">
              <ParticleSystem
                rainfallIntensity={0.5}
                groundwaterFlow={0.3}
                showRainfall={true}
                showGroundwater={true}
              />
            </div>
          )}

          {/* FRI 3D Layer Overlay */}
          {visibleLayers.fri && (
            <div className="absolute inset-0 pointer-events-none">
              <FRI3DLayer
                friData={friData}
                selectedTaluka={selectedTaluka}
                onTalukaSelect={setSelectedTaluka}
              />
            </div>
          )}
        </div>
      )}

      {/* Mode Toggle Button */}
      <button
        onClick={toggle3DMode}
        className="absolute top-2 left-2 bg-black/70 hover:bg-black/90 text-white px-3 py-1 rounded-md text-xs transition-colors z-10"
      >
        {is3DMode ? '2D Mode' : '3D Mode'}
      </button>

      {/* 3D Controls (only visible in 3D mode) */}
      {is3DMode && (
        <div className="absolute top-2 right-2 bg-black/70 backdrop-blur-sm text-white rounded-lg p-2 z-10">
          <div className="space-y-2">
            <div>
              <label className="block text-xs mb-1">Terrain</label>
              <input
                type="range"
                min="0.1"
                max="3.0"
                step="0.1"
                value={terrainExaggeration}
                onChange={(e) => setTerrainExaggeration(Number(e.target.value))}
                className="w-20 h-1 bg-gray-600 rounded-lg appearance-none cursor-pointer"
              />
            </div>
            <div className="flex items-center">
              <input
                type="checkbox"
                checked={showParticles}
                onChange={(e) => setShowParticles(e.target.checked)}
                className="mr-1"
              />
              <label className="text-xs">Particles</label>
            </div>
          </div>
        </div>
      )}

      {/* Map overlay for additional info (2D mode) */}
      {!is3DMode && (
        <div className="absolute top-12 left-2 glass-effect rounded-md px-2 py-1 text-xs text-gray-600">
          {mapStyle === 'satellite' ? 'Satellite' : 'Street Map'}
        </div>
      )}

      {/* Legend for FRI data when visible */}
      {visibleLayers.fri && !is3DMode && (
        <div className="absolute bottom-2 left-2 glass-effect rounded-md p-2">
          <p className="text-xs font-medium text-gray-700 mb-1">FRI Levels</p>
          <div className="space-y-1">
            <div className="flex items-center text-xs">
              <div className="w-3 h-3 risk-very-low rounded mr-1"></div>
              <span>Very Low</span>
            </div>
            <div className="flex items-center text-xs">
              <div className="w-3 h-3 risk-low rounded mr-1"></div>
              <span>Low</span>
            </div>
            <div className="flex items-center text-xs">
              <div className="w-3 h-3 risk-medium rounded mr-1"></div>
              <span>Medium</span>
            </div>
            <div className="flex items-center text-xs">
              <div className="w-3 h-3 risk-high rounded mr-1"></div>
              <span>High</span>
            </div>
            <div className="flex items-center text-xs">
              <div className="w-3 h-3 risk-critical rounded mr-1"></div>
              <span>Critical</span>
            </div>
          </div>
        </div>
      )}

      {/* Selected taluka indicator */}
      {selectedTaluka && (
        <div className="absolute top-2 right-2 glass-effect rounded-md px-2 py-1">
          <p className="text-xs text-gray-600">
            Selected: {selectedTaluka.properties.TALUKA_NAME || selectedTaluka.properties.taluka_name}
          </p>
        </div>
      )}
    </div>
  )
}

export default MapLibreMap