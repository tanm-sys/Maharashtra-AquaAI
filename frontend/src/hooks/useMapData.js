import { useState, useEffect, useCallback } from 'react'
import * as turf from '@turf/turf'
import toast from 'react-hot-toast'

/**
 * Custom hook for loading and managing map data (taluka boundaries, FRI data, etc.)
 * @param {Date} currentDate - Current selected date for data filtering
 * @returns {Object} - { talukaData, friData, isLoading, error }
 */
export function useMapData(currentDate) {
  const [talukaData, setTalukaData] = useState(null)
  const [friData, setFriData] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load taluka boundaries data
  const loadTalukaData = useCallback(async () => {
    try {
      // In a real application, this would load from local files or API
      // For now, we'll create a mock taluka boundaries structure
      const mockTalukaData = {
        type: 'FeatureCollection',
        features: [
          // This would be populated with actual Maharashtra taluka data
          // Each feature would have properties like TALUKA_ID, TALUKA_NAME, DISTRICT, etc.
        ]
      }

      // Simulate loading delay
      await new Promise(resolve => setTimeout(resolve, 1000))

      setTalukaData(mockTalukaData)
    } catch (err) {
      console.error('Error loading taluka data:', err)
      setError('Failed to load taluka boundaries')
      toast.error('Failed to load taluka boundaries')
    }
  }, [])

  // Load FRI data for the current date
  const loadFRIData = useCallback(async (date) => {
    try {
      // In a real application, this would load FRI data for the specific date
      // For now, we'll create mock FRI data structure
      const mockFRIData = {
        type: 'FeatureCollection',
        features: [
          // This would be populated with actual FRI data for each taluka
          // Each feature would have properties like FRI_SCORE, RISK_LEVEL, etc.
        ]
      }

      // Simulate loading delay
      await new Promise(resolve => setTimeout(resolve, 800))

      setFriData(mockFRIData)
    } catch (err) {
      console.error('Error loading FRI data:', err)
      setError('Failed to load FRI data')
      toast.error('Failed to load FRI data')
    }
  }, [])

  // Initial data loading
  useEffect(() => {
    const loadData = async () => {
      setIsLoading(true)
      setError(null)

      try {
        await Promise.all([
          loadTalukaData(),
          loadFRIData(currentDate)
        ])
      } catch (err) {
        console.error('Error loading map data:', err)
        setError('Failed to load map data')
      } finally {
        setIsLoading(false)
      }
    }

    loadData()
  }, [currentDate, loadTalukaData, loadFRIData])

  // Reload data when date changes
  useEffect(() => {
    if (currentDate && talukaData) {
      loadFRIData(currentDate)
    }
  }, [currentDate, loadFRIData, talukaData])

  // Process and combine taluka and FRI data
  const processedData = useMemo(() => {
    if (!talukaData || !friData) return null

    // Combine taluka boundaries with FRI data
    // In a real application, this would join the data based on taluka IDs
    return {
      ...talukaData,
      features: talukaData.features.map(taluka => {
        // Find corresponding FRI data for this taluka
        const friFeature = friData.features.find(
          fri => fri.properties.TALUKA_ID === taluka.properties.TALUKA_ID
        )

        return {
          ...taluka,
          properties: {
            ...taluka.properties,
            ...(friFeature ? friFeature.properties : {}),
            // Add computed properties for styling
            riskColor: getRiskColor(friFeature?.properties?.FRI_SCORE || 0),
            riskLevel: getRiskLevel(friFeature?.properties?.FRI_SCORE || 0)
          }
        }
      })
    }
  }, [talukaData, friData])

  return {
    talukaData: processedData || talukaData,
    friData,
    isLoading,
    error,
    refetch: () => {
      loadTalukaData()
      loadFRIData(currentDate)
    }
  }
}

/**
 * Get risk level based on FRI score
 * @param {number} friScore - FRI score (0-100)
 * @returns {string} - Risk level category
 */
function getRiskLevel(friScore) {
  if (friScore >= 80) return 'critical'
  if (friScore >= 60) return 'high'
  if (friScore >= 40) return 'medium'
  if (friScore >= 20) return 'low'
  return 'very-low'
}

/**
 * Get color for risk level
 * @param {number} friScore - FRI score (0-100)
 * @returns {string} - Color class name
 */
function getRiskColor(friScore) {
  const level = getRiskLevel(friScore)
  const colors = {
    'critical': '#dc2626',
    'high': '#ea580c',
    'medium': '#ca8a04',
    'low': '#16a34a',
    'very-low': '#15803d'
  }
  return colors[level] || colors['very-low']
}

/**
 * Calculate color opacity based on confidence
 * @param {number} confidence - Confidence score (0-1)
 * @returns {number} - Opacity value (0-1)
 */
export function getConfidenceOpacity(confidence) {
  if (!confidence) return 0.7
  return Math.max(0.4, Math.min(0.9, confidence))
}

/**
 * Format FRI score for display
 * @param {number} score - FRI score
 * @returns {string} - Formatted score
 */
export function formatFRIScore(score) {
  if (typeof score !== 'number') return 'N/A'
  return score.toFixed(1)
}

/**
 * Get risk level description
 * @param {string} level - Risk level
 * @returns {string} - Human readable description
 */
export function getRiskDescription(level) {
  const descriptions = {
    'critical': 'Critical - Immediate action required',
    'high': 'High - Close monitoring needed',
    'medium': 'Medium - Regular monitoring',
    'low': 'Low - Minimal concern',
    'very-low': 'Very Low - Good condition'
  }
  return descriptions[level] || 'Unknown'
}