import React, { useEffect, useMemo, useContext } from 'react'
import { AppContext } from '../../context/AppContext'
import { useMapData, formatFRIScore, getRiskDescription } from '../../hooks/useMapData'
import toast from 'react-hot-toast'

// Color scheme for FRI risk levels
const FRI_COLORS = {
  'very-low': '#15803d',   // Green 800
  'low': '#16a34a',        // Green 600
  'medium': '#ca8a04',     // Yellow 600
  'high': '#ea580c',       // Orange 600
  'critical': '#dc2626'    // Red 600
}

// Risk level thresholds
const RISK_THRESHOLDS = {
  'very-low': [0, 20],
  'low': [20, 40],
  'medium': [40, 60],
  'high': [60, 80],
  'critical': [80, 100]
}

const FRILayer = ({ map }) => {
  const { currentDate, visibleLayers } = useContext(AppContext)
  const { talukaData, friData, isLoading, error } = useMapData(currentDate)

  // Process FRI data for visualization
  const processedFRIData = useMemo(() => {
    if (!talukaData || !friData) return null

    return {
      type: 'FeatureCollection',
      features: talukaData.features.map(taluka => {
        // Find corresponding FRI data
        const friFeature = friData.features.find(
          fri => fri.properties.TALUKA_ID === taluka.properties.TALUKA_ID
        )

        const friScore = friFeature?.properties?.FRI_SCORE || 0
        const riskLevel = getRiskLevel(friScore)

        return {
          ...taluka,
          properties: {
            ...taluka.properties,
            ...friFeature?.properties,
            FRI_SCORE: friScore,
            RISK_LEVEL: riskLevel,
            RISK_COLOR: FRI_COLORS[riskLevel],
            RISK_DESCRIPTION: getRiskDescription(riskLevel),
            // Add formatted values for display
            formattedScore: formatFRIScore(friScore),
            opacity: getOpacity(friScore, friFeature?.properties?.CONFIDENCE)
          }
        }
      }).filter(feature => feature.properties.FRI_SCORE > 0) // Only show features with FRI data
    }
  }, [talukaData, friData])

  // Add/remove FRI layer on map
  useEffect(() => {
    if (!map || !processedFRIData) return

    const mapInstance = map

    // Remove existing FRI layer
    if (mapInstance.getLayer('fri-choropleth')) {
      mapInstance.removeLayer('fri-choropleth')
    }
    if (mapInstance.getLayer('fri-borders')) {
      mapInstance.removeLayer('fri-borders')
    }
    if (mapInstance.getSource('fri-data')) {
      mapInstance.removeSource('fri-data')
    }

    // Add FRI data source
    mapInstance.addSource('fri-data', {
      type: 'geojson',
      data: processedFRIData
    })

    // Add choropleth layer
    mapInstance.addLayer({
      id: 'fri-choropleth',
      type: 'fill',
      source: 'fri-data',
      paint: {
        'fill-color': ['get', 'RISK_COLOR'],
        'fill-opacity': ['get', 'opacity']
      }
    })

    // Add border layer for better definition
    mapInstance.addLayer({
      id: 'fri-borders',
      type: 'line',
      source: 'fri-data',
      paint: {
        'line-color': '#ffffff',
        'line-width': 1,
        'line-opacity': 0.8
      }
    })

    // Add hover effects
    const handleMouseEnter = (e) => {
      if (e.features.length > 0) {
        const feature = e.features[0]
        const properties = feature.properties

        mapInstance.getCanvas().style.cursor = 'pointer'

        // Show popup with FRI information
        const popup = new maplibregl.Popup()
          .setLngLat(e.lngLat)
          .setHTML(`
            <div class="p-2">
              <h3 class="font-semibold text-sm mb-1">${properties.TALUKA_NAME || 'Unknown Taluka'}</h3>
              <p class="text-xs text-gray-600 mb-2">${properties.DISTRICT || 'Unknown District'}</p>
              <div class="space-y-1">
                <p class="text-sm">
                  <span class="font-medium">FRI Score:</span>
                  <span class="ml-1 font-bold" style="color: ${properties.RISK_COLOR}">
                    ${properties.formattedScore}
                  </span>
                </p>
                <p class="text-xs">
                  <span class="font-medium">Risk Level:</span>
                  <span class="ml-1 capitalize" style="color: ${properties.RISK_COLOR}">
                    ${properties.RISK_LEVEL?.replace('-', ' ')}
                  </span>
                </p>
                <p class="text-xs text-gray-600">${properties.RISK_DESCRIPTION || ''}</p>
              </div>
            </div>
          `)
          .addTo(mapInstance)
      }
    }

    const handleMouseLeave = () => {
      mapInstance.getCanvas().style.cursor = ''
    }

    mapInstance.on('mouseenter', 'fri-choropleth', handleMouseEnter)
    mapInstance.on('mouseleave', 'fri-choropleth', handleMouseLeave)

    // Cleanup function
    return () => {
      if (mapInstance.getLayer('fri-choropleth')) {
        mapInstance.removeLayer('fri-choropleth')
      }
      if (mapInstance.getLayer('fri-borders')) {
        mapInstance.removeLayer('fri-borders')
      }
      if (mapInstance.getSource('fri-data')) {
        mapInstance.removeSource('fri-data')
      }

      mapInstance.off('mouseenter', 'fri-choropleth', handleMouseEnter)
      mapInstance.off('mouseleave', 'fri-choropleth', handleMouseLeave)
    }
  }, [map, processedFRIData])

  // Handle loading and error states
  useEffect(() => {
    if (error) {
      toast.error('Failed to load FRI data for visualization')
    }
  }, [error])

  // Don't render anything if layer is not visible
  if (!visibleLayers.fri) {
    return null
  }

  return (
    <>
      {/* FRI Legend */}
      <div className="absolute bottom-4 left-4 bg-white rounded-lg shadow-lg p-3 z-10">
        <h4 className="text-sm font-semibold text-gray-900 mb-2">FRI Risk Levels</h4>
        <div className="space-y-1">
          {Object.entries(RISK_THRESHOLDS).map(([level, [min, max]]) => (
            <div key={level} className="flex items-center text-xs">
              <div
                className="w-4 h-3 rounded mr-2 border border-gray-300"
                style={{ backgroundColor: FRI_COLORS[level] }}
              ></div>
              <span className="capitalize text-gray-700">
                {level.replace('-', ' ')} ({min}-{max})
              </span>
            </div>
          ))}
        </div>
        <div className="mt-2 pt-2 border-t border-gray-200">
          <p className="text-xs text-gray-500">
            Click on talukas for detailed information
          </p>
        </div>
      </div>

      {/* Loading indicator */}
      {isLoading && (
        <div className="absolute top-4 right-4 bg-white rounded-lg shadow-lg p-2 z-10">
          <div className="flex items-center space-x-2">
            <div className="spinner w-4 h-4"></div>
            <span className="text-xs text-gray-600">Loading FRI data...</span>
          </div>
        </div>
      )}
    </>
  )
}

/**
 * Get risk level based on FRI score
 */
function getRiskLevel(friScore) {
  if (friScore >= 80) return 'critical'
  if (friScore >= 60) return 'high'
  if (friScore >= 40) return 'medium'
  if (friScore >= 20) return 'low'
  return 'very-low'
}

/**
 * Get opacity based on FRI score and confidence
 */
function getOpacity(friScore, confidence) {
  const baseOpacity = 0.7
  const confidenceMultiplier = confidence ? Math.max(0.4, Math.min(1, confidence)) : 0.7
  return baseOpacity * confidenceMultiplier
}

export default FRILayer