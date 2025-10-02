import React, { useEffect, useState } from 'react'
import { useSpring, animated } from '@react-spring/web'

// Skeleton loading component
export const SkeletonLoader = ({
  width = '100%',
  height = '1rem',
  className = "",
  variant = 'rounded', // 'rounded', 'circular', 'rectangular'
  ...props
}) => {
  const [pulse, setPulse] = useState(true)

  useEffect(() => {
    const interval = setInterval(() => {
      setPulse(prev => !prev)
    }, 1500)

    return () => clearInterval(interval)
  }, [])

  const getBorderRadius = () => {
    switch (variant) {
      case 'circular': return '50%'
      case 'rounded': return '0.5rem'
      case 'rectangular': return '0'
      default: return '0.5rem'
    }
  }

  return (
    <animated.div
      className={`bg-gradient-to-r from-gray-200 via-gray-300 to-gray-200 bg-[length:200%_100%] ${className}`}
      style={{
        width,
        height,
        borderRadius: getBorderRadius(),
        animation: pulse ? 'shimmer 1.5s ease-in-out infinite' : 'none'
      }}
      {...props}
    />
  )
}

// Wave loading animation
export const WaveLoader = ({
  size = 60,
  color = '#3B82F6',
  speed = 1,
  className = ""
}) => {
  const [waveOffset, setWaveOffset] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setWaveOffset(prev => (prev + 5) % 360)
    }, 50 / speed)

    return () => clearInterval(interval)
  }, [speed])

  const bars = Array.from({ length: 5 }, (_, i) => {
    const delay = i * 0.2
    const height = Math.sin((waveOffset * Math.PI / 180) + delay) * 20 + 30

    return (
      <animated.div
        key={i}
        className="bg-blue-500 rounded-t"
        style={{
          width: '8px',
          height: `${height}px`,
          margin: '0 2px',
          transformOrigin: 'bottom'
        }}
      />
    )
  })

  return (
    <div className={`flex items-end justify-center ${className}`} style={{ width: size, height: size }}>
      {bars}
    </div>
  )
}

// Dots loading animation
export const DotsLoader = ({
  size = 8,
  color = '#3B82F6',
  count = 3,
  speed = 1,
  className = ""
}) => {
  const [activeDot, setActiveDot] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setActiveDot(prev => (prev + 1) % count)
    }, 300 / speed)

    return () => clearInterval(interval)
  }, [count, speed])

  return (
    <div className={`flex space-x-2 ${className}`}>
      {Array.from({ length: count }, (_, i) => (
        <animated.div
          key={i}
          className="rounded-full"
          style={{
            width: size,
            height: size,
            backgroundColor: color,
            opacity: activeDot === i ? 1 : 0.3,
            transform: activeDot === i ? 'scale(1.2)' : 'scale(1)'
          }}
        />
      ))}
    </div>
  )
}

// Spinner with customizable design
export const SpinnerLoader = ({
  size = 40,
  color = '#3B82F6',
  thickness = 4,
  speed = 1,
  className = "",
  variant = 'default' // 'default', 'ring', 'bars'
}) => {
  const [rotation, setRotation] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setRotation(prev => (prev + 6) % 360)
    }, 16 / speed)

    return () => clearInterval(interval)
  }, [speed])

  if (variant === 'ring') {
    return (
      <div className={`relative ${className}`} style={{ width: size, height: size }}>
        <svg width={size} height={size} className="animate-spin">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={size / 2 - thickness}
            fill="none"
            stroke="currentColor"
            strokeWidth={thickness}
            className="text-gray-200"
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={size / 2 - thickness}
            fill="none"
            stroke={color}
            strokeWidth={thickness}
            strokeLinecap="round"
            strokeDasharray={`${2 * Math.PI * (size / 2 - thickness)}`}
            strokeDashoffset={`${2 * Math.PI * (size / 2 - thickness) * 0.75}`}
          />
        </svg>
      </div>
    )
  }

  if (variant === 'bars') {
    return (
      <div className={`flex space-x-1 ${className}`}>
        {Array.from({ length: 5 }, (_, i) => (
          <animated.div
            key={i}
            className="bg-blue-500"
            style={{
              width: '4px',
              height: '20px',
              transformOrigin: 'bottom',
              transform: rotation.to(rot => `rotate(${(rot + i * 72) % 360}deg) scaleY(${0.5 + Math.sin((rot + i * 72) * Math.PI / 180) * 0.5})`)
            }}
          />
        ))}
      </div>
    )
  }

  return (
    <animated.div
      className={className}
      style={{
        width: size,
        height: size,
        border: `${thickness}px solid #e5e7eb`,
        borderTop: `${thickness}px solid ${color}`,
        borderRadius: '50%',
        transform: rotation.to(rot => `rotate(${rot}deg)`)
      }}
    />
  )
}

// Progress bar with smooth animation
export const ProgressLoader = ({
  progress = 0,
  height = 4,
  color = '#3B82F6',
  backgroundColor = '#e5e7eb',
  className = "",
  showPercentage = false,
  ...props
}) => {
  const { animatedProgress } = useSpring({
    animatedProgress: progress,
    config: { tension: 100, friction: 20 }
  })

  return (
    <div className={`relative ${className}`} {...props}>
      <div
        className="w-full rounded-full overflow-hidden"
        style={{
          height,
          backgroundColor
        }}
      >
        <animated.div
          className="h-full rounded-full transition-all duration-300"
          style={{
            width: animatedProgress.to(p => `${p}%`),
            backgroundColor: color
          }}
        />
      </div>
      {showPercentage && (
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-xs font-medium text-gray-700">
            {Math.round(progress)}%
          </span>
        </div>
      )}
    </div>
  )
}

// Morphing blob loader
export const BlobLoader = ({
  size = 60,
  color = '#3B82F6',
  speed = 1,
  className = ""
}) => {
  const [blobShape, setBlobShape] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setBlobShape(prev => (prev + 0.1) % (Math.PI * 2))
    }, 50 / speed)

    return () => clearInterval(interval)
  }, [speed])

  const points = Array.from({ length: 6 }, (_, i) => {
    const angle = (i / 6) * Math.PI * 2 + blobShape
    const radius = 20 + Math.sin(angle * 2) * 5
    const x = Math.cos(angle) * radius
    const y = Math.sin(angle) * radius
    return `${x},${y}`
  }).join(' ')

  return (
    <div className={`flex items-center justify-center ${className}`} style={{ width: size, height: size }}>
      <svg width={size} height={size}>
        <polygon
          points={points}
          fill={color}
          className="animate-pulse"
        />
      </svg>
    </div>
  )
}

// Typewriter effect loader
export const TypewriterLoader = ({
  text = 'Loading',
  speed = 200,
  className = "",
  ...props
}) => {
  const [displayText, setDisplayText] = useState('')
  const [currentIndex, setCurrentIndex] = useState(0)
  const [isDeleting, setIsDeleting] = useState(false)

  useEffect(() => {
    const timeout = setTimeout(() => {
      if (!isDeleting) {
        if (currentIndex < text.length) {
          setDisplayText(prev => prev + text[currentIndex])
          setCurrentIndex(prev => prev + 1)
        } else {
          setIsDeleting(true)
        }
      } else {
        if (displayText.length > 0) {
          setDisplayText(prev => prev.slice(0, -1))
        } else {
          setIsDeleting(false)
          setCurrentIndex(0)
        }
      }
    }, isDeleting ? speed / 2 : speed)

    return () => clearTimeout(timeout)
  }, [currentIndex, displayText, isDeleting, text, speed])

  return (
    <div className={className} {...props}>
      <span>{displayText}</span>
      <span className="animate-pulse">|</span>
    </div>
  )
}

// Card skeleton for content loading
export const CardSkeleton = ({
  className = "",
  showAvatar = true,
  lines = 3,
  ...props
}) => {
  return (
    <div className={`bg-white p-6 rounded-lg shadow-sm border ${className}`} {...props}>
      {showAvatar && (
        <SkeletonLoader
          variant="circular"
          width="3rem"
          height="3rem"
          className="mb-4"
        />
      )}
      <SkeletonLoader width="80%" height="1.5rem" className="mb-2" />
      <SkeletonLoader width="60%" height="1rem" className="mb-4" />
      {Array.from({ length: lines }, (_, i) => (
        <SkeletonLoader
          key={i}
          width={`${90 - i * 10}%`}
          height="0.875rem"
          className={i < lines - 1 ? "mb-2" : ""}
        />
      ))}
    </div>
  )
}

// Table skeleton for data loading
export const TableSkeleton = ({
  rows = 5,
  columns = 4,
  className = "",
  ...props
}) => {
  return (
    <div className={`bg-white rounded-lg shadow-sm border ${className}`} {...props}>
      {/* Header */}
      <div className="p-4 border-b">
        <div className="flex space-x-4">
          {Array.from({ length: columns }, (_, i) => (
            <SkeletonLoader key={i} width={`${80 + Math.random() * 20}%`} height="1rem" />
          ))}
        </div>
      </div>
      {/* Rows */}
      {Array.from({ length: rows }, (_, rowIndex) => (
        <div key={rowIndex} className="p-4 border-b last:border-b-0">
          <div className="flex space-x-4">
            {Array.from({ length: columns }, (_, colIndex) => (
              <SkeletonLoader
                key={colIndex}
                width={`${70 + Math.random() * 30}%`}
                height="0.875rem"
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

// Main LoadingAnimation component
const LoadingAnimation = ({
  type = 'spinner', // 'spinner', 'dots', 'wave', 'progress', 'skeleton', 'blob', 'typewriter'
  className = "",
  ...props
}) => {
  const renderLoader = () => {
    switch (type) {
      case 'spinner':
        return <SpinnerLoader className={className} {...props} />
      case 'dots':
        return <DotsLoader className={className} {...props} />
      case 'wave':
        return <WaveLoader className={className} {...props} />
      case 'progress':
        return <ProgressLoader className={className} {...props} />
      case 'skeleton':
        return <SkeletonLoader className={className} {...props} />
      case 'blob':
        return <BlobLoader className={className} {...props} />
      case 'typewriter':
        return <TypewriterLoader className={className} {...props} />
      default:
        return <SpinnerLoader className={className} {...props} />
    }
  }

  return renderLoader()
}

export default LoadingAnimation