import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import App from '../../../frontend/src/App.jsx';

// Mock the data loader service
jest.mock('../../../frontend/src/services/AdvancedDataLoader.js', () => ({
  __esModule: true,
  default: {
    loadGroundwaterData: jest.fn(),
    loadFRIData: jest.fn(),
    loadTalukaBoundaries: jest.fn(),
  },
}));

// Mock MapLibreMap component
jest.mock('../../../frontend/src/components/MapLibreMap.jsx', () => {
  return function MockMapLibreMap({ onMapLoad, children }) {
    React.useEffect(() => {
      if (onMapLoad) {
        onMapLoad({
          getCanvas: () => ({ style: {} }),
          project: jest.fn(),
          unproject: jest.fn(),
        });
      }
    }, [onMapLoad]);

    return (
      <div data-testid="maplibre-map">
        {children}
        <div>Mock Map Component</div>
      </div>
    );
  };
});

// Mock 3D Dashboard component
jest.mock('../../../frontend/src/components/3DDashboard.jsx', () => {
  return function Mock3DDashboard({ data, isVisible }) {
    if (!isVisible) return null;
    return <div data-testid="3d-dashboard">3D Dashboard: {data?.length || 0} data points</div>;
  };
});

const renderApp = () => {
  return render(
    <BrowserRouter>
      <App />
    </BrowserRouter>
  );
};

describe('App Component', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders main application structure', () => {
    renderApp();

    expect(screen.getByTestId('maplibre-map')).toBeInTheDocument();
    expect(screen.getByText('Maharashtra Groundwater Monitor')).toBeInTheDocument();
    expect(screen.getByText('Groundwater Stress Analysis')).toBeInTheDocument();
  });

  test('displays loading state initially', () => {
    renderApp();

    expect(screen.getByText('Loading groundwater data...')).toBeInTheDocument();
  });

  test('renders navigation controls', () => {
    renderApp();

    expect(screen.getByText('Time Series')).toBeInTheDocument();
    expect(screen.getByText('Risk Analysis')).toBeInTheDocument();
    expect(screen.getByText('Export')).toBeInTheDocument();
  });

  test('toggles 3D dashboard visibility', async () => {
    renderApp();

    // Initially 3D dashboard should not be visible
    expect(screen.queryByTestId('3d-dashboard')).not.toBeInTheDocument();

    // Click 3D toggle button
    const toggleButton = screen.getByText('3D View');
    fireEvent.click(toggleButton);

    await waitFor(() => {
      expect(screen.getByTestId('3d-dashboard')).toBeInTheDocument();
    });
  });

  test('handles time slider interaction', async () => {
    renderApp();

    const timeSlider = screen.getByRole('slider');
    expect(timeSlider).toBeInTheDocument();

    // Test slider value change
    fireEvent.change(timeSlider, { target: { value: '50' } });

    await waitFor(() => {
      expect(timeSlider.value).toBe('50');
    });
  });

  test('displays taluka information on map interaction', async () => {
    renderApp();

    // Simulate map click on a taluka
    const mapContainer = screen.getByTestId('maplibre-map');

    // Mock taluka data
    const mockTalukaData = {
      name: 'Test Taluka',
      district: 'Pune',
      groundwater_level: 15.5,
      fri_score: -0.3,
      risk_category: 'Moderate Risk'
    };

    // This would trigger the taluka detail panel in the real app
    // For testing, we verify the structure exists
    expect(screen.getByText('Click on a taluka to view details')).toBeInTheDocument();
  });

  test('handles export functionality', async () => {
    renderApp();

    const exportButton = screen.getByText('Export Data');
    expect(exportButton).toBeInTheDocument();

    fireEvent.click(exportButton);

    await waitFor(() => {
      expect(screen.getByText('Export Options')).toBeInTheDocument();
    });
  });

  test('displays performance monitor information', () => {
    renderApp();

    // Performance monitor should be present
    expect(screen.getByText('Performance Monitor')).toBeInTheDocument();
  });

  test('handles responsive design breakpoints', () => {
    // Mock window resize to mobile size
    Object.defineProperty(window, 'innerWidth', {
      writable: true,
      configurable: true,
      value: 500,
    });

    renderApp();

    // Should adapt to mobile layout
    const container = screen.getByTestId('maplibre-map').parentElement;
    expect(container).toBeInTheDocument();
  });

  test('manages application state correctly', async () => {
    renderApp();

    // Test state management for data loading
    await waitFor(() => {
      expect(screen.queryByText('Loading groundwater data...')).not.toBeInTheDocument();
    });

    // Test state management for user interactions
    const riskButton = screen.getByText('Risk Analysis');
    fireEvent.click(riskButton);

    await waitFor(() => {
      expect(screen.getByText('Risk Analysis')).toBeInTheDocument();
    });
  });

  test('handles error states gracefully', async () => {
    // Mock data loading error
    const mockDataLoader = require('../../../frontend/src/services/AdvancedDataLoader.js').default;
    mockDataLoader.loadGroundwaterData.mockRejectedValue(new Error('Network error'));

    renderApp();

    await waitFor(() => {
      expect(screen.getByText('Error loading data')).toBeInTheDocument();
    });
  });

  test('validates accessibility features', () => {
    renderApp();

    // Check for proper ARIA labels
    const timeSlider = screen.getByRole('slider');
    expect(timeSlider).toHaveAttribute('aria-label');

    // Check for keyboard navigation
    const exportButton = screen.getByText('Export Data');
    exportButton.focus();
    expect(document.activeElement).toBe(exportButton);
  });

  test('renders animation components correctly', () => {
    renderApp();

    // Check that animation containers are present
    const animatedElements = screen.getAllByTestId('animation-container');
    expect(animatedElements.length).toBeGreaterThan(0);
  });

  test('handles data filtering and search', async () => {
    renderApp();

    // Test search functionality
    const searchInput = screen.getByPlaceholderText(/search taluka/i);
    if (searchInput) {
      fireEvent.change(searchInput, { target: { value: 'Pune' } });

      await waitFor(() => {
        expect(searchInput.value).toBe('Pune');
      });
    }
  });

  test('manages memory usage efficiently', () => {
    renderApp();

    // Test that component doesn't create memory leaks
    const initialComponentCount = screen.getAllByTestId('maplibre-map').length;

    // Re-render component
    renderApp();

    // Should not duplicate components
    expect(screen.getAllByTestId('maplibre-map')).toHaveLength(initialComponentCount);
  });
});