import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import PerformanceTracker from '../../../src/services/PerformanceTracker.js';

// Mock performance API
const mockPerformance = {
  now: jest.fn(() => Date.now()),
  mark: jest.fn(),
  measure: jest.fn(),
  getEntriesByName: jest.fn(() => []),
  getEntriesByType: jest.fn(() => []),
  clearMarks: jest.fn(),
  clearMeasures: jest.fn(),
  clearResourceTimings: jest.fn(),
};

Object.defineProperty(window, 'performance', {
  writable: true,
  value: mockPerformance,
});

// Mock Web Vitals
jest.mock('web-vitals', () => ({
  getCLS: jest.fn((callback) => callback({ value: 0.1 })),
  getFID: jest.fn((callback) => callback({ value: 100 })),
  getFCP: jest.fn((callback) => callback({ value: 1.5 })),
  getLCP: jest.fn((callback) => callback({ value: 2.5 })),
  getTTFB: jest.fn((callback) => callback({ value: 100 })),
}));

describe('PerformanceTracker - Enhanced Monitoring Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    localStorage.clear();
    sessionStorage.clear();
  });

  describe('Real-time Metrics Collection', () => {
    test('collects frontend performance metrics', async () => {
      const performanceTracker = new PerformanceTracker();

      // Simulate performance measurements
      mockPerformance.getEntriesByType.mockReturnValue([
        { name: 'navigation', startTime: 0, responseEnd: 100 },
        { name: 'paint', startTime: 50 },
      ]);

      const metrics = await performanceTracker.collectMetrics();

      expect(metrics).toHaveProperty('navigationTiming');
      expect(metrics).toHaveProperty('paintTiming');
      expect(metrics).toHaveProperty('resourceTiming');
      expect(metrics).toHaveProperty('memoryUsage');
    });

    test('tracks Core Web Vitals', async () => {
      const performanceTracker = new PerformanceTracker();

      const metrics = await performanceTracker.collectWebVitals();

      expect(metrics).toHaveProperty('CLS'); // Cumulative Layout Shift
      expect(metrics).toHaveProperty('FID'); // First Input Delay
      expect(metrics).toHaveProperty('FCP'); // First Contentful Paint
      expect(metrics).toHaveProperty('LCP'); // Largest Contentful Paint
      expect(metrics).toHaveProperty('TTFB'); // Time to First Byte

      expect(metrics.CLS).toBe(0.1);
      expect(metrics.FID).toBe(100);
      expect(metrics.FCP).toBe(1.5);
      expect(metrics.LCP).toBe(2.5);
      expect(metrics.TTFB).toBe(100);
    });

    test('monitors memory usage patterns', async () => {
      const performanceTracker = new PerformanceTracker();

      // Mock memory API
      Object.defineProperty(mockPerformance, 'memory', {
        writable: true,
        value: {
          usedJSHeapSize: 50 * 1024 * 1024, // 50MB
          totalJSHeapSize: 100 * 1024 * 1024, // 100MB
          jsHeapSizeLimit: 200 * 1024 * 1024, // 200MB
        },
      });

      const metrics = await performanceTracker.collectMemoryMetrics();

      expect(metrics).toHaveProperty('usedJSHeapSize');
      expect(metrics).toHaveProperty('totalJSHeapSize');
      expect(metrics).toHaveProperty('jsHeapSizeLimit');
      expect(metrics).toHaveProperty('heapUsagePercentage');

      expect(metrics.usedJSHeapSize).toBe(50 * 1024 * 1024);
      expect(metrics.heapUsagePercentage).toBe(50); // 50% of total
    });
  });

  describe('Custom Performance Alerts', () => {
    test('alerts on performance regressions', async () => {
      const performanceTracker = new PerformanceTracker();
      const alertCallback = jest.fn();

      performanceTracker.onPerformanceAlert(alertCallback);

      // Simulate slow performance
      mockPerformance.getEntriesByName.mockReturnValue([
        { name: 'data-loading', startTime: 0, duration: 5000 }, // 5 seconds
      ]);

      await performanceTracker.trackCustomMetric('data-loading', 5000);

      expect(alertCallback).toHaveBeenCalledWith(
        expect.objectContaining({
          type: 'slow_performance',
          severity: 'warning',
          metric: 'data-loading',
          value: 5000,
          threshold: expect.any(Number),
        })
      );
    });

    test('alerts on memory pressure', async () => {
      const performanceTracker = new PerformanceTracker();
      const alertCallback = jest.fn();

      performanceTracker.onPerformanceAlert(alertCallback);

      // Simulate high memory usage
      Object.defineProperty(mockPerformance, 'memory', {
        writable: true,
        value: {
          usedJSHeapSize: 180 * 1024 * 1024, // 180MB
          totalJSHeapSize: 200 * 1024 * 1024, // 200MB
          jsHeapSizeLimit: 200 * 1024 * 1024, // 200MB
        },
      });

      await performanceTracker.checkMemoryPressure();

      expect(alertCallback).toHaveBeenCalledWith(
        expect.objectContaining({
          type: 'memory_pressure',
          severity: 'critical',
          usedMemory: 180 * 1024 * 1024,
          totalMemory: 200 * 1024 * 1024,
          percentage: 90,
        })
      );
    });

    test('alerts on network performance issues', async () => {
      const performanceTracker = new PerformanceTracker();
      const alertCallback = jest.fn();

      performanceTracker.onPerformanceAlert(alertCallback);

      // Simulate slow network requests
      const slowRequests = Array.from({ length: 5 }, (_, i) => ({
        name: `request-${i}`,
        startTime: i * 1000,
        responseEnd: (i + 1) * 1000 + 2000, // 2 second responses
      }));

      mockPerformance.getEntriesByType.mockReturnValue(slowRequests);

      await performanceTracker.analyzeNetworkPerformance();

      expect(alertCallback).toHaveBeenCalledWith(
        expect.objectContaining({
          type: 'slow_network',
          severity: 'warning',
          averageResponseTime: expect.any(Number),
          slowRequests: expect.any(Number),
        })
      );
    });
  });

  describe('Trend Analysis', () => {
    test('identifies performance patterns and trends', async () => {
      const performanceTracker = new PerformanceTracker();

      // Simulate performance data over time
      const performanceData = [
        { timestamp: Date.now() - 300000, value: 1000 }, // 5 minutes ago
        { timestamp: Date.now() - 240000, value: 1100 }, // 4 minutes ago
        { timestamp: Date.now() - 180000, value: 1050 }, // 3 minutes ago
        { timestamp: Date.now() - 120000, value: 1200 }, // 2 minutes ago
        { timestamp: Date.now() - 60000, value: 1150 },  // 1 minute ago
      ];

      performanceData.forEach(data => {
        performanceTracker.recordMetric('response-time', data.value, data.timestamp);
      });

      const trends = performanceTracker.analyzeTrends('response-time');

      expect(trends).toHaveProperty('trend');
      expect(trends).toHaveProperty('average');
      expect(trends).toHaveProperty('volatility');
      expect(trends).toHaveProperty('direction');

      expect(trends.average).toBeGreaterThan(1000);
      expect(trends.trend).toMatch(/increasing|decreasing|stable/);
    });

    test('detects performance anomalies', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record normal performance data
      for (let i = 0; i < 10; i++) {
        performanceTracker.recordMetric('response-time', 1000 + Math.random() * 200);
      }

      // Record anomalous data point
      performanceTracker.recordMetric('response-time', 5000); // 5x slower

      const anomalies = performanceTracker.detectAnomalies('response-time');

      expect(anomalies).toHaveLength(1);
      expect(anomalies[0]).toHaveProperty('value');
      expect(anomalies[0]).toHaveProperty('timestamp');
      expect(anomalies[0]).toHaveProperty('deviation');
      expect(anomalies[0].value).toBe(5000);
    });

    test('predicts future performance based on trends', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record historical data with clear trend
      const baseTime = Date.now();
      for (let i = 0; i < 20; i++) {
        const value = 1000 + i * 50; // Increasing trend
        performanceTracker.recordMetric('response-time', value, baseTime - (20 - i) * 60000);
      }

      const prediction = performanceTracker.predictPerformance('response-time', 5); // Predict 5 minutes ahead

      expect(prediction).toHaveProperty('predictedValue');
      expect(prediction).toHaveProperty('confidence');
      expect(prediction).toHaveProperty('trend');

      expect(prediction.predictedValue).toBeGreaterThan(1000);
      expect(prediction.confidence).toBeGreaterThan(0);
      expect(prediction.confidence).toBeLessThanOrEqual(1);
    });
  });

  describe('Export Capabilities', () => {
    test('exports metrics for external analysis', async () => {
      const performanceTracker = new PerformanceTracker();

      // Generate some test data
      for (let i = 0; i < 10; i++) {
        performanceTracker.recordMetric('response-time', 1000 + i * 100);
        performanceTracker.recordMetric('memory-usage', 50 * 1024 * 1024 + i * 1024 * 1024);
      }

      const exportData = performanceTracker.exportMetrics();

      expect(exportData).toHaveProperty('metadata');
      expect(exportData).toHaveProperty('metrics');
      expect(exportData).toHaveProperty('summary');
      expect(exportData).toHaveProperty('timestamp');

      expect(exportData.metrics).toHaveProperty('response-time');
      expect(exportData.metrics).toHaveProperty('memory-usage');
      expect(exportData.summary).toHaveProperty('averages');
      expect(exportData.summary).toHaveProperty('peaks');
      expect(exportData.summary).toHaveProperty('trends');
    });

    test('exports metrics in multiple formats', async () => {
      const performanceTracker = new PerformanceTracker();

      performanceTracker.recordMetric('test-metric', 1000);

      const jsonExport = performanceTracker.exportMetrics('json');
      const csvExport = performanceTracker.exportMetrics('csv');

      expect(typeof jsonExport).toBe('string');
      expect(typeof csvExport).toBe('string');

      // JSON should be parseable
      expect(() => JSON.parse(jsonExport)).not.toThrow();

      // CSV should contain headers and data
      expect(csvExport).toContain('timestamp');
      expect(csvExport).toContain('test-metric');
      expect(csvExport).toContain('1000');
    });
  });

  describe('Integration with External Systems', () => {
    test('sends metrics to external monitoring systems', async () => {
      const mockFetch = jest.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: 'success' }),
      });

      global.fetch = mockFetch;

      const performanceTracker = new PerformanceTracker({
        externalEndpoint: 'https://monitoring.example.com/metrics',
      });

      performanceTracker.recordMetric('test-metric', 1000);

      await performanceTracker.sendToExternalSystem();

      expect(mockFetch).toHaveBeenCalledWith(
        'https://monitoring.example.com/metrics',
        expect.objectContaining({
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: expect.stringContaining('test-metric'),
        })
      );
    });

    test('handles external system failures gracefully', async () => {
      global.fetch = jest.fn().mockRejectedValue(new Error('External system unavailable'));

      const performanceTracker = new PerformanceTracker({
        externalEndpoint: 'https://monitoring.example.com/metrics',
      });

      performanceTracker.recordMetric('test-metric', 1000);

      // Should not throw error
      await expect(performanceTracker.sendToExternalSystem()).resolves.not.toThrow();
    });
  });

  describe('Performance Benchmarking', () => {
    test('runs automated performance benchmarks', async () => {
      const performanceTracker = new PerformanceTracker();

      const benchmarkResults = await performanceTracker.runBenchmarks([
        'data-loading',
        'map-rendering',
        'memory-usage',
      ]);

      expect(benchmarkResults).toHaveProperty('summary');
      expect(benchmarkResults).toHaveProperty('details');
      expect(benchmarkResults).toHaveProperty('timestamp');

      expect(benchmarkResults.details).toHaveProperty('data-loading');
      expect(benchmarkResults.details).toHaveProperty('map-rendering');
      expect(benchmarkResults.details).toHaveProperty('memory-usage');
    });

    test('compares performance against baselines', async () => {
      const performanceTracker = new PerformanceTracker();

      // Set baseline metrics
      const baseline = {
        'data-loading': { average: 1000, p95: 1500 },
        'map-rendering': { average: 500, p95: 800 },
      };

      performanceTracker.setBaselines(baseline);

      // Record current metrics
      performanceTracker.recordMetric('data-loading', 1200);
      performanceTracker.recordMetric('map-rendering', 600);

      const comparison = performanceTracker.compareToBaseline();

      expect(comparison).toHaveProperty('data-loading');
      expect(comparison).toHaveProperty('map-rendering');

      expect(comparison['data-loading']).toHaveProperty('current');
      expect(comparison['data-loading']).toHaveProperty('baseline');
      expect(comparison['data-loading']).toHaveProperty('difference');
      expect(comparison['data-loading']).toHaveProperty('percentage');
    });
  });

  describe('Resource Usage Tracking', () => {
    test('monitors CPU usage patterns', async () => {
      const performanceTracker = new PerformanceTracker();

      // Mock Performance Observer for CPU measurements
      const mockObserver = {
        observe: jest.fn(),
        disconnect: jest.fn(),
      };

      global.PerformanceObserver = jest.fn().mockImplementation((callback) => {
        mockObserver.callback = callback;
        return mockObserver;
      });

      performanceTracker.startCPUTracking();

      // Simulate CPU measurements
      mockObserver.callback({
        getEntries: () => [
          { name: 'cpu-usage', startTime: 0, duration: 100 },
        ],
      });

      const cpuMetrics = performanceTracker.getCPUMetrics();

      expect(cpuMetrics).toHaveProperty('averageUsage');
      expect(cpuMetrics).toHaveProperty('peakUsage');
      expect(cpuMetrics).toHaveProperty('measurements');
    });

    test('tracks network usage and efficiency', async () => {
      const performanceTracker = new PerformanceTracker();

      // Mock network resource timings
      const networkEntries = [
        {
          name: 'https://api.example.com/data',
          startTime: 0,
          responseStart: 100,
          responseEnd: 300,
          transferSize: 1024,
          encodedBodySize: 512,
        },
      ];

      mockPerformance.getEntriesByType.mockReturnValue(networkEntries);

      const networkMetrics = performanceTracker.analyzeNetworkPerformance();

      expect(networkMetrics).toHaveProperty('totalRequests');
      expect(networkMetrics).toHaveProperty('averageResponseTime');
      expect(networkMetrics).toHaveProperty('totalTransferSize');
      expect(networkMetrics).toHaveProperty('compressionRatio');

      expect(networkMetrics.totalRequests).toBe(1);
      expect(networkMetrics.averageResponseTime).toBe(200); // 300 - 100
      expect(networkMetrics.compressionRatio).toBe(0.5); // 512/1024
    });
  });

  describe('Error Correlation', () => {
    test('correlates errors with performance metrics', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record performance degradation
      performanceTracker.recordMetric('response-time', 5000);

      // Simulate error occurrence
      const error = new Error('Network timeout');
      error.timestamp = Date.now();

      performanceTracker.recordError(error);

      const correlation = performanceTracker.correlateErrorsWithPerformance();

      expect(correlation).toHaveProperty('errorRate');
      expect(correlation).toHaveProperty('performanceImpact');
      expect(correlation).toHaveProperty('correlations');

      expect(correlation.errorRate).toBeGreaterThan(0);
      expect(correlation.performanceImpact).toBeDefined();
    });

    test('identifies performance-related error patterns', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record slow performance followed by errors
      for (let i = 0; i < 5; i++) {
        performanceTracker.recordMetric('response-time', 4000 + i * 1000);
        if (i >= 3) {
          performanceTracker.recordError(new Error(`Timeout ${i}`));
        }
      }

      const patterns = performanceTracker.identifyErrorPatterns();

      expect(patterns).toHaveProperty('performanceCorrelations');
      expect(patterns).toHaveProperty('errorSequences');
      expect(patterns).toHaveProperty('recommendations');

      expect(patterns.performanceCorrelations.length).toBeGreaterThan(0);
    });
  });

  describe('Automated Optimization Suggestions', () => {
    test('suggests optimizations based on performance data', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record inefficient performance patterns
      for (let i = 0; i < 10; i++) {
        performanceTracker.recordMetric('memory-usage', 100 * 1024 * 1024 + i * 10 * 1024 * 1024);
        performanceTracker.recordMetric('cache-miss-rate', 0.8 + i * 0.02);
      }

      const suggestions = performanceTracker.generateOptimizationSuggestions();

      expect(suggestions).toHaveProperty('highPriority');
      expect(suggestions).toHaveProperty('mediumPriority');
      expect(suggestions).toHaveProperty('lowPriority');

      expect(suggestions.highPriority.length).toBeGreaterThan(0);
      expect(suggestions.highPriority[0]).toHaveProperty('issue');
      expect(suggestions.highPriority[0]).toHaveProperty('impact');
      expect(suggestions.highPriority[0]).toHaveProperty('solution');
    });

    test('prioritizes optimization suggestions by impact', async () => {
      const performanceTracker = new PerformanceTracker();

      // Record multiple performance issues
      performanceTracker.recordMetric('memory-usage', 150 * 1024 * 1024); // High memory
      performanceTracker.recordMetric('response-time', 3000); // Slow response
      performanceTracker.recordMetric('cache-miss-rate', 0.9); // Poor caching

      const suggestions = performanceTracker.generateOptimizationSuggestions();

      // Should prioritize by potential impact
      const highPriorityIssues = suggestions.highPriority.map(s => s.issue);
      expect(highPriorityIssues.length).toBeGreaterThan(0);

      // Memory issues should be high priority
      const hasMemorySuggestion = highPriorityIssues.some(issue =>
        issue.toLowerCase().includes('memory')
      );
      expect(hasMemorySuggestion).toBe(true);
    });
  });
});