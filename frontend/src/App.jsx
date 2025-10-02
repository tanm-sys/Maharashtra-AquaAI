import React, { useState, useCallback, useMemo } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import MapLibreMap from './components/MapLibreMap'
import TalukaDetailPanel from './components/TalukaDetailPanel'
import TimeSlider from './components/TimeSlider'
import ExportPanel from './components/ExportPanel'
import AdvancedExportPanel from './components/AdvancedExportPanel'
import FRILayer from './components/layers/FRILayer'
import OverlayManager from './components/layers/OverlayManager'
import ThreeDDashboard from './components/3DDashboard'
import PerformanceMonitor from './components/PerformanceMonitor'
import { AppContext } from './context/AppContext'
import { useLocalStorage } from './hooks/useLocalStorage'
import toast, { Toaster } from 'react-hot-toast'

// Mode toggle component
const ModeToggle = ({ mode, onModeChange }) => (
  <div className="flex items-center space-x-4 mb-4">
    <span className="text-sm font-medium text-gray-700">Mode:</span>
    <div className="flex bg-gray-100 rounded-lg p-1">
      <button
        onClick={() => onModeChange('public')}
        className={`px-3 py-1 text-sm font-medium rounded-md transition-colors ${
          mode === 'public'
            ? 'bg-white text-blue-600 shadow-sm'
            : 'text-gray-500 hover:text-gray-700'
        }`}
      >
        Public
      </button>
      <button
        onClick={() => onModeChange('analyst')}
        className={`px-3 py-1 text-sm font-medium rounded-md transition-colors ${
          mode === 'analyst'
            ? 'bg-white text-blue-600 shadow-sm'
            : 'text-gray-500 hover:text-gray-700'
        }`}
      >
        Analyst
      </button>
    </div>
  </div>
)

// Navigation component
const Navigation = ({ currentPath, onNavigate }) => (
  <nav className="bg-white shadow-sm border-b border-gray-200">
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
      <div className="flex justify-between items-center h-16">
        <div className="flex items-center space-x-8">
          <h1 className="text-xl font-semibold text-gray-900">Maharashtra Groundwater Monitor</h1>
          <div className="hidden md:flex space-x-4">
            <button
              onClick={() => onNavigate('/')}
              className={`px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                currentPath === '/'
                  ? 'bg-blue-100 text-blue-700'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              Dashboard
            </button>
            <button
              onClick={() => onNavigate('/map')}
              className={`px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                currentPath === '/map'
                  ? 'bg-blue-100 text-blue-700'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              2D Map
            </button>
            <button
              onClick={() => onNavigate('/3d-dashboard')}
              className={`px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                currentPath === '/3d-dashboard'
                  ? 'bg-blue-100 text-blue-700'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              3D Dashboard
            </button>
          </div>
        </div>
        <ModeToggle mode={currentPath.includes('analyst') ? 'analyst' : 'public'} onModeChange={() => {}} />
      </div>
    </div>
  </nav>
)

// Header component
const Header = ({ title, mode, onModeChange, currentPath, onNavigate }) => (
  <header>
    <Navigation currentPath={currentPath} onNavigate={onNavigate} />
  </header>
)

// Main layout component
const Layout = ({ children, mode, onModeChange, currentPath, onNavigate }) => (
  <div className="min-h-screen bg-gray-50">
    <Header
      title="Maharashtra Groundwater Monitor"
      mode={mode}
      onModeChange={onModeChange}
      currentPath={currentPath}
      onNavigate={onNavigate}
    />
    <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {children}
    </main>
    {/* Performance Monitor - only in analyst mode */}
    {mode === 'analyst' && (
      <PerformanceMonitor
        position="top-right"
        autoAdjustQuality={true}
        targetFPS={45}
      />
    )}
  </div>
)

// Home/Dashboard component
const Dashboard = ({ mode }) => {
  const isAnalystMode = mode === 'analyst'

  return (
    <div className="space-y-6">
      {/* Welcome section */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <h2 className="text-2xl font-bold text-gray-900 mb-2">
          Welcome to Maharashtra Groundwater Monitoring System
        </h2>
        <p className="text-gray-600">
          {isAnalystMode
            ? 'Advanced analytical tools for groundwater risk assessment and monitoring across Maharashtra talukas.'
            : 'Interactive visualization of groundwater conditions and flood risk indicators across Maharashtra.'
          }
        </p>
      </div>

      {/* Quick stats or featured content */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {isAnalystMode ? 'Active Monitoring' : 'Current Status'}
          </h3>
          <p className="text-2xl font-bold text-blue-600">
            {isAnalystMode ? '357 Talukas' : 'Maharashtra'}
          </p>
          <p className="text-sm text-gray-500">Under monitoring</p>
        </div>

        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            Last Updated
          </h3>
          <p className="text-2xl font-bold text-green-600">Today</p>
          <p className="text-sm text-gray-500">Data refreshed</p>
        </div>

        <div className="bg-white rounded-lg shadow-sm p-6">
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            {isAnalystMode ? 'Risk Indicators' : 'FRI Levels'}
          </h3>
          <p className="text-2xl font-bold text-orange-600">
            {isAnalystMode ? 'Multiple' : 'Available'}
          </p>
          <p className="text-sm text-gray-500">Data layers</p>
        </div>
      </div>
    </div>
  )
}

// Main App component
function App() {
  // Application state
  const [mode, setMode] = useLocalStorage('app-mode', 'public')
  const [selectedTaluka, setSelectedTaluka] = useState(null)
  const [currentDate, setCurrentDate] = useState(new Date())
  const [visibleLayers, setVisibleLayers] = useState({
    fri: true,
    ndvi: false,
    rainfall: false,
    groundwater: false,
  })
  const [mapStyle, setMapStyle] = useLocalStorage('map-style', 'satellite')
  const [currentPath, setCurrentPath] = useState(window.location.pathname)

  // Error handling
  const handleError = useCallback((error, errorInfo) => {
    console.error('Application Error:', error, errorInfo)
    toast.error('An error occurred. Please try again.')
  }, [])

  // Navigation handler
  const handleNavigate = useCallback((path) => {
    setCurrentPath(path)
    window.history.pushState(null, '', path)
  }, [])

  // Context value
  const contextValue = useMemo(() => ({
    mode,
    selectedTaluka,
    setSelectedTaluka,
    currentDate,
    setCurrentDate,
    visibleLayers,
    setVisibleLayers,
    mapStyle,
    setMapStyle,
    isAnalystMode: mode === 'analyst',
  }), [
    mode,
    selectedTaluka,
    currentDate,
    visibleLayers,
    mapStyle,
  ])

  return (
    <AppContext.Provider value={contextValue}>
      <Layout mode={mode} onModeChange={setMode} currentPath={currentPath} onNavigate={handleNavigate}>
        <div className="space-y-6">
          <Routes>
            <Route
              path="/"
              element={<Dashboard mode={mode} />}
            />
            <Route
              path="/map"
              element={
                <div className="space-y-4">
                  {/* Control panels */}
                  <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
                    <div className="lg:col-span-3">
                      <MapLibreMap />
                    </div>
                    <div className="space-y-4">
                      {contextValue.isAnalystMode && (
                        <OverlayManager />
                      )}
                      <TimeSlider />
                      {selectedTaluka && (
                        <TalukaDetailPanel taluka={selectedTaluka} />
                      )}
                      <ExportPanel />
                      {contextValue.isAnalystMode && (
                        <AdvancedExportPanel />
                      )}
                    </div>
                  </div>
                </div>
              }
            />
            <Route
              path="/3d-dashboard"
              element={
                <div className="space-y-4">
                  <ThreeDDashboard
                    elevationData={null}
                    groundwaterData={null}
                    friData={null}
                    shapData={null}
                    rainfallData={null}
                  />
                </div>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </div>
      </Layout>

      {/* Toast notifications */}
      <Toaster
        position="top-right"
        toastOptions={{
          duration: 4000,
          style: {
            background: '#363636',
            color: '#fff',
          },
          success: {
            duration: 3000,
            style: {
              background: '#10B981',
            },
          },
          error: {
            duration: 5000,
            style: {
              background: '#EF4444',
            },
          },
        }}
      />
    </AppContext.Provider>
  )
}

export default App