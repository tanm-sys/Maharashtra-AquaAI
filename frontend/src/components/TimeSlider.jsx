import React, { useState, useEffect, useContext, useCallback } from 'react'
import { AppContext } from '../context/AppContext'
import { format, subMonths, startOfMonth, isBefore, isAfter } from 'date-fns'
import toast from 'react-hot-toast'

// Date range configuration
const DATE_CONFIG = {
  startDate: new Date('2019-01-01'),
  endDate: new Date(),
  currentDate: new Date()
}

// Animation speeds (milliseconds between steps)
const ANIMATION_SPEEDS = {
  slow: 1000,
  normal: 500,
  fast: 250
}

const TimeSlider = () => {
  const { currentDate, setCurrentDate, isAnalystMode } = useContext(AppContext)

  const [isPlaying, setIsPlaying] = useState(false)
  const [animationSpeed, setAnimationSpeed] = useState('normal')
  const [selectedRange, setSelectedRange] = useState({
    start: subMonths(DATE_CONFIG.currentDate, 12),
    end: DATE_CONFIG.currentDate
  })
  const [isLoading, setIsLoading] = useState(false)

  // Generate month options for the slider
  const generateMonthOptions = useCallback(() => {
    const options = []
    let current = startOfMonth(DATE_CONFIG.startDate)
    const end = startOfMonth(DATE_CONFIG.endDate)

    while (isBefore(current, end) || current.getTime() === end.getTime()) {
      options.push({
        value: current.toISOString(),
        label: format(current, 'MMM yyyy'),
        date: current
      })
      current = startOfMonth(subMonths(current, -1)) // Move to next month
    }

    return options
  }, [])

  const monthOptions = generateMonthOptions()

  // Find current date index in options
  const currentDateIndex = monthOptions.findIndex(
    option => option.date.getTime() === startOfMonth(currentDate).getTime()
  )

  // Handle play/pause
  const handlePlayPause = useCallback(async () => {
    if (isPlaying) {
      setIsPlaying(false)
      return
    }

    setIsPlaying(true)

    // Animation loop
    const animate = async () => {
      const currentIndex = monthOptions.findIndex(
        option => option.date.getTime() === startOfMonth(currentDate).getTime()
      )

      if (currentIndex < monthOptions.length - 1) {
        const nextDate = monthOptions[currentIndex + 1].date
        setCurrentDate(nextDate)

        setTimeout(() => {
          if (isPlaying) {
            animate()
          }
        }, ANIMATION_SPEEDS[animationSpeed])
      } else {
        setIsPlaying(false)
        toast.info('Reached end of available data')
      }
    }

    animate()
  }, [isPlaying, currentDate, monthOptions, animationSpeed, setCurrentDate])

  // Handle manual date change
  const handleDateChange = useCallback((event) => {
    const selectedValue = event.target.value
    const selectedOption = monthOptions.find(option => option.value === selectedValue)

    if (selectedOption) {
      setIsLoading(true)
      setCurrentDate(selectedOption.date)

      // Simulate loading delay for data
      setTimeout(() => {
        setIsLoading(false)
        toast.success(`Data loaded for ${selectedOption.label}`)
      }, 300)
    }
  }, [monthOptions, setCurrentDate])

  // Handle range selection
  const handleRangeChange = useCallback((type, date) => {
    setSelectedRange(prev => ({
      ...prev,
      [type]: date
    }))
  }, [])

  // Handle speed change
  const handleSpeedChange = useCallback((speed) => {
    setAnimationSpeed(speed)
  }, [])

  // Handle step navigation
  const handleStepNavigation = useCallback((direction) => {
    const currentIndex = monthOptions.findIndex(
      option => option.date.getTime() === startOfMonth(currentDate).getTime()
    )

    let newIndex = currentIndex
    if (direction === 'next' && currentIndex < monthOptions.length - 1) {
      newIndex = currentIndex + 1
    } else if (direction === 'prev' && currentIndex > 0) {
      newIndex = currentIndex - 1
    }

    if (newIndex !== currentIndex) {
      const newDate = monthOptions[newIndex].date
      setIsLoading(true)
      setCurrentDate(newDate)

      setTimeout(() => {
        setIsLoading(false)
        toast.success(`Data loaded for ${monthOptions[newIndex].label}`)
      }, 300)
    }
  }, [currentDate, monthOptions, setCurrentDate])

  // Auto-stop animation when reaching end
  useEffect(() => {
    const currentIndex = monthOptions.findIndex(
      option => option.date.getTime() === startOfMonth(currentDate).getTime()
    )

    if (isPlaying && currentIndex >= monthOptions.length - 1) {
      setIsPlaying(false)
    }
  }, [currentDate, isPlaying, monthOptions])

  // Cleanup animation on unmount
  useEffect(() => {
    return () => {
      setIsPlaying(false)
    }
  }, [])

  return (
    <div className="bg-white rounded-lg shadow-sm p-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Time Navigation</h3>
        <div className="text-xs text-gray-500">
          {format(currentDate, 'MMM yyyy')}
        </div>
      </div>

      {/* Main time slider */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <button
            onClick={() => handleStepNavigation('prev')}
            disabled={currentDateIndex <= 0}
            className="p-2 text-gray-400 hover:text-gray-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
          </button>

          <div className="flex-1 mx-4">
            <input
              type="range"
              min="0"
              max={monthOptions.length - 1}
              value={currentDateIndex}
              onChange={handleDateChange}
              className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer slider"
              style={{
                background: `linear-gradient(to right, #3b82f6 0%, #3b82f6 ${((currentDateIndex) / (monthOptions.length - 1)) * 100}%, #e5e7eb ${((currentDateIndex) / (monthOptions.length - 1)) * 100}%, #e5e7eb 100%)`
              }}
            />
          </div>

          <button
            onClick={() => handleStepNavigation('next')}
            disabled={currentDateIndex >= monthOptions.length - 1}
            className="p-2 text-gray-400 hover:text-gray-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
            </svg>
          </button>
        </div>

        {/* Current date display */}
        <div className="text-center">
          <div className="text-sm font-medium text-gray-900">
            {format(currentDate, 'MMMM yyyy')}
          </div>
          <div className="text-xs text-gray-500">
            {isLoading ? 'Loading data...' : 'Data loaded'}
          </div>
        </div>
      </div>

      {/* Animation controls */}
      {isAnalystMode && (
        <div className="border-t border-gray-200 pt-4 space-y-3">
          {/* Play/Pause and Speed controls */}
          <div className="flex items-center justify-between">
            <button
              onClick={handlePlayPause}
              disabled={isLoading}
              className={`flex items-center space-x-2 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
                isPlaying
                  ? 'bg-orange-100 text-orange-800 hover:bg-orange-200'
                  : 'bg-blue-100 text-blue-800 hover:bg-blue-200'
              } disabled:opacity-50 disabled:cursor-not-allowed`}
            >
              {isPlaying ? (
                <>
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zM7 8a1 1 0 012 0v4a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v4a1 1 0 102 0V8a1 1 0 00-1-1z" clipRule="evenodd" />
                  </svg>
                  <span>Pause</span>
                </>
              ) : (
                <>
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM9.555 7.168A1 1 0 008 8v4a1 1 0 001.555.832l3-2a1 1 0 000-1.664l-3-2z" clipRule="evenodd" />
                  </svg>
                  <span>Play</span>
                </>
              )}
            </button>

            {/* Speed controls */}
            <div className="flex items-center space-x-1">
              {['slow', 'normal', 'fast'].map((speed) => (
                <button
                  key={speed}
                  onClick={() => handleSpeedChange(speed)}
                  className={`px-2 py-1 text-xs font-medium rounded transition-colors ${
                    animationSpeed === speed
                      ? 'bg-blue-600 text-white'
                      : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                  }`}
                >
                  {speed}
                </button>
              ))}
            </div>
          </div>

          {/* Date range selector */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-gray-700">Analysis Range</label>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs text-gray-500 mb-1">Start</label>
                <input
                  type="month"
                  value={format(selectedRange.start, 'yyyy-MM')}
                  min={format(DATE_CONFIG.startDate, 'yyyy-MM')}
                  max={format(selectedRange.end, 'yyyy-MM')}
                  onChange={(e) => handleRangeChange('start', new Date(e.target.value))}
                  className="w-full text-sm border border-gray-300 rounded-md px-2 py-1 focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
              <div>
                <label className="block text-xs text-gray-500 mb-1">End</label>
                <input
                  type="month"
                  value={format(selectedRange.end, 'yyyy-MM')}
                  min={format(selectedRange.start, 'yyyy-MM')}
                  max={format(DATE_CONFIG.endDate, 'yyyy-MM')}
                  onChange={(e) => handleRangeChange('end', new Date(e.target.value))}
                  className="w-full text-sm border border-gray-300 rounded-md px-2 py-1 focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                />
              </div>
            </div>
          </div>

          {/* Quick date presets */}
          <div className="space-y-2">
            <label className="text-sm font-medium text-gray-700">Quick Select</label>
            <div className="grid grid-cols-2 gap-2">
              {[
                { label: '1 Month', months: 1 },
                { label: '3 Months', months: 3 },
                { label: '6 Months', months: 6 },
                { label: '1 Year', months: 12 }
              ].map((preset) => (
                <button
                  key={preset.label}
                  onClick={() => {
                    const endDate = new Date()
                    const startDate = subMonths(endDate, preset.months)
                    setSelectedRange({ start: startDate, end: endDate })
                    toast.info(`Range set to ${preset.label}`)
                  }}
                  className="px-3 py-1 text-xs bg-gray-100 hover:bg-gray-200 text-gray-700 rounded transition-colors"
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Data info */}
      <div className="pt-3 border-t border-gray-200">
        <div className="flex items-center justify-between text-xs text-gray-500">
          <span>
            {format(DATE_CONFIG.startDate, 'MMM yyyy')} - {format(DATE_CONFIG.endDate, 'MMM yyyy')}
          </span>
          <span>
            {monthOptions.length} time steps
          </span>
        </div>
      </div>
    </div>
  )
}

export default TimeSlider