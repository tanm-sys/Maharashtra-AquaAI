import React, { useRef, useEffect, useState, useCallback } from 'react'
import { useSpring, animated, useScroll } from '@react-spring/web'
import { useInView } from 'react-intersection-observer'

// Parallax layer component
export const ParallaxLayer = ({
  children,
  speed = 0.5,
  offset = 0,
  className = "",
  style = {},
  ...props
}) => {
  const [scrollY, setScrollY] = useState(0)

  useEffect(() => {
    const handleScroll = () => setScrollY(window.scrollY)
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  const y = -(scrollY * speed) + offset

  return (
    <animated.div
      className={className}
      style={{
        transform: y.to(y => `translateY(${y}px)`),
        ...style
      }}
      {...props}
    >
      {children}
    </animated.div>
  )
}

// Floating elements with physics-based animation
export const FloatingElement = ({
  children,
  amplitude = 10,
  frequency = 1,
  delay = 0,
  className = "",
  ...props
}) => {
  const [time, setTime] = useState(0)

  useEffect(() => {
    const startTime = Date.now() + delay
    const animate = () => {
      const elapsed = (Date.now() - startTime) * 0.001
      setTime(elapsed * frequency)
      requestAnimationFrame(animate)
    }
    animate()
  }, [frequency, delay])

  const floatY = Math.sin(time) * amplitude
  const floatX = Math.cos(time * 0.7) * amplitude * 0.3
  const rotate = Math.sin(time * 0.5) * 2

  return (
    <animated.div
      className={className}
      style={{
        transform: [
          floatY.to(y => `translateY(${y}px)`),
          floatX.to(x => `translateX(${x}px)`),
          rotate.to(r => `rotate(${r}deg)`)
        ].reduce((acc, transform) => ({ ...acc, transform }), {})
      }}
      {...props}
    >
      {children}
    </animated.div>
  )
}

// Scroll-triggered parallax section
export const ParallaxSection = ({
  children,
  speed = 0.5,
  className = "",
  containerClassName = "",
  threshold = 0.1,
  ...props
}) => {
  const [ref, inView] = useInView({ threshold })
  const [scrollY, setScrollY] = useState(0)

  useEffect(() => {
    if (!inView) return

    const handleScroll = () => setScrollY(window.scrollY)
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [inView])

  const y = scrollY * speed

  return (
    <div ref={ref} className={containerClassName}>
      <animated.div
        className={className}
        style={{
          transform: y.to(y => `translateY(${y}px)`)
        }}
        {...props}
      >
        {children}
      </animated.div>
    </div>
  )
}

// Multi-layer parallax background
export const ParallaxBackground = ({
  layers = [],
  className = "",
  ...props
}) => {
  const [scrollY, setScrollY] = useState(0)

  useEffect(() => {
    const handleScroll = () => setScrollY(window.scrollY)
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  return (
    <div className={`relative overflow-hidden ${className}`} {...props}>
      {layers.map((layer, index) => (
        <animated.div
          key={index}
          className="absolute inset-0"
          style={{
            transform: scrollY.to(y => `translateY(${y * layer.speed}px)`),
            zIndex: layer.zIndex || index
          }}
        >
          {layer.content}
        </animated.div>
      ))}
    </div>
  )
}

// Smooth scroll container with momentum
export const SmoothScrollContainer = ({
  children,
  damping = 0.1,
  className = "",
  ...props
}) => {
  const containerRef = useRef()
  const [scrollY, setScrollY] = useState(0)
  const [targetScrollY, setTargetScrollY] = useState(0)

  useEffect(() => {
    const handleScroll = (e) => {
      setTargetScrollY(e.target.scrollTop)
    }

    const container = containerRef.current
    if (container) {
      container.addEventListener('scroll', handleScroll, { passive: true })
      return () => container.removeEventListener('scroll', handleScroll)
    }
  }, [])

  useEffect(() => {
    const animate = () => {
      setScrollY(prev => {
        const diff = targetScrollY - prev
        return prev + diff * damping
      })
      requestAnimationFrame(animate)
    }
    animate()
  }, [targetScrollY, damping])

  return (
    <div ref={containerRef} className={`overflow-auto ${className}`} {...props}>
      <animated.div style={{ transform: scrollY.to(y => `translateY(-${y}px)`) }}>
        {children}
      </animated.div>
    </div>
  )
}

// Parallax text with individual character animation
export const ParallaxText = ({
  children,
  stagger = 50,
  speed = 0.3,
  className = "",
  childClassName = "",
  ...props
}) => {
  const [scrollY, setScrollY] = useState(0)
  const textArray = children.split('')

  useEffect(() => {
    const handleScroll = () => setScrollY(window.scrollY)
    window.addEventListener('scroll', handleScroll, { passive: true })
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  return (
    <div className={className} {...props}>
      {textArray.map((char, index) => (
        <animated.span
          key={index}
          className={childClassName}
          style={{
            display: 'inline-block',
            transform: scrollY.to(y => `translateY(${y * speed + index * stagger}px)`)
          }}
        >
          {char === ' ' ? '\u00A0' : char}
        </animated.span>
      ))}
    </div>
  )
}

// Mouse-following parallax element
export const MouseParallax = ({
  children,
  sensitivity = 0.1,
  className = "",
  ...props
}) => {
  const [mousePosition, setMousePosition] = useState({ x: 0, y: 0 })
  const elementRef = useRef()

  const handleMouseMove = useCallback((e) => {
    if (elementRef.current) {
      const rect = elementRef.current.getBoundingClientRect()
      const centerX = rect.left + rect.width / 2
      const centerY = rect.top + rect.height / 2

      setMousePosition({
        x: (e.clientX - centerX) * sensitivity,
        y: (e.clientY - centerY) * sensitivity
      })
    }
  }, [sensitivity])

  useEffect(() => {
    window.addEventListener('mousemove', handleMouseMove, { passive: true })
    return () => window.removeEventListener('mousemove', handleMouseMove)
  }, [handleMouseMove])

  return (
    <animated.div
      ref={elementRef}
      className={className}
      style={{
        transform: mousePosition.x.to(x =>
          mousePosition.y.to(y => `translate(${x}px, ${y}px)`)
        )
      }}
      {...props}
    >
      {children}
    </animated.div>
  )
}

// Inertia scroll with spring physics
export const InertiaScroll = ({
  children,
  tension = 100,
  friction = 20,
  className = "",
  ...props
}) => {
  const [scrollY, setScrollY] = useState(0)
  const [velocity, setVelocity] = useState(0)
  const lastScrollY = useRef(0)
  const animationFrame = useRef()

  const { animatedScrollY } = useSpring({
    animatedScrollY: scrollY,
    config: { tension, friction }
  })

  useEffect(() => {
    const handleScroll = (e) => {
      const currentScrollY = e.target.scrollTop
      const deltaY = currentScrollY - lastScrollY.current

      setVelocity(deltaY)
      setScrollY(currentScrollY)
      lastScrollY.current = currentScrollY
    }

    const container = props.containerRef?.current || window
    container.addEventListener('scroll', handleScroll, { passive: true })

    return () => container.removeEventListener('scroll', handleScroll)
  }, [props.containerRef])

  return (
    <animated.div
      className={className}
      style={{
        transform: animatedScrollY.to(y => `translateY(-${y}px)`)
      }}
      {...props}
    >
      {children}
    </animated.div>
  )
}

// Main ParallaxContainer component
const ParallaxContainer = ({
  children,
  type = 'basic', // 'basic', 'multiLayer', 'mouseFollow', 'inertia'
  speed = 0.5,
  className = "",
  ...props
}) => {
  const renderParallax = () => {
    switch (type) {
      case 'multiLayer':
        return <ParallaxBackground className={className} {...props}>{children}</ParallaxBackground>
      case 'mouseFollow':
        return <MouseParallax className={className} {...props}>{children}</MouseParallax>
      case 'inertia':
        return <InertiaScroll className={className} {...props}>{children}</InertiaScroll>
      case 'basic':
      default:
        return <ParallaxLayer speed={speed} className={className} {...props}>{children}</ParallaxLayer>
    }
  }

  return renderParallax()
}

export default ParallaxContainer