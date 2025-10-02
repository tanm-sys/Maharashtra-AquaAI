import React, { useRef, useMemo, useEffect, useState, useCallback } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Text, Html, OrbitControls, Box } from '@react-three/drei'
import * as THREE from 'three'
import { useSpring, animated } from '@react-spring/three'
import { AppContext } from '../../context/AppContext'

// SHAP feature configuration
const FEATURE_CATEGORIES = {
  rainfall: { color: '#3B82F6', icon: '🌧️' },
  groundwater: { color: '#10B981', icon: '💧' },
  soil_moisture: { color: '#8B5CF6', icon: '🪨' },
  ndvi: { color: '#F59E0B', icon: '🌱' },
  temperature: { color: '#EF4444', icon: '🌡️' },
  elevation: { color: '#6B7280', icon: '🏔️' }
}

// Custom shader for SHAP bars
const SHAPBarMaterial = new THREE.ShaderMaterial({
  uniforms: {
    time: { value: 0 },
    importance: { value: 0.5 },
    category: { value: 0.0 },
    hoverIntensity: { value: 0.0 },
    baseColor: { value: new THREE.Color() }
  },
  vertexShader: `
    uniform float time;
    uniform float importance;
    uniform float category;
    uniform float hoverIntensity;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying float vImportance;
    varying float vCategory;

    void main() {
      vPosition = position;
      vNormal = normal;
      vImportance = importance;
      vCategory = category;

      vec3 pos = position;

      // Scale height based on importance
      float height = importance * 5.0;
      pos.y = height / 2.0; // Center the bar
      pos.z *= height;

      // Add hover animation
      if (hoverIntensity > 0.0) {
        pos.y += sin(time * 3.0) * hoverIntensity * 0.1;
      }

      gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
    }
  `,
  fragmentShader: `
    uniform float time;
    uniform float importance;
    uniform float category;
    uniform float hoverIntensity;
    uniform vec3 baseColor;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying float vImportance;
    varying float vCategory;

    void main() {
      vec3 color = baseColor;

      // Add lighting
      vec3 lightDirection = normalize(vec3(1.0, 1.0, 1.0));
      float lightIntensity = max(dot(vNormal, lightDirection), 0.0);

      // Importance-based brightness
      color *= (0.5 + importance * 0.5);

      // Hover effect
      if (hoverIntensity > 0.0) {
        color += vec3(0.2, 0.2, 0.2) * hoverIntensity;
        // Add pulsing effect
        float pulse = sin(time * 4.0) * 0.3 + 0.7;
        color *= pulse;
      }

      // Top face highlight
      if (vNormal.y > 0.9) {
        color += vec3(0.3, 0.3, 0.3);
      }

      gl_FragColor = vec4(color * lightIntensity, 0.9);
    }
  `,
  transparent: true
})

// Individual SHAP bar component
function SHAPBar({
  featureName,
  shapValue,
  category,
  position,
  onHover,
  isHovered = false,
  maxImportance = 1.0
}) {
  const meshRef = useRef()
  const materialRef = useRef()

  const categoryConfig = FEATURE_CATEGORIES[category] || FEATURE_CATEGORIES.rainfall

  // Normalize SHAP value for visualization
  const normalizedImportance = useMemo(() => {
    return Math.abs(shapValue) / maxImportance
  }, [shapValue, maxImportance])

  // Animation springs
  const { scale, hoverScale, barHeight } = useSpring({
    scale: 1.0,
    hoverScale: isHovered ? 1.1 : 1.0,
    barHeight: normalizedImportance * 5.0,
    config: { mass: 1, tension: 280, friction: 60 }
  })

  // Animation loop
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.uniforms.time.value = state.clock.elapsedTime
      materialRef.current.uniforms.importance.value = normalizedImportance
      materialRef.current.uniforms.category.value = Object.keys(FEATURE_CATEGORIES).indexOf(category) / Object.keys(FEATURE_CATEGORIES).length
      materialRef.current.uniforms.hoverIntensity.value = isHovered ? 1.0 : 0.0
      materialRef.current.uniforms.baseColor.value.setStyle(categoryConfig.color)
    }
  })

  const handlePointerOver = useCallback((event) => {
    event.stopPropagation()
    onHover?.(featureName, true)
    document.body.style.cursor = 'pointer'
  }, [onHover, featureName])

  const handlePointerOut = useCallback((event) => {
    event.stopPropagation()
    onHover?.(featureName, false)
    document.body.style.cursor = 'auto'
  }, [onHover, featureName])

  return (
    <group position={position}>
      <animated.mesh
        ref={meshRef}
        scale={scale.to(s => [s * hoverScale.get(), s, s * hoverScale.get()])}
        onPointerOver={handlePointerOver}
        onPointerOut={handlePointerOut}
      >
        <boxGeometry args={[0.8, barHeight.get(), 0.8]} />
        <primitive object={SHAPBarMaterial} ref={materialRef} />
      </animated.mesh>

      {/* Feature label */}
      <Text
        position={[0, -0.5, 0]}
        fontSize={0.2}
        color="black"
        anchorX="center"
        anchorY="middle"
      >
        {categoryConfig.icon}
      </Text>

      {/* Hover tooltip */}
      {isHovered && (
        <Html position={[0, barHeight.get() / 2 + 0.5, 0]} center>
          <div className="bg-black/90 text-white px-3 py-2 rounded-lg text-sm min-w-max">
            <div className="font-medium">{featureName}</div>
            <div className="text-gray-300">
              SHAP Value: {shapValue.toFixed(4)}
            </div>
            <div className="text-gray-300">
              Importance: {(normalizedImportance * 100).toFixed(1)}%
            </div>
            <div className={`text-xs ${shapValue > 0 ? 'text-green-400' : 'text-red-400'}`}>
              {shapValue > 0 ? 'Positive' : 'Negative'} Contribution
            </div>
          </div>
        </Html>
      )}
    </group>
  )
}

// Particle flow effect for feature contributions
function SHAPFlowParticles({ shapData, hoveredFeature }) {
  const particlesRef = useRef()

  const particleData = useMemo(() => {
    if (!shapData) return { positions: [], colors: [] }

    const positions = []
    const colors = []

    shapData.forEach((item, index) => {
      if (Math.abs(item.shapValue) > 0.01) { // Only show significant contributions
        // Create particle trail from base to SHAP value
        const steps = 10
        for (let step = 0; step < steps; step++) {
          const t = step / steps
          const x = index * 1.2
          const y = t * Math.abs(item.shapValue) * 2
          const z = (Math.random() - 0.5) * 0.5

          positions.push(x, y, z)

          // Color based on contribution
          const intensity = t * (item.shapValue > 0 ? 1 : -1)
          if (item.shapValue > 0) {
            colors.push(0.2, 0.8, 0.2, 0.6) // Green for positive
          } else {
            colors.push(0.8, 0.2, 0.2, 0.6) // Red for negative
          }
        }
      }
    })

    return {
      positions: new Float32Array(positions),
      colors: new Float32Array(colors)
    }
  }, [shapData])

  useFrame((state) => {
    if (particlesRef.current) {
      particlesRef.current.rotation.y = state.clock.elapsedTime * 0.1
    }
  })

  if (particleData.positions.length === 0) return null

  return (
    <points ref={particlesRef}>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          count={particleData.positions.length / 3}
          array={particleData.positions}
          itemSize={3}
        />
        <bufferAttribute
          attach="attributes-color"
          count={particleData.colors.length / 4}
          array={particleData.colors}
          itemSize={4}
        />
      </bufferGeometry>
      <pointsMaterial
        size={0.05}
        vertexColors={true}
        transparent={true}
        opacity={0.6}
      />
    </points>
  )
}

// Camera controller for focus animations
function SHAPCameraController({ focusIndex, featureCount }) {
  const { camera } = useThree()

  const targetPosition = useMemo(() => {
    if (focusIndex === null) {
      return [featureCount * 0.6, 3, 8]
    }
    return [focusIndex * 1.2, 3, 6]
  }, [focusIndex, featureCount])

  useEffect(() => {
    camera.position.lerp(new THREE.Vector3(...targetPosition), 0.1)
    camera.lookAt(featureCount * 0.6, 0, 0)
  }, [camera, targetPosition, featureCount])

  return null
}

// Main SHAP 3D Chart component
const SHAP3DChart = ({
  shapData,
  selectedFeature,
  onFeatureSelect,
  className = "",
  showParticles = true,
  animationSpeed = 1.0
}) => {
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [hoveredFeature, setHoveredFeature] = useState(null)
  const [focusedFeature, setFocusedFeature] = useState(null)

  // Process SHAP data
  const processedData = useMemo(() => {
    if (!shapData) return []

    const maxImportance = Math.max(...shapData.map(item => Math.abs(item.shapValue)))

    return shapData.map((item, index) => ({
      ...item,
      normalizedImportance: Math.abs(item.shapValue) / maxImportance,
      position: [index * 1.2, 0, 0]
    }))
  }, [shapData])

  useEffect(() => {
    if (processedData.length > 0) {
      setIsLoading(false)
    }
  }, [processedData])

  const handleBarHover = useCallback((featureName, isHovering) => {
    setHoveredFeature(isHovering ? featureName : null)
  }, [])

  const handleBarClick = useCallback((featureName) => {
    setFocusedFeature(focusedFeature === featureName ? null : featureName)
    onFeatureSelect?.(featureName)
  }, [focusedFeature, onFeatureSelect])

  if (error) {
    return (
      <div className={`w-full h-96 bg-red-50 border border-red-200 rounded-lg flex items-center justify-center ${className}`}>
        <div className="text-center">
          <p className="text-red-600 mb-2">Failed to load SHAP data</p>
          <button
            onClick={() => setError(null)}
            className="px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className={`relative w-full h-96 bg-gradient-to-b from-slate-50 to-slate-100 rounded-lg overflow-hidden ${className}`}>
      <Canvas
        camera={{
          position: [processedData.length * 0.6, 3, 8],
          fov: 60,
          near: 0.1,
          far: 100
        }}
        onCreated={({ gl }) => {
          gl.setClearColor('#f8fafc')
          gl.shadowMap.enabled = true
        }}
      >
        {/* Lighting */}
        <ambientLight intensity={0.6} />
        <directionalLight position={[10, 10, 5]} intensity={0.8} castShadow />

        {/* Ground plane */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[processedData.length * 0.6, -0.1, 0]} receiveShadow>
          <planeGeometry args={[processedData.length * 1.5, 10]} />
          <meshLambertMaterial color="#e2e8f0" transparent opacity={0.3} />
        </mesh>

        {/* SHAP Bars */}
        {processedData.map((item, index) => (
          <SHAPBar
            key={item.featureName}
            featureName={item.featureName}
            shapValue={item.shapValue}
            category={item.category}
            position={item.position}
            maxImportance={1.0}
            isHovered={hoveredFeature === item.featureName}
            onHover={handleBarHover}
            onClick={() => handleBarClick(item.featureName)}
          />
        ))}

        {/* Particle flow effects */}
        {showParticles && (
          <SHAPFlowParticles
            shapData={processedData}
            hoveredFeature={hoveredFeature}
          />
        )}

        {/* Camera controller */}
        <SHAPCameraController
          focusIndex={focusedFeature ? processedData.findIndex(d => d.featureName === focusedFeature) : null}
          featureCount={processedData.length}
        />

        {/* Controls */}
        <OrbitControls
          enablePan={true}
          enableZoom={true}
          enableRotate={true}
          minDistance={5}
          maxDistance={20}
          maxPolarAngle={Math.PI / 2}
        />
      </Canvas>

      {/* Control panel */}
      <div className="absolute top-4 left-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <div className="space-y-2">
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Animation Speed
            </label>
            <input
              type="range"
              min="0.0"
              max="2.0"
              step="0.1"
              value={animationSpeed}
              onChange={(e) => {/* Handle animation speed */}}
              className="w-24 h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer"
            />
          </div>
          <div className="flex items-center">
            <input
              type="checkbox"
              checked={showParticles}
              onChange={(e) => {/* Handle particles toggle */}}
              className="mr-2"
            />
            <label className="text-xs text-gray-700">Show Particles</label>
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="absolute top-4 right-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <p className="text-xs font-medium text-gray-700 mb-2">Feature Categories</p>
        <div className="space-y-1">
          {Object.entries(FEATURE_CATEGORIES).map(([key, config]) => (
            <div key={key} className="flex items-center text-xs">
              <span className="mr-2">{config.icon}</span>
              <span className="capitalize">{key.replace('_', ' ')}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Statistics */}
      <div className="absolute bottom-4 left-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <p className="text-xs font-medium text-gray-700 mb-2">SHAP Summary</p>
        <div className="space-y-1 text-xs">
          <div className="flex justify-between">
            <span>Features:</span>
            <span className="font-mono">{processedData.length}</span>
          </div>
          <div className="flex justify-between">
            <span>Positive Impact:</span>
            <span className="font-mono text-green-600">
              {processedData.filter(d => d.shapValue > 0).length}
            </span>
          </div>
          <div className="flex justify-between">
            <span>Negative Impact:</span>
            <span className="font-mono text-red-600">
              {processedData.filter(d => d.shapValue < 0).length}
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default SHAP3DChart