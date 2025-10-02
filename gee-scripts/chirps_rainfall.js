/**
 * CHIRPS Rainfall Anomaly Processing for Maharashtra
 *
 * Processes CHIRPS daily rainfall data to compute monthly and seasonal anomalies
 * at taluka level for Maharashtra state. Includes monsoon season adjustments.
 *
 * Dataset: UCSB-CHG/CHIRPS/DAILY
 * Output: Monthly rainfall anomalies as CSV and compressed COG rasters
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');

// Configuration constants
var CHIRPS_DATASET = 'UCSB-CHG/CHIRPS/DAILY';
var OUTPUT_FOLDER = 'maharashtra_chirps_rainfall';
var MONSOON_MONTHS = [6, 7, 8, 9];  // June to September (JJAS)
var BASELINE_START_YEAR = 1981;
var BASELINE_END_YEAR = 2010;

/**
 * Load CHIRPS daily rainfall data
 * @param {ee.Date} startDate - Start date for data loading
 * @param {ee.Date} endDate - End date for data loading
 * @return {ee.ImageCollection} CHIRPS daily rainfall data
 */
function loadCHIRPSData(startDate, endDate) {
  var chirps = ee.ImageCollection(CHIRPS_DATASET)
    .filterDate(startDate, endDate)
    .select('precipitation');

  utils.logProcessing('Loaded CHIRPS data', {
    dataset: CHIRPS_DATASET,
    start_date: startDate.format('YYYY-MM-dd'),
    end_date: endDate.format('YYYY-MM-dd'),
    image_count: chirps.size().getInfo()
  });

  return chirps;
}

/**
 * Compute monthly rainfall totals from daily CHIRPS data
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.Image} Monthly rainfall total
 */
function computeMonthlyRainfall(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var dailyData = loadCHIRPSData(startDate, endDate);

  // Sum daily precipitation to get monthly total
  var monthlyTotal = dailyData.select('precipitation').sum()
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('month', month)
    .set('system:index', year + '_' + String(month).padStart(2, '0'));

  // Convert from mm to mm (no conversion needed for CHIRPS)
  var monthlyTotal_mm = monthlyTotal.rename('precipitation_monthly_mm');

  utils.logProcessing('Computed monthly rainfall', {
    year: year,
    month: month,
    day_count: dailyData.size().getInfo()
  });

  return monthlyTotal_mm;
}

/**
 * Compute seasonal rainfall totals for monsoon periods
 * @param {number} year - Year to process
 * @return {ee.Image} Seasonal rainfall total
 */
function computeSeasonalRainfall(year) {
  var startDate = ee.Date.fromYMD(year, 6, 1);  // Start of monsoon season
  var endDate = ee.Date.fromYMD(year, 9, 30);   // End of monsoon season

  var monsoonData = loadCHIRPSData(startDate, endDate);

  var seasonalTotal = monsoonData.select('precipitation').sum()
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('season', 'JJAS')
    .rename('precipitation_seasonal_mm');

  utils.logProcessing('Computed seasonal rainfall', {
    year: year,
    season: 'JJAS',
    day_count: monsoonData.size().getInfo()
  });

  return seasonalTotal;
}

/**
 * Compute rainfall anomalies relative to baseline period
 * @param {ee.Image} rainfallImage - Monthly or seasonal rainfall image
 * @return {ee.Image} Rainfall image with anomaly bands
 */
function computeRainfallAnomalies(rainfallImage) {
  var isMonthly = rainfallImage.get('month') !== undefined;
  var year = rainfallImage.get('year');

  utils.logProcessing('Computing rainfall anomalies', {
    year: year,
    type: isMonthly ? 'monthly' : 'seasonal'
  });

  // Load baseline data for the same period
  var baselineImages = [];

  for (var baselineYear = BASELINE_START_YEAR; baselineYear <= BASELINE_END_YEAR; baselineYear++) {
    if (isMonthly) {
      var month = rainfallImage.get('month');
      var baselineMonthly = computeMonthlyRainfall(baselineYear, month);
      baselineImages.push(baselineMonthly);
    } else {
      var baselineSeasonal = computeSeasonalRainfall(baselineYear);
      baselineImages.push(baselineSeasonal);
    }
  }

  var baselineCollection = ee.ImageCollection(baselineImages);

  // Compute baseline mean
  var baselineMean = baselineCollection.mean()
    .rename(isMonthly ? 'precipitation_baseline_monthly_mm' : 'precipitation_baseline_seasonal_mm');

  // Compute anomaly
  var rainfallBand = rainfallImage.select('precipitation_.*_mm');
  var anomaly = rainfallBand.subtract(baselineMean.select(rainfallBand.bandNames().get(0)))
    .rename(isMonthly ? 'precipitation_monthly_anomaly_mm' : 'precipitation_seasonal_anomaly_mm');

  // Compute percent anomaly
  var percentAnomaly = rainfallBand.subtract(baselineMean.select(rainfallBand.bandNames().get(0)))
    .divide(baselineMean.select(rainfallBand.bandNames().get(0)))
    .multiply(100)
    .rename(isMonthly ? 'precipitation_monthly_anomaly_percent' : 'precipitation_seasonal_anomaly_percent');

  return rainfallImage.addBands([anomaly, percentAnomaly]);
}

/**
 * Aggregate rainfall data to taluka level
 * @param {ee.Image} rainfallImage - Rainfall image to aggregate
 * @param {ee.FeatureCollection} talukas - Maharashtra taluka boundaries
 * @return {ee.FeatureCollection} Taluka-level aggregated rainfall
 */
function aggregateRainfallToTalukas(rainfallImage, talukas) {
  utils.logProcessing('Aggregating rainfall to talukas', {
    image_date: rainfallImage.date().format('YYYY-MM-dd'),
    taluka_count: talukas.size().getInfo()
  });

  // Use sum reducer for rainfall totals
  return utils.aggregateToTalukas(
    rainfallImage,
    talukas,
    'precipitation_.*_mm',
    ee.Reducer.sum(),
    5566  // ~5.5km scale for CHIRPS native resolution
  );
}

/**
 * Process monthly rainfall for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.FeatureCollection} Monthly taluka-level rainfall data
 */
function processMonthlyRainfall(year, month) {
  utils.logProcessing('Processing monthly rainfall', {
    year: year,
    month: month
  });

  // Compute monthly total
  var monthlyRainfall = computeMonthlyRainfall(year, month);

  // Compute anomalies
  var monthlyAnomalies = computeRainfallAnomalies(monthlyRainfall);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaRainfall = aggregateRainfallToTalukas(monthlyAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaRainfall.map(function(feature) {
    var monthlyTotal = feature.get('precipitation_monthly_mm_sum');
    var monthlyAnomaly = feature.get('precipitation_monthly_anomaly_mm_sum');
    var monthlyPercentAnomaly = feature.get('precipitation_monthly_anomaly_percent_sum');

    return feature
      .set('rainfall_monthly_mm', monthlyTotal)
      .set('rainfall_monthly_anomaly_mm', monthlyAnomaly)
      .set('rainfall_monthly_anomaly_percent', monthlyPercentAnomaly)
      .set('rainfall_category', categorizeRainfall(monthlyTotal, month))
      .set('data_source', 'UCSB_CHG_CHIRPS_DAILY')
      .set('processing_level', 'L3_MONTHLY')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '5.5km')
      .set('temporal_resolution', 'monthly');
  });

  return enrichedResults;
}

/**
 * Process seasonal monsoon rainfall
 * @param {number} year - Year to process
 * @return {ee.FeatureCollection} Seasonal taluka-level rainfall data
 */
function processSeasonalRainfall(year) {
  utils.logProcessing('Processing seasonal rainfall', {
    year: year,
    season: 'JJAS'
  });

  // Compute seasonal total
  var seasonalRainfall = computeSeasonalRainfall(year);

  // Compute anomalies
  var seasonalAnomalies = computeRainfallAnomalies(seasonalRainfall);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaRainfall = aggregateRainfallToTalukas(seasonalAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaRainfall.map(function(feature) {
    var seasonalTotal = feature.get('precipitation_seasonal_mm_sum');
    var seasonalAnomaly = feature.get('precipitation_seasonal_anomaly_mm_sum');
    var seasonalPercentAnomaly = feature.get('precipitation_seasonal_anomaly_percent_sum');

    return feature
      .set('rainfall_seasonal_mm', seasonalTotal)
      .set('rainfall_seasonal_anomaly_mm', seasonalAnomaly)
      .set('rainfall_seasonal_anomaly_percent', seasonalPercentAnomaly)
      .set('rainfall_category', categorizeSeasonalRainfall(seasonalTotal))
      .set('data_source', 'UCSB_CHG_CHIRPS_DAILY')
      .set('processing_level', 'L3_SEASONAL')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '5.5km')
      .set('temporal_resolution', 'seasonal');
  });

  return enrichedResults;
}

/**
 * Categorize monthly rainfall for drought/flood assessment
 * @param {ee.Number} rainfall_mm - Monthly rainfall in mm
 * @param {ee.Number} month - Month (1-12)
 * @return {ee.String} Rainfall category
 */
function categorizeRainfall(rainfall_mm, month) {
  var rainfall = ee.Number(rainfall_mm);
  var monthNum = ee.Number(month);

  // Month-specific thresholds (simplified - would need region-specific climatology)
  var thresholds = ee.Algorithms.If(
    monthNum.gte(6).And(monthNum.lte(9)),  // Monsoon months
    [100, 200, 300],  // Monsoon thresholds: deficit, normal, surplus
    [20, 50, 100]     // Non-monsoon thresholds
  );

  var deficit = ee.Number(ee.List(thresholds).get(0));
  var normal = ee.Number(ee.List(thresholds).get(1));
  var surplus = ee.Number(ee.List(thresholds).get(2));

  return ee.Algorithms.If(
    rainfall.lt(deficit), 'deficit',
    ee.Algorithms.If(
      rainfall.lt(normal), 'below_normal',
      ee.Algorithms.If(
        rainfall.lt(surplus), 'normal',
        'surplus'
      )
    )
  );
}

/**
 * Categorize seasonal monsoon rainfall
 * @param {ee.Number} seasonal_rainfall_mm - Seasonal rainfall in mm
 * @return {ee.String} Seasonal rainfall category
 */
function categorizeSeasonalRainfall(seasonal_rainfall_mm) {
  var rainfall = ee.Number(seasonal_rainfall_mm);

  // Typical monsoon seasonal totals for Maharashtra (simplified)
  return ee.Algorithms.If(
    rainfall.lt(400), 'drought',
    ee.Algorithms.If(
      rainfall.lt(600), 'below_normal',
      ee.Algorithms.If(
        rainfall.lt(800), 'normal',
        ee.Algorithms.If(
          rainfall.lt(1000), 'above_normal',
          'excess'
        )
      )
    )
  );
}

/**
 * Export monthly rainfall data as CSV
 * @param {ee.FeatureCollection} rainfallData - Taluka rainfall data to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyRainfallCSV(rainfallData, year, month) {
  var filename = 'chirps_monthly_rainfall_' + year + '_' + String(month).padStart(2, '0');

  var metadata = utils.createExportMetadata('CHIRPS_MONTHLY_RAINFALL', ee.Date.fromYMD(year, month, 15), {
    year: year,
    month: month,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    dataset: CHIRPS_DATASET,
    aggregation_level: 'taluka',
    units: 'mm'
  });

  var enrichedData = rainfallData.map(function(feature) {
    return feature.set('export_metadata', metadata);
  });

  var exportConfig = {
    collection: enrichedData,
    description: filename,
    folder: OUTPUT_FOLDER,
    fileFormat: 'CSV'
  };

  utils.retryTask(function() {
    Export.table.toDrive(exportConfig);
    return 'CHIRPS_' + filename;
  }, 3, 5000);

  utils.logProcessing('Monthly rainfall CSV export started', {
    filename: filename,
    feature_count: enrichedData.size().getInfo()
  });
}

/**
 * Export monthly rainfall as compressed Cloud-Optimized GeoTIFF
 * @param {ee.Image} rainfallImage - Monthly rainfall image to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyRainfallCOG(rainfallImage, year, month) {
  var filename = 'chirps_monthly_rainfall_' + year + '_' + String(month).padStart(2, '0');

  var exportConfig = {
    image: rainfallImage.select('precipitation_monthly_mm'),
    description: filename + '_cog',
    folder: OUTPUT_FOLDER,
    fileFormat: 'GeoTIFF',
    formatOptions: {
      cloudOptimized: true,
      compression: 'LZW'
    },
    region: boundaries.createMaharashtraUnion(boundaries.getMaharashtraTalukas(false)),
    scale: 5566,
    crs: 'EPSG:4326',
    maxPixels: 1e13
  };

  utils.retryTask(function() {
    Export.image.toDrive(exportConfig);
    return 'CHIRPS_COG_' + filename;
  }, 3, 5000);

  utils.logProcessing('Monthly rainfall COG export started', {
    filename: filename,
    scale: 5566
  });
}

/**
 * Batch process rainfall data for multiple months
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessRainfall(startYear, endYear) {
  utils.logProcessing('Starting rainfall batch processing', {
    start_year: startYear,
    end_year: endYear
  });

  var years = ee.List.sequence(startYear, endYear);
  var months = ee.List.sequence(1, 12);

  var yearMonths = years.map(function(year) {
    return months.map(function(month) {
      return [ee.Number(year), ee.Number(month)];
    });
  }).flatten();

  yearMonths.evaluate(function(ymList) {
    ymList.forEach(function(ym) {
      var year = ym[0];
      var month = ym[1];

      try {
        var monthlyData = processMonthlyRainfall(year, month);

        if (monthlyData) {
          exportMonthlyRainfallCSV(monthlyData, year, month);

          // Also export COG for selected months (e.g., monsoon months)
          if (MONSOON_MONTHS.indexOf(month) !== -1) {
            var monthlyImage = computeMonthlyRainfall(year, month);
            var monthlyAnomalies = computeRainfallAnomalies(monthlyImage);
            exportMonthlyRainfallCOG(monthlyAnomalies, year, month);
          }

          utils.logProcessing('Completed processing month', {
            year: year,
            month: month
          });
        }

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

// Export main functions
exports.loadCHIRPSData = loadCHIRPSData;
exports.computeMonthlyRainfall = computeMonthlyRainfall;
exports.computeSeasonalRainfall = computeSeasonalRainfall;
exports.computeRainfallAnomalies = computeRainfallAnomalies;
exports.aggregateRainfallToTalukas = aggregateRainfallToTalukas;
exports.processMonthlyRainfall = processMonthlyRainfall;
exports.processSeasonalRainfall = processSeasonalRainfall;
exports.exportMonthlyRainfallCSV = exportMonthlyRainfallCSV;
exports.exportMonthlyRainfallCOG = exportMonthlyRainfallCOG;
exports.batchProcessRainfall = batchProcessRainfall;