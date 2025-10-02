import React, { useState, useContext } from 'react'
import { AppContext } from '../context/AppContext'
import { format } from 'date-fns'
import toast from 'react-hot-toast'

// Export format configurations
const EXPORT_FORMATS = {
  csv: {
    name: 'CSV',
    description: 'Comma-separated values for spreadsheet applications',
    extension: '.csv',
    mimeType: 'text/csv'
  },
  geojson: {
    name: 'GeoJSON',
    description: 'Geographic JSON format for GIS applications',
    extension: '.geojson',
    mimeType: 'application/geo+json'
  },
  pdf: {
    name: 'PDF Report',
    description: 'Comprehensive PDF report with charts and analysis',
    extension: '.pdf',
    mimeType: 'application/pdf'
  },
  png: {
    name: 'PNG Image',
    description: 'Map snapshot as PNG image',
    extension: '.png',
    mimeType: 'image/png'
  }
}

// Data types available for export
const DATA_TYPES = {
  fri: {
    name: 'FRI Data',
    description: 'Flood Risk Index scores and analysis',
    availableFormats: ['csv', 'geojson', 'pdf']
  },
  taluka: {
    name: 'Taluka Boundaries',
    description: 'Geographic boundaries and metadata',
    availableFormats: ['geojson', 'csv']
  },
  anomalies: {
    name: 'Anomaly Data',
    description: 'Component anomaly analysis',
    availableFormats: ['csv', 'pdf']
  },
  shap: {
    name: 'SHAP Analysis',
    description: 'Model explanations and feature importance',
    availableFormats: ['csv', 'pdf']
  }
}

const ExportPanel = ({ map }) => {
  const { selectedTaluka, currentDate, isAnalystMode } = useContext(AppContext)
  const [isExporting, setIsExporting] = useState(false)
  const [selectedDataTypes, setSelectedDataTypes] = useState(['fri'])
  const [selectedFormats, setSelectedFormats] = useState(['csv'])
  const [includeCharts, setIncludeCharts] = useState(true)
  const [includeMapSnapshot, setIncludeMapSnapshot] = useState(true)

  // Handle data type selection
  const handleDataTypeChange = (dataType) => {
    setSelectedDataTypes(prev =>
      prev.includes(dataType)
        ? prev.filter(type => type !== dataType)
        : [...prev, dataType]
    )
  }

  // Handle format selection
  const handleFormatChange = (format) => {
    setSelectedFormats(prev =>
      prev.includes(format)
        ? prev.filter(f => f !== format)
        : [...prev, format]
    )
  }

  // Generate filename with timestamp
  const generateFilename = (dataType, format) => {
    const timestamp = format(currentDate, 'yyyy-MM-dd')
    const talukaName = selectedTaluka?.properties?.TALUKA_NAME?.replace(/\s+/g, '_').toLowerCase() || 'maharashtra'
    return `${talukaName}_${dataType}_${timestamp}${EXPORT_FORMATS[format].extension}`
  }

  // Export data based on type and format
  const exportData = async (dataType, format) => {
    setIsExporting(true)

    try {
      let data, filename

      switch (dataType) {
        case 'fri':
          data = await generateFRIData()
          filename = generateFilename('fri', format)
          break
        case 'taluka':
          data = await generateTalukaData()
          filename = generateFilename('taluka', format)
          break
        case 'anomalies':
          data = await generateAnomalyData()
          filename = generateFilename('anomalies', format)
          break
        case 'shap':
          data = await generateSHAPData()
          filename = generateFilename('shap', format)
          break
        default:
          throw new Error(`Unknown data type: ${dataType}`)
      }

      // Export based on format
      switch (format) {
        case 'csv':
          await exportToCSV(data, filename)
          break
        case 'geojson':
          await exportToGeoJSON(data, filename)
          break
        case 'pdf':
          await exportToPDF(data, filename)
          break
        case 'png':
          await exportMapSnapshot(filename)
          break
        default:
          throw new Error(`Unknown format: ${format}`)
      }

      toast.success(`Exported ${dataType} data as ${format.toUpperCase()}`)
    } catch (error) {
      console.error('Export error:', error)
      toast.error(`Failed to export ${dataType} data`)
    } finally {
      setIsExporting(false)
    }
  }

  // Generate mock FRI data
  const generateFRIData = async () => {
    // In a real application, this would fetch actual FRI data
    return {
      type: 'FeatureCollection',
      features: [
        // Mock taluka features with FRI data
        {
          type: 'Feature',
          properties: {
            TALUKA_ID: 'pune',
            TALUKA_NAME: 'Pune',
            DISTRICT: 'Pune',
            FRI_SCORE: 67.5,
            RISK_LEVEL: 'high',
            CONFIDENCE: 0.85,
            LAST_UPDATED: currentDate.toISOString()
          },
          geometry: {
            type: 'Polygon',
            coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
          }
        }
      ]
    }
  }

  // Generate mock taluka data
  const generateTalukaData = async () => {
    return {
      type: 'FeatureCollection',
      features: [
        // Mock taluka boundary features
        {
          type: 'Feature',
          properties: {
            TALUKA_ID: 'pune',
            TALUKA_NAME: 'Pune',
            DISTRICT: 'Pune',
            AREA_SQ_KM: 15643,
            POPULATION: 9429408
          },
          geometry: {
            type: 'Polygon',
            coordinates: [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]
          }
        }
      ]
    }
  }

  // Generate mock anomaly data
  const generateAnomalyData = async () => {
    return {
      taluka: selectedTaluka?.properties?.TALUKA_NAME || 'Selected Taluka',
      date: currentDate.toISOString(),
      anomalies: {
        rainfall: -15.2,
        groundwater: -8.7,
        vegetation: -12.1,
        soil_moisture: -5.3,
        temperature: 2.1
      },
      analysis: 'Based on historical comparison and current conditions'
    }
  }

  // Generate mock SHAP data
  const generateSHAPData = async () => {
    return {
      taluka: selectedTaluka?.properties?.TALUKA_NAME || 'Selected Taluka',
      model_version: 'v2.1',
      prediction_date: currentDate.toISOString(),
      features: [
        { name: 'Rainfall Anomaly', importance: 0.35, impact: 'negative' },
        { name: 'Groundwater Depth', importance: 0.28, impact: 'negative' },
        { name: 'NDVI Change', importance: 0.22, impact: 'negative' },
        { name: 'Soil Moisture', importance: 0.15, impact: 'positive' }
      ]
    }
  }

  // Export to CSV
  const exportToCSV = async (data, filename) => {
    if (data.type === 'FeatureCollection') {
      // Convert GeoJSON to CSV
      const csvData = data.features.map(feature => ({
        taluka_id: feature.properties.TALUKA_ID,
        taluka_name: feature.properties.TALUKA_NAME,
        district: feature.properties.DISTRICT,
        fri_score: feature.properties.FRI_SCORE,
        risk_level: feature.properties.RISK_LEVEL,
        confidence: feature.properties.CONFIDENCE
      }))

      const headers = Object.keys(csvData[0] || {})
      const csvContent = [
        headers.join(','),
        ...csvData.map(row => headers.map(header => row[header]).join(','))
      ].join('\n')

      downloadFile(csvContent, filename, 'text/csv')
    } else {
      // Convert object to CSV
      const csvContent = objectToCSV(data)
      downloadFile(csvContent, filename, 'text/csv')
    }
  }

  // Export to GeoJSON
  const exportToGeoJSON = async (data, filename) => {
    const geoJsonContent = JSON.stringify(data, null, 2)
    downloadFile(geoJsonContent, filename, 'application/geo+json')
  }

  // Export to PDF (mock implementation)
  const exportToPDF = async (data, filename) => {
    // In a real application, this would use a PDF generation library
    toast.info('PDF generation would create a comprehensive report with charts and analysis')
    // For demo, we'll create a simple text file
    const pdfContent = `PDF Report for ${data.taluka || 'Maharashtra'}\nGenerated: ${new Date().toISOString()}\n\nData: ${JSON.stringify(data, null, 2)}`
    downloadFile(pdfContent, filename.replace('.pdf', '.txt'), 'text/plain')
  }

  // Export map snapshot
  const exportMapSnapshot = async (filename) => {
    if (!map) {
      toast.error('Map not available for snapshot')
      return
    }

    try {
      // In a real application, this would use html2canvas or similar
      toast.info('Map snapshot would be captured and downloaded as PNG')
      // For demo, we'll create a placeholder
      const canvas = document.createElement('canvas')
      canvas.width = 800
      canvas.height = 600
      const ctx = canvas.getContext('2d')
      ctx.fillStyle = '#f0f9ff'
      ctx.fillRect(0, 0, canvas.width, canvas.height)
      ctx.fillStyle = '#0369a1'
      ctx.font = '24px Arial'
      ctx.textAlign = 'center'
      ctx.fillText('Map Snapshot Placeholder', canvas.width / 2, canvas.height / 2)

      canvas.toBlob((blob) => {
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = filename
        a.click()
        URL.revokeObjectURL(url)
      })
    } catch (error) {
      toast.error('Failed to capture map snapshot')
    }
  }

  // Utility function to download file
  const downloadFile = (content, filename, mimeType) => {
    const blob = new Blob([content], { type: mimeType })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  // Utility function to convert object to CSV
  const objectToCSV = (obj) => {
    const flattenObject = (o, prefix = '') => {
      let result = {}
      for (let key in o) {
        if (typeof o[key] === 'object' && o[key] !== null && !Array.isArray(o[key])) {
          Object.assign(result, flattenObject(o[key], `${prefix}${key}_`))
        } else {
          result[`${prefix}${key}`] = o[key]
        }
      }
      return result
    }

    const flattened = flattenObject(obj)
    const headers = Object.keys(flattened)
    const values = Object.values(flattened)

    return [
      headers.join(','),
      values.map(v => typeof v === 'string' ? `"${v}"` : v).join(',')
    ].join('\n')
  }

  // Handle bulk export
  const handleBulkExport = async () => {
    if (selectedDataTypes.length === 0 || selectedFormats.length === 0) {
      toast.error('Please select data types and formats to export')
      return
    }

    setIsExporting(true)

    try {
      for (const dataType of selectedDataTypes) {
        for (const format of selectedFormats) {
          if (DATA_TYPES[dataType].availableFormats.includes(format)) {
            await exportData(dataType, format)
            // Small delay between exports
            await new Promise(resolve => setTimeout(resolve, 500))
          }
        }
      }
      toast.success(`Exported ${selectedDataTypes.length * selectedFormats.length} files`)
    } catch (error) {
      toast.error('Bulk export failed')
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <div className="bg-white rounded-lg shadow-sm p-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Export Data</h3>
        <div className="text-xs text-gray-500">
          {selectedTaluka ? 'Taluka Selected' : 'All Data'}
        </div>
      </div>

      {/* Data type selection */}
      <div className="space-y-3">
        <h4 className="text-sm font-medium text-gray-700">Data Types</h4>
        {Object.entries(DATA_TYPES).map(([key, config]) => (
          <div key={key} className="flex items-start space-x-3">
            <input
              type="checkbox"
              id={`data-${key}`}
              checked={selectedDataTypes.includes(key)}
              onChange={() => handleDataTypeChange(key)}
              className="mt-1 rounded border-gray-300 text-blue-600 focus:ring-blue-500"
            />
            <div className="flex-1">
              <label htmlFor={`data-${key}`} className="text-sm font-medium text-gray-900">
                {config.name}
              </label>
              <p className="text-xs text-gray-600">{config.description}</p>
              <div className="flex flex-wrap gap-1 mt-1">
                {config.availableFormats.map(format => (
                  <span key={format} className="inline-flex items-center px-2 py-1 rounded text-xs bg-gray-100 text-gray-600">
                    {format.toUpperCase()}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Format selection */}
      <div className="space-y-3">
        <h4 className="text-sm font-medium text-gray-700">Export Formats</h4>
        <div className="grid grid-cols-2 gap-2">
          {Object.entries(EXPORT_FORMATS).map(([key, config]) => (
            <div key={key} className="flex items-center space-x-2">
              <input
                type="checkbox"
                id={`format-${key}`}
                checked={selectedFormats.includes(key)}
                onChange={() => handleFormatChange(key)}
                className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
              />
              <label htmlFor={`format-${key}`} className="text-sm text-gray-900">
                {config.name}
              </label>
            </div>
          ))}
        </div>
      </div>

      {/* Export options for analyst mode */}
      {isAnalystMode && (
        <div className="space-y-3 pt-3 border-t border-gray-200">
          <h4 className="text-sm font-medium text-gray-700">Export Options</h4>

          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="include-charts"
              checked={includeCharts}
              onChange={(e) => setIncludeCharts(e.target.checked)}
              className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
            />
            <label htmlFor="include-charts" className="text-sm text-gray-900">
              Include charts in PDF
            </label>
          </div>

          <div className="flex items-center space-x-2">
            <input
              type="checkbox"
              id="include-map"
              checked={includeMapSnapshot}
              onChange={(e) => setIncludeMapSnapshot(e.target.checked)}
              className="rounded border-gray-300 text-blue-600 focus:ring-blue-500"
            />
            <label htmlFor="include-map" className="text-sm text-gray-900">
              Include map snapshot
            </label>
          </div>
        </div>
      )}

      {/* Export actions */}
      <div className="space-y-2 pt-3 border-t border-gray-200">
        <button
          onClick={handleBulkExport}
          disabled={isExporting || selectedDataTypes.length === 0 || selectedFormats.length === 0}
          className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed text-white py-2 px-4 rounded-md transition-colors"
        >
          {isExporting ? (
            <div className="flex items-center justify-center space-x-2">
              <div className="spinner w-4 h-4"></div>
              <span>Exporting...</span>
            </div>
          ) : (
            `Export ${selectedDataTypes.length} data type${selectedDataTypes.length > 1 ? 's' : ''} as ${selectedFormats.length} format${selectedFormats.length > 1 ? 's' : ''}`
          )}
        </button>

        {/* Individual export buttons */}
        <div className="grid grid-cols-2 gap-2">
          <button
            onClick={() => exportData('fri', 'csv')}
            disabled={isExporting}
            className="text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 py-2 px-3 rounded-md transition-colors disabled:opacity-50"
          >
            Quick CSV
          </button>
          <button
            onClick={() => exportData('fri', 'png')}
            disabled={isExporting || !map}
            className="text-sm bg-green-100 hover:bg-green-200 text-green-700 py-2 px-3 rounded-md transition-colors disabled:opacity-50"
          >
            Map Image
          </button>
        </div>
      </div>

      {/* Export info */}
      <div className="text-xs text-gray-500 bg-gray-50 rounded-md p-3">
        <p className="mb-1">
          <strong>Tip:</strong> Select multiple data types and formats for bulk export
        </p>
        <p>
          Files will be downloaded with timestamps and taluka names for easy identification
        </p>
      </div>
    </div>
  )
}

export default ExportPanel