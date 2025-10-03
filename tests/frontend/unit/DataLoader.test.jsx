import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import DataLoader from '../../../src/services/DataLoader.js';

// Mock fetch for network requests
global.fetch = jest.fn();

// Mock performance API
Object.defineProperty(window, 'performance', {
  writable: true,
  value: {
    now: jest.fn(() => Date.now()),
    mark: jest.fn(),
    measure: jest.fn(),
    getEntriesByName: jest.fn(() => []),
    getEntriesByType: jest.fn(() => []),
  },
});

// Mock IntersectionObserver
global.IntersectionObserver = class IntersectionObserver {
  constructor() {}
  observe() { return null; }
  disconnect() { return null; }
  unobserve() { return null; }
};

describe('DataLoader Service - Enhanced Performance Tests', () => {
  const mockGroundwaterData = {
    type: 'FeatureCollection',
    features: [
      {
        type: 'Feature',
        id: 'TLK001',
        properties: {
          name: 'Test Taluka',
          district: 'Pune',
          groundwater_level: 15.5,
          fri_score: -0.3,
          risk_category: 'Moderate Risk'
        },
        geometry: {
          type: 'Polygon',
          coordinates: [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]
        }
      }
    ]
  };

  beforeEach(() => {
    jest.clearAllMocks();
    fetch.mockClear();
    localStorage.clear();
    sessionStorage.clear();
  });

  describe('LRU Cache Implementation', () => {
    test('implements LRU cache with 150 item capacity', async () => {
      fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Load same data multiple times
      for (let i = 0; i < 5; i++) {
        await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');
      }

      // Should only make one network request due to caching
      expect(fetch).toHaveBeenCalledTimes(1);
    });

    test('evicts least recently used items when cache exceeds capacity', async () => {
      const dataLoader = new DataLoader();

      // Mock different responses for different time ranges
      fetch.mockImplementation((url) => {
        const timeRange = url.match(/start_date=(\d{4}-\d{2}-\d{2})/)?.[1];
        return Promise.resolve({
          ok: true,
          json: async () => ({
            ...mockGroundwaterData,
            timeRange,
            cached: false
          }),
        });
      });

      // Load 160 different time ranges (exceeds 150 capacity)
      const promises = [];
      for (let i = 0; i < 160; i++) {
        const date = `2023-${String(i % 12 + 1).padStart(2, '0')}-01`;
        promises.push(dataLoader.loadGroundwaterData(date, '2023-12-31'));
      }

      await Promise.all(promises);

      // Should have made requests for all items initially
      expect(fetch).toHaveBeenCalledTimes(160);

      // Access first 10 items again (should be cached)
      for (let i = 0; i < 10; i++) {
        const date = `2023-${String(i % 12 + 1).padStart(2, '0')}-01`;
        await dataLoader.loadGroundwaterData(date, '2023-12-31');
      }

      // Should not make additional requests for cached items
      expect(fetch).toHaveBeenCalledTimes(160);
    });

    test('provides cache statistics and hit/miss ratios', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Load data multiple times
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31'); // Cache hit
      await dataLoader.loadGroundwaterData('2023-02-01', '2023-12-31'); // Cache miss

      const stats = dataLoader.getCacheStats();

      expect(stats).toHaveProperty('hitRate');
      expect(stats).toHaveProperty('missRate');
      expect(stats).toHaveProperty('totalRequests');
      expect(stats).toHaveProperty('cacheSize');
      expect(stats.hitRate).toBeGreaterThan(0);
      expect(stats.missRate).toBeGreaterThan(0);
      expect(stats.hitRate + stats.missRate).toBe(1);
    });
  });

  describe('Memory Pressure Detection', () => {
    test('automatically clears cache when memory usage exceeds 80%', async () => {
      // Mock high memory usage
      Object.defineProperty(window, 'performance', {
        writable: true,
        value: {
          memory: {
            usedJSHeapSize: 800 * 1024 * 1024, // 800MB
            totalJSHeapSize: 1000 * 1024 * 1024, // 1000MB
            jsHeapSizeLimit: 1000 * 1024 * 1024, // 1000MB
          },
          now: jest.fn(() => Date.now()),
          mark: jest.fn(),
          measure: jest.fn(),
          getEntriesByName: jest.fn(() => []),
          getEntriesByType: jest.fn(() => []),
        },
      });

      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Load data to populate cache
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      // Trigger memory pressure check
      dataLoader.checkMemoryPressure();

      // Cache should be cleared due to high memory usage
      const stats = dataLoader.getCacheStats();
      expect(stats.cacheSize).toBe(0);
    });

    test('preserves cache when memory usage is below threshold', async () => {
      // Mock normal memory usage
      Object.defineProperty(window, 'performance', {
        writable: true,
        value: {
          memory: {
            usedJSHeapSize: 400 * 1024 * 1024, // 400MB
            totalJSHeapSize: 1000 * 1024 * 1024, // 1000MB
            jsHeapSizeLimit: 1000 * 1024 * 1024, // 1000MB
          },
          now: jest.fn(() => Date.now()),
          mark: jest.fn(),
          measure: jest.fn(),
          getEntriesByName: jest.fn(() => []),
          getEntriesByType: jest.fn(() => []),
        },
      });

      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Load data to populate cache
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      // Trigger memory pressure check
      dataLoader.checkMemoryPressure();

      // Cache should be preserved
      const stats = dataLoader.getCacheStats();
      expect(stats.cacheSize).toBeGreaterThan(0);
    });
  });

  describe('Intelligent Prefetching', () => {
    test('prefetches likely-to-be-needed data based on user behavior', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Simulate user accessing sequential time periods
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');
      await dataLoader.loadGroundwaterData('2023-02-01', '2023-12-31');
      await dataLoader.loadGroundwaterData('2023-03-01', '2023-12-31');

      // Should prefetch next likely time period
      const prefetchedData = dataLoader.getPrefetchedData('2023-04-01');
      expect(prefetchedData).toBeDefined();
    });

    test('adapts prefetching based on access patterns', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Simulate user accessing monthly data consistently
      const months = ['01', '02', '03', '04', '05'];
      for (const month of months) {
        await dataLoader.loadGroundwaterData(`2023-${month}-01`, '2023-12-31');
      }

      // Should learn pattern and prefetch next month
      const nextMonth = '2023-06-01';
      const prefetchedData = dataLoader.getPrefetchedData(nextMonth);
      expect(prefetchedData).toBeDefined();
    });
  });

  describe('Batch Request Processing', () => {
    test('combines multiple requests for same time periods', async () => {
      fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Make multiple simultaneous requests for same data
      const promises = [
        dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31'),
        dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31'),
        dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31'),
      ];

      await Promise.all(promises);

      // Should only make one network request
      expect(fetch).toHaveBeenCalledTimes(1);
    });

    test('processes batch requests efficiently', async () => {
      const batchData = {
        ...mockGroundwaterData,
        features: Array.from({ length: 100 }, (_, i) => ({
          ...mockGroundwaterData.features[0],
          id: `TLK${String(i + 1).padStart(3, '0')}`,
        })),
      };

      fetch.mockResolvedValueOnce({
        ok: true,
        json: async () => batchData,
      });

      const dataLoader = new DataLoader();

      // Load large dataset
      const startTime = performance.now();
      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');
      const endTime = performance.now();

      // Should complete within reasonable time (less than 2 seconds for 100 features)
      expect(endTime - startTime).toBeLessThan(2000);
    });
  });

  describe('Error Handling and Resilience', () => {
    test('handles network failures gracefully', async () => {
      fetch.mockRejectedValueOnce(new Error('Network error'));

      const dataLoader = new DataLoader();

      const result = await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      expect(result).toBeNull();
      expect(dataLoader.getLastError()).toContain('Network error');
    });

    test('implements retry logic for transient failures', async () => {
      // Fail twice, then succeed
      fetch
        .mockRejectedValueOnce(new Error('Connection timeout'))
        .mockRejectedValueOnce(new Error('Connection timeout'))
        .mockResolvedValueOnce({
          ok: true,
          json: async () => mockGroundwaterData,
        });

      const dataLoader = new DataLoader();

      const result = await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      // Should eventually succeed after retries
      expect(result).toBeDefined();
      expect(fetch).toHaveBeenCalledTimes(3);
    });

    test('provides fallback data when primary source fails', async () => {
      fetch.mockRejectedValue(new Error('Primary source failed'));

      const dataLoader = new DataLoader();

      // Mock fallback data in localStorage
      const fallbackData = JSON.stringify(mockGroundwaterData);
      localStorage.setItem('fallback_groundwater_data', fallbackData);

      const result = await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      expect(result).toBeDefined();
      expect(result).toEqual(mockGroundwaterData);
    });
  });

  describe('Performance Monitoring Integration', () => {
    test('tracks and reports performance metrics', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      const metrics = dataLoader.getPerformanceMetrics();

      expect(metrics).toHaveProperty('averageResponseTime');
      expect(metrics).toHaveProperty('cacheHitRate');
      expect(metrics).toHaveProperty('memoryUsage');
      expect(metrics).toHaveProperty('networkRequests');
    });

    test('alerts on performance regressions', async () => {
      fetch.mockImplementation(() =>
        new Promise(resolve =>
          setTimeout(() => resolve({
            ok: true,
            json: async () => mockGroundwaterData,
          }), 1000) // Simulate slow response
        )
      );

      const dataLoader = new DataLoader();
      const alertCallback = jest.fn();

      dataLoader.onPerformanceAlert(alertCallback);

      await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      // Should trigger performance alert for slow response
      expect(alertCallback).toHaveBeenCalledWith(
        expect.objectContaining({
          type: 'slow_response',
          severity: 'warning',
        })
      );
    });
  });

  describe('Concurrent Access Handling', () => {
    test('handles concurrent requests safely', async () => {
      let requestCount = 0;
      fetch.mockImplementation(async () => {
        requestCount++;
        await new Promise(resolve => setTimeout(resolve, 100));
        return {
          ok: true,
          json: async () => ({ ...mockGroundwaterData, requestId: requestCount }),
        };
      });

      const dataLoader = new DataLoader();

      // Make 10 concurrent requests
      const promises = Array.from({ length: 10 }, () =>
        dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31')
      );

      const results = await Promise.all(promises);

      // All requests should succeed
      expect(results).toHaveLength(10);
      results.forEach(result => {
        expect(result).toBeDefined();
      });

      // Should only make one network request due to caching
      expect(fetch).toHaveBeenCalledTimes(1);
    });

    test('maintains data consistency under concurrent load', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Simulate rapid concurrent access
      const operations = [];
      for (let i = 0; i < 50; i++) {
        operations.push(
          dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31')
        );
      }

      const results = await Promise.all(operations);

      // All operations should return consistent data
      results.forEach(result => {
        expect(result).toEqual(mockGroundwaterData);
      });
    });
  });

  describe('Memory Leak Prevention', () => {
    test('properly cleans up resources', () => {
      const dataLoader = new DataLoader();

      // Load some data
      dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');

      // Clear cache and verify cleanup
      dataLoader.clearCache();

      const stats = dataLoader.getCacheStats();
      expect(stats.cacheSize).toBe(0);
      expect(stats.totalRequests).toBe(0);
    });

    test('prevents memory accumulation over time', async () => {
      fetch.mockResolvedValue({
        ok: true,
        json: async () => mockGroundwaterData,
      });

      const dataLoader = new DataLoader();

      // Load and clear data multiple times
      for (let i = 0; i < 10; i++) {
        await dataLoader.loadGroundwaterData('2023-01-01', '2023-12-31');
        dataLoader.clearCache();
      }

      const metrics = dataLoader.getPerformanceMetrics();
      expect(metrics.memoryUsage).toBeLessThan(50 * 1024 * 1024); // Less than 50MB
    });
  });
});