import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import ServiceWorkerManager from '../../../src/components/ServiceWorkerManager.jsx';

// Mock service worker registration
const mockServiceWorker = {
  register: jest.fn(),
  addEventListener: jest.fn(),
  removeEventListener: jest.fn(),
  update: jest.fn(),
  unregister: jest.fn(),
};

Object.defineProperty(navigator, 'serviceWorker', {
  writable: true,
  value: mockServiceWorker,
});

// Mock fetch for cache operations
global.fetch = jest.fn();

// Mock caches API
Object.defineProperty(window, 'caches', {
  writable: true,
  value: {
    open: jest.fn(),
    match: jest.fn(),
    delete: jest.fn(),
    keys: jest.fn(),
  },
});

// Mock BroadcastChannel
global.BroadcastChannel = class BroadcastChannel {
  constructor() {
    this.onmessage = null;
    this.postMessage = jest.fn();
    this.close = jest.fn();
  }
};

describe('ServiceWorkerManager - Enhanced Performance Tests', () => {
  const mockProps = {
    onCacheUpdate: jest.fn(),
    onOfflineReady: jest.fn(),
    onUpdateAvailable: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();

    // Reset service worker mock
    mockServiceWorker.register.mockResolvedValue({
      installing: null,
      waiting: null,
      active: { state: 'activated' },
      addEventListener: jest.fn(),
      removeEventListener: jest.fn(),
      update: jest.fn(),
      unregister: jest.fn(),
    });

    // Reset caches mock
    window.caches.open.mockResolvedValue({
      add: jest.fn(),
      addAll: jest.fn(),
      put: jest.fn(),
      match: jest.fn(),
      delete: jest.fn(),
    });

    window.caches.match.mockResolvedValue(null);
    window.caches.keys.mockResolvedValue([]);
  });

  describe('Offline Data Caching', () => {
    test('caches static assets for offline use', async () => {
      const mockCache = {
        addAll: jest.fn().mockResolvedValue(undefined),
      };
      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(window.caches.open).toHaveBeenCalledWith('groundwater-monitor-v1');
      });

      await waitFor(() => {
        expect(mockCache.addAll).toHaveBeenCalledWith(
          expect.arrayContaining([
            expect.stringContaining('/static/'),
            expect.stringContaining('.js'),
            expect.stringContaining('.css'),
          ])
        );
      });
    });

    test('caches critical data for offline functionality', async () => {
      const mockCache = {
        put: jest.fn().mockResolvedValue(undefined),
      };
      window.caches.open.mockResolvedValue(mockCache);

      const mockGroundwaterData = {
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: { name: 'Test Taluka' },
            geometry: { type: 'Point', coordinates: [0, 0] },
          },
        ],
      };

      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockCache.put).toHaveBeenCalledWith(
          expect.stringContaining('/api/groundwater'),
          expect.any(Response)
        );
      });
    });

    test('serves cached data when offline', async () => {
      const mockCachedResponse = {
        ok: true,
        json: async () => ({ cached: true, data: 'test' }),
      };

      window.caches.match.mockResolvedValue(mockCachedResponse);

      render(<ServiceWorkerManager {...mockProps} />);

      // Simulate going offline
      Object.defineProperty(navigator, 'onLine', {
        writable: true,
        value: false,
      });

      window.dispatchEvent(new Event('offline'));

      await waitFor(() => {
        expect(window.caches.match).toHaveBeenCalled();
      });
    });
  });

  describe('Background Sync', () => {
    test('syncs data when connection is restored', async () => {
      render(<ServiceWorkerManager {...mockProps} />);

      // Simulate going offline then online
      Object.defineProperty(navigator, 'onLine', {
        writable: true,
        value: false,
      });
      window.dispatchEvent(new Event('offline'));

      await waitFor(() => {
        expect(mockProps.onOfflineReady).toHaveBeenCalled();
      });

      Object.defineProperty(navigator, 'onLine', {
        writable: true,
        value: true,
      });
      window.dispatchEvent(new Event('online'));

      await waitFor(() => {
        expect(mockServiceWorker.register).toHaveBeenCalled();
      });
    });

    test('queues data updates for background sync', async () => {
      const mockRegistration = {
        sync: {
          register: jest.fn().mockResolvedValue(undefined),
        },
      };
      mockServiceWorker.register.mockResolvedValue(mockRegistration);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockRegistration.sync.register).toHaveBeenCalledWith('background-sync');
      });
    });
  });

  describe('Push Notifications', () => {
    test('requests notification permission and subscribes to updates', async () => {
      const mockPushManager = {
        subscribe: jest.fn().mockResolvedValue({
          endpoint: 'https://example.com/push',
          getKey: jest.fn(),
        }),
      };

      const mockRegistration = {
        pushManager: mockPushManager,
        showNotification: jest.fn(),
      };

      mockServiceWorker.register.mockResolvedValue(mockRegistration);

      // Mock notification permission
      Object.defineProperty(Notification, 'requestPermission', {
        writable: true,
        value: jest.fn().mockResolvedValue('granted'),
      });

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(Notification.requestPermission).toHaveBeenCalled();
      });

      await waitFor(() => {
        expect(mockPushManager.subscribe).toHaveBeenCalled();
      });
    });

    test('handles notification permission denial gracefully', async () => {
      Object.defineProperty(Notification, 'requestPermission', {
        writable: true,
        value: jest.fn().mockResolvedValue('denied'),
      });

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(Notification.requestPermission).toHaveBeenCalled();
      });

      // Should not attempt to subscribe if permission denied
      expect(mockServiceWorker.register).toHaveBeenCalled();
    });
  });

  describe('Stale-While-Revalidate Strategy', () => {
    test('serves cached data while updating in background', async () => {
      const cachedData = { cached: true, timestamp: Date.now() - 3600000 };
      const freshData = { cached: false, timestamp: Date.now() };

      window.caches.match
        .mockResolvedValueOnce({
          ok: true,
          json: async () => cachedData,
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => freshData,
        });

      fetch.mockResolvedValue({
        ok: true,
        json: async () => freshData,
      });

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            data: cachedData,
            fromCache: true,
          })
        );
      });

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            data: freshData,
            fromCache: false,
          })
        );
      });
    });

    test('falls back to network when cache is stale', async () => {
      const staleData = { cached: true, timestamp: Date.now() - 86400000 }; // 24 hours old

      window.caches.match.mockResolvedValue({
        ok: true,
        json: async () => staleData,
      });

      fetch.mockResolvedValue({
        ok: true,
        json: async () => ({ cached: false, fresh: true }),
      });

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(fetch).toHaveBeenCalled();
      });
    });
  });

  describe('Cache Management', () => {
    test('automatically cleans up old cache versions', async () => {
      window.caches.keys.mockResolvedValue([
        'groundwater-monitor-v1',
        'groundwater-monitor-v2',
        'groundwater-monitor-v3',
      ]);

      window.caches.delete.mockResolvedValue(true);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(window.caches.delete).toHaveBeenCalledWith('groundwater-monitor-v1');
        expect(window.caches.delete).toHaveBeenCalledWith('groundwater-monitor-v2');
      });

      // Should keep current version
      expect(window.caches.delete).not.toHaveBeenCalledWith('groundwater-monitor-v3');
    });

    test('manages cache size limits', async () => {
      const mockCache = {
        keys: jest.fn().mockResolvedValue(Array.from({ length: 100 }, (_, i) => `request-${i}`)),
        delete: jest.fn().mockResolvedValue(true),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockCache.delete).toHaveBeenCalled();
      });
    });

    test('implements intelligent cache eviction policies', async () => {
      const mockCache = {
        keys: jest.fn().mockResolvedValue([
          'recent-request-1',
          'recent-request-2',
          'old-request-1',
          'old-request-2',
        ]),
        delete: jest.fn().mockResolvedValue(true),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        // Should prioritize keeping recent requests
        expect(mockCache.delete).toHaveBeenCalledWith('old-request-1');
        expect(mockCache.delete).toHaveBeenCalledWith('old-request-2');
      });
    });
  });

  describe('Error Handling and Resilience', () => {
    test('handles service worker registration failures', async () => {
      mockServiceWorker.register.mockRejectedValue(new Error('Registration failed'));

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            error: 'Registration failed',
          })
        );
      });
    });

    test('recovers from cache corruption', async () => {
      window.caches.open.mockRejectedValue(new Error('Cache corrupted'));

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(window.caches.delete).toHaveBeenCalled();
      });
    });

    test('handles network failures during cache updates', async () => {
      fetch.mockRejectedValue(new Error('Network error'));

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            error: expect.any(String),
          })
        );
      });
    });
  });

  describe('Performance Monitoring', () => {
    test('tracks cache performance metrics', async () => {
      const mockCache = {
        match: jest.fn().mockResolvedValue({
          ok: true,
          json: async () => ({ cached: true }),
        }),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            performance: expect.objectContaining({
              cacheHitRate: expect.any(Number),
              responseTime: expect.any(Number),
            }),
          })
        );
      });
    });

    test('monitors service worker update frequency', async () => {
      const mockRegistration = {
        addEventListener: jest.fn(),
        update: jest.fn().mockResolvedValue(undefined),
      };

      mockServiceWorker.register.mockResolvedValue(mockRegistration);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockRegistration.update).toHaveBeenCalled();
      });
    });
  });

  describe('Cross-tab Communication', () => {
    test('broadcasts cache updates to other tabs', async () => {
      const mockBroadcastChannel = new BroadcastChannel('cache-updates');
      const mockCache = {
        put: jest.fn().mockResolvedValue(undefined),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockBroadcastChannel.postMessage).toHaveBeenCalledWith(
          expect.objectContaining({
            type: 'CACHE_UPDATED',
          })
        );
      });

      mockBroadcastChannel.close();
    });

    test('receives cache updates from other tabs', async () => {
      const mockBroadcastChannel = new BroadcastChannel('cache-updates');

      render(<ServiceWorkerManager {...mockProps} />);

      // Simulate message from another tab
      const cacheUpdateMessage = {
        type: 'CACHE_UPDATED',
        data: { timestamp: Date.now() },
      };

      mockBroadcastChannel.onmessage({ data: cacheUpdateMessage });

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(cacheUpdateMessage);
      });

      mockBroadcastChannel.close();
    });
  });

  describe('Resource Optimization', () => {
    test('prevents duplicate service worker registrations', async () => {
      render(<ServiceWorkerManager {...mockProps} />);

      // Re-render component
      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        // Should only register once
        expect(mockServiceWorker.register).toHaveBeenCalledTimes(1);
      });
    });

    test('optimizes cache storage usage', async () => {
      const largeData = 'x'.repeat(1024 * 1024); // 1MB of data
      const mockCache = {
        put: jest.fn().mockResolvedValue(undefined),
        keys: jest.fn().mockResolvedValue([`large-data-${largeData}`]),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockCache.put).toHaveBeenCalled();
      });
    });

    test('implements lazy loading for non-critical resources', async () => {
      const mockCache = {
        addAll: jest.fn().mockResolvedValue(undefined),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        // Should prioritize critical resources
        expect(mockCache.addAll).toHaveBeenCalledWith(
          expect.arrayContaining([
            expect.stringContaining('critical'),
          ])
        );
      });
    });
  });

  describe('Security and Privacy', () => {
    test('validates cache content integrity', async () => {
      const mockCache = {
        match: jest.fn().mockResolvedValue({
          ok: true,
          json: async () => ({ data: 'test', checksum: 'invalid' }),
        }),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            integrity: 'failed',
          })
        );
      });
    });

    test('sanitizes cached data before serving', async () => {
      const maliciousData = {
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            properties: {
              name: '<script>alert("xss")</script>',
              district: 'Test',
            },
            geometry: { type: 'Point', coordinates: [0, 0] },
          },
        ],
      };

      const mockCache = {
        match: jest.fn().mockResolvedValue({
          ok: true,
          json: async () => maliciousData,
        }),
      };

      window.caches.open.mockResolvedValue(mockCache);

      render(<ServiceWorkerManager {...mockProps} />);

      await waitFor(() => {
        expect(mockProps.onCacheUpdate).toHaveBeenCalledWith(
          expect.objectContaining({
            data: expect.not.stringContaining('<script>'),
          })
        );
      });
    });
  });
});