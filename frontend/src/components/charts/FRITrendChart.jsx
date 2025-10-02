import React, { useMemo, useContext } from 'react'
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale,
  ChartOptions
} from 'chart.js'
import { Line } from 'react-chartjs-2'
import 'chartjs-adapter-date-fns'
import { AppContext } from '../../context/AppContext'
import { format } from 'date-fns'

// Register Chart.js components
ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  TimeScale
)

// Mock data for FRI trends
const generateMockFRIData = (talukaId, months = 24) => {
  const data = []
  const baseDate = new Date()
  baseDate.setMonth(baseDate.getMonth() - months)

  for (let i = 0; i < months; i++) {
    const date = new Date(baseDate)
    date.setMonth(date.getMonth() + i)

    // Generate realistic FRI trend data
    const baseScore = 45 + Math.sin(i * 0.3) * 15 + Math.random() * 10
    const friScore = Math.max(0, Math.min(100, baseScore))

    data.push({
      date: date.toISOString(),
      friScore: Math.round(friScore * 10) / 10,
      confidence: 0.7 + Math.random() * 0.25 // 70-95% confidence
    })
  }

  return data
}

const FRITrendChart = ({ taluka, height = 300, showLegend = true }) => {
  const { isAnalystMode } = useContext(AppContext)

  // Generate mock data for the selected taluka
  const chartData = useMemo(() => {
    const talukaId = taluka?.properties?.TALUKA_ID || 'default'
    const rawData = generateMockFRIData(talukaId)

    return {
      datasets: [
        {
          label: 'FRI Score',
          data: rawData.map(item => ({
            x: item.date,
            y: item.friScore
          })),
          borderColor: '#3b82f6',
          backgroundColor: 'rgba(59, 130, 246, 0.1)',
          borderWidth: 2,
          pointRadius: 3,
          pointHoverRadius: 6,
          pointBackgroundColor: '#3b82f6',
          pointBorderColor: '#ffffff',
          pointBorderWidth: 2,
          tension: 0.1,
          fill: true
        },
        // Confidence interval (only in analyst mode)
        ...(isAnalystMode ? [{
          label: 'Confidence Range',
          data: rawData.map(item => ({
            x: item.date,
            y: item.friScore * (1 - (1 - item.confidence) * 0.5) // Lower bound
          })),
          borderColor: 'transparent',
          backgroundColor: 'rgba(59, 130, 246, 0.05)',
          pointRadius: 0,
          tension: 0.1,
          fill: '+1'
        },
        {
          label: 'Confidence Range',
          data: rawData.map(item => ({
            x: item.date,
            y: item.friScore * (1 + (1 - item.confidence) * 0.5) // Upper bound
          })),
          borderColor: 'transparent',
          backgroundColor: 'rgba(59, 130, 246, 0.05)',
          pointRadius: 0,
          tension: 0.1,
          fill: false
        }] : [])
      ]
    }
  }, [taluka, isAnalystMode])

  const options = useMemo(() => ({
    responsive: true,
    maintainAspectRatio: false,
    interaction: {
      mode: 'index',
      intersect: false,
    },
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
        borderColor: '#3b82f6',
        borderWidth: 1,
        cornerRadius: 8,
        displayColors: true,
        callbacks: {
          title: (context) => {
            return format(new Date(context[0].parsed.x), 'MMM yyyy')
          },
          label: (context) => {
            const value = context.parsed.y
            const datasetLabel = context.dataset.label

            if (datasetLabel === 'FRI Score') {
              return `FRI Score: ${value.toFixed(1)}`
            } else if (datasetLabel === 'Confidence Range') {
              return `Confidence: ±${((1 - 0.85) * 100).toFixed(0)}%` // Mock confidence display
            }
            return `${datasetLabel}: ${value.toFixed(1)}`
          },
          afterLabel: (context) => {
            if (context.datasetIndex === 0) { // Main FRI score dataset
              const riskLevel = getRiskLevel(context.parsed.y)
              return `Risk Level: ${riskLevel.replace('-', ' ')}`
            }
            return ''
          }
        }
      }
    },
    scales: {
      x: {
        type: 'time',
        time: {
          displayFormats: {
            month: 'MMM yyyy'
          }
        },
        grid: {
          color: 'rgba(0, 0, 0, 0.1)',
          borderColor: 'rgba(0, 0, 0, 0.2)'
        },
        ticks: {
          color: '#6b7280',
          font: {
            size: 11
          },
          maxRotation: 45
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
    elements: {
      point: {
        hoverBorderWidth: 3
      }
    },
    animation: {
      duration: 750,
      easing: 'easeInOutQuart'
    }
  }), [showLegend])

  return (
    <div className="chart-container" style={{ height }}>
      <Line data={chartData} options={options} />

      {/* Chart footer with additional info */}
      <div className="mt-4 flex items-center justify-between text-xs text-gray-500">
        <div className="flex items-center space-x-4">
          <span>
            Showing {chartData.datasets[0]?.data.length || 0} data points
          </span>
          {isAnalystMode && (
            <span>
              Confidence intervals shown
            </span>
          )}
        </div>
        <div className="flex items-center space-x-2">
          <div className="flex items-center space-x-1">
            <div className="w-3 h-3 bg-blue-500 rounded-full"></div>
            <span>FRI Score</span>
          </div>
          {isAnalystMode && (
            <div className="flex items-center space-x-1">
              <div className="w-3 h-2 bg-blue-100 border border-blue-300"></div>
              <span>Confidence</span>
            </div>
          )}
        </div>
      </div>
    </div>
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

export default FRITrendChart