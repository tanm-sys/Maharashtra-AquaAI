import React, { useRef, useMemo, useEffect, useState, useCallback } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Points, PointMaterial } from '@react-three/drei'
import * as THREE from 'three'
import { useSpring, animated } from '@react-spring/three'
import { AppContext } from '../../context/AppContext'

// Particle system configuration
const PARTICLE_CONFIG = {
  count: 10000,
  rainfall: {
    speed: 0.02,
    spread: 2.0,
    intensity: 1.0
  },
  groundwater: {
    flowSpeed: 0.01,
    absorption: 0.005,
    maxDepth: 10.0
  }
}

// Custom particle shader material
const ParticleMaterial = new THREE.ShaderMaterial({
  uniforms: {
    time: { value: 0 },
    size: { value: 2.0 },
    scale: { value: 1.0 },
    color: { value: new THREE.Color(0x4A90E2) }
  },
  vertexShader: `
    uniform float time;
    uniform float size;
    uniform float scale;

    attribute float particleType;
    attribute float life;
    attribute vec3 velocity;
    attribute float mass;

    varying float vLife;
    varying float vType;
    varying vec3 vVelocity;

    void main() {
      vLife = life;
      vType = particleType;
      vVelocity = velocity;

      vec3 pos = position;

      // Apply different behaviors based on particle type
      if (particleType < 0.5) {
        // Rainfall particles - fall from sky
        pos.y -= time * 0.02;
        pos.x += sin(time + position.x * 0.1) * 0.01;
        pos.z += cos(time + position.z * 0.1) * 0.01;

        // Reset particles that fall too low
        if (pos.y < -5.0) {
          pos.y = 20.0;
          pos.x = position.x + (sin(time * 2.0) * 10.0);
          pos.z = position.z + (cos(time * 1.5) * 10.0);
        }
      } else {
        // Groundwater flow particles
        pos += velocity * time * 0.01;

        // Simulate absorption into ground
        if (pos.y > -mass * 10.0) {
          pos.y -= 0.005;
        }

        // Reset particles that go too deep
        if (pos.y < -mass * 10.0 - 5.0) {
          pos.y = 0.0;
          pos.x += (sin(time) * 5.0);
          pos.z += (cos(time * 0.7) * 5.0);
        }
      }

      vec4 mvPosition = modelViewMatrix * vec4(pos, 1.0);
      gl_Position = projectionMatrix * mvPosition;
      gl_PointSize = size * scale * (300.0 / -mvPosition.z);
    }
  `,
  fragmentShader: `
    varying float vLife;
    varying float vType;
    varying vec3 vVelocity;

    void main() {
      // Create circular particles
      vec2 center = gl_PointCoord - vec2(0.5);
      float dist = length(center);

      if (dist > 0.5) discard;

      // Different colors for different particle types
      vec3 color;
      if (vType < 0.5) {
        // Rainfall - blue with transparency based on life
        color = vec3(0.3, 0.6, 1.0);
        color *= (1.0 - dist * 2.0);
      } else {
        // Groundwater - green/brown with flow indication
        float speed = length(vVelocity);
        color = mix(vec3(0.2, 0.8, 0.3), vec3(0.8, 0.4, 0.2), speed * 5.0);
        color *= (1.0 - dist * 2.0) * vLife;
      }

      gl_FragColor = vec4(color, 0.8 * (1.0 - dist));
    }
  `,
  transparent: true,
  blending: THREE.AdditiveBlending,
  depthWrite: false
})

// Individual particle component
function Particles({ count = PARTICLE_CONFIG.count, type = 'rainfall' }) {
  const pointsRef = useRef()
  const materialRef = useRef()

  // Generate particle data
  const particleData = useMemo(() => {
    const positions = new Float32Array(count * 3)
    const velocities = new Float32Array(count * 3)
    const lives = new Float32Array(count)
    const masses = new Float32Array(count)
    const types = new Float32Array(count)

    for (let i = 0; i < count; i++) {
      const i3 = i * 3

      // Random positions across the terrain
      positions[i3] = (Math.random() - 0.5) * 100
      positions[i3 + 1] = type === 'rainfall' ? Math.random() * 20 : Math.random() * 5
      positions[i3 + 2] = (Math.random() - 0.5) * 100

      // Random velocities
      velocities[i3] = (Math.random() - 0.5) * 0.02
      velocities[i3 + 1] = type === 'rainfall' ? -Math.random() * 0.05 : -Math.random() * 0.01
      velocities[i3 + 2] = (Math.random() - 0.5) * 0.02

      lives[i] = Math.random()
      masses[i] = Math.random()
      types[i] = type === 'rainfall' ? 0.0 : 1.0
    }

    return { positions, velocities, lives, masses, types }
  }, [count, type])

  // Animation loop
  useFrame((state) => {
    if (materialRef.current) {
      materialRef.current.uniforms.time.value = state.clock.elapsedTime
    }

    if (pointsRef.current) {
      // Update particle positions based on type
      const positions = pointsRef.current.geometry.attributes.position.array

      for (let i = 0; i < count; i++) {
        const i3 = i * 3

        if (type === 'rainfall') {
          // Rainfall animation
          positions[i3 + 1] -= PARTICLE_CONFIG.rainfall.speed
          positions[i3] += Math.sin(state.clock.elapsedTime + i * 0.1) * 0.01
          positions[i3 + 2] += Math.cos(state.clock.elapsedTime * 0.7 + i * 0.1) * 0.01

          // Reset particles that fall too low
          if (positions[i3 + 1] < -5.0) {
            positions[i3 + 1] = 20.0
            positions[i3] = particleData.positions[i3] + (Math.sin(state.clock.elapsedTime * 2.0) * 10.0)
            positions[i3 + 2] = particleData.positions[i3 + 2] + (Math.cos(state.clock.elapsedTime * 1.5) * 10.0)
          }
        } else {
          // Groundwater flow animation
          const velocity = [
            particleData.velocities[i3] + Math.sin(state.clock.elapsedTime * 0.5 + i * 0.1) * 0.005,
            particleData.velocities[i3 + 1] - PARTICLE_CONFIG.groundwater.absorption,
            particleData.velocities[i3 + 2] + Math.cos(state.clock.elapsedTime * 0.3 + i * 0.1) * 0.005
          ]

          positions[i3] += velocity[0]
          positions[i3 + 1] += velocity[1]
          positions[i3 + 2] += velocity[2]

          // Reset particles that go too deep
          if (positions[i3 + 1] < -particleData.masses[i] * PARTICLE_CONFIG.groundwater.maxDepth - 5.0) {
            positions[i3 + 1] = 0.0
            positions[i3] += (Math.sin(state.clock.elapsedTime) * 5.0)
            positions[i3 + 2] += (Math.cos(state.clock.elapsedTime * 0.7) * 5.0)
          }
        }
      }

      pointsRef.current.geometry.attributes.position.needsUpdate = true
    }
  })

  return (
    <Points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          count={count}
          array={particleData.positions}
          itemSize={3}
        />
        <bufferAttribute
          attach="attributes-velocity"
          count={count}
          array={particleData.velocities}
          itemSize={3}
        />
        <bufferAttribute
          attach="attributes-life"
          count={count}
          array={particleData.lives}
          itemSize={1}
        />
        <bufferAttribute
          attach="attributes-mass"
          count={count}
          array={particleData.masses}
          itemSize={1}
        />
        <bufferAttribute
          attach="attributes-particleType"
          count={count}
          array={particleData.types}
          itemSize={1}
        />
      </bufferGeometry>
      <pointsMaterial
        ref={materialRef}
        size={type === 'rainfall' ? 3.0 : 2.0}
        sizeAttenuation={true}
        transparent={true}
        vertexColors={true}
      />
    </Points>
  )
}

// Particle system controller
function ParticleController({ rainfallIntensity = 1.0, groundwaterFlow = 1.0 }) {
  const { camera } = useThree()

  // Animate particle system properties
  const { animatedIntensity, animatedFlow } = useSpring({
    animatedIntensity: rainfallIntensity,
    animatedFlow: groundwaterFlow,
    config: { mass: 1, tension: 120, friction: 50 }
  })

  return (
    <group>
      {/* Rainfall particles */}
      {rainfallIntensity > 0 && (
        <Particles
          count={Math.floor(PARTICLE_CONFIG.count * 0.6 * rainfallIntensity)}
          type="rainfall"
        />
      )}

      {/* Groundwater flow particles */}
      {groundwaterFlow > 0 && (
        <Particles
          count={Math.floor(PARTICLE_CONFIG.count * 0.4 * groundwaterFlow)}
          type="groundwater"
        />
      )}
    </group>
  )
}

// Loading component
function ParticleLoadingFallback() {
  return (
    <div className="flex items-center justify-center w-full h-64 bg-gray-50 rounded-lg">
      <div className="text-center">
        <div className="animate-pulse flex space-x-1 mb-4">
          <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce"></div>
          <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '0.1s' }}></div>
          <div className="w-2 h-2 bg-blue-400 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }}></div>
        </div>
        <p className="text-gray-600 text-sm">Loading particle effects...</p>
      </div>
    </div>
  )
}

// Main Particle System component
const ParticleSystem = ({
  rainfallData,
  groundwaterData,
  rainfallIntensity = 1.0,
  groundwaterFlow = 1.0,
  showRainfall = true,
  showGroundwater = true,
  className = ""
}) => {
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [particleCount, setParticleCount] = useState(PARTICLE_CONFIG.count)

  useEffect(() => {
    // Simulate loading time for particle system initialization
    const timer = setTimeout(() => {
      setIsLoading(false)
    }, 1000)

    return () => clearTimeout(timer)
  }, [])

  // Adjust particle count based on performance
  useEffect(() => {
    const handleResize = () => {
      // Reduce particle count on smaller screens for better performance
      if (window.innerWidth < 768) {
        setParticleCount(Math.floor(PARTICLE_CONFIG.count * 0.5))
      } else if (window.innerWidth < 1200) {
        setParticleCount(Math.floor(PARTICLE_CONFIG.count * 0.7))
      } else {
        setParticleCount(PARTICLE_CONFIG.count)
      }
    }

    handleResize()
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [])

  if (error) {
    return (
      <div className={`w-full h-64 bg-red-50 border border-red-200 rounded-lg flex items-center justify-center ${className}`}>
        <div className="text-center">
          <p className="text-red-600 mb-2">Failed to load particle system</p>
          <button
            onClick={() => setError(null)}
            className="px-3 py-1 bg-red-600 text-white rounded text-sm hover:bg-red-700 transition-colors"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className={`relative w-full h-64 bg-gradient-to-b from-gray-900 to-gray-700 rounded-lg overflow-hidden ${className}`}>
      <Suspense fallback={<ParticleLoadingFallback />}>
        <Canvas
          camera={{
            position: [0, 10, 30],
            fov: 75,
            near: 0.1,
            far: 1000
          }}
          onCreated={({ gl }) => {
            gl.setClearColor('#1a1a2e')
          }}
        >
          {/* Ambient lighting for particles */}
          <ambientLight intensity={0.2} />

          {/* Particle system */}
          <ParticleController
            rainfallIntensity={showRainfall ? rainfallIntensity : 0}
            groundwaterFlow={showGroundwater ? groundwaterFlow : 0}
          />
        </Canvas>
      </Suspense>

      {/* Control panel */}
      <div className="absolute top-2 right-2 bg-black/70 backdrop-blur-sm rounded-lg p-2">
        <div className="flex items-center space-x-2 text-white text-xs">
          <span className="w-2 h-2 bg-blue-400 rounded-full animate-pulse"></span>
          <span>Rainfall</span>
          <span className="w-2 h-2 bg-green-400 rounded-full animate-pulse ml-2"></span>
          <span>Groundwater</span>
        </div>
      </div>

      {/* Intensity indicators */}
      <div className="absolute bottom-2 left-2 bg-black/70 backdrop-blur-sm rounded-lg p-2">
        <div className="space-y-1 text-white text-xs">
          <div className="flex items-center justify-between">
            <span>Rainfall:</span>
            <span className="ml-2 font-mono">
              {Math.round(rainfallIntensity * 100)}%
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Flow:</span>
            <span className="ml-2 font-mono">
              {Math.round(groundwaterFlow * 100)}%
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default ParticleSystem