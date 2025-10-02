import React, { useMemo, useContext } from 'react'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ChartOptions
} from 'chart.js'
import { Bar } from 'react-chartjs-2'
import { AppContext } from '../../context/AppContext'

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend
)

// Mock SHAP data
const generateMockSHAPData = (talukaId) => {
  const baseFeatures = [
    { name: 'Rainfall Anomaly', baseImportance: 0.35, variability: 0.1 },
    { name: 'Groundwater Depth', baseImportance: 0.28, variability: 0.08 },
    { name: 'NDVI Change', baseImportance: 0.22, variability: 0.06 },
    { name: 'Soil Moisture', baseImportance: 0.15, variability: 0.05 },
    { name: 'Temperature', baseImportance: 0.12, variability: 0.04 },
    { name: 'Land Use Change', baseImportance: 0.08, variability: 0.03 },
    { name: 'Slope', baseImportance: 0.05, variability: 0.02 },
    { name: 'Elevation', baseImportance: 0.03, variability: 0.01 }
  ]

  return baseFeatures.map(feature => ({
    ...feature,
    importance: Math.max(0, feature.baseImportance + (Math.random() - 0.5) * feature.variability),
    impact: Math.random() > 0.5 ? 'positive' : 'negative'
  })).sort((a, b) => b.importance - a.importance)
}

const SHAPChart = ({ taluka, height = 300, maxFeatures = 8 }) => {
  const { isAnalystMode } = useContext(AppContext)

  // Generate mock SHAP data
  const shapData = useMemo(() => {
    const talukaId = taluka?.properties?.TALUKA_ID || 'default'
    return generateMockSHAPData(talukaId)
  }, [taluka])

  const chartData = useMemo(() => {
    const topFeatures = shapData.slice(0, maxFeatures)

    return {
      labels: topFeatures.map(feature => feature.name),
      datasets: [
        {
          label: 'Feature Importance',
          data: topFeatures.map(feature => feature.importance * 100), // Convert to percentage
          backgroundColor: topFeatures.map(feature =>
            feature.impact === 'positive'
              ? 'rgba(34, 197, 94, 0.8)'
              : 'rgba(239, 68, 68, 0.8)'
          ),
          borderColor: topFeatures.map(feature =>
            feature.impact === 'positive'
              ? 'rgb(34, 197, 94)'
              : 'rgb(239, 68, 68)'
          ),
          borderWidth: 1,
          borderRadius: 4,
          borderSkipped: false,
        }
      ]
    }
  }, [shapData, maxFeatures])

  const options = useMemo(() => ({
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: 'y', // Horizontal bar chart
    plugins: {
      legend: {
        display: false // Hide legend for cleaner look
      },
      tooltip: {
        backgroundColor: 'rgba(0, 0, 0, 0.8)',
        titleColor: '#ffffff',
        bodyColor: '#ffffff',
        borderColor: '#6b7280',
        borderWidth: 1,
        cornerRadius: 8,
        displayColors: true,
        callbacks: {
          title: (context) => {
            return context[0].label
          },
          label: (context) => {
            const importance = context.parsed.x
            const feature = shapData[context.dataIndex]
            return [
              `Importance: ${importance.toFixed(1)}%`,
              `Impact: ${feature.impact}`
            ]
          },
          afterLabel: (context) => {
            const feature = shapData[context.dataIndex]
            return `Rank: #${context.dataIndex + 1} of ${shapData.length} features`
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
        max: 40, // Max 40% for better visualization
        grid: {
          color: 'rgba(0, 0, 0, 0.1)',
          borderColor: 'rgba(0, 0, 0, 0.2)'
        },
        ticks: {
          color: '#6b7280',
          font: {
            size: 11
          },
          callback: function(value) {
            return value + '%'
          }
        }
      },
      y: {
        grid: {
          display: false,
          borderColor: 'rgba(0, 0, 0, 0.2)'
        },
        ticks: {
          color: '#6b7280',
          font: {
            size: 11
          },
          callback: function(value) {
            const label = this.getLabelForValue(value)
            // Truncate long labels
            return label.length > 20 ? label.substring(0, 20) + '...' : label
          }
        }
      }
    },
    animation: {
      duration: 750,
      easing: 'easeInOutQuart'
    }
  }), [shapData])

  // Don't render if not in analyst mode or no SHAP data
  if (!isAnalystMode || shapData.length === 0) {
    return (
      <div className="chart-container flex items-center justify-center" style={{ height }}>
        <div className="text-center text-gray-500">
          <p className="text-sm">SHAP Analysis</p>
          <p className="text-xs">Available in Analyst Mode</p>
        </div>
      </div>
    )
  }

  return (
    <div className="chart-container" style={{ height }}>
      <Bar data={chartData} options={options} />

      {/* SHAP summary statistics */}
      <div className="mt-4 grid grid-cols-3 gap-4 text-xs text-gray-500">
        <div className="text-center">
          <div className="font-medium text-gray-700">
            {shapData.length}
          </div>
          <div>Total Features</div>
        </div>
        <div className="text-center">
          <div className="font-medium text-gray-700">
            {shapData.filter(f => f.impact === 'positive').length}
          </div>
          <div>Positive Impact</div>
        </div>
        <div className="text-center">
          <div className="font-medium text-gray-700">
            {(shapData[0]?.importance * 100 || 0).toFixed(1)}%
          </div>
          <div>Top Feature</div>
        </div>
      </div>

      {/* Feature details table for analyst mode */}
      <div className="mt-4 pt-4 border-t border-gray-200">
        <h4 className="text-sm font-medium text-gray-900 mb-2">Feature Details</h4>
        <div className="space-y-1 max-h-32 overflow-y-auto">
          {shapData.slice(0, maxFeatures).map((feature, index) => (
            <div key={index} className="flex items-center justify-between text-xs py-1">
              <div className="flex items-center space-x-2">
                <span className="font-medium text-gray-500 w-4">#{index + 1}</span>
                <span className="text-gray-700 truncate flex-1">{feature.name}</span>
              </div>
              <div className="flex items-center space-x-2">
                <div className={`w-2 h-2 rounded-full ${
                  feature.impact === 'positive' ? 'bg-green-500' : 'bg-red-500'
                }`}></div>
                <span className={`font-medium w-12 text-right ${
                  feature.impact === 'positive' ? 'text-green-600' : 'text-red-600'
                }`}>
                  {(feature.importance * 100).toFixed(1)}%
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

export default SHAPChart