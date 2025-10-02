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

// Mock anomaly data
const generateMockAnomalies = (talukaId) => {
  const baseAnomalies = {
    rainfall: -15 + Math.random() * 10,      // -15 to -5%
    groundwater: -8 + Math.random() * 6,     // -8 to -2%
    vegetation: -12 + Math.random() * 8,     // -12 to -4%
    soil_moisture: -5 + Math.random() * 4,   // -5 to -1%
    temperature: 2 + Math.random() * 3       // 2 to 5%
  }

  // Add some positive anomalies occasionally
  if (Math.random() > 0.7) {
    const positiveKeys = ['rainfall', 'soil_moisture']
    const key = positiveKeys[Math.floor(Math.random() * positiveKeys.length)]
    baseAnomalies[key] = Math.abs(baseAnomalies[key])
  }

  return baseAnomalies
}

const AnomalyChart = ({ taluka, height = 300, showLegend = true }) => {
  const { isAnalystMode } = useContext(AppContext)

  // Generate mock anomaly data
  const anomalyData = useMemo(() => {
    const talukaId = taluka?.properties?.TALUKA_ID || 'default'
    return generateMockAnomalies(talukaId)
  }, [taluka])

  const chartData = useMemo(() => {
    const labels = Object.keys(anomalyData).map(key =>
      key.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
    )

    const values = Object.values(anomalyData)

    return {
      labels,
      datasets: [
        {
          label: 'Anomaly (%)',
          data: values,
          backgroundColor: values.map(value =>
            value >= 0 ? 'rgba(34, 197, 94, 0.8)' : 'rgba(239, 68, 68, 0.8)'
          ),
          borderColor: values.map(value =>
            value >= 0 ? 'rgb(34, 197, 94)' : 'rgb(239, 68, 68)'
          ),
          borderWidth: 1,
          borderRadius: 4,
          borderSkipped: false,
        }
      ]
    }
  }, [anomalyData])

  const options = useMemo(() => ({
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: 'y', // Horizontal bar chart
    plugins: {
      legend: {
        display: showLegend,
        position: 'top',
        labels: {
          font: {
            size: 12
          },
          usePointStyle: true
        }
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
          label: (context) => {
            const value = context.parsed.x
            const label = context.label
            const sign = value >= 0 ? '+' : ''
            return `${label}: ${sign}${value.toFixed(1)}%`
          },
          afterLabel: (context) => {
            const value = context.parsed.x
            if (Math.abs(value) > 10) {
              return value < 0 ? 'Significant deficit' : 'Significant surplus'
            } else if (Math.abs(value) > 5) {
              return value < 0 ? 'Moderate deficit' : 'Moderate surplus'
            } else {
              return value < 0 ? 'Minor deficit' : 'Minor surplus'
            }
          }
        }
      }
    },
    scales: {
      x: {
        beginAtZero: true,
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
            return (value >= 0 ? '+' : '') + value + '%'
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
          }
        }
      }
    },
    animation: {
      duration: 750,
      easing: 'easeInOutQuart'
    }
  }), [showLegend])

  return (
    <div className="chart-container" style={{ height }}>
      <Bar data={chartData} options={options} />

      {/* Chart summary */}
      <div className="mt-4 grid grid-cols-2 gap-4 text-xs text-gray-500">
        <div className="text-center">
          <div className="font-medium text-gray-700">
            {Object.values(anomalyData).filter(v => v < 0).length}
          </div>
          <div>Components in deficit</div>
        </div>
        <div className="text-center">
          <div className="font-medium text-gray-700">
            {Object.values(anomalyData).filter(v => v >= 0).length}
          </div>
          <div>Components in surplus</div>
        </div>
      </div>

      {/* Detailed breakdown for analyst mode */}
      {isAnalystMode && (
        <div className="mt-4 pt-4 border-t border-gray-200">
          <h4 className="text-sm font-medium text-gray-900 mb-2">Detailed Breakdown</h4>
          <div className="space-y-2">
            {Object.entries(anomalyData).map(([key, value]) => (
              <div key={key} className="flex items-center justify-between text-xs">
                <span className="text-gray-600 capitalize">
                  {key.replace('_', ' ')}
                </span>
                <div className="flex items-center space-x-2">
                  <div className={`w-16 h-2 rounded-full ${
                    value >= 0 ? 'bg-green-200' : 'bg-red-200'
                  }`}>
                    <div
                      className={`h-full rounded-full transition-all ${
                        value >= 0 ? 'bg-green-500' : 'bg-red-500'
                      }`}
                      style={{
                        width: `${Math.min(Math.abs(value), 100)}%`,
                        marginLeft: value < 0 ? `${100 - Math.abs(value)}%` : '0'
                      }}
                    />
                  </div>
                  <span className={`font-medium w-12 text-right ${
                    value >= 0 ? 'text-green-600' : 'text-red-600'
                  }`}>
                    {value >= 0 ? '+' : ''}{value.toFixed(1)}%
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default AnomalyChart