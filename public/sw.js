// Service Worker for Maharashtra Groundwater Monitoring System
// Provides offline caching, background sync, and performance optimizations

const CACHE_NAME = 'maharashtra-groundwater-v1.0.0'
const STATIC_CACHE = 'static-v1.0.0'
const DATA_CACHE = 'data-v1.0.0'

// Files to cache for offline functionality
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/static/js/bundle.js',
  '/static/css/main.css',
  '/manifest.json'
]

// API endpoints that should be cached
const API_CACHE_PATTERNS = [
  /\/api\/taluka/,
  /\/api\/fri/,
  /\/data\/maharashtra_talukas\.geojson$/,
  /\/data\/processed\//
]

// Install event - cache static assets
self.addEventListener('install', (event) => {
  console.log('Service Worker: Installing...')

  event.waitUntil(
    Promise.all([
      // Cache static assets
      caches.open(STATIC_CACHE).then((cache) => {
        console.log('Service Worker: Caching static assets')
        return cache.addAll(STATIC_ASSETS)
      })
    ])
  )

  // Force activation of new service worker
  self.skipWaiting()
})

// Activate event - clean up old caches
self.addEventListener('activate', (event) => {
  console.log('Service Worker: Activating...')

  event.waitUntil(
    Promise.all([
      // Clean up old caches
      caches.keys().then((cacheNames) => {
        return Promise.all(
          cacheNames.map((cacheName) => {
            if (cacheName !== STATIC_CACHE && cacheName !== DATA_CACHE && cacheName !== CACHE_NAME) {
              console.log('Service Worker: Deleting old cache:', cacheName)
              return caches.delete(cacheName)
            }
          })
        )
      }),
      // Take control of all clients
      self.clients.claim()
    ])
  )
})

// Fetch event - implement caching strategies
self.addEventListener('fetch', (event) => {
  const { request } = event
  const url = new URL(request.url)

  // Skip non-HTTP requests
  if (!request.url.startsWith('http')) return

  // Handle different types of requests
  if (isAPIRequest(request.url)) {
    event.respondWith(handleAPIRequest(request))
  } else if (isStaticAsset(request.url)) {
    event.respondWith(handleStaticAssetRequest(request))
  } else if (isDataRequest(request.url)) {
    event.respondWith(handleDataRequest(request))
  } else {
    event.respondWith(
      fetch(request).catch(() => {
        // Fallback for other requests
        return caches.match('/')
      })
    )
  }
})

// Handle API requests with network-first strategy
async function handleAPIRequest(request) {
  try {
    // Try network first
    const networkResponse = await fetch(request)

    // Cache successful responses
    if (networkResponse.ok) {
      const cache = await caches.open(DATA_CACHE)
      cache.put(request, networkResponse.clone())
    }

    return networkResponse
  } catch (error) {
    console.log('Service Worker: Network failed, trying cache for:', request.url)

    // Fallback to cache
    const cachedResponse = await caches.match(request)
    if (cachedResponse) {
      return cachedResponse
    }

    // Return error response if no cache available
    return new Response(JSON.stringify({
      error: 'Offline',
      message: 'This data is not available offline'
    }), {
      status: 503,
      headers: { 'Content-Type': 'application/json' }
    })
  }
}

// Handle static assets with cache-first strategy
async function handleStaticAssetRequest(request) {
  const cachedResponse = await caches.match(request)
  if (cachedResponse) {
    return cachedResponse
  }

  try {
    const networkResponse = await fetch(request)
    if (networkResponse.ok) {
      const cache = await caches.open(STATIC_CACHE)
      cache.put(request, networkResponse.clone())
    }
    return networkResponse
  } catch (error) {
    console.error('Service Worker: Failed to load static asset:', request.url)
    return new Response('Not Found', { status: 404 })
  }
}

// Handle data requests with stale-while-revalidate strategy
async function handleDataRequest(request) {
  const cache = await caches.open(DATA_CACHE)
  const cachedResponse = await cache.match(request)

  // Start network request (don't await)
  const networkPromise = fetch(request).then((networkResponse) => {
    if (networkResponse.ok) {
      cache.put(request, networkResponse.clone())
    }
    return networkResponse
  }).catch((error) => {
    console.log('Service Worker: Network failed for data request:', request.url)
    return null
  })

  // Return cached version immediately if available
  if (cachedResponse) {
    // Update cache in background
    networkPromise.catch(() => {}) // Suppress errors
    return cachedResponse
  }

  // No cache available, wait for network
  return networkPromise
}

// Background sync for offline actions
self.addEventListener('sync', (event) => {
  console.log('Service Worker: Background sync triggered:', event.tag)

  if (event.tag === 'background-sync') {
    event.waitUntil(handleBackgroundSync())
  }
})

// Handle background sync
async function handleBackgroundSync() {
  try {
    // Sync any pending data uploads or updates
    console.log('Service Worker: Performing background sync')

    // Notify clients that sync is complete
    const clients = await self.clients.matchAll()
    clients.forEach((client) => {
      client.postMessage({
        type: 'BACKGROUND_SYNC_COMPLETE',
        timestamp: Date.now()
      })
    })
  } catch (error) {
    console.error('Service Worker: Background sync failed:', error)
  }
}

// Push notifications for data updates
self.addEventListener('push', (event) => {
  console.log('Service Worker: Push received')

  if (!event.data) return

  try {
    const data = event.data.json()

    const options = {
      body: data.body || 'New groundwater data available',
      icon: '/icons/icon-192x192.png',
      badge: '/icons/badge-72x72.png',
      tag: data.tag || 'data-update',
      data: data.url || '/',
      actions: [
        {
          action: 'view',
          title: 'View Data',
          icon: '/icons/view-icon.png'
        },
        {
          action: 'dismiss',
          title: 'Dismiss'
        }
      ]
    }

    event.waitUntil(
      self.registration.showNotification(
        data.title || 'Maharashtra Groundwater Monitor',
        options
      )
    )
  } catch (error) {
    console.error('Service Worker: Push notification error:', error)
  }
})

// Handle notification clicks
self.addEventListener('notificationclick', (event) => {
  console.log('Service Worker: Notification clicked:', event.action)

  event.notification.close()

  if (event.action === 'view') {
    event.waitUntil(
      self.clients.openWindow(event.notification.data || '/')
    )
  }
})

// Utility functions
function isAPIRequest(url) {
  return API_CACHE_PATTERNS.some(pattern => pattern.test(url))
}

function isStaticAsset(url) {
  return url.includes('/static/') || url.includes('.js') || url.includes('.css') || url.includes('.png') || url.includes('.jpg')
}

function isDataRequest(url) {
  return url.includes('/data/') && (url.includes('.geojson') || url.includes('.tif') || url.includes('.parquet'))
}

// Handle messages from main thread
self.addEventListener('message', (event) => {
  console.log('Service Worker: Message received:', event.data)

  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting()
  }

  if (event.data && event.data.type === 'GET_CACHE_INFO') {
    event.waitUntil(
      getCacheInfo().then((info) => {
        event.source.postMessage({
          type: 'CACHE_INFO',
          data: info
        })
      })
    )
  }
})

// Get cache information for debugging
async function getCacheInfo() {
  const cacheNames = await caches.keys()
  const cacheInfo = {}

  for (const cacheName of cacheNames) {
    const cache = await caches.open(cacheName)
    const keys = await cache.keys()
    cacheInfo[cacheName] = {
      size: keys.length,
      urls: keys.map(req => req.url)
    }
  }

  return cacheInfo
}