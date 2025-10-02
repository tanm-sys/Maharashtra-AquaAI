import React, { useRef, useMemo, useEffect, useState, Suspense } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls, useTexture, Plane, shaderMaterial } from '@react-three/drei'
import * as THREE from 'three'
import { useSpring, animated } from '@react-spring/three'
import { AppContext } from '../../context/AppContext'

// Custom shader material for terrain with groundwater visualization
const TerrainMaterial = shaderMaterial(
  {
    time: 0,
    elevationTexture: null,
    groundwaterTexture: null,
    waterLevel: 0.5,
    exaggeration: 1.0,
    colorRamp: null
  },
  // Vertex shader
  `
    uniform float time;
    uniform float exaggeration;
    uniform sampler2D elevationTexture;
    uniform sampler2D groundwaterTexture;
    uniform float waterLevel;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying vec2 vUv;
    varying float vElevation;
    varying float vGroundwater;

    void main() {
      vUv = uv;

      // Sample elevation data
      vec4 elevationData = texture2D(elevationTexture, uv);
      float elevation = elevationData.r * exaggeration;

      // Sample groundwater data
      vec4 groundwaterData = texture2D(groundwaterTexture, uv);
      float groundwater = groundwaterData.r;

      vElevation = elevation;
      vGroundwater = groundwater;

      // Create displaced position
      vec3 pos = position;
      pos.z = elevation;

      // Add groundwater depression effect
      float depression = (1.0 - groundwater) * 0.5;
      pos.z -= depression;

      vPosition = pos;
      vNormal = normal;

      gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
    }
  `,
  // Fragment shader
  `
    uniform float time;
    uniform float waterLevel;
    uniform sampler2D colorRamp;

    varying vec3 vPosition;
    varying vec3 vNormal;
    varying vec2 vUv;
    varying float vElevation;
    varying float vGroundwater;

    void main() {
      // Base terrain color from elevation
      vec3 baseColor = vec3(0.2 + vElevation * 0.8, 0.4 + vElevation * 0.4, 0.1 + vElevation * 0.3);

      // Groundwater influence - blue tint for high groundwater
      float groundwaterInfluence = vGroundwater;
      vec3 waterColor = vec3(0.1, 0.3 + groundwaterInfluence * 0.7, 0.8 + groundwaterInfluence * 0.2);
      baseColor = mix(baseColor, waterColor, groundwaterInfluence * 0.6);

      // Add some surface water effects
      if (vGroundwater > waterLevel) {
        float waterEffect = (vGroundwater - waterLevel) * 2.0;
        baseColor = mix(baseColor, vec3(0.2, 0.5, 1.0), waterEffect);
      }

      // Lighting
      vec3 lightDirection = normalize(vec3(1.0, 1.0, 1.0));
      float lightIntensity = max(dot(vNormal, lightDirection), 0.0);
      baseColor *= (0.3 + lightIntensity * 0.7);

      // Add subtle animation
      float pulse = sin(time * 2.0 + vPosition.x * 0.1) * 0.05 + 0.95;
      baseColor *= pulse;

      gl_FragColor = vec4(baseColor, 1.0);
    }
  `
)

// Terrain geometry component
function TerrainGeometry({ elevationData, groundwaterData, exaggeration = 1.0, waterLevel = 0.5 }) {
  const meshRef = useRef()
  const materialRef = useRef()

  // Create textures from data
  const elevationTexture = useMemo(() => {
    if (!elevationData) return null
    const texture = new THREE.DataTexture(
      elevationData,
      512, 512,
      THREE.RedFormat,
      THREE.FloatType
    )
    texture.needsUpdate = true
    return texture
  }, [elevationData])

  const groundwaterTexture = useMemo(() => {
    if (!groundwaterData) return null
    const texture = new THREE.DataTexture(
      groundwaterData,
      512, 512,
      THREE.RedFormat,
      THREE.FloatType
    )
    texture.needsUpdate = true
    return texture
  }, [groundwaterData])

  // Animation loop
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.time = state.clock.elapsedTime
      materialRef.current.waterLevel = waterLevel
      materialRef.current.exaggeration = exaggeration
      materialRef.current.elevationTexture = elevationTexture
      materialRef.current.groundwaterTexture = groundwaterTexture
    }
  })

  if (!elevationTexture || !groundwaterTexture) {
    return null
  }

  return (
    <mesh ref={meshRef} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[100, 100, 256, 256]} />
      <terrainMaterial
        ref={materialRef}
        elevationTexture={elevationTexture}
        groundwaterTexture={groundwaterTexture}
        waterLevel={waterLevel}
        exaggeration={exaggeration}
      />
    </mesh>
  )
}

// Camera controller for smooth transitions
function CameraController({ targetPosition, targetLookAt }) {
  const { camera } = useThree()
  const { position, lookAt } = useSpring({
    position: targetPosition,
    lookAt: targetLookAt,
    config: { mass: 1, tension: 120, friction: 50 }
  })

  useEffect(() => {
    camera.position.set(targetPosition[0], targetPosition[1], targetPosition[2])
  }, [camera, targetPosition])

  return null
}

// Loading fallback component
function TerrainLoadingFallback() {
  return (
    <div className="flex items-center justify-center w-full h-96 bg-gray-100 rounded-lg">
      <div className="text-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
        <p className="text-gray-600">Loading 3D Terrain...</p>
      </div>
    </div>
  )
}

// Main 3D Terrain Layer component
const Terrain3DLayer = ({
  elevationData,
  groundwaterData,
  exaggeration = 1.0,
  waterLevel = 0.5,
  className = ""
}) => {
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  // Camera animation state
  const [cameraState, setCameraState] = useState({
    position: [50, 30, 50],
    lookAt: [0, 0, 0]
  })

  useEffect(() => {
    if (elevationData && groundwaterData) {
      setIsLoading(false)
    }
  }, [elevationData, groundwaterData])

  const handleTerrainClick = (event) => {
    // Handle terrain interaction
    const worldPosition = event.point
    console.log('Terrain clicked at:', worldPosition)
    // Could trigger data sampling at this location
  }

  if (error) {
    return (
      <div className={`w-full h-96 bg-red-50 border border-red-200 rounded-lg flex items-center justify-center ${className}`}>
        <div className="text-center">
          <p className="text-red-600 mb-2">Failed to load terrain data</p>
          <button
            onClick={() => window.location.reload()}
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
      <Suspense fallback={<TerrainLoadingFallback />}>
        <Canvas
          camera={{
            position: cameraState.position,
            fov: 60,
            near: 0.1,
            far: 1000
          }}
          onCreated={({ gl }) => {
            gl.setClearColor('#87CEEB')
            gl.shadowMap.enabled = true
            gl.shadowMap.type = THREE.PCFSoftShadowMap
          }}
        >
          {/* Lighting setup */}
          <ambientLight intensity={0.4} />
          <directionalLight
            position={[50, 50, 25]}
            intensity={1}
            castShadow
            shadow-mapSize-width={2048}
            shadow-mapSize-height={2048}
            shadow-camera-far={200}
            shadow-camera-left={-50}
            shadow-camera-right={50}
            shadow-camera-top={50}
            shadow-camera-bottom={-50}
          />

          {/* Terrain geometry */}
          <TerrainGeometry
            elevationData={elevationData}
            groundwaterData={groundwaterData}
            exaggeration={exaggeration}
            waterLevel={waterLevel}
          />

          {/* Camera controller */}
          <CameraController
            targetPosition={cameraState.position}
            targetLookAt={cameraState.lookAt}
          />

          {/* Controls */}
          <OrbitControls
            enablePan={true}
            enableZoom={true}
            enableRotate={true}
            minDistance={10}
            maxDistance={200}
            maxPolarAngle={Math.PI / 2}
          />
        </Canvas>
      </Suspense>

      {/* Control panel overlay */}
      <div className="absolute top-4 left-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <div className="space-y-2">
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Terrain Exaggeration
            </label>
            <input
              type="range"
              min="0.1"
              max="3.0"
              step="0.1"
              value={exaggeration}
              onChange={(e) => {/* Handle exaggeration change */}}
              className="w-24 h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-700 mb-1">
              Water Level
            </label>
            <input
              type="range"
              min="0.0"
              max="1.0"
              step="0.01"
              value={waterLevel}
              onChange={(e) => {/* Handle water level change */}}
              className="w-24 h-1 bg-gray-200 rounded-lg appearance-none cursor-pointer"
            />
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="absolute bottom-4 left-4 bg-white/90 backdrop-blur-sm rounded-lg p-3 shadow-lg">
        <p className="text-xs font-medium text-gray-700 mb-2">Groundwater Levels</p>
        <div className="space-y-1">
          <div className="flex items-center text-xs">
            <div className="w-3 h-3 bg-blue-200 rounded mr-2"></div>
            <span>Low</span>
          </div>
          <div className="flex items-center text-xs">
            <div className="w-3 h-3 bg-blue-400 rounded mr-2"></div>
            <span>Medium</span>
          </div>
          <div className="flex items-center text-xs">
            <div className="w-3 h-3 bg-blue-600 rounded mr-2"></div>
            <span>High</span>
          </div>
          <div className="flex items-center text-xs">
            <div className="w-3 h-3 bg-cyan-400 rounded mr-2"></div>
            <span>Surface Water</span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default Terrain3DLayer