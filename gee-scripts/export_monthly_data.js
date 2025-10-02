/**
 * Main Export Script for Maharashtra Groundwater Monitoring System
 *
 * Coordinates monthly batch processing for all remote sensing datasets.
 * Handles taluka-level aggregation, export management, and error handling
 * for API rate limits. Orchestrates all individual dataset processors.
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import all dataset processors
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');
var grace = require('users/mgp/gee-scripts/grace_anomaly');
var chirps = require('users/mgp/gee-scripts/chirps_rainfall');
var ndvi = require('users/mgp/gee-scripts/ndvi_composites');
var smap = require('users/mgp/gee-scripts/smap_soil_moisture');
var surfaceWater = require('users/mgp/gee-scripts/surface_water');

// Configuration constants
var OUTPUT_FOLDER = 'maharashtra_monthly_exports';
var BATCH_SIZE = 500;  // Number of features per export batch
var API_DELAY_MS = 3000;  // Delay between API calls to respect rate limits
var MAX_CONCURRENT_EXPORTS = 3;  // Maximum concurrent export tasks

/**
 * Process all datasets for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.Dictionary} Processing results and metadata
 */
function processMonthlyData(year, month) {
  utils.logProcessing('Starting monthly data processing', {
    year: year,
    month: month,
    processing_timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss')
  });

  var processingResults = {};

  try {
    // Process GRACE groundwater anomalies
    utils.logProcessing('Processing GRACE data', { year: year, month: month });
    var graceData = grace.processMonthlyGRACE(year, month);
    if (graceData) {
      grace.exportMonthlyGRACE(graceData, year, month);
      processingResults.grace = {
        status: 'success',
        feature_count: graceData.size().getInfo(),
        export_filename: 'grace_anomalies_' + year + '_' + String(month).padStart(2, '0')
      };
    } else {
      processingResults.grace = { status: 'no_data' };
    }

    // Add delay between datasets to respect API limits
    ee.Number(API_DELAY_MS / 1000).evaluate(function() {
      // Process CHIRPS rainfall data
      utils.logProcessing('Processing CHIRPS rainfall data', { year: year, month: month });
      var rainfallData = chirps.processMonthlyRainfall(year, month);
      if (rainfallData) {
        chirps.exportMonthlyRainfallCSV(rainfallData, year, month);
        processingResults.chirps = {
          status: 'success',
          feature_count: rainfallData.size().getInfo(),
          export_filename: 'chirps_monthly_rainfall_' + year + '_' + String(month).padStart(2, '0')
        };
      } else {
        processingResults.chirps = { status: 'no_data' };
      }
    });

    ee.Number(API_DELAY_MS * 2 / 1000).evaluate(function() {
      // Process NDVI composites
      utils.logProcessing('Processing NDVI composite data', { year: year, month: month });
      var ndviData = ndvi.processMonthlyNDVI(year, month);
      if (ndviData) {
        ndvi.exportMonthlyNDVICSV(ndviData, year, month);
        processingResults.ndvi = {
          status: 'success',
          feature_count: ndviData.size().getInfo(),
          export_filename: 'ndvi_monthly_' + year + '_' + String(month).padStart(2, '0')
        };
      } else {
        processingResults.ndvi = { status: 'no_data' };
      }
    });

    ee.Number(API_DELAY_MS * 3 / 1000).evaluate(function() {
      // Process SMAP soil moisture
      utils.logProcessing('Processing SMAP soil moisture data', { year: year, month: month });
      var soilMoistureData = smap.processMonthlySoilMoisture(year, month);
      if (soilMoistureData) {
        smap.exportMonthlySoilMoistureCSV(soilMoistureData, year, month);
        processingResults.smap = {
          status: 'success',
          feature_count: soilMoistureData.size().getInfo(),
          export_filename: 'smap_soil_moisture_' + year + '_' + String(month).padStart(2, '0')
        };
      } else {
        processingResults.smap = { status: 'no_data' };
      }
    });

    ee.Number(API_DELAY_MS * 4 / 1000).evaluate(function() {
      // Process surface water extent
      utils.logProcessing('Processing surface water extent data', { year: year, month: month });
      var waterData = surfaceWater.processMonthlyWaterExtent(year, month);
      if (waterData) {
        surfaceWater.exportMonthlyWaterCSV(waterData, year, month);
        processingResults.surface_water = {
          status: 'success',
          feature_count: waterData.size().getInfo(),
          export_filename: 'surface_water_' + year + '_' + String(month).padStart(2, '0')
        };
      } else {
        processingResults.surface_water = { status: 'no_data' };
      }
    });

    // Create integrated dataset combining all available data
    ee.Number(API_DELAY_MS * 5 / 1000).evaluate(function() {
      createIntegratedDataset(year, month, processingResults);
    });

    return ee.Dictionary(processingResults);

  } catch (error) {
    utils.logProcessing('Error in monthly processing', {
      year: year,
      month: month,
      error: error.message
    });

    return ee.Dictionary({
      error: error.message,
      processing_timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss')
    });
  }
}

/**
 * Create integrated dataset combining all available datasets for a month
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 * @param {object} processingResults - Results from individual dataset processing
 */
function createIntegratedDataset(year, month, processingResults) {
  utils.logProcessing('Creating integrated dataset', {
    year: year,
    month: month,
    available_datasets: Object.keys(processingResults)
  });

  // This would require spatial joins between datasets
  // For now, create a metadata file documenting the integrated processing

  var integrationMetadata = {
    year: year,
    month: month,
    processing_timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss'),
    datasets_processed: processingResults,
    integration_status: 'datasets_processed_separately',
    next_steps: 'spatial_join_required_for_integrated_analysis',
    export_folders: [
      'maharashtra_grace_anomalies',
      'maharashtra_chirps_rainfall',
      'maharashtra_ndvi_composites',
      'maharashtra_smap_soil_moisture',
      'maharashtra_surface_water'
    ]
  };

  // Export integration metadata
  var metadataFeature = ee.Feature(null, integrationMetadata);
  var metadataCollection = ee.FeatureCollection([metadataFeature]);

  var filename = 'integration_metadata_' + year + '_' + String(month).padStart(2, '0');

  var exportConfig = {
    collection: metadataCollection,
    description: filename,
    folder: OUTPUT_FOLDER,
    fileFormat: 'CSV'
  };

  utils.retryTask(function() {
    Export.table.toDrive(exportConfig);
    return 'INTEGRATION_' + filename;
  }, 3, 5000);

  utils.logProcessing('Integration metadata exported', {
    filename: filename
  });
}

/**
 * Batch process multiple months with rate limiting
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessMonthlyData(startYear, endYear) {
  utils.logProcessing('Starting batch monthly processing', {
    start_year: startYear,
    end_year: endYear,
    total_months: (endYear - startYear + 1) * 12
  });

  var years = ee.List.sequence(startYear, endYear);
  var months = ee.List.sequence(1, 12);

  var yearMonths = years.map(function(year) {
    return months.map(function(month) {
      return [ee.Number(year), ee.Number(month)];
    });
  }).flatten();

  // Process months sequentially to respect API limits
  yearMonths.evaluate(function(ymList) {
    processMonthsSequentially(ymList, 0);
  });
}

/**
 * Process months sequentially with delays to respect API limits
 * @param {Array} ymList - List of [year, month] arrays
 * @param {number} index - Current index in the list
 */
function processMonthsSequentially(ymList, index) {
  if (index >= ymList.length) {
    utils.logProcessing('Batch processing completed', {
      total_months_processed: ymList.length
    });
    return;
  }

  var ym = ymList[index];
  var year = ym[0];
  var month = ym[1];

  utils.logProcessing('Processing month ' + (index + 1) + ' of ' + ymList.length, {
    year: year,
    month: month
  });

  try {
    var results = processMonthlyData(year, month);

    // Wait before processing next month
    var delayMs = API_DELAY_MS * 6;  // Longer delay between months
    ee.Number(delayMs / 1000).evaluate(function() {
      processMonthsSequentially(ymList, index + 1);
    });

  } catch (error) {
    utils.logProcessing('Error processing month, continuing with next', {
      year: year,
      month: month,
      error: error.message,
      continuing_to_index: index + 1
    });

    // Continue with next month even if current month failed
    var delayMs = API_DELAY_MS * 3;
    ee.Number(delayMs / 1000).evaluate(function() {
      processMonthsSequentially(ymList, index + 1);
    });
  }
}

/**
 * Monitor and manage export tasks
 * @param {number} maxConcurrent - Maximum number of concurrent export tasks
 * @return {ee.Dictionary} Task management status
 */
function manageExportTasks(maxConcurrent) {
  if (!maxConcurrent) {
    maxConcurrent = MAX_CONCURRENT_EXPORTS;
  }

  var tasks = ee.data.getTaskList();
  var runningTasks = tasks.filter(function(task) {
    return task.state === 'RUNNING' || task.state === 'READY';
  });

  var taskStatus = {
    total_tasks: tasks.length,
    running_tasks: runningTasks.length,
    max_concurrent: maxConcurrent,
    can_start_new: runningTasks.length < maxConcurrent,
    timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss')
  };

  utils.logProcessing('Export task status', taskStatus);

  return ee.Dictionary(taskStatus);
}

/**
 * Validate complete processing workflow
 * @param {number} year - Year to validate
 * @param {number} month - Month to validate
 * @return {ee.Dictionary} Validation results
 */
function validateMonthlyProcessing(year, month) {
  utils.logProcessing('Validating monthly processing', {
    year: year,
    month: month
  });

  var validationResults = {
    year: year,
    month: month,
    validation_timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss'),
    datasets: {}
  };

  // Check if taluka boundaries are available
  var talukas = boundaries.getTalukasWithArea(true);
  validationResults.taluka_count = talukas.size().getInfo();

  // Validate each dataset (check if data exists for the period)
  try {
    var graceValidation = grace.validateGRACEQuality(year, month);
    validationResults.datasets.grace = graceValidation;
  } catch (error) {
    validationResults.datasets.grace = { error: error.message };
  }

  // Add validation for other datasets as needed

  return ee.Dictionary(validationResults);
}

/**
 * Create comprehensive processing report
 * @param {number} startYear - Start year for report
 * @param {number} endYear - End year for report
 * @return {ee.FeatureCollection} Processing report
 */
function createProcessingReport(startYear, endYear) {
  utils.logProcessing('Creating processing report', {
    start_year: startYear,
    end_year: endYear
  });

  var reportData = {
    report_period: startYear + '-' + endYear,
    report_timestamp: ee.Date.now().format('YYYY-MM-dd HH:mm:ss'),
    system_info: {
      gee_version: 'JavaScript API',
      boundary_dataset: 'FAO/GAUL/2015/level2',
      taluka_count: boundaries.getTalukasWithArea(true).size().getInfo()
    },
    datasets: {
      grace: {
        dataset: 'NASA/GRACE/MASS_GRIDS/LAND',
        baseline: '2004-2010',
        variables: ['lwe_thickness_anomaly_mm'],
        units: 'mm'
      },
      chirps: {
        dataset: 'UCSB-CHG/CHIRPS/DAILY',
        baseline: '1981-2010',
        variables: ['precipitation_monthly_mm', 'precipitation_monthly_anomaly_mm'],
        units: 'mm'
      },
      ndvi: {
        datasets: ['MODIS/061/MOD13Q1', 'COPERNICUS/S2_SR_HARMONIZED'],
        baseline: '2000-2020',
        variables: ['NDVI_scaled', 'NDVI_anomaly'],
        units: 'unitless'
      },
      smap: {
        dataset: 'NASA_USDA/HSL/SMAP10KM_soil_moisture',
        baseline: '2015-2020',
        variables: ['surface_soil_moisture_mm', 'surface_soil_moisture_anomaly_mm'],
        units: 'mm'
      },
      surface_water: {
        dataset: 'JRC/GSW1_4/MonthlyHistory',
        baseline: '1984-2020',
        variables: ['surface_water_area_km2', 'surface_water_anomaly_km2'],
        units: 'km²'
      }
    },
    export_configuration: {
      output_folder: OUTPUT_FOLDER,
      batch_size: BATCH_SIZE,
      api_delay_ms: API_DELAY_MS,
      max_concurrent_exports: MAX_CONCURRENT_EXPORTS,
      export_formats: ['CSV', 'GeoTIFF (COG)']
    },
    processing_workflow: {
      steps: [
        'Load Maharashtra taluka boundaries (FAO/GAUL/2015)',
        'Process GRACE groundwater anomalies',
        'Process CHIRPS rainfall data',
        'Generate NDVI composites (MODIS + Sentinel-2)',
        'Process SMAP soil moisture data',
        'Process surface water extent (JRC GSW)',
        'Aggregate all data to taluka level',
        'Export results to Google Drive',
        'Generate integration metadata'
      ],
      error_handling: 'Retry logic with exponential backoff',
      rate_limiting: 'Sequential processing with API delays'
    }
  };

  var reportFeature = ee.Feature(null, reportData);
  var reportCollection = ee.FeatureCollection([reportFeature]);

  var filename = 'processing_report_' + startYear + '_' + endYear;

  var exportConfig = {
    collection: reportCollection,
    description: filename,
    folder: OUTPUT_FOLDER,
    fileFormat: 'CSV'
  };

  utils.retryTask(function() {
    Export.table.toDrive(exportConfig);
    return 'REPORT_' + filename;
  }, 3, 5000);

  utils.logProcessing('Processing report exported', {
    filename: filename
  });

  return reportCollection;
}

/**
 * Main function to run complete monthly processing workflow
 * @param {number} year - Year to process (optional, defaults to current year)
 * @param {number} month - Month to process (optional, defaults to current month)
 */
function runMonthlyProcessing(year, month) {
  // Default to current year and month if not specified
  if (!year) {
    var currentDate = ee.Date.now();
    year = currentDate.get('year');
    month = currentDate.get('month');
  }

  utils.logProcessing('=== STARTING MAHARASHTRA GROUNDWATER MONITORING PROCESSING ===', {
    year: year,
    month: month,
    processing_mode: 'monthly'
  });

  // Validate processing environment
  var validation = validateMonthlyProcessing(year, month);

  // Run main processing
  var results = processMonthlyData(year, month);

  // Create processing report
  var report = createProcessingReport(year, year);

  utils.logProcessing('=== PROCESSING COMPLETED ===', {
    year: year,
    month: month,
    results: results,
    report_available: true
  });

  return ee.Dictionary({
    status: 'completed',
    year: year,
    month: month,
    results: results,
    validation: validation,
    report: report
  });
}

/**
 * Batch process historical data for backfilling
 * @param {number} startYear - Start year for historical processing
 * @param {number} endYear - End year for historical processing
 */
function runHistoricalProcessing(startYear, endYear) {
  utils.logProcessing('=== STARTING HISTORICAL DATA PROCESSING ===', {
    start_year: startYear,
    end_year: endYear,
    processing_mode: 'historical_batch'
  });

  // Process each year sequentially
  var years = ee.List.sequence(startYear, endYear);

  years.evaluate(function(yearList) {
    processYearsSequentially(yearList, 0);
  });
}

/**
 * Process years sequentially for historical data
 * @param {Array} yearList - List of years to process
 * @param {number} index - Current index in the list
 */
function processYearsSequentially(yearList, index) {
  if (index >= yearList.length) {
    utils.logProcessing('Historical processing completed', {
      total_years_processed: yearList.length
    });

    // Create final historical report
    createProcessingReport(Math.min.apply(null, yearList), Math.max.apply(null, yearList));
    return;
  }

  var year = yearList[index];

  utils.logProcessing('Processing historical year ' + (index + 1) + ' of ' + yearList.length, {
    year: year
  });

  // Process all months for this year
  var months = ee.List.sequence(1, 12);
  var yearMonths = months.map(function(month) {
    return [ee.Number(year), ee.Number(month)];
  });

  yearMonths.evaluate(function(ymList) {
    // Process all months for this year
    ymList.forEach(function(ym) {
      var year = ym[0];
      var month = ym[1];

      try {
        processMonthlyData(year, month);
      } catch (error) {
        utils.logProcessing('Error in historical processing', {
          year: year,
          month: month,
          error: error.message
        });
      }
    });

    // Wait before processing next year
    var delayMs = API_DELAY_MS * 15;  // Longer delay between years
    ee.Number(delayMs / 1000).evaluate(function() {
      processYearsSequentially(yearList, index + 1);
    });
  });
}

// Export main functions for use in other modules or direct execution
exports.processMonthlyData = processMonthlyData;
exports.batchProcessMonthlyData = batchProcessMonthlyData;
exports.manageExportTasks = manageExportTasks;
exports.validateMonthlyProcessing = validateMonthlyProcessing;
exports.createProcessingReport = createProcessingReport;
exports.runMonthlyProcessing = runMonthlyProcessing;
exports.runHistoricalProcessing = runHistoricalProcessing;

// Example usage (uncomment to run):
// runMonthlyProcessing(2024, 1);  // Process January 2024
// runHistoricalProcessing(2020, 2023);  // Process 2020-2023 historical data