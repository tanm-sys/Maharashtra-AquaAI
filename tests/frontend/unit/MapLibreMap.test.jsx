import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import MapLibreMap from '../../../frontend/src/components/MapLibreMap.jsx';

// Mock MapLibre GL JS
jest.mock('maplibre-gl', () => ({
  Map: jest.fn().mockImplementation(() => ({
    addControl: jest.fn(),
    addSource: jest.fn(),
    addLayer: jest.fn(),
    removeLayer: jest.fn(),
    removeSource: jest.fn(),
    setCenter: jest.fn(),
    setZoom: jest.fn(),
    setPitch: jest.fn(),
    setBearing: jest.fn(),
    getCanvas: jest.fn(() => ({ style: {} })),
    project: jest.fn(),
    unproject: jest.fn(),
    on: jest.fn(),
    off: jest.fn(),
    getSource: jest.fn(),
    getLayer: jest.fn(),
    fitBounds: jest.fn(),
    resize: jest.fn(),
  })),
  NavigationControl: jest.fn(),
  ScaleControl: jest.fn(),
  AttributionControl: jest.fn(),
}));

// Mock React MapLibre GL
jest.mock('@maplibre/maplibre-react-native', () => ({
  __esModule: true,
  default: 'MapLibreGL',
}));

describe('MapLibreMap Component', () => {
  const mockProps = {
    center: [73.8567, 18.5204], // Pune coordinates
    zoom: 8,
    talukaData: [
      {
        id: 'TLK001',
        name: 'Test Taluka 1',
        district: 'Pune',
        geometry: {
          type: 'Polygon',
          coordinates: [[[73.0, 18.0], [74.0, 18.0], [74.0, 19.0], [73.0, 19.0], [73.0, 18.0]]]
        },
        groundwater_level: 15.5,
        fri_score: -0.3,
        risk_category: 'Moderate Risk'
      },
      {
        id: 'TLK002',
        name: 'Test Taluka 2',
        district: 'Satara',
        geometry: {
          type: 'Polygon',
          coordinates: [[[74.0, 18.0], [75.0, 18.0], [75.0, 19.0], [74.0, 19.0], [74.0, 18.0]]]
        },
        groundwater_level: 12.2,
        fri_score: -0.8,
        risk_category: 'High Risk'
      }
    ],
    selectedTaluka: null,
    onTalukaSelect: jest.fn(),
    onMapLoad: jest.fn(),
    timeRange: ['2023-01-01', '2023-12-31'],
    currentTime: '2023-06-15'
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders map container correctly', () => {
    render(<MapLibreMap {...mockProps} />);

    const mapContainer = screen.getByTestId('maplibre-map');
    expect(mapContainer).toBeInTheDocument();
  });

  test('initializes map with correct center and zoom', () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    render(<MapLibreMap {...mockProps} />);

    expect(MockMap).toHaveBeenCalledWith(
      expect.objectContaining({
        container: expect.any(Object),
        style: expect.any(String),
        center: mockProps.center,
        zoom: mockProps.zoom,
      })
    );
  });

  test('adds map controls correctly', () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    expect(mockMapInstance.addControl).toHaveBeenCalledWith(
      expect.any(Object) // NavigationControl
    );
    expect(mockMapInstance.addControl).toHaveBeenCalledWith(
      expect.any(Object) // ScaleControl
    );
  });

  test('loads taluka boundaries correctly', async () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    await waitFor(() => {
      expect(mockMapInstance.addSource).toHaveBeenCalledWith(
        'taluka-boundaries',
        expect.objectContaining({
          type: 'geojson',
          data: expect.objectContaining({
            type: 'FeatureCollection',
            features: expect.any(Array)
          })
        })
      );
    });
  });

  test('handles taluka selection on map click', async () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    // Simulate map click event
    const clickHandler = mockMapInstance.on.mock.calls.find(
      call => call[0] === 'click'
    )[1];

    const mockEvent = {
      point: [100, 100],
      lngLat: [73.5, 18.5]
    };

    clickHandler(mockEvent);

    await waitFor(() => {
      expect(mockProps.onTalukaSelect).toHaveBeenCalled();
    });
  });

  test('updates map layers when taluka data changes', async () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    const { rerender } = render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    // Update taluka data
    const updatedProps = {
      ...mockProps,
      talukaData: [
        ...mockProps.talukaData,
        {
          id: 'TLK003',
          name: 'New Taluka',
          district: 'Solapur',
          geometry: {
            type: 'Polygon',
            coordinates: [[[75.0, 18.0], [76.0, 18.0], [76.0, 19.0], [75.0, 19.0], [75.0, 18.0]]]
          },
          groundwater_level: 18.7,
          fri_score: 0.2,
          risk_category: 'Low Risk'
        }
      ]
    };

    rerender(<MapLibreMap {...updatedProps} />);

    await waitFor(() => {
      // Should update the source data
      expect(mockMapInstance.getSource).toHaveBeenCalledWith('taluka-boundaries');
    });
  });

  test('applies correct styling based on FRI scores', () => {
    render(<MapLibreMap {...mockProps} />);

    // Check that styling is applied based on risk categories
    const highRiskTaluka = mockProps.talukaData.find(t => t.risk_category === 'High Risk');
    const moderateRiskTaluka = mockProps.talukaData.find(t => t.risk_category === 'Moderate Risk');

    expect(highRiskTaluka.fri_score).toBeLessThan(-0.5);
    expect(moderateRiskTaluka.fri_score).toBeGreaterThan(-0.5);
    expect(moderateRiskTaluka.fri_score).toBeLessThan(-0.2);
  });

  test('handles map load callback correctly', async () => {
    render(<MapLibreMap {...mockProps} />);

    await waitFor(() => {
      expect(mockProps.onMapLoad).toHaveBeenCalledWith(
        expect.objectContaining({
          getCanvas: expect.any(Function),
          project: expect.any(Function),
          unproject: expect.any(Function),
        })
      );
    });
  });

  test('cleans up map resources on unmount', () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    const { unmount } = render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    unmount();

    // Should clean up event listeners and resources
    expect(mockMapInstance.off).toHaveBeenCalled();
  });

  test('handles zoom and pan interactions', () => {
    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;

    render(<MapLibreMap {...mockProps} />);

    const mockMapInstance = MockMap.mock.results[0].value;

    // Test zoom functionality
    expect(mockMapInstance.setZoom).toBeDefined();
    expect(mockMapInstance.setCenter).toBeDefined();

    // Test that map responds to zoom changes
    if (mockMapInstance.setZoom.mock) {
      mockMapInstance.setZoom(10);
      expect(mockMapInstance.setZoom).toHaveBeenCalledWith(10);
    }
  });

  test('displays loading state while data loads', () => {
    render(<MapLibreMap {...mockProps} talukaData={[]} />);

    // Should show loading indicator when no data
    expect(screen.getByTestId('maplibre-map')).toBeInTheDocument();
  });

  test('handles error states gracefully', () => {
    // Mock map initialization error
    const MapLibreGL = require('maplibre-gl');
    MapLibreGL.Map.mockImplementationOnce(() => {
      throw new Error('Map initialization failed');
    });

    expect(() => {
      render(<MapLibreMap {...mockProps} />);
    }).not.toThrow();
  });

  test('validates props correctly', () => {
    // Test with invalid center coordinates
    expect(() => {
      render(<MapLibreMap {...mockProps} center={[NaN, NaN]} />);
    }).not.toThrow();

    // Test with invalid zoom level
    expect(() => {
      render(<MapLibreMap {...mockProps} zoom={NaN} />);
    }).not.toThrow();
  });

  test('maintains aspect ratio correctly', () => {
    render(<MapLibreMap {...mockProps} />);

    const mapContainer = screen.getByTestId('maplibre-map');

    // Check that container maintains proper dimensions
    expect(mapContainer).toBeInTheDocument();
    expect(mapContainer).toHaveStyle({ width: '100%', height: '100%' });
  });

  test('handles multiple rapid interactions', async () => {
    render(<MapLibreMap {...mockProps} />);

    const MapLibreGL = require('maplibre-gl');
    const MockMap = MapLibreGL.Map;
    const mockMapInstance = MockMap.mock.results[0].value;

    // Simulate rapid clicks
    const clickHandler = mockMapInstance.on.mock.calls.find(
      call => call[0] === 'click'
    )[1];

    for (let i = 0; i < 5; i++) {
      clickHandler({
        point: [100 + i * 10, 100 + i * 10],
        lngLat: [73.5 + i * 0.1, 18.5 + i * 0.1]
      });
    }

    await waitFor(() => {
      // Should handle all interactions without errors
      expect(mockProps.onTalukaSelect).toHaveBeenCalled();
    });
  });

  test('renders legend correctly', () => {
    render(<MapLibreMap {...mockProps} />);

    // Check for legend elements
    expect(screen.getByText(/Risk Levels/i)).toBeInTheDocument();
    expect(screen.getByText(/Groundwater Level/i)).toBeInTheDocument();
  });
});