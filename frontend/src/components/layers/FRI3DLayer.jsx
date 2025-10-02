import React, { useRef, useMemo, useEffect, useState, useCallback } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Extrude, Text, Html } from '@react-three/drei'
import * as THREE from 'three'
import { useSpring, animated } from '@react-spring/three'
import { AppContext } from '../../context/AppContext'

// FRI Risk level configuration
const FRI_RISK_LEVELS = {
  veryLow: { color: '#10B981', height: 0.5, threshold: 0.2 },
  low: { color: '#3B82F6', height: 1.0, threshold: 0.4 },
  medium: { color: '#F59E0B', height: 1.5, threshold: 0.6 },
  high: { color: '#EF4444', height: 2.0, threshold: 0.8 },
  critical: { color: '#7C2D12', height: 2.5, threshold: 1.0 }
}

// Custom shader for FRI visualization
const FRIMaterial = new THREE.ShaderMaterial({
  uniforms: {
    time: { value: 0 },
    riskLevel: { value: 0.5 },
    hoverIntensity: { value: 0.0 },
    color: { value: new THREE.Color() }
  },
  vertexShader: `
    uniform float time;
    uniform float riskLevel;
    uniform float hoverIntensity;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying float vRiskLevel;
    varying float vHover;

    // Noise function for subtle animation
    float noise(vec3 position, float time) {
      return fract(sin(dot(position.xyz + time * 0.1, vec3(12.9898, 78.233, 45.164))) * 43758.5453);
    }

    void main() {
      vPosition = position;
      vNormal = normal;
      vRiskLevel = riskLevel;
      vHover = hoverIntensity;

      vec3 pos = position;

      // Extrude based on risk level
      float extrusion = riskLevel * 3.0;
      pos.z = extrusion;

      // Add subtle pulsing animation for high-risk areas
      if (riskLevel > 0.7) {
        float pulse = sin(time * 2.0 + position.x * 0.1 + position.y * 0.1) * 0.1 + 1.0;
        pos.z *= pulse;
      }

      // Hover effect - slight lift
      pos.z += hoverIntensity * 0.5;

      gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
    }
  `,
  fragmentShader: `
    uniform float time;
    uniform float riskLevel;
    uniform float hoverIntensity;
    uniform vec3 color;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying float vRiskLevel;
    varying float vHover;

    void main() {
      vec3 baseColor = color;

      // Add lighting
      vec3 lightDirection = normalize(vec3(1.0, 1.0, 1.0));
      float lightIntensity = max(dot(vNormal, lightDirection), 0.0);

      // Risk-based color modulation
      if (vRiskLevel > 0.8) {
        // Critical areas - add red pulsing
        float pulse = sin(time * 3.0) * 0.3 + 0.7;
        baseColor = mix(baseColor, vec3(1.0, 0.2, 0.2), 0.3 * pulse);
      } else if (vRiskLevel > 0.6) {
        // High-risk areas - orange tint
        baseColor = mix(baseColor, vec3(1.0, 0.5, 0.0), 0.2);
      }

      // Hover effect - brighten
      baseColor *= (1.0 + vHover * 0.3);

      // Fresnel effect for edges
      vec3 viewDirection = normalize(cameraPosition - vPosition);
      float fresnel = 1.0 - abs(dot(viewDirection, vNormal));
      fresnel = pow(fresnel, 2.0);

      baseColor += vec3(0.3, 0.3, 0.3) * fresnel * (1.0 + vHover);

      gl_FragColor = vec4(baseColor * lightIntensity, 0.9);
    }
  `,
  transparent: true,
  side: THREE.DoubleSide
})

// Individual FRI polygon component
function FRIPolygon({
  geometry,
  friScore,
  talukaName,
  position,
  onHover,
  onClick,
  isHovered = false,
  isSelected = false
}) {
  const meshRef = useRef()
  const materialRef = useRef()

  // Get risk level configuration
  const riskLevel = useMemo(() => {
    if (friScore <= FRI_RISK_LEVELS.veryLow.threshold) return FRI_RISK_LEVELS.veryLow
    if (friScore <= FRI_RISK_LEVELS.low.threshold) return FRI_RISK_LEVELS.low
    if (friScore <= FRI_RISK_LEVELS.medium.threshold) return FRI_RISK_LEVELS.medium
    if (friScore <= FRI_RISK_LEVELS.high.threshold) return FRI_RISK_LEVELS.high
    return FRI_RISK_LEVELS.critical
  }, [friScore])

  // Animation springs
  const { scale, hoverScale, color } = useSpring({
    scale: isSelected ? 1.1 : 1.0,
    hoverScale: isHovered ? 1.05 : 1.0,
    color: riskLevel.color,
    config: { mass: 1, tension: 280, friction: 60 }
  })

  // Animation loop
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.uniforms.time.value = state.clock.elapsedTime
      materialRef.current.uniforms.riskLevel.value = friScore
      materialRef.current.uniforms.hoverIntensity.value = isHovered ? 1.0 : 0.0
      materialRef.current.uniforms.color.value.setStyle(riskLevel.color)
    }
  })

  const handleClick = useCallback((event) => {
    event.stopPropagation()
    onClick?.(talukaName, friScore)
  }, [onClick, talukaName, friScore])

  const handlePointerOver = useCallback((event) => {
    event.stopPropagation()
    onHover?.(talukaName, true)
    document.body.style.cursor = 'pointer'
  }, [onHover, talukaName])

  const handlePointerOut = useCallback((event) => {
    event.stopPropagation()
    onHover?.(talukaName, false)
    document.body.style.cursor = 'auto'
  }, [onHover, talukaName])

  return (
    <group position={position}>
      <animated.mesh
        ref={meshRef}
        scale={scale.to(s => [s * hoverScale.get(), s * hoverScale.get(), s])}
        onClick={handleClick}
        onPointerOver={handlePointerOver}
        onPointerOut={handlePointerOut}
      >
        <extrudeGeometry args={[geometry, { depth: riskLevel.height, bevelEnabled: false }]} />
        <primitive object={FRIMaterial} ref={materialRef} />
      </animated.mesh>

      {/* Risk level indicator */}
      {isHovered && (
        <Html position={[0, 0, riskLevel.height + 0.5]} center>
          <div className="bg-black/80 text-white px-2 py-1 rounded text-xs whitespace-nowrap">
            <div className="font-medium">{talukaName}</div>
            <div className="text-gray-300">
              FRI: {(friScore * 100).toFixed(1)}%
            </div>
            <div className="text-gray-300 capitalize">
              Risk: {Object.keys(FRI_RISK_LEVELS).find(key =>
                FRI_RISK_LEVELS[key] === riskLevel
              )}
            </div>
          </div>
        </Html>
      )}
    </group>
  )
}

// FRI data processor
function useFRI3DData(friData) {
  return useMemo(() => {
    if (!friData?.features) return []

    return friData.features.map(feature => {
      const friScore = feature.properties.FRI_SCORE || feature.properties.fri_score || 0.5
      const talukaName = feature.properties.TALUKA_NAME || feature.properties.taluka_name || 'Unknown'

      // Convert GeoJSON geometry to Three.js geometry
      let geometry = null
      if (feature.geometry.type === 'Polygon') {
        geometry = new THREE.Shape()
        const coordinates = feature.geometry.coordinates[0]
        coordinates.forEach((coord, index) => {
          const [x, y] = coord
          if (index === 0) {
            geometry.moveTo(x, y)
          } else {
            geometry.lineTo(x, y)
          }
        })
      }

      return {
        id: feature.properties.TALUKA_ID || feature.properties.taluka_id,
        geometry,
        friScore,
        talukaName,
        position: [0, 0, 0] // Will be calculated based on centroid
      }
    }).filter(item => item.geometry !== null)
  }, [friData])
}

// Main FRI 3D Layer component
const FRI3DLayer = ({
  friData,
  selectedTaluka,
  onTalukaSelect,
  className = "",
  showLabels = true,
  animationSpeed = 1.0
}) => {
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [hoveredTaluka, setHoveredTaluka] = useState(null)
  const [cameraPosition, setCameraPosition] = useState([0, 50, 50])

  // Process FRI data for 3D visualization
  const friPolygons = useFRI3DData(friData)

  useEffect(() => {
    if (friPolygons.length > 0) {
      setIsLoading(false)
    }
  }, [friPolygons])

  const handlePolygonHover = useCallback((talukaName, isHovering) => {
    setHoveredTaluka(isHovering ? talukaName : null)
  }, [])

  const handlePolygonClick = useCallback((talukaName, friScore) => {
    onTalukaSelect?.(talukaName, friScore)
  }, [onTalukaSelect])

  if (error) {
    return (
      <div className={`w-full h-96 bg-red-50 border border-red-200 rounded-lg flex items-center justify-center ${className}`}>
        <div className="text-center">
          <p className="text-red-600 mb-2">Failed to load FRI data</p>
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
    <div className={`relative w-full h-96 bg-gradient-to-b from-blue-50 to-green-50 rounded-lg overflow-hidden ${className}`}>
      <Canvas
        camera={{
          position: cameraPosition,
          fov: 60,
          near: 0.1,
          far: 1000
        }}
        onCreated={({ gl, camera }) => {
          gl.setClearColor('#f0f9ff')
          gl.shadowMap.enabled = true
          gl.shadowMap.type = THREE.PCFSoftShadowMap
        }}
      >
        {/* Lighting setup */}
        <ambientLight intensity={0.6} />
        <directionalLight
          position={[50, 50, 25]}
          intensity={0.8}
          castShadow
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
        />

        {/* FRI Polygons */}
        {friPolygons.map((polygon) => (
          <FRIPolygon
            key={polygon.id}
            geometry={polygon.geometry}
            friScore={polygon.friScore}
            talukaName={polygon.talukaName}
            position={polygon.position}
            isHovered={hoveredTaluka === polygon.talukaName}
            isSelected={selectedTaluka === polygon.talukaName}
            onHover={handlePolygonHover}
            onClick={handlePolygonClick}
          />
        ))}

        {/* Camera controls */}
        <OrbitControls
          enablePan={true}
          enableZoom={true}
          enableRotate={true}
          minDistance={20}
          maxDistance={200}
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
              onChange={(e) => {/* Handle animation speed change */}}
              className="w-24 h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer"
            />
          </div>
          <div className="flex items-center">
            <input
              type="checkbox"
              checked={showLabels}
              onChange={(e) => {/* Handle labels toggle */}}
              className="mr-2"
            />
            <label className="text-xs text-gray-700">Show Labels</label>
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="absolute bottom-4 left-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <p className="text-xs font-medium text-gray-700 mb-2">Flood Risk Index (FRI)</p>
        <div className="space-y-1">
          {Object.entries(FRI_RISK_LEVELS).map(([key, config]) => (
            <div key={key} className="flex items-center text-xs">
              <div
                className="w-3 h-3 rounded mr-2 border border-gray-300"
                style={{ backgroundColor: config.color }}
              ></div>
              <span className="capitalize">{key.replace(/([A-Z])/g, ' $1').trim()}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Statistics panel */}
      <div className="absolute bottom-4 right-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <p className="text-xs font-medium text-gray-700 mb-2">Risk Distribution</p>
        <div className="space-y-1 text-xs">
          {Object.entries(FRI_RISK_LEVELS).map(([key, config]) => {
            const count = friPolygons.filter(p => {
              if (p.friScore <= FRI_RISK_LEVELS.veryLow.threshold) return key === 'veryLow'
              if (p.friScore <= FRI_RISK_LEVELS.low.threshold) return key === 'low'
              if (p.friScore <= FRI_RISK_LEVELS.medium.threshold) return key === 'medium'
              if (p.friScore <= FRI_RISK_LEVELS.high.threshold) return key === 'high'
              return key === 'critical'
            }).length

            return (
              <div key={key} className="flex justify-between">
                <span className="capitalize">{key.replace(/([A-Z])/g, ' $1').trim()}:</span>
                <span className="font-mono ml-2">{count}</span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

export default FRI3DLayer