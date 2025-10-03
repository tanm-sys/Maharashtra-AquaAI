import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'

/**
 * Service Worker Manager Component
 * Handles service worker registration, updates, and offline functionality
 */
const ServiceWorkerManager = () => {
  const [registration, setRegistration] = useState(null)
  const [isOffline, setIsOffline] = useState(!navigator.onLine)
  const [cacheInfo, setCacheInfo] = useState(null)
  const [updateAvailable, setUpdateAvailable] = useState(false)

  useEffect(() => {
    registerServiceWorker()
    setupEventListeners()

    return () => {
      removeEventListeners()
    }
  }, [])

  const registerServiceWorker = async () => {
    if ('serviceWorker' in navigator) {
      try {
        const reg = await navigator.serviceWorker.register('/sw.js', {
          scope: '/'
        })

        console.log('Service Worker: Registered successfully')
        setRegistration(reg)

        // Check for updates
        reg.addEventListener('updatefound', () => {
          const newWorker = reg.installing
          if (newWorker) {
            newWorker.addEventListener('statechange', () => {
              if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
                setUpdateAvailable(true)
                toast.success('App update available! Refresh to update.')
              }
            })
          }
        })

        // Handle controller change (new SW activated)
        navigator.serviceWorker.addEventListener('controllerchange', () => {
          console.log('Service Worker: New version activated')
          toast.success('App updated successfully!')
          window.location.reload()
        })

        // Get cache info periodically
        setInterval(() => {
          getCacheInfo(reg)
        }, 30000) // Every 30 seconds

      } catch (error) {
        console.error('Service Worker: Registration failed:', error)
        toast.error('Failed to enable offline support')
      }
    }
  }

  const setupEventListeners = () => {
    // Online/offline status
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    // Service worker messages
    navigator.serviceWorker?.addEventListener('message', handleSWMessage)
  }

  const removeEventListeners = () => {
    window.removeEventListener('online', handleOnline)
    window.removeEventListener('offline', handleOffline)
    navigator.serviceWorker?.removeEventListener('message', handleSWMessage)
  }

  const handleOnline = () => {
    setIsOffline(false)
    toast.success('Back online!')

    // Trigger background sync if supported
    if ('serviceWorker' in navigator && 'sync' in window.ServiceWorkerRegistration.prototype) {
      registration?.sync.register('background-sync').catch((error) => {
        console.log('Background sync registration failed:', error)
      })
    }
  }

  const handleOffline = () => {
    setIsOffline(true)
    toast('Working offline - some features may be limited', {
      icon: '📱',
      duration: 4000
    })
  }

  const handleSWMessage = (event) => {
    console.log('Service Worker message:', event.data)

    if (event.data.type === 'BACKGROUND_SYNC_COMPLETE') {
      toast.success('Data synchronized!')
    }

    if (event.data.type === 'CACHE_INFO') {
      setCacheInfo(event.data.data)
    }
  }

  const getCacheInfo = async (reg) => {
    if (reg?.active) {
      reg.active.postMessage({ type: 'GET_CACHE_INFO' })
    }
  }

  const updateApp = () => {
    if (registration?.waiting) {
      registration.waiting.postMessage({ type: 'SKIP_WAITING' })
    }
  }

  const clearCaches = async () => {
    try {
      const cacheNames = await caches.keys()
      await Promise.all(
        cacheNames.map((cacheName) => caches.delete(cacheName))
      )

      toast.success('Cache cleared successfully')
      setCacheInfo(null)

      // Reload to get fresh data
      window.location.reload()
    } catch (error) {
      console.error('Failed to clear caches:', error)
      toast.error('Failed to clear cache')
    }
  }

  // Don't render anything - this is a utility component
  return null
}

export default ServiceWorkerManager