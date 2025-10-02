import React, { useState, useEffect, useContext } from 'react'
import { AppContext } from '../context/AppContext'
import { formatFRIScore, getRiskDescription } from '../hooks/useMapData'
import toast from 'react-hot-toast'

// Mock data for demonstration
const MOCK_TALUKA_DATA = {
  'pune': {
    name: 'Pune',
    district: 'Pune',
    area: '15643 sq km',
    population: '9.4 million',
    friScore: 67.5,
    riskLevel: 'high',
    trend: 'increasing',
    anomalies: {
      rainfall: -15,
      groundwater: -8,
      vegetation: -12,
      soil_moisture: -5
    },
    shapFeatures: [
      { name: 'Rainfall Anomaly', importance: 0.35, impact: 'negative' },
      { name: 'Groundwater Depth', importance: 0.28, impact: 'negative' },
      { name: 'NDVI Change', importance: 0.22, impact: 'negative' },
      { name: 'Soil Moisture', importance: 0.15, impact: 'positive' }
    ]
  }
}

const TalukaDetailPanel = ({ taluka, onClose }) => {
  const { isAnalystMode } = useContext(AppContext)
  const [activeTab, setActiveTab] = useState('overview')
  const [isLoading, setIsLoading] = useState(false)

  // Get taluka data (in real app, this would fetch from API)
  const talukaData = MOCK_TALUKA_DATA[taluka?.properties?.TALUKA_ID?.toLowerCase()] || {
    name: taluka?.properties?.TALUKA_NAME || 'Unknown Taluka',
    district: taluka?.properties?.DISTRICT || 'Unknown District',
    area: 'N/A',
    population: 'N/A',
    friScore: taluka?.properties?.FRI_SCORE || 0,
    riskLevel: taluka?.properties?.RISK_LEVEL || 'unknown',
    trend: 'stable',
    anomalies: {},
    shapFeatures: []
  }

  // Handle tab change
  const handleTabChange = (tab) => {
    setActiveTab(tab)
    if (tab === 'shap' && talukaData.shapFeatures.length === 0) {
      toast.info('SHAP analysis not available for this taluka')
    }
  }

  // Handle export actions
  const handleExport = (format) => {
    toast.success(`Exporting taluka data as ${format.toUpperCase()}`)
    // In real app, this would trigger actual export
  }

  if (!taluka) {
    return (
      <div className="bg-white rounded-lg shadow-sm p-6 text-center">
        <p className="text-gray-500">Select a taluka to view details</p>
      </div>
    )
  }

  return (
    <div className="bg-white rounded-lg shadow-sm overflow-hidden">
      {/* Header */}
      <div className="bg-gray-50 px-6 py-4 border-b border-gray-200">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">
              {talukaData.name}
            </h3>
            <p className="text-sm text-gray-600">
              {talukaData.district} District • {talukaData.area}
            </p>
          </div>
          <div className="flex items-center space-x-2">
            {/* Export buttons for analyst mode */}
            {isAnalystMode && (
              <div className="flex space-x-1">
                <button
                  onClick={() => handleExport('csv')}
                  className="px-3 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-700 transition-colors"
                >
                  CSV
                </button>
                <button
                  onClick={() => handleExport('pdf')}
                  className="px-3 py-1 text-xs bg-green-600 text-white rounded hover:bg-green-700 transition-colors"
                >
                  PDF
                </button>
              </div>
            )}
            <button
              onClick={onClose}
              className="text-gray-400 hover:text-gray-600 transition-colors"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>

        {/* FRI Score and Risk Level */}
        <div className="mt-4 flex items-center space-x-4">
          <div className="text-center">
            <div className="text-2xl font-bold text-gray-900">
              {formatFRIScore(talukaData.friScore)}
            </div>
            <div className="text-xs text-gray-600">FRI Score</div>
          </div>
          <div className="flex-1">
            <div className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-medium ${
              talukaData.riskLevel === 'critical' ? 'bg-red-100 text-red-800' :
              talukaData.riskLevel === 'high' ? 'bg-orange-100 text-orange-800' :
              talukaData.riskLevel === 'medium' ? 'bg-yellow-100 text-yellow-800' :
              talukaData.riskLevel === 'low' ? 'bg-green-100 text-green-800' :
              'bg-gray-100 text-gray-800'
            }`}>
              <span className="capitalize">{talukaData.riskLevel.replace('-', ' ')}</span>
            </div>
            <p className="text-xs text-gray-600 mt-1">
              {getRiskDescription(talukaData.riskLevel)}
            </p>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="flex">
          {['overview', 'trends', 'anomalies', 'shap'].map((tab) => (
            <button
              key={tab}
              onClick={() => handleTabChange(tab)}
              className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      <div className="p-6">
        {activeTab === 'overview' && <OverviewTab data={talukaData} />}
        {activeTab === 'trends' && <TrendsTab data={talukaData} />}
        {activeTab === 'anomalies' && <AnomaliesTab data={talukaData} />}
        {activeTab === 'shap' && <ShapTab data={talukaData} />}
      </div>
    </div>
  )
}

// Overview Tab Component
const OverviewTab = ({ data }) => (
  <div className="space-y-6">
    <div className="grid grid-cols-2 gap-4">
      <div className="bg-gray-50 rounded-lg p-4">
        <h4 className="text-sm font-medium text-gray-900 mb-2">Area</h4>
        <p className="text-lg font-semibold text-gray-700">{data.area}</p>
      </div>
      <div className="bg-gray-50 rounded-lg p-4">
        <h4 className="text-sm font-medium text-gray-900 mb-2">Population</h4>
        <p className="text-lg font-semibold text-gray-700">{data.population}</p>
      </div>
    </div>

    <div>
      <h4 className="text-sm font-medium text-gray-900 mb-3">Current Status</h4>
      <div className="space-y-2">
        <div className="flex justify-between items-center">
          <span className="text-sm text-gray-600">Risk Trend</span>
          <span className={`text-sm font-medium ${
            data.trend === 'increasing' ? 'text-red-600' :
            data.trend === 'decreasing' ? 'text-green-600' :
            'text-gray-600'
          }`}>
            {data.trend === 'increasing' ? '↗ Increasing' :
             data.trend === 'decreasing' ? '↘ Decreasing' :
             '→ Stable'}
          </span>
        </div>
        <div className="flex justify-between items-center">
          <span className="text-sm text-gray-600">Last Updated</span>
          <span className="text-sm text-gray-900">Today</span>
        </div>
      </div>
    </div>
  </div>
)

// Trends Tab Component (Placeholder for chart)
const TrendsTab = ({ data }) => (
  <div className="space-y-4">
    <div className="bg-gray-50 rounded-lg p-8 text-center">
      <p className="text-gray-500 mb-2">FRI Trend Chart</p>
      <p className="text-sm text-gray-400">
        Chart.js integration would render FRI time series here
      </p>
      <div className="mt-4 text-xs text-gray-400">
        Historical FRI scores over time with trend analysis
      </div>
    </div>
  </div>
)

// Anomalies Tab Component
const AnomaliesTab = ({ data }) => (
  <div className="space-y-4">
    <h4 className="text-sm font-medium text-gray-900">Component Anomalies</h4>
    <div className="space-y-3">
      {Object.entries(data.anomalies).map(([key, value]) => (
        <div key={key} className="flex items-center justify-between">
          <span className="text-sm text-gray-600 capitalize">
            {key.replace('_', ' ')}
          </span>
          <div className="flex items-center space-x-2">
            <div className={`w-16 h-2 rounded-full ${
              value < 0 ? 'bg-red-200' : 'bg-green-200'
            }`}>
              <div
                className={`h-full rounded-full transition-all ${
                  value < 0 ? 'bg-red-500' : 'bg-green-500'
                }`}
                style={{
                  width: `${Math.min(Math.abs(value), 100)}%`,
                  marginLeft: value < 0 ? `${100 - Math.abs(value)}%` : '0'
                }}
              />
            </div>
            <span className={`text-sm font-medium w-12 text-right ${
              value < 0 ? 'text-red-600' : 'text-green-600'
            }`}>
              {value > 0 ? '+' : ''}{value}%
            </span>
          </div>
        </div>
      ))}
    </div>
  </div>
)

// SHAP Tab Component
const ShapTab = ({ data }) => (
  <div className="space-y-4">
    <h4 className="text-sm font-medium text-gray-900">Feature Importance (SHAP)</h4>
    {data.shapFeatures.length > 0 ? (
      <div className="space-y-3">
        {data.shapFeatures.map((feature, index) => (
          <div key={index} className="flex items-center justify-between">
            <span className="text-sm text-gray-600">{feature.name}</span>
            <div className="flex items-center space-x-2">
              <div className="w-24 h-2 bg-gray-200 rounded-full">
                <div
                  className={`h-full rounded-full transition-all ${
                    feature.impact === 'positive' ? 'bg-green-500' : 'bg-red-500'
                  }`}
                  style={{ width: `${feature.importance * 100}%` }}
                />
              </div>
              <span className="text-sm font-medium w-16 text-right">
                {(feature.importance * 100).toFixed(1)}%
              </span>
            </div>
          </div>
        ))}
      </div>
    ) : (
      <div className="bg-gray-50 rounded-lg p-6 text-center">
        <p className="text-gray-500 text-sm">SHAP analysis not available</p>
        <p className="text-xs text-gray-400 mt-1">
          Model explanations will be available for talukas with sufficient data
        </p>
      </div>
    )}
  </div>
)

export default TalukaDetailPanel