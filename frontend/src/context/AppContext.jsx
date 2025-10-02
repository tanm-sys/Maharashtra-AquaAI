import { createContext } from 'react'

// Create the context
export const AppContext = createContext({
  // Mode and UI state
  mode: 'public',
  isAnalystMode: false,

  // Map and selection state
  selectedTaluka: null,
  setSelectedTaluka: () => {},

  // Time state
  currentDate: new Date(),
  setCurrentDate: () => {},

  // Layer visibility state
  visibleLayers: {
    fri: true,
    ndvi: false,
    rainfall: false,
    groundwater: false,
  },
  setVisibleLayers: () => {},

  // Map style state
  mapStyle: 'satellite',
  setMapStyle: () => {},
})

// Context provider component (will be used in App.jsx)
export const AppProvider = ({ children, value }) => {
  return (
    <AppContext.Provider value={value}>
      {children}
    </AppContext.Provider>
  )
}