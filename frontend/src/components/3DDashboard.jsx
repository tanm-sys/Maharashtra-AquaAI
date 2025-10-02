import React, { useRef, useMemo, useEffect, useState, useCallback } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import {
  OrbitControls,
  PerspectiveCamera,
  Environment,
  ContactShadows,
  Html,
  Text,
  Float,
  MeshDistortMaterial,
  Sphere,
  Box
} from '@react-three/drei'
import * as THREE from 'three'
import { useSpring, animated } from '@react-spring/three'
import { AppContext } from '../context/AppContext'
import Terrain3DLayer from './layers/Terrain3DLayer'
import ParticleSystem from './effects/ParticleSystem'
import FRI3DLayer from './layers/FRI3DLayer'
import SHAP3DChart from './charts/SHAP3DChart'

// Dashboard panel component
function DashboardPanel({
  title,
  position,
  children,
  size = [2, 1.5],
  color = '#ffffff',
  onClick,
  isActive = false
}) {
  const meshRef = useRef()

  const { scale, glow } = useSpring({
    scale: isActive ? 1.05 : 1.0,
    glow: isActive ? 1.0 : 0.0,
    config: { mass: 1, tension: 280, friction: 60 }
  })

  return (
    <group position={position}>
      <animated.mesh
        ref={meshRef}
        scale={scale}
        onClick={onClick}
        onPointerOver={() => document.body.style.cursor = 'pointer'}
        onPointerOut={() => document.body.style.cursor = 'auto'}
      >
        <boxGeometry args={[size[0], size[1], 0.1]} />
        <meshStandardMaterial
          color={color}
          transparent
          opacity={0.9}
          emissive={glow.to(g => isActive ? '#444444' : '#000000')}
        />
      </animated.mesh>

      {/* Panel title */}
      <Text
        position={[0, size[1] / 2 + 0.1, 0]}
        fontSize={0.15}
        color="#333333"
        anchorX="center"
        anchorY="middle"
      >
        {title}
      </Text>

      {/* Panel content */}
      <Html
        position={[0, 0, 0.06]}
        transform
        occlude
        style={{
          width: size[0] * 100,
          height: size[1] * 100,
          pointerEvents: 'none'
        }}
      >
        <div className="w-full h-full flex items-center justify-center">
          {children}
        </div>
      </Html>
    </group>
  )
}

// 3D Data visualization widgets
function DataWidget({
  title,
  value,
  unit,
  position,
  color = '#3B82F6',
  trend = 0,
  ...props
}) {
  return (
    <group position={position}>
      <Html center>
        <div className="bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg min-w-32">
          <div className="text-xs text-gray-600 mb-1">{title}</div>
          <div className="text-lg font-bold text-gray-900">
            {value}
            <span className="text-sm text-gray-500 ml-1">{unit}</span>
          </div>
          {trend !== 0 && (
            <div className={`text-xs flex items-center mt-1 ${trend > 0 ? 'text-green-600' : 'text-red-600'}`}>
              <span>{trend > 0 ? '↗' : '↘'}</span>
              <span className="ml-1">{Math.abs(trend)}%</span>
            </div>
          )}
        </div>
      </Html>
    </group>
  )
}

// Interactive 3D controls
function ControlWidget({
  title,
  value,
  min,
  max,
  step = 1,
  position,
  onChange,
  unit = '',
  ...props
}) {
  const [localValue, setLocalValue] = useState(value)

  const handleChange = useCallback((newValue) => {
    setLocalValue(newValue)
    onChange?.(newValue)
  }, [onChange])

  return (
    <group position={position}>
      <Html center>
        <div className="bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg min-w-40">
          <div className="text-xs text-gray-600 mb-2">{title}</div>
          <input
            type="range"
            min={min}
            max={max}
            step={step}
            value={localValue}
            onChange={(e) => handleChange(Number(e.target.value))}
            className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer"
          />
          <div className="text-sm text-gray-800 mt-1">
            {localValue}{unit}
          </div>
        </div>
      </Html>
    </group>
  )
}

// Camera controller for smooth transitions between views
function CameraController({ activeView, views }) {
  const { camera } = useThree()
  const targetCamera = views[activeView] || views.default

  useFrame(() => {
    camera.position.lerp(new THREE.Vector3(...targetCamera.position), 0.05)
    camera.lookAt(new THREE.Vector3(...targetCamera.lookAt))
  })

  return null
}

// Floating data points
function FloatingDataPoints({ dataPoints = [] }) {
  return (
    <group>
      {dataPoints.map((point, index) => (
        <Float key={index} speed={2} rotationIntensity={0.5} floatIntensity={0.5}>
          <Sphere position={point.position} args={[0.05]}>
            <meshStandardMaterial
              color={point.color}
              emissive={point.color}
              emissiveIntensity={0.3}
            />
          </Sphere>
        </Float>
      ))}
    </group>
  )
}

// Main 3D Dashboard component
const ThreeDDashboard = ({
  elevationData,
  groundwaterData,
  friData,
  shapData,
  rainfallData,
  className = "",
  activeView = 'overview',
  onViewChange,
  ...props
}) => {
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [hoveredPanel, setHoveredPanel] = useState(null)
  const [selectedWidget, setSelectedWidget] = useState(null)

  // Camera view configurations
  const cameraViews = useMemo(() => ({
    overview: {
      position: [0, 8, 12],
      lookAt: [0, 0, 0]
    },
    terrain: {
      position: [0, 5, 8],
      lookAt: [0, 0, 0]
    },
    fri: {
      position: [8, 6, 8],
      lookAt: [0, 0, 0]
    },
    shap: {
      position: [-8, 6, 8],
      lookAt: [0, 0, 0]
    },
    particles: {
      position: [0, 12, 6],
      lookAt: [0, 0, 0]
    }
  }), [])

  // Sample data for widgets
  const widgetData = useMemo(() => ({
    totalArea: { value: '307,713', unit: 'km²', trend: 0 },
    avgFRI: { value: '0.45', unit: '', trend: -5.2 },
    groundwaterLevel: { value: '12.5', unit: 'm', trend: 2.1 },
    rainfall: { value: '847', unit: 'mm', trend: -8.3 }
  }), [])

  // Sample floating data points
  const dataPoints = useMemo(() => [
    { position: [2, 1, 2], color: '#3B82F6' },
    { position: [-2, 2, 1], color: '#10B981' },
    { position: [1, 3, -2], color: '#F59E0B' },
    { position: [-3, 1, -1], color: '#EF4444' },
    { position: [0, 4, 0], color: '#8B5CF6' }
  ], [])

  useEffect(() => {
    // Simulate loading
    const timer = setTimeout(() => {
      setIsLoading(false)
    }, 2000)

    return () => clearTimeout(timer)
  }, [])

  const handlePanelClick = useCallback((panelName) => {
    setSelectedWidget(panelName)
    onViewChange?.(panelName)
  }, [onViewChange])

  if (error) {
    return (
      <div className={`w-full h-screen bg-red-50 flex items-center justify-center ${className}`}>
        <div className="text-center">
          <p className="text-red-600 mb-4">Failed to load 3D Dashboard</p>
          <button
            onClick={() => setError(null)}
            className="px-6 py-3 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className={`relative w-full h-screen bg-gradient-to-br from-slate-900 via-blue-900 to-slate-900 ${className}`}>
      <Canvas
        shadows
        camera={{
          position: cameraViews[activeView]?.position || [0, 8, 12],
          fov: 60,
          near: 0.1,
          far: 1000
        }}
        onCreated={({ gl }) => {
          gl.setClearColor('#0f172a')
          gl.shadowMap.enabled = true
          gl.shadowMap.type = THREE.PCFSoftShadowMap
        }}
      >
        {/* Environment and lighting */}
        <Environment preset="night" />
        <ambientLight intensity={0.3} />
        <directionalLight
          position={[10, 10, 5]}
          intensity={1}
          castShadow
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
        />

        {/* Ground plane */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.1, 0]} receiveShadow>
          <planeGeometry args={[50, 50]} />
          <meshStandardMaterial color="#1e293b" transparent opacity={0.6} />
        </mesh>

        {/* Dashboard panels */}
        <DashboardPanel
          title="Terrain Analysis"
          position={[-6, 2, 0]}
          size={[3, 2]}
          isActive={activeView === 'terrain'}
          onClick={() => handlePanelClick('terrain')}
        >
          <div className="text-sm text-gray-600">3D Elevation Model</div>
        </DashboardPanel>

        <DashboardPanel
          title="FRI Visualization"
          position={[0, 2, 0]}
          size={[3, 2]}
          isActive={activeView === 'fri'}
          onClick={() => handlePanelClick('fri')}
        >
          <div className="text-sm text-gray-600">Flood Risk Index</div>
        </DashboardPanel>

        <DashboardPanel
          title="SHAP Analysis"
          position={[6, 2, 0]}
          size={[3, 2]}
          isActive={activeView === 'shap'}
          onClick={() => handlePanelClick('shap')}
        >
          <div className="text-sm text-gray-600">Model Interpretability</div>
        </DashboardPanel>

        {/* Data widgets */}
        <DataWidget
          title="Total Area"
          value={widgetData.totalArea.value}
          unit={widgetData.totalArea.unit}
          trend={widgetData.totalArea.trend}
          position={[-8, 4, 2]}
          color="#3B82F6"
        />

        <DataWidget
          title="Avg FRI Score"
          value={widgetData.avgFRI.value}
          unit={widgetData.avgFRI.unit}
          trend={widgetData.avgFRI.trend}
          position={[-8, 3, 2]}
          color="#10B981"
        />

        {/* Control widgets */}
        <ControlWidget
          title="Terrain Exaggeration"
          value={1.0}
          min={0.1}
          max={3.0}
          step={0.1}
          position={[8, 4, 2]}
          onChange={(value) => console.log('Exaggeration:', value)}
          unit="x"
        />

        <ControlWidget
          title="Particle Intensity"
          value={1.0}
          min={0.0}
          max={2.0}
          step={0.1}
          position={[8, 3, 2]}
          onChange={(value) => console.log('Intensity:', value)}
          unit=""
        />

        {/* Floating data points */}
        <FloatingDataPoints dataPoints={dataPoints} />

        {/* Camera controller */}
        <CameraController activeView={activeView} views={cameraViews} />

        {/* Controls */}
        <OrbitControls
          enablePan={true}
          enableZoom={true}
          enableRotate={true}
          minDistance={5}
          maxDistance={50}
          maxPolarAngle={Math.PI / 2}
        />
      </Canvas>

      {/* UI Overlay */}
      <div className="absolute top-4 left-4 bg-black/70 backdrop-blur-sm text-white rounded-lg p-4">
        <h2 className="text-lg font-bold mb-2">3D Groundwater Dashboard</h2>
        <div className="space-y-1 text-sm">
          <div>Active View: <span className="capitalize text-blue-400">{activeView}</span></div>
          <div>Status: <span className="text-green-400">Live</span></div>
        </div>
      </div>

      {/* View selector */}
      <div className="absolute top-4 right-4 bg-black/70 backdrop-blur-sm text-white rounded-lg p-4">
        <div className="text-sm font-medium mb-2">Views</div>
        <div className="grid grid-cols-2 gap-2">
          {Object.keys(cameraViews).map((view) => (
            <button
              key={view}
              onClick={() => handlePanelClick(view)}
              className={`px-3 py-1 text-xs rounded transition-colors ${
                activeView === view
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-700 hover:bg-gray-600'
              }`}
            >
              {view.charAt(0).toUpperCase() + view.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Legend */}
      <div className="absolute bottom-4 left-4 bg-black/70 backdrop-blur-sm text-white rounded-lg p-4">
        <div className="text-sm font-medium mb-2">Data Layers</div>
        <div className="space-y-1 text-xs">
          <div className="flex items-center">
            <div className="w-3 h-3 bg-blue-500 rounded mr-2"></div>
            <span>Elevation</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-green-500 rounded mr-2"></div>
            <span>Groundwater</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-orange-500 rounded mr-2"></div>
            <span>FRI Risk</span>
          </div>
          <div className="flex items-center">
            <div className="w-3 h-3 bg-purple-500 rounded mr-2"></div>
            <span>SHAP Values</span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ThreeDDashboard