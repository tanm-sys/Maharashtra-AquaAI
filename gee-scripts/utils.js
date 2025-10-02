/**
 * Utility Functions for Maharashtra Groundwater Monitoring System
 *
 * Common functions for anomaly computation, spatial aggregation, export formatting,
 * error handling, and logging for GEE processing workflows.
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');

/**
 * Compute monthly anomalies relative to a baseline period
 * @param {ee.ImageCollection} collection - Time series data collection
 * @param {string} bandName - Name of the band to compute anomalies for
 * @param {number} startYear - Baseline start year
 * @param {number} endYear - Baseline end year
 * @param {boolean} monthly - Whether to compute monthly anomalies or annual
 * @return {ee.ImageCollection} Collection with anomaly bands
 */
function computeAnomalies(collection, bandName, startYear, endYear, monthly) {
  // Filter to baseline period
  var baselineStart = ee.Date.fromYMD(startYear, 1, 1);
  var baselineEnd = ee.Date.fromYMD(endYear, 12, 31);

  var baseline = collection.filterDate(baselineStart, baselineEnd);

  // Compute monthly or annual means for baseline
  if (monthly) {
    var months = ee.List.sequence(1, 12);

    var monthlyMeans = months.map(function(month) {
      var monthFilter = baseline.filter(ee.Filter.calendarMonth(month));

      var monthMean = monthFilter.select(bandName).mean()
        .set('month', month)
        .set('system:time_start', ee.Date.fromYMD(2000, month, 15).millis());

      return monthMean.rename([bandName + '_baseline_month_' + month]);
    });

    var baselineCollection = ee.ImageCollection.fromImages(monthlyMeans);

    // Function to compute anomaly for each image
    var computeAnomaly = function(image) {
      var imageMonth = image.date().get('month');
      var baselineMean = baselineCollection.filter(ee.Filter.eq('month', imageMonth)).first();

      var anomaly = image.select(bandName).subtract(baselineMean.select(bandName + '_baseline_month_' + imageMonth))
        .rename([bandName + '_anomaly']);

      return image.addBands(anomaly);
    };

  } else {
    // Annual baseline mean
    var baselineMean = baseline.select(bandName).mean()
      .rename([bandName + '_baseline']);

    // Function to compute annual anomaly
    var computeAnomaly = function(image) {
      var anomaly = image.select(bandName).subtract(baselineMean.select(bandName + '_baseline'))
        .rename([bandName + '_anomaly']);

      return image.addBands(anomaly);
    };
  }

  return collection.map(computeAnomaly);
}

/**
 * Perform area-weighted spatial aggregation to taluka level
 * @param {ee.Image} image - Image to aggregate
 * @param {ee.FeatureCollection} talukas - Taluka boundaries
 * @param {string} bandName - Band to aggregate
 * @param {ee.Reducer} reducer - GEE reducer to use (mean, sum, etc.)
 * @param {number} scale - Scale in meters for aggregation
 * @return {ee.FeatureCollection} Aggregated results per taluka
 */
function aggregateToTalukas(image, talukas, bandName, reducer, scale) {
  // Default reducer is mean if not specified
  if (!reducer) {
    reducer = ee.Reducer.mean();
  }

  // Default scale is 1000m if not specified
  if (!scale) {
    scale = 1000;
  }

  // Reduce image to taluka boundaries
  var aggregated = image.select(bandName).reduceRegions({
    collection: talukas,
    reducer: reducer,
    scale: scale,
    crs: 'EPSG:4326'
  });

  // Add metadata
  return aggregated.map(function(feature) {
    return feature
      .set('aggregation_date', image.date().format('YYYY-MM-dd'))
      .set('aggregation_band', bandName)
      .set('aggregation_scale', scale)
      .set('aggregation_method', reducer.getOutputs()[0]);
  });
}

/**
 * Batch export multiple images as CSV files
 * @param {ee.FeatureCollection} collection - Features to export
 * @param {string} folder - Google Drive folder name
 * @param {string} prefix - Filename prefix
 * @param {number} batchSize - Number of features per export (to avoid limits)
 */
function batchExportToCSV(collection, folder, prefix, batchSize) {
  if (!batchSize) {
    batchSize = 1000;  // Default batch size
  }

  var size = collection.size();
  var numBatches = size.divide(batchSize).ceil();

  var batches = ee.List.sequence(0, numBatches.subtract(1));

  batches.evaluate(function(batchIndices) {
    batchIndices.forEach(function(batchIndex) {
      var start = ee.Number(batchIndex).multiply(batchSize);
      var end = start.add(batchSize).min(size);

      var batch = collection.toList(batchSize, start);

      var batchCollection = ee.FeatureCollection(batch);

      var filename = prefix + '_batch_' + batchIndex;

      var exportTask = Export.table.toDrive({
        collection: batchCollection,
        description: filename,
        folder: folder,
        fileFormat: 'CSV'
      });

      exportTask.start();

      print('Started export task:', filename);
    });
  });
}

/**
 * Create standardized metadata for exports
 * @param {string} datasetName - Name of the dataset
 * @param {ee.Date} date - Processing date
 * @param {object} params - Processing parameters
 * @return {ee.Dictionary} Standardized metadata
 */
function createExportMetadata(datasetName, date, params) {
  return ee.Dictionary({
    'dataset_name': datasetName,
    'processing_date': date.format('YYYY-MM-dd HH:mm:ss'),
    'processing_timestamp': date.millis(),
    'system_version': ee.String('GEE JavaScript API'),
    'projection': 'EPSG:4326',
    'parameters': params,
    'maharashtra_groundwater_monitor_version': '1.0.0'
  });
}

/**
 * Validate data quality and coverage
 * @param {ee.Image} image - Image to validate
 * @param {ee.Geometry} roi - Region of interest
 * @param {string} bandName - Band to check
 * @return {ee.Dictionary} Quality metrics
 */
function validateDataQuality(image, roi, bandName) {
  var band = image.select(bandName);

  // Calculate basic statistics
  var stats = band.reduceRegion({
    reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true).combine(ee.Reducer.stdDev(), '', true),
    geometry: roi,
    scale: 1000,
    maxPixels: 1e9
  });

  // Calculate coverage (non-null pixels)
  var totalPixels = band.reduceRegion({
    reducer: ee.Reducer.count(),
    geometry: roi,
    scale: 1000,
    maxPixels: 1e9
  });

  var validPixels = band.mask().reduceRegion({
    reducer: ee.Reducer.sum(),
    geometry: roi,
    scale: 1000,
    maxPixels: 1e9
  });

  var coverage = ee.Number(validPixels.get(bandName + '_mask_sum'))
    .divide(ee.Number(totalPixels.get(bandName + '_count')))
    .multiply(100);

  return ee.Dictionary({
    'band_name': bandName,
    'min_value': stats.get(bandName + '_min'),
    'max_value': stats.get(bandName + '_max'),
    'mean_value': stats.get(bandName + '_mean'),
    'std_dev': stats.get(bandName + '_stdDev'),
    'coverage_percent': coverage,
    'validation_date': ee.Date.now().format('YYYY-MM-dd HH:mm:ss')
  });
}

/**
 * Retry mechanism for failed GEE tasks
 * @param {function} taskFunction - Function that starts the GEE task
 * @param {number} maxRetries - Maximum number of retry attempts
 * @param {number} delayMs - Delay between retries in milliseconds
 * @return {string} Task ID of the successful export
 */
function retryTask(taskFunction, maxRetries, delayMs) {
  if (!maxRetries) maxRetries = 3;
  if (!delayMs) delayMs = 5000;

  var attempt = 0;

  function attemptTask() {
    try {
      var taskId = taskFunction();

      // Check task status after a short delay
      var checkStatus = function() {
        var tasks = ee.data.getTaskList();
        var currentTask = tasks.find(function(task) {
          return task.id === taskId;
        });

        if (currentTask && currentTask.state === 'FAILED') {
          if (attempt < maxRetries) {
            attempt++;
            print('Task failed, retrying attempt', attempt, 'of', maxRetries);
            ee.Number(1).evaluate(function() {
              // Wait before retry
              var wait = function() {
                attemptTask();
              };
              ee.Number(delayMs / 1000).evaluate(wait);
            });
          } else {
            throw new Error('Task failed after ' + maxRetries + ' attempts');
          }
        } else if (currentTask && currentTask.state === 'COMPLETED') {
          print('Task completed successfully after', attempt + 1, 'attempts');
          return taskId;
        } else {
          // Task still running, check again later
          ee.Number(30000).evaluate(checkStatus);  // Check every 30 seconds
        }
      };

      ee.Number(10000).evaluate(checkStatus);  // Initial check after 10 seconds

      return taskId;

    } catch (error) {
      if (attempt < maxRetries) {
        attempt++;
        print('Error on attempt', attempt, ':', error.message);
        print('Retrying in', delayMs / 1000, 'seconds...');

        ee.Number(delayMs / 1000).evaluate(function() {
          attemptTask();
        });
      } else {
        throw new Error('All retry attempts failed: ' + error.message);
      }
    }
  }

  return attemptTask();
}

/**
 * Log processing information with timestamps
 * @param {string} message - Log message
 * @param {object} data - Additional data to log
 */
function logProcessing(message, data) {
  var timestamp = ee.Date.now().format('YYYY-MM-dd HH:mm:ss');
  var logEntry = {
    timestamp: timestamp,
    message: message,
    data: data
  };

  print('LOG [' + timestamp.getInfo() + ']:', message);
  if (data) {
    print('Data:', JSON.stringify(data));
  }
}

/**
 * Format date for consistent filename generation
 * @param {ee.Date} date - Date to format
 * @param {string} format - Date format ('YYYY-MM', 'YYYY-MM-DD', etc.)
 * @return {ee.String} Formatted date string
 */
function formatDateForFilename(date, format) {
  if (!format) format = 'YYYY-MM-DD';

  return date.format(format);
}

/**
 * Create standardized filename for exports
 * @param {string} dataset - Dataset name
 * @param {ee.Date} date - Processing date
 * @param {string} suffix - Additional suffix
 * @return {ee.String} Standardized filename
 */
function createStandardFilename(dataset, date, suffix) {
  var dateStr = formatDateForFilename(date, 'YYYY-MM-DD');
  var filename = dataset + '_' + dateStr.getInfo();

  if (suffix) {
    filename += '_' + suffix;
  }

  return ee.String(filename);
}

// Export utility functions
exports.computeAnomalies = computeAnomalies;
exports.aggregateToTalukas = aggregateToTalukas;
exports.batchExportToCSV = batchExportToCSV;
exports.createExportMetadata = createExportMetadata;
exports.validateDataQuality = validateDataQuality;
exports.retryTask = retryTask;
exports.logProcessing = logProcessing;
exports.formatDateForFilename = formatDateForFilename;
exports.createStandardFilename = createStandardFilename;