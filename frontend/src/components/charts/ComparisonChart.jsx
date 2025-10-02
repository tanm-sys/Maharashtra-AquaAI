import React, { useState, useMemo, useContext } from 'react'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  Legend,
  ChartOptions
} from 'chart.js'
import { Bar, Line } from 'react-chartjs-2'
import { AppContext } from '../../context/AppContext'
import { format } from 'date-fns'

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  Legend
)

// Mock comparison data for multiple talukas
const generateMockComparisonData = (talukas, currentDate) => {
  return talukas.map(taluka => {
    const baseScore = 40 + Math.random() * 40 // 40-80 range
    return {
      id: taluka.properties.TALUKA_ID,
      name: taluka.properties.TALUKA_NAME,
      district: taluka.properties.DISTRICT,
      friScore: Math.round(baseScore * 10) / 10,
      riskLevel: getRiskLevel(baseScore),
      trend: Math.random() > 0.5 ? 'up' : 'down',
      // Historical data for trend comparison
      historical: Array.from({ length: 6 }, (_, i) => ({
        month: format(new Date(currentDate.getFullYear(), currentDate.getMonth() - 5 + i, 1), 'MMM'),
        score: Math.round((baseScore + (Math.random() - 0.5) * 20) * 10) / 10
      }))
    }
  })
}

const ComparisonChart = ({
  talukas = [],
  selectedTalukas = [],
  chartType = 'bar',
  height = 400,
  showLegend = true
}) => {
  const { isAnalystMode, currentDate } = useContext(AppContext)
  const [viewMode, setViewMode] = useState('current') // 'current' or 'trend'

  // Generate comparison data
  const comparisonData = useMemo(() => {
    const dataTalukas = selectedTalukas.length > 0 ? selectedTalukas : talukas.slice(0, 5)
    return generateMockComparisonData(dataTalukas, currentDate)
  }, [talukas, selectedTalukas, currentDate])

  const chartData = useMemo(() => {
    if (viewMode === 'trend') {
      // Line chart for trend comparison
      return {
        labels: comparisonData[0]?.historical.map(h => h.month) || [],
        datasets: comparisonData.map((taluka, index) => ({
          label: taluka.name,
          data: taluka.historical.map(h => h.score),
          borderColor: getTalukaColor(index),
          backgroundColor: 'transparent',
          borderWidth: 2,
          pointRadius: 4,
          pointHoverRadius: 6,
          pointBackgroundColor: getTalukaColor(index),
          pointBorderColor: '#ffffff',
          pointBorderWidth: 2,
          tension: 0.1
        }))
      }
    } else {
      // Bar chart for current comparison
      return {
        labels: comparisonData.map(taluka => taluka.name),
        datasets: [
          {
            label: 'FRI Score',
            data: comparisonData.map(taluka => taluka.friScore),
            backgroundColor: comparisonData.map((taluka, index) =>
              taluka.riskLevel === 'critical' ? '#dc2626' :
              taluka.riskLevel === 'high' ? '#ea580c' :
              taluka.riskLevel === 'medium' ? '#ca8a04' :
              taluka.riskLevel === 'low' ? '#16a34a' :
              '#15803d'
            ),
            borderColor: comparisonData.map(() => '#ffffff'),
            borderWidth: 1,
            borderRadius: 4,
            borderSkipped: false,
          }
        ]
      }
    }
  }, [comparisonData, viewMode])

  const options = useMemo(() => {
    const baseOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: showLegend,
          position: 'top',
          labels: {
            usePointStyle: true,
            padding: 20,
            font: {
              size: 12
            }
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
            title: (context) => {
              if (viewMode === 'trend') {
                return `${context[0].dataset.label} - ${context[0].label}`
              }
              return context[0].label
            },
            label: (context) => {
              const value = context.parsed.y || context.parsed.x
              return `FRI Score: ${value.toFixed(1)}`
            },
            afterLabel: (context) => {
              if (viewMode === 'current') {
                const taluka = comparisonData[context.dataIndex]
                return `Risk Level: ${taluka.riskLevel.replace('-', ' ')}`
              }
              return ''
            }
          }
        }
      },
      scales: {
        x: {
          grid: {
            color: 'rgba(0, 0, 0, 0.1)',
            borderColor: 'rgba(0, 0, 0, 0.2)'
          },
          ticks: {
            color: '#6b7280',
            font: {
              size: 11
            },
            maxRotation: viewMode === 'trend' ? 45 : 0
          }
        },
        y: {
          beginAtZero: true,
          max: 100,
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
              return value.toFixed(0)
            }
          }
        }
      },
      animation: {
        duration: 750,
        easing: 'easeInOutQuart'
      }
    }

    return baseOptions
  }, [showLegend, viewMode, comparisonData])

  // Don't render if no talukas to compare
  if (comparisonData.length === 0) {
    return (
      <div className="chart-container flex items-center justify-center" style={{ height }}>
        <div className="text-center text-gray-500">
          <p className="text-sm">No talukas selected for comparison</p>
          <p className="text-xs">Select multiple talukas to view comparison</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Chart type selector */}
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Taluka Comparison</h3>
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setViewMode('current')}
            className={`px-3 py-1 text-sm font-medium rounded transition-colors ${
              viewMode === 'current'
                ? 'bg-blue-600 text-white'
                : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
            }`}
          >
            Current
          </button>
          <button
            onClick={() => setViewMode('trend')}
            className={`px-3 py-1 text-sm font-medium rounded transition-colors ${
              viewMode === 'trend'
                ? 'bg-blue-600 text-white'
                : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
            }`}
          >
            Trend
          </button>
        </div>
      </div>

      {/* Chart */}
      <div className="chart-container" style={{ height }}>
        {chartType === 'line' || viewMode === 'trend' ? (
          <Line data={chartData} options={options} />
        ) : (
          <Bar data={chartData} options={options} />
        )}
      </div>

      {/* Comparison summary */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
        <div className="bg-gray-50 rounded-lg p-3 text-center">
          <div className="font-medium text-gray-700">
            {comparisonData.length}
          </div>
          <div className="text-gray-500">Talukas</div>
        </div>
        <div className="bg-red-50 rounded-lg p-3 text-center">
          <div className="font-medium text-red-700">
            {comparisonData.filter(t => t.riskLevel === 'critical' || t.riskLevel === 'high').length}
          </div>
          <div className="text-gray-500">High Risk</div>
        </div>
        <div className="bg-yellow-50 rounded-lg p-3 text-center">
          <div className="font-medium text-yellow-700">
            {comparisonData.filter(t => t.riskLevel === 'medium').length}
          </div>
          <div className="text-gray-500">Medium Risk</div>
        </div>
        <div className="bg-green-50 rounded-lg p-3 text-center">
          <div className="font-medium text-green-700">
            {comparisonData.filter(t => t.riskLevel === 'low' || t.riskLevel === 'very-low').length}
          </div>
          <div className="text-gray-500">Low Risk</div>
        </div>
      </div>

      {/* Taluka details table */}
      {isAnalystMode && (
        <div className="mt-4 pt-4 border-t border-gray-200">
          <h4 className="text-sm font-medium text-gray-900 mb-2">Detailed Comparison</h4>
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left py-2 text-gray-500">Taluka</th>
                  <th className="text-left py-2 text-gray-500">District</th>
                  <th className="text-right py-2 text-gray-500">FRI Score</th>
                  <th className="text-center py-2 text-gray-500">Risk Level</th>
                  <th className="text-center py-2 text-gray-500">Trend</th>
                </tr>
              </thead>
              <tbody>
                {comparisonData.map((taluka, index) => (
                  <tr key={taluka.id} className="border-b border-gray-100">
                    <td className="py-2 text-gray-900">{taluka.name}</td>
                    <td className="py-2 text-gray-600">{taluka.district}</td>
                    <td className="py-2 text-right font-medium">
                      {taluka.friScore.toFixed(1)}
                    </td>
                    <td className="py-2 text-center">
                      <span className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${
                        taluka.riskLevel === 'critical' ? 'bg-red-100 text-red-800' :
                        taluka.riskLevel === 'high' ? 'bg-orange-100 text-orange-800' :
                        taluka.riskLevel === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                        'bg-green-100 text-green-800'
                      }`}>
                        {taluka.riskLevel.replace('-', ' ')}
                      </span>
                    </td>
                    <td className="py-2 text-center">
                      <span className={`inline-flex items-center ${
                        taluka.trend === 'up' ? 'text-red-600' : 'text-green-600'
                      }`}>
                        {taluka.trend === 'up' ? '↗' : '↘'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

/**
 * Get color for taluka in comparison chart
 */
function getTalukaColor(index) {
  const colors = [
    '#3b82f6', // Blue
    '#ef4444', // Red
    '#10b981', // Green
    '#f59e0b', // Yellow
    '#8b5cf6', // Purple
    '#06b6d4', // Cyan
    '#f97316', // Orange
    '#84cc16'  // Lime
  ]
  return colors[index % colors.length]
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

export default ComparisonChart