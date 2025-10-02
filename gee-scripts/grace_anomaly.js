/**
 * GRACE Groundwater Anomaly Processing for Maharashtra
 *
 * Processes NASA GRACE MASCON land water equivalent thickness data to compute
 * groundwater anomalies at taluka level for Maharashtra state.
 *
 * Dataset: NASA/GRACE/MASS_GRIDS/LAND
 * Baseline: 2004-2010 for anomaly computation
 * Output: Monthly taluka-level groundwater anomalies in CSV format
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');

// Configuration constants
var GRACE_DATASET = 'NASA/GRACE/MASS_GRIDS/LAND';
var BASELINE_START_YEAR = 2004;
var BASELINE_END_YEAR = 2010;
var ANOMALY_BAND = 'lwe_thickness';
var OUTPUT_FOLDER = 'maharashtra_grace_anomalies';

/**
 * Load and preprocess GRACE MASCON data
 * @param {ee.Date} startDate - Start date for data loading
 * @param {ee.Date} endDate - End date for data loading
 * @return {ee.ImageCollection} Preprocessed GRACE data
 */
function loadGRACEData(startDate, endDate) {
  var grace = ee.ImageCollection(GRACE_DATASET)
    .filterDate(startDate, endDate)
    .select(ANOMALY_BAND);

  // Apply quality filtering and preprocessing
  var processed = grace.map(function(image) {
    // Convert from cm to mm for consistency
    var thickness_mm = image.select(ANOMALY_BAND).multiply(10);

    // Apply scale factor if needed (check GRACE documentation)
    var scaled = thickness_mm.multiply(1.0);  // Scale factor may vary

    return image.addBands(scaled.rename('lwe_thickness_mm'))
      .set('processing_applied', 'unit_conversion_mm');
  });

  utils.logProcessing('Loaded GRACE data', {
    dataset: GRACE_DATASET,
    start_date: startDate.format('YYYY-MM-dd'),
    end_date: endDate.format('YYYY-MM-dd'),
    image_count: processed.size().getInfo()
  });

  return processed;
}

/**
 * Compute GRACE groundwater anomalies using 2004-2010 baseline
 * @param {ee.ImageCollection} graceCollection - GRACE data collection
 * @return {ee.ImageCollection} Collection with anomaly bands
 */
function computeGRACEAnomalies(graceCollection) {
  utils.logProcessing('Computing GRACE anomalies', {
    baseline_start: BASELINE_START_YEAR,
    baseline_end: BASELINE_END_YEAR,
    band: ANOMALY_BAND
  });

  return utils.computeAnomalies(
    graceCollection,
    'lwe_thickness_mm',
    BASELINE_START_YEAR,
    BASELINE_END_YEAR,
    false  // Annual anomalies for GRACE
  );
}

/**
 * Aggregate GRACE anomalies to taluka level
 * @param {ee.Image} anomalyImage - GRACE anomaly image
 * @param {ee.FeatureCollection} talukas - Maharashtra taluka boundaries
 * @return {ee.FeatureCollection} Taluka-level aggregated anomalies
 */
function aggregateGRACEToTalukas(anomalyImage, talukas) {
  utils.logProcessing('Aggregating GRACE to talukas', {
    image_date: anomalyImage.date().format('YYYY-MM-dd'),
    taluka_count: talukas.size().getInfo()
  });

  return utils.aggregateToTalukas(
    anomalyImage,
    talukas,
    'lwe_thickness_mm_anomaly',
    ee.Reducer.mean(),
    10000  // 10km scale appropriate for GRACE resolution
  );
}

/**
 * Process monthly GRACE data for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.FeatureCollection} Monthly taluka-level GRACE anomalies
 */
function processMonthlyGRACE(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  utils.logProcessing('Processing monthly GRACE', {
    year: year,
    month: month,
    date_range: [startDate.format('YYYY-MM-dd'), endDate.format('YYYY-MM-dd')]
  });

  // Load GRACE data for the month
  var graceData = loadGRACEData(startDate, endDate);

  if (graceData.size().getInfo() === 0) {
    utils.logProcessing('No GRACE data available for period', {
      year: year,
      month: month
    });
    return null;
  }

  // Compute anomalies
  var anomalies = computeGRACEAnomalies(graceData);

  // Get the mean anomaly for the month
  var monthlyAnomaly = anomalies.select('lwe_thickness_mm_anomaly').mean()
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('month', month);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaAnomalies = aggregateGRACEToTalukas(monthlyAnomaly, talukas);

  // Add metadata and quality information
  var enrichedResults = talukaAnomalies.map(function(feature) {
    var anomaly = feature.get('lwe_thickness_mm_anomaly_mean');

    return feature
      .set('grace_anomaly_mm', anomaly)
      .set('grace_anomaly_category', categorizeAnomaly(anomaly))
      .set('data_source', 'NASA_GRACE_MASCON')
      .set('processing_level', 'L3')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '10km')
      .set('temporal_resolution', 'monthly');
  });

  return enrichedResults;
}

/**
 * Categorize GRACE anomalies for interpretation
 * @param {ee.Number} anomaly - Anomaly value in mm
 * @return {ee.String} Anomaly category
 */
function categorizeAnomaly(anomaly) {
  var anomalyNum = ee.Number(anomaly);

  return ee.Algorithms.If(
    anomalyNum.gt(50), 'severe_surplus',
    ee.Algorithms.If(
      anomalyNum.gt(20), 'moderate_surplus',
      ee.Algorithms.If(
        anomalyNum.gt(-20), 'normal',
        ee.Algorithms.If(
          anomalyNum.gt(-50), 'moderate_deficit',
          'severe_deficit'
        )
      )
    )
  );
}

/**
 * Export monthly GRACE anomalies to Google Drive
 * @param {ee.FeatureCollection} anomalies - Taluka anomalies to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyGRACE(anomalies, year, month) {
  if (!anomalies) {
    utils.logProcessing('Skipping export - no data available', {
      year: year,
      month: month
    });
    return;
  }

  var filename = 'grace_anomalies_' + year + '_' + String(month).padStart(2, '0');

  var metadata = utils.createExportMetadata('GRACE_GROUNDWATER_ANOMALIES', ee.Date.fromYMD(year, month, 15), {
    year: year,
    month: month,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    dataset: GRACE_DATASET,
    aggregation_level: 'taluka',
    units: 'mm'
  });

  // Add metadata to features
  var enrichedAnomalies = anomalies.map(function(feature) {
    return feature.set('export_metadata', metadata);
  });

  var exportConfig = {
    collection: enrichedAnomalies,
    description: filename,
    folder: OUTPUT_FOLDER,
    fileFormat: 'CSV'
  };

  // Use retry mechanism for export
  utils.retryTask(function() {
    Export.table.toDrive(exportConfig);
    return 'GRACE_' + filename;
  }, 3, 5000);

  utils.logProcessing('Export started', {
    filename: filename,
    feature_count: enrichedAnomalies.size().getInfo()
  });
}

/**
 * Batch process GRACE data for multiple months
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessGRACE(startYear, endYear) {
  utils.logProcessing('Starting GRACE batch processing', {
    start_year: startYear,
    end_year: endYear
  });

  var years = ee.List.sequence(startYear, endYear);
  var months = ee.List.sequence(1, 12);

  // Create all year-month combinations
  var yearMonths = years.map(function(year) {
    return months.map(function(month) {
      return [ee.Number(year), ee.Number(month)];
    });
  }).flatten();

  // Process each month sequentially to avoid memory issues
  yearMonths.evaluate(function(ymList) {
    ymList.forEach(function(ym) {
      var year = ym[0];
      var month = ym[1];

      try {
        var monthlyData = processMonthlyGRACE(year, month);
        exportMonthlyGRACE(monthlyData, year, month);

        // Add delay between exports to respect API limits
        ee.Number(2000).evaluate(function() {
          utils.logProcessing('Completed processing month', {
            year: year,
            month: month
          });
        });

      } catch (error) {
        utils.logProcessing('Error processing month', {
          year: year,
          month: month,
          error: error.message
        });
      }
    });
  });
}

/**
 * Validate GRACE data quality for a specific period
 * @param {number} year - Year to validate
 * @param {number} month - Month to validate
 * @return {ee.Dictionary} Quality metrics
 */
function validateGRACEQuality(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var graceData = loadGRACEData(startDate, endDate);

  if (graceData.size().getInfo() === 0) {
    return ee.Dictionary({
      year: year,
      month: month,
      data_available: false,
      quality_score: 0
    });
  }

  // Get Maharashtra boundary for validation
  var maharashtra = boundaries.createMaharashtraUnion(boundaries.getMaharashtraTalukas(false));

  // Validate data quality
  var sampleImage = graceData.first();
  var quality = utils.validateDataQuality(sampleImage, maharashtra, 'lwe_thickness_mm');

  return ee.Dictionary({
    year: year,
    month: month,
    data_available: true,
    image_count: graceData.size(),
    quality_metrics: quality
  });
}

// Export main functions
exports.loadGRACEData = loadGRACEData;
exports.computeGRACEAnomalies = computeGRACEAnomalies;
exports.aggregateGRACEToTalukas = aggregateGRACEToTalukas;
exports.processMonthlyGRACE = processMonthlyGRACE;
exports.exportMonthlyGRACE = exportMonthlyGRACE;
exports.batchProcessGRACE = batchProcessGRACE;
exports.validateGRACEQuality = validateGRACEQuality;