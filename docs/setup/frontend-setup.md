# React Frontend Development Setup Guide

This comprehensive guide covers setting up the React frontend development environment for the Maharashtra Groundwater Monitoring System, including Node.js setup, dependency management, and development tools configuration.

## Prerequisites

- **Node.js** >= 18.0.0, < 20.0.0 (recommended: 18.17.0 LTS)
- **npm** >= 9.0.0 (comes with Node.js)
- **Git** for version control
- **Modern web browser** (Chrome, Firefox, Safari, Edge)

## Step 1: Node.js Installation

### 1.1 Verify Node.js Installation

```bash
# Check Node.js version
node --version
# Should output: v18.0.0 or higher

# Check npm version
npm --version
# Should output: 9.0.0 or higher
```

### 1.2 Install Node.js (if not installed)

**Option 1: Official Installer (Recommended)**

**Ubuntu/Debian:**
```bash
# Using NodeSource repository
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt-get install -y nodejs
```

**macOS (with Homebrew):**
```bash
brew install node@18
```

**Windows:**
- Download from: https://nodejs.org/
- Use LTS version 18.x

**Option 2: Node Version Manager (nvm)**

```bash
# Install nvm
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash

# Restart terminal or run:
source ~/.bashrc

# Install and use Node.js 18
nvm install 18
nvm use 18
nvm alias default 18
```

## Step 2: Project Setup

### 2.1 Navigate to Frontend Directory

```bash
# Navigate to project root
cd maharashtra-groundwater-monitor

# Navigate to frontend directory
cd frontend

# Verify package.json exists
ls -la package.json
```

### 2.2 Install Dependencies

```bash
# Install all dependencies
npm install

# If you encounter permission issues
npm install --no-optional

# Or use yarn (if preferred)
yarn install
```

### 2.3 Verify Installation

```bash
# Check installed packages
npm list --depth=0

# Should show all dependencies from package.json
# Key packages: react, maplibre-gl, chart.js, etc.
```

## Step 3: Development Environment

### 3.1 Start Development Server

```bash
# Start development server
npm run dev

# Alternative using yarn
yarn dev

# Should output something like:
# ➜  Local:   http://localhost:5173/
# ➜  Network:   http://192.168.1.100:5173/
```

### 3.2 Access Development Environment

1. **Open Browser**: Navigate to http://localhost:5173/
2. **Verify Installation**: Should see the Maharashtra Groundwater Monitor interface
3. **Check Console**: Open DevTools (F12) to verify no errors

### 3.3 Development Workflow

```bash
# Terminal 1: Frontend development
npm run dev

# Terminal 2: Backend API (if running)
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Terminal 3: Data processing (if needed)
python python-pipeline/src/core/pipeline.py
```

## Step 4: Code Quality Tools

### 4.1 Linting and Formatting

```bash
# Run ESLint
npm run lint

# Fix linting issues automatically
npm run lint:fix

# Type checking (if using TypeScript)
npm run type-check
```

### 4.2 Code Formatting

```bash
# Format code with Prettier
npx prettier --write "src/**/*.{js,jsx,ts,tsx,json,css,md}"

# Check formatting
npx prettier --check "src/**/*.{js,jsx,ts,tsx,json,css,md}"
```

## Step 5: Testing Setup

### 5.1 Run Test Suite

```bash
# Run all tests
npm test

# Run tests in watch mode
npm run test:watch

# Run tests with UI
npm run test:ui

# Run specific test file
npx vitest src/components/MapLibreMap.test.jsx
```

### 5.2 Test Configuration

The project uses Vitest for testing. Configuration in `vitest.config.js`:

```javascript
// vitest.config.js
import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.js'],
  },
})
```

## Step 6: Build and Preview

### 6.1 Production Build

```bash
# Create production build
npm run build

# Preview production build locally
npm run preview

# Build output will be in frontend/dist/
```

### 6.2 Build Optimization

```bash
# Analyze bundle size
npx vite-bundle-analyzer

# Build with source maps for debugging
npm run build -- --sourcemap

# Build with specific configuration
NODE_ENV=production npm run build
```

## Step 7: IDE Configuration

### 7.1 VS Code Setup

1. **Install Extensions**
   - ES7+ React/Redux/React-Native snippets
   - Prettier - Code formatter
   - ESLint
   - Tailwind CSS IntelliSense (if using Tailwind)

2. **Configuration Files**

```json
// .vscode/settings.json
{
  "editor.formatOnSave": true,
  "editor.defaultFormatter": "esbenp.prettier-vscode",
  "editor.codeActionsOnSave": {
    "source.fixAll.eslint": true
  },
  "emmet.includeLanguages": {
    "javascript": "javascriptreact",
    "typescript": "typescriptreact"
  },
  "files.associations": {
    "*.jsx": "javascriptreact",
    "*.js": "javascript"
  }
}
```

```json
// .vscode/launch.json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug Vite App",
      "type": "node",
      "request": "launch",
      "program": "${workspaceFolder}/node_modules/.bin/vite",
      "args": ["--host", "0.0.0.0"],
      "cwd": "${workspaceFolder}",
      "console": "integratedTerminal"
    }
  ]
}
```

### 7.2 WebStorm/PyCharm Setup

1. **Configure Project**
   - File → Settings → Languages & Frameworks → Node.js
   - Set Node.js interpreter to project node_modules/.bin/node

2. **Enable Coding Assistance**
   - Enable JSX/React support
   - Configure ESLint and Prettier
   - Set up live templates for React components

## Step 8: Environment Configuration

### 8.1 Environment Variables

Create `.env` file in frontend directory:

```env
# Development Environment
VITE_APP_TITLE=Maharashtra Groundwater Monitor
VITE_API_BASE_URL=http://localhost:8000
VITE_DEBUG=true

# Map Configuration
VITE_MAP_DEFAULT_CENTER=[76.0,18.5]
VITE_MAP_DEFAULT_ZOOM=7
VITE_MAP_STYLE=satellite

# Feature Flags
VITE_ENABLE_SHAP_ANALYSIS=true
VITE_ENABLE_ADVANCED_CHARTS=true
VITE_ENABLE_OFFLINE_MODE=true

# Performance
VITE_CACHE_DURATION=1800000
VITE_MAX_RETRIES=3
```

### 8.2 Environment-Specific Configuration

```javascript
// src/config/environment.js
export const config = {
  development: {
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
    debug: import.meta.env.VITE_DEBUG === 'true',
    logLevel: 'debug'
  },
  production: {
    apiBaseUrl: import.meta.env.VITE_API_BASE_URL || '/api',
    debug: false,
    logLevel: 'error'
  }
}

export const currentConfig = config[import.meta.env.MODE] || config.development
```

## Step 9: Component Development

### 9.1 Component Structure

```
src/
├── components/
│   ├── ui/           # Reusable UI components
│   ├── charts/       # Chart components
│   ├── map/          # Map-related components
│   ├── layout/       # Layout components
│   └── forms/        # Form components
├── hooks/            # Custom React hooks
├── services/         # API services
├── utils/            # Utility functions
├── styles/           # CSS styles
└── types/            # TypeScript definitions
```

### 9.2 Creating New Components

```bash
# Generate component structure
mkdir -p src/components/new-feature
touch src/components/new-feature/index.jsx
touch src/components/new-feature/NewFeature.jsx
touch src/components/new-feature/NewFeature.test.jsx
touch src/components/new-feature/README.md
```

### 9.3 Component Template

```jsx
// src/components/new-feature/NewFeature.jsx
import React from 'react'
import PropTypes from 'prop-types'
import styles from './NewFeature.module.css'

/**
 * NewFeature component description
 * @param {Object} props - Component props
 * @param {string} props.title - Component title
 * @param {Function} props.onAction - Action callback
 */
export const NewFeature = ({ title, onAction, ...props }) => {
  return (
    <div className={styles.container} {...props}>
      <h2 className={styles.title}>{title}</h2>
      <button
        className={styles.button}
        onClick={onAction}
        type="button"
      >
        Action
      </button>
    </div>
  )
}

NewFeature.propTypes = {
  title: PropTypes.string.isRequired,
  onAction: PropTypes.func.isRequired
}

NewFeature.defaultProps = {
  title: 'New Feature'
}

export default NewFeature
```

## Step 10: State Management

### 10.1 Zustand Store Setup

```javascript
// src/stores/appStore.js
import { create } from 'zustand'
import { devtools, persist } from 'zustand/middleware'

export const useAppStore = create(
  devtools(
    persist(
      (set, get) => ({
        // State
        mapData: null,
        selectedDistrict: null,
        timeRange: null,

        // Actions
        setMapData: (data) => set({ mapData: data }),
        setSelectedDistrict: (district) => set({ selectedDistrict: district }),
        setTimeRange: (range) => set({ timeRange: range }),

        // Computed values
        getFilteredData: () => {
          const { mapData, selectedDistrict, timeRange } = get()
          // Filter logic here
          return filteredData
        }
      }),
      {
        name: 'maharashtra-monitor-storage',
        partialize: (state) => ({
          selectedDistrict: state.selectedDistrict,
          timeRange: state.timeRange
        })
      }
    ),
    { name: 'AppStore' }
  )
)
```

### 10.2 Custom Hooks

```javascript
// src/hooks/useMapData.js
import { useState, useEffect } from 'react'
import { useAppStore } from '../stores/appStore'

export const useMapData = (district = null) => {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const { mapData, setMapData } = useAppStore()

  const fetchData = async (districtFilter) => {
    setLoading(true)
    setError(null)

    try {
      const response = await fetch(`/api/map-data?district=${districtFilter}`)
      const data = await response.json()
      setMapData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData(district)
  }, [district])

  return { data: mapData, loading, error, refetch: () => fetchData(district) }
}
```

## Step 11: API Integration

### 11.1 API Service Setup

```javascript
// src/services/api.js
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

class ApiService {
  constructor() {
    this.baseURL = API_BASE_URL
    this.defaultHeaders = {
      'Content-Type': 'application/json'
    }
  }

  async request(endpoint, options = {}) {
    const url = `${this.baseURL}${endpoint}`
    const config = {
      headers: { ...this.defaultHeaders, ...options.headers },
      ...options
    }

    try {
      const response = await fetch(url, config)

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      return await response.json()
    } catch (error) {
      console.error('API request failed:', error)
      throw error
    }
  }

  // Groundwater data endpoints
  async getGroundwaterData(params = {}) {
    const queryString = new URLSearchParams(params).toString()
    return this.request(`/api/groundwater?${queryString}`)
  }

  async getDistrictData(districtId) {
    return this.request(`/api/districts/${districtId}`)
  }

  async getTimeSeriesData(districtId, startDate, endDate) {
    return this.request(`/api/timeseries/${districtId}`, {
      method: 'POST',
      body: JSON.stringify({ startDate, endDate })
    })
  }
}

export const apiService = new ApiService()
```

### 11.2 React Query Setup

```javascript
// src/main.jsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App.jsx'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      cacheTime: 1000 * 60 * 10, // 10 minutes
      retry: 3,
      refetchOnWindowFocus: false
    }
  }
})

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>
)
```

## Step 12: Troubleshooting

### 12.1 Common Issues

**Issue**: `npm install` fails with permission error

**Solution**:
```bash
# Use npm with --no-optional flag
npm install --no-optional

# Or use npx to avoid global installation
npx create-react-app my-app
```

**Issue**: Development server won't start

**Solution**:
```bash
# Check if port 5173 is in use
lsof -i :5173

# Kill process using the port
kill -9 <PID>

# Or use different port
npm run dev -- --port 3000
```

**Issue**: Module not found errors

**Solution**:
```bash
# Clear npm cache
npm cache clean --force

# Delete node_modules and reinstall
rm -rf node_modules package-lock.json
npm install
```

### 12.2 Performance Issues

**Issue**: Slow development server

**Solution**:
```bash
# Enable polling for file changes (useful for Docker/network drives)
npm run dev -- --force

# Use legacy OpenSSL provider (Node.js 17+)
export NODE_OPTIONS="--openssl-legacy-provider"
npm run dev
```

**Issue**: Large bundle size

**Solution**:
```bash
# Analyze bundle
npx vite-bundle-analyzer

# Use dynamic imports for route-based code splitting
const MapComponent = lazy(() => import('./components/MapLibreMap'))
```

## Step 13: Production Deployment

### 13.1 Build Optimization

```bash
# Production build with optimization
npm run build

# Preview production build
npm run preview

# Build with specific configuration
NODE_ENV=production npm run build
```

### 13.2 Docker Deployment

Create `Dockerfile.frontend`:

```dockerfile
FROM node:18-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production

COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/nginx.conf

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### 13.3 Environment Variables for Production

```env
# Production Environment Variables
VITE_APP_TITLE="Maharashtra Groundwater Monitor - Production"
VITE_API_BASE_URL=https://api.yourdomain.com
VITE_DEBUG=false
VITE_ENABLE_PWA=true
```

## Step 14: Advanced Development

### 14.1 Hot Module Replacement (HMR)

```javascript
// vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    hmr: {
      port: 5173,
    },
  },
  optimizeDeps: {
    include: ['react', 'react-dom', 'maplibre-gl']
  }
})
```

### 14.2 Progressive Web App (PWA)

```javascript
// vite.config.js (add PWA plugin)
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg}']
      }
    })
  ]
})
```

## Support

For additional help:

- **React Documentation**: https://react.dev/
- **Vite Documentation**: https://vitejs.dev/
- **MapLibre GL JS**: https://maplibre.org/maplibre-gl-js-docs/
- **Chart.js Documentation**: https://www.chartjs.org/docs/

## Next Steps

After completing React setup:

1. ✅ Proceed to [Data Setup Guide](data-setup.md)
2. 🎨 Customize UI components and styling
3. 🧪 Write tests for new components
4. 📱 Test responsive design on different devices
5. 🚀 Deploy to production environment

---

**Happy React coding!** ⚛️