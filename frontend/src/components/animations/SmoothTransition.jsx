import React, { useEffect, useState } from 'react'
import { Transition } from 'react-transition-group'
import { useSpring, animated, useTransition } from '@react-spring/web'
import { useInView } from 'react-intersection-observer'

// Spring animation configurations
const SPRING_CONFIGS = {
  gentle: { mass: 1, tension: 120, friction: 14 },
  quick: { mass: 1, tension: 280, friction: 60 },
  slow: { mass: 1, tension: 80, friction: 20 },
  bounce: { mass: 1, tension: 280, friction: 10 }
}

// Fade transition component
export const FadeTransition = ({
  children,
  show = true,
  duration = 300,
  config = SPRING_CONFIGS.gentle,
  className = "",
  ...props
}) => {
  const transitions = useTransition(show, {
    from: { opacity: 0 },
    enter: { opacity: 1 },
    leave: { opacity: 0 },
    config,
    ...props
  })

  return transitions((styles, item) =>
    item ? (
      <animated.div style={styles} className={className}>
        {children}
      </animated.div>
    ) : null
  )
}

// Slide transition component
export const SlideTransition = ({
  children,
  show = true,
  direction = 'up', // 'up', 'down', 'left', 'right'
  distance = 20,
  duration = 300,
  config = SPRING_CONFIGS.gentle,
  className = "",
  ...props
}) => {
  const getTransform = (direction) => {
    switch (direction) {
      case 'up': return `translateY(${distance}px)`
      case 'down': return `translateY(-${distance}px)`
      case 'left': return `translateX(${distance}px)`
      case 'right': return `translateX(-${distance}px)`
      default: return `translateY(${distance}px)`
    }
  }

  const transitions = useTransition(show, {
    from: {
      opacity: 0,
      transform: getTransform(direction)
    },
    enter: {
      opacity: 1,
      transform: 'translateY(0px)'
    },
    leave: {
      opacity: 0,
      transform: getTransform(direction)
    },
    config,
    ...props
  })

  return transitions((styles, item) =>
    item ? (
      <animated.div style={styles} className={className}>
        {children}
      </animated.div>
    ) : null
  )
}

// Scale transition component
export const ScaleTransition = ({
  children,
  show = true,
  scale = 0.8,
  duration = 300,
  config = SPRING_CONFIGS.quick,
  className = "",
  ...props
}) => {
  const transitions = useTransition(show, {
    from: {
      opacity: 0,
      transform: `scale(${scale})`
    },
    enter: {
      opacity: 1,
      transform: 'scale(1)'
    },
    leave: {
      opacity: 0,
      transform: `scale(${scale})`
    },
    config,
    ...props
  })

  return transitions((styles, item) =>
    item ? (
      <animated.div style={styles} className={className}>
        {children}
      </animated.div>
    ) : null
  )
}

// Staggered children animation
export const StaggeredTransition = ({
  children,
  show = true,
  stagger = 100,
  direction = 'up',
  className = "",
  childClassName = "",
  ...props
}) => {
  const childrenArray = React.Children.toArray(children)

  return (
    <div className={className}>
      {childrenArray.map((child, index) => (
        <SlideTransition
          key={index}
          show={show}
          direction={direction}
          className={childClassName}
          delay={index * stagger}
          {...props}
        >
          {child}
        </SlideTransition>
      ))}
    </div>
  )
}

// Page transition wrapper
export const PageTransition = ({
  children,
  pathname,
  className = "",
  ...props
}) => {
  const [displayChildren, setDisplayChildren] = useState(children)

  useEffect(() => {
    setDisplayChildren(children)
  }, [children])

  return (
    <FadeTransition show={true} className={className} {...props}>
      {displayChildren}
    </FadeTransition>
  )
}

// Intersection Observer triggered animation
export const ScrollReveal = ({
  children,
  threshold = 0.1,
  triggerOnce = true,
  direction = 'up',
  distance = 30,
  delay = 0,
  className = "",
  ...props
}) => {
  const [ref, inView] = useInView({
    threshold,
    triggerOnce
  })

  return (
    <SlideTransition
      ref={ref}
      show={inView}
      direction={direction}
      distance={distance}
      delay={delay}
      className={className}
      {...props}
    >
      {children}
    </SlideTransition>
  )
}

// Morphing shape transition
export const MorphTransition = ({
  children,
  show = true,
  morphFrom = { scale: 0.8, rotate: -180 },
  morphTo = { scale: 1, rotate: 0 },
  config = SPRING_CONFIGS.bounce,
  className = "",
  ...props
}) => {
  const transitions = useTransition(show, {
    from: {
      opacity: 0,
      transform: `scale(${morphFrom.scale}) rotate(${morphFrom.rotate}deg)`
    },
    enter: {
      opacity: 1,
      transform: `scale(${morphTo.scale}) rotate(${morphTo.rotate}deg)`
    },
    leave: {
      opacity: 0,
      transform: `scale(${morphFrom.scale}) rotate(${morphFrom.rotate}deg)`
    },
    config,
    ...props
  })

  return transitions((styles, item) =>
    item ? (
      <animated.div style={styles} className={className}>
        {children}
      </animated.div>
    ) : null
  )
}

// Liquid loading animation
export const LiquidLoader = ({
  size = 40,
  color = '#3B82F6',
  speed = 1,
  className = ""
}) => {
  const [liquidLevel, setLiquidLevel] = useState(0)

  useEffect(() => {
    const interval = setInterval(() => {
      setLiquidLevel(prev => (prev + 5) % 100)
    }, 100 / speed)

    return () => clearInterval(interval)
  }, [speed])

  return (
    <div className={`relative ${className}`} style={{ width: size, height: size }}>
      <svg width={size} height={size} className="transform -rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={size / 2 - 4}
          fill="none"
          stroke="#e5e7eb"
          strokeWidth="2"
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={size / 2 - 4}
          fill="none"
          stroke={color}
          strokeWidth="3"
          strokeLinecap="round"
          strokeDasharray={`${2 * Math.PI * (size / 2 - 4)}`}
          strokeDashoffset={`${2 * Math.PI * (size / 2 - 4) * (1 - liquidLevel / 100)}`}
          className="transition-all duration-100"
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center">
        <div
          className="rounded-full transition-all duration-100"
          style={{
            width: size * 0.6,
            height: size * 0.6,
            backgroundColor: color,
            opacity: liquidLevel / 100
          }}
        />
      </div>
    </div>
  )
}

// Pulse animation component
export const PulseAnimation = ({
  children,
  intensity = 1.0,
  speed = 1.0,
  className = "",
  ...props
}) => {
  const [pulseScale, setPulseScale] = useState(1)

  useEffect(() => {
    const interval = setInterval(() => {
      const time = Date.now() * 0.001 * speed
      const scale = 1 + Math.sin(time) * 0.1 * intensity
      setPulseScale(scale)
    }, 16) // 60fps

    return () => clearInterval(interval)
  }, [intensity, speed])

  return (
    <animated.div
      className={className}
      style={{
        transform: pulseScale.to(scale => `scale(${scale})`)
      }}
      {...props}
    >
      {children}
    </animated.div>
  )
}

// Main SmoothTransition component that combines multiple animation types
const SmoothTransition = ({
  children,
  type = 'fade', // 'fade', 'slide', 'scale', 'staggered', 'scrollReveal', 'morph'
  show = true,
  className = "",
  ...props
}) => {
  const renderTransition = () => {
    switch (type) {
      case 'fade':
        return <FadeTransition show={show} className={className} {...props}>{children}</FadeTransition>
      case 'slide':
        return <SlideTransition show={show} className={className} {...props}>{children}</SlideTransition>
      case 'scale':
        return <ScaleTransition show={show} className={className} {...props}>{children}</ScaleTransition>
      case 'staggered':
        return <StaggeredTransition show={show} className={className} {...props}>{children}</StaggeredTransition>
      case 'scrollReveal':
        return <ScrollReveal className={className} {...props}>{children}</ScrollReveal>
      case 'morph':
        return <MorphTransition show={show} className={className} {...props}>{children}</MorphTransition>
      default:
        return <FadeTransition show={show} className={className} {...props}>{children}</FadeTransition>
    }
  }

  return renderTransition()
}

export default SmoothTransition