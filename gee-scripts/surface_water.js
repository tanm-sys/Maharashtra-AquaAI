/**
 * Surface Water Extent Processing for Maharashtra Groundwater Monitoring
 *
 * Processes JRC Global Surface Water dataset for surface water extent mapping,
 * seasonal aggregation, and drought indicator computation. Provides water body
 * masks for integration with other remote sensing datasets.
 *
 * Dataset: JRC/GSW1_4/MonthlyHistory
 * Output: Monthly and seasonal surface water extent at taluka level
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');

// Configuration constants
var GSW_DATASET = 'JRC/GSW1_4/MonthlyHistory';
var OUTPUT_FOLDER = 'maharashtra_surface_water';
var BASELINE_START_YEAR = 1984;  // GSW dataset start
var BASELINE_END_YEAR = 2020;

/**
 * Load JRC Global Surface Water monthly history data
 * @param {ee.Date} startDate - Start date for data loading
 * @param {ee.Date} endDate - End date for data loading
 * @return {ee.ImageCollection} GSW monthly water data
 */
function loadGSWData(startDate, endDate) {
  var gsw = ee.ImageCollection(GSW_DATASET)
    .filterDate(startDate, endDate)
    .select(['water']);

  utils.logProcessing('Loaded GSW data', {
    dataset: GSW_DATASET,
    start_date: startDate.format('YYYY-MM-dd'),
    end_date: endDate.format('YYYY-MM-dd'),
    image_count: gsw.size().getInfo()
  });

  return gsw;
}

/**
 * Create monthly surface water extent composite
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.Image} Monthly surface water extent
 */
function createMonthlyWaterExtent(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var gswData = loadGSWData(startDate, endDate);

  if (gswData.size().getInfo() === 0) {
    utils.logProcessing('No GSW data available', { year: year, month: month });
    return null;
  }

  // Create monthly composite - use maximum water extent (most conservative)
  var monthlyWater = gswData.select('water').max()
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('month', month)
    .set('composite_method', 'maximum_extent')
    .rename('water_extent');

  utils.logProcessing('Created monthly water extent', {
    year: year,
    month: month,
    image_count: gswData.size().getInfo()
  });

  return monthlyWater;
}

/**
 * Create seasonal surface water extent composite
 * @param {number} year - Year to process
 * @param {string} season - Season ('monsoon', 'winter', 'summer')
 * @return {ee.Image} Seasonal surface water extent
 */
function createSeasonalWaterExtent(year, season) {
  var startDate, endDate;

  switch (season) {
    case 'monsoon':
      startDate = ee.Date.fromYMD(year, 6, 1);   // June
      endDate = ee.Date.fromYMD(year, 9, 30);   // September
      break;
    case 'winter':
      startDate = ee.Date.fromYMD(year, 10, 1);  // October
      endDate = ee.Date.fromYMD(year + 1, 1, 31); // January next year
      break;
    case 'summer':
      startDate = ee.Date.fromYMD(year, 2, 1);   // February
      endDate = ee.Date.fromYMD(year, 5, 31);   // May
      break;
    default:
      utils.logProcessing('Invalid season specified', { season: season });
      return null;
  }

  var gswData = loadGSWData(startDate, endDate);

  if (gswData.size().getInfo() === 0) {
    utils.logProcessing('No GSW data available for season', {
      year: year,
      season: season
    });
    return null;
  }

  // Create seasonal composite using maximum water extent
  var seasonalWater = gswData.select('water').max()
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('season', season)
    .set('composite_method', 'maximum_extent')
    .rename('water_extent_seasonal');

  utils.logProcessing('Created seasonal water extent', {
    year: year,
    season: season,
    image_count: gswData.size().getInfo()
  });

  return seasonalWater;
}

/**
 * Compute water extent anomalies relative to baseline period
 * @param {ee.Image} waterImage - Water extent image
 * @return {ee.Image} Water extent image with anomaly bands
 */
function computeWaterExtentAnomalies(waterImage) {
  var year = waterImage.get('year');
  var month = waterImage.get('month');
  var isSeasonal = waterImage.get('season') !== undefined;

  utils.logProcessing('Computing water extent anomalies', {
    year: year,
    month: month,
    season: waterImage.get('season'),
    type: isSeasonal ? 'seasonal' : 'monthly'
  });

  // Load baseline data for the same period
  var baselineImages = [];

  for (var baselineYear = BASELINE_START_YEAR; baselineYear <= BASELINE_END_YEAR; baselineYear++) {
    if (isSeasonal) {
      var season = waterImage.get('season');
      var baselineSeasonal = createSeasonalWaterExtent(baselineYear, season);
      if (baselineSeasonal) {
        baselineImages.push(baselineSeasonal.select('water_extent_seasonal'));
      }
    } else {
      var baselineMonthly = createMonthlyWaterExtent(baselineYear, month);
      if (baselineMonthly) {
        baselineImages.push(baselineMonthly.select('water_extent'));
      }
    }
  }

  if (baselineImages.length === 0) {
    utils.logProcessing('No baseline data available for anomalies', {
      year: year,
      month: month,
      season: waterImage.get('season')
    });
    return waterImage;
  }

  var baselineCollection = ee.ImageCollection(baselineImages);
  var baselineMean = baselineCollection.mean()
    .rename(isSeasonal ? 'water_extent_baseline_seasonal' : 'water_extent_baseline');

  // Compute anomaly (difference from baseline)
  var waterBand = waterImage.select(isSeasonal ? 'water_extent_seasonal' : 'water_extent');
  var anomaly = waterBand.subtract(baselineMean)
    .rename(isSeasonal ? 'water_extent_seasonal_anomaly' : 'water_extent_anomaly');

  // Compute percent anomaly
  var percentAnomaly = waterBand.subtract(baselineMean)
    .divide(baselineMean)
    .multiply(100)
    .rename(isSeasonal ? 'water_extent_seasonal_anomaly_percent' : 'water_extent_anomaly_percent');

  return waterImage.addBands([anomaly, percentAnomaly]);
}

/**
 * Aggregate water extent to taluka level
 * @param {ee.Image} waterImage - Water extent image to aggregate
 * @param {ee.FeatureCollection} talukas - Maharashtra taluka boundaries
 * @return {ee.FeatureCollection} Taluka-level aggregated water extent
 */
function aggregateWaterToTalukas(waterImage, talukas) {
  utils.logProcessing('Aggregating water extent to talukas', {
    image_date: waterImage.date().format('YYYY-MM-dd'),
    taluka_count: talukas.size().getInfo()
  });

  // Use sum reducer for water extent (area calculation)
  return utils.aggregateToTalukas(
    waterImage,
    talukas,
    'water_extent.*',
    ee.Reducer.sum(),
    30  // 30m scale for Landsat-based GSW data
  );
}

/**
 * Process monthly surface water extent for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.FeatureCollection} Monthly taluka-level water extent data
 */
function processMonthlyWaterExtent(year, month) {
  utils.logProcessing('Processing monthly water extent', {
    year: year,
    month: month
  });

  // Create monthly water extent
  var monthlyWater = createMonthlyWaterExtent(year, month);

  if (!monthlyWater) {
    utils.logProcessing('No water extent data available for processing', {
      year: year,
      month: month
    });
    return null;
  }

  // Compute anomalies
  var waterAnomalies = computeWaterExtentAnomalies(monthlyWater);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaWater = aggregateWaterToTalukas(waterAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaWater.map(function(feature) {
    var waterExtent = feature.get('water_extent_sum');
    var waterAnomaly = feature.get('water_extent_anomaly_sum');
    var waterPercentAnomaly = feature.get('water_extent_anomaly_percent_sum');

    return feature
      .set('surface_water_area_m2', waterExtent)
      .set('surface_water_area_km2', ee.Number(waterExtent).divide(1e6))
      .set('surface_water_anomaly_m2', waterAnomaly)
      .set('surface_water_anomaly_km2', ee.Number(waterAnomaly).divide(1e6))
      .set('surface_water_anomaly_percent', waterPercentAnomaly)
      .set('water_extent_category', categorizeWaterExtent(waterExtent))
      .set('water_availability', categorizeWaterAvailability(waterAnomaly))
      .set('data_source', 'JRC_GSW1_4_MonthlyHistory')
      .set('processing_level', 'L3_MONTHLY')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '30m')
      .set('temporal_resolution', 'monthly');
  });

  return enrichedResults;
}

/**
 * Process seasonal surface water extent
 * @param {number} year - Year to process
 * @param {string} season - Season to process ('monsoon', 'winter', 'summer')
 * @return {ee.FeatureCollection} Seasonal taluka-level water extent data
 */
function processSeasonalWaterExtent(year, season) {
  utils.logProcessing('Processing seasonal water extent', {
    year: year,
    season: season
  });

  // Create seasonal water extent
  var seasonalWater = createSeasonalWaterExtent(year, season);

  if (!seasonalWater) {
    utils.logProcessing('No seasonal water extent data available for processing', {
      year: year,
      season: season
    });
    return null;
  }

  // Compute anomalies
  var waterAnomalies = computeWaterExtentAnomalies(seasonalWater);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaWater = aggregateWaterToTalukas(waterAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaWater.map(function(feature) {
    var waterExtent = feature.get('water_extent_seasonal_sum');
    var waterAnomaly = feature.get('water_extent_seasonal_anomaly_sum');
    var waterPercentAnomaly = feature.get('water_extent_seasonal_anomaly_percent_sum');

    return feature
      .set('surface_water_area_m2', waterExtent)
      .set('surface_water_area_km2', ee.Number(waterExtent).divide(1e6))
      .set('surface_water_anomaly_m2', waterAnomaly)
      .set('surface_water_anomaly_km2', ee.Number(waterAnomaly).divide(1e6))
      .set('surface_water_anomaly_percent', waterPercentAnomaly)
      .set('water_extent_category', categorizeSeasonalWaterExtent(waterExtent, season))
      .set('water_availability', categorizeSeasonalWaterAvailability(waterAnomaly, season))
      .set('data_source', 'JRC_GSW1_4_MonthlyHistory')
      .set('processing_level', 'L3_SEASONAL')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '30m')
      .set('temporal_resolution', 'seasonal');
  });

  return enrichedResults;
}

/**
 * Categorize water extent for drought/flood assessment
 * @param {ee.Number} waterExtent - Water extent in square meters
 * @return {ee.String} Water extent category
 */
function categorizeWaterExtent(waterExtent) {
  var extent = ee.Number(waterExtent).divide(1e6);  // Convert to km²

  return ee.Algorithms.If(
    extent.lt(1), 'very_low',
    ee.Algorithms.If(
      extent.lt(10), 'low',
      ee.Algorithms.If(
        extent.lt(50), 'moderate',
        ee.Algorithms.If(
          extent.lt(100), 'high',
          'very_high'
        )
      )
    )
  );
}

/**
 * Categorize seasonal water extent based on season-specific thresholds
 * @param {ee.Number} waterExtent - Water extent in square meters
 * @param {string} season - Season for context
 * @return {ee.String} Seasonal water extent category
 */
function categorizeSeasonalWaterExtent(waterExtent, season) {
  var extent = ee.Number(waterExtent).divide(1e6);  // Convert to km²

  // Season-specific thresholds (simplified - would need region-specific data)
  var thresholds = ee.Algorithms.If(
    ee.String(season).equals('monsoon'),
    [50, 100, 200],  // Monsoon: higher water levels expected
    ee.Algorithms.If(
      ee.String(season).equals('winter'),
      [10, 30, 60],   // Winter: moderate water levels
      [5, 15, 30]     // Summer: lower water levels
    )
  );

  var low = ee.Number(ee.List(thresholds).get(0));
  var moderate = ee.Number(ee.List(thresholds).get(1));
  var high = ee.Number(ee.List(thresholds).get(2));

  return ee.Algorithms.If(
    extent.lt(low), 'low',
    ee.Algorithms.If(
      extent.lt(moderate), 'moderate',
      ee.Algorithms.If(
        extent.lt(high), 'high',
        'very_high'
      )
    )
  );
}

/**
 * Categorize water availability based on anomalies
 * @param {ee.Number} waterAnomaly - Water extent anomaly in square meters
 * @return {ee.String} Water availability category
 */
function categorizeWaterAvailability(waterAnomaly) {
  var anomaly = ee.Number(waterAnomaly).divide(1e6);  // Convert to km²

  return ee.Algorithms.If(
    anomaly.lt(-20), 'severe_deficit',
    ee.Algorithms.If(
      anomaly.lt(-10), 'moderate_deficit',
      ee.Algorithms.If(
        anomaly.lt(-5), 'mild_deficit',
        ee.Algorithms.If(
          anomaly.lt(5), 'normal',
          ee.Algorithms.If(
            anomaly.lt(10), 'above_normal',
            'much_above_normal'
          )
        )
      )
    )
  );
}

/**
 * Categorize seasonal water availability
 * @param {ee.Number} waterAnomaly - Water extent anomaly in square meters
 * @param {string} season - Season for context
 * @return {ee.String} Seasonal water availability category
 */
function categorizeSeasonalWaterAvailability(waterAnomaly, season) {
  var anomaly = ee.Number(waterAnomaly).divide(1e6);  // Convert to km²

  // Season-specific anomaly thresholds
  var thresholds = ee.Algorithms.If(
    ee.String(season).equals('monsoon'),
    [-50, -25, 25, 50],  // Monsoon: larger variations expected
    [-20, -10, 10, 20]   // Other seasons: smaller variations
  );

  var severeDeficit = ee.Number(ee.List(thresholds).get(0));
  var moderateDeficit = ee.Number(ee.List(thresholds).get(1));
  var moderateSurplus = ee.Number(ee.List(thresholds).get(2));
  var severeSurplus = ee.Number(ee.List(thresholds).get(3));

  return ee.Algorithms.If(
    anomaly.lt(severeDeficit), 'severe_deficit',
    ee.Algorithms.If(
      anomaly.lt(moderateDeficit), 'moderate_deficit',
      ee.Algorithms.If(
        anomaly.lt(moderateSurplus), 'normal',
        ee.Algorithms.If(
          anomaly.lt(severeSurplus), 'moderate_surplus',
          'severe_surplus'
        )
      )
    )
  );
}

/**
 * Create water body mask for excluding water from other datasets
 * @param {ee.Image} waterImage - Water extent image
 * @param {number} bufferMeters - Buffer distance around water bodies
 * @return {ee.Image} Water mask for use with other datasets
 */
function createWaterMask(waterImage, bufferMeters) {
  if (!bufferMeters) {
    bufferMeters = 100;  // Default 100m buffer
  }

  var waterMask = waterImage.select('water_extent').gt(0);

  if (bufferMeters > 0) {
    // Create buffer around water bodies
    var bufferedMask = waterMask.fastDistanceTransform(1000).lt(bufferMeters);
    return bufferedMask.rename('water_mask');
  }

  return waterMask.rename('water_mask');
}

/**
 * Export monthly surface water data as CSV
 * @param {ee.FeatureCollection} waterData - Taluka water data to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyWaterCSV(waterData, year, month) {
  if (!waterData) {
    utils.logProcessing('Skipping CSV export - no data available', {
      year: year,
      month: month
    });
    return;
  }

  var filename = 'surface_water_' + year + '_' + String(month).padStart(2, '0');

  var metadata = utils.createExportMetadata('SURFACE_WATER_EXTENT', ee.Date.fromYMD(year, month, 15), {
    year: year,
    month: month,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    dataset: GSW_DATASET,
    aggregation_level: 'taluka',
    units: 'square_meters'
  });

  var enrichedData = waterData.map(function(feature) {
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
    return 'GSW_' + filename;
  }, 3, 5000);

  utils.logProcessing('Surface water CSV export started', {
    filename: filename,
    feature_count: enrichedData.size().getInfo()
  });
}

/**
 * Export seasonal surface water data as CSV
 * @param {ee.FeatureCollection} waterData - Taluka water data to export
 * @param {number} year - Year of data
 * @param {string} season - Season of data
 */
function exportSeasonalWaterCSV(waterData, year, season) {
  if (!waterData) {
    utils.logProcessing('Skipping seasonal CSV export - no data available', {
      year: year,
      season: season
    });
    return;
  }

  var filename = 'surface_water_seasonal_' + year + '_' + season;

  var metadata = utils.createExportMetadata('SEASONAL_SURFACE_WATER_EXTENT', ee.Date.fromYMD(year, 6, 15), {
    year: year,
    season: season,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    dataset: GSW_DATASET,
    aggregation_level: 'taluka',
    units: 'square_meters'
  });

  var enrichedData = waterData.map(function(feature) {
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
    return 'GSW_SEASONAL_' + filename;
  }, 3, 5000);

  utils.logProcessing('Seasonal surface water CSV export started', {
    filename: filename,
    feature_count: enrichedData.size().getInfo()
  });
}

/**
 * Batch process surface water data for multiple months
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessSurfaceWater(startYear, endYear) {
  utils.logProcessing('Starting surface water batch processing', {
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
        var monthlyData = processMonthlyWaterExtent(year, month);

        if (monthlyData) {
          exportMonthlyWaterCSV(monthlyData, year, month);

          utils.logProcessing('Completed surface water processing for month', {
            year: year,
            month: month
          });
        }

      } catch (error) {
        utils.logProcessing('Error processing surface water for month', {
          year: year,
          month: month,
          error: error.message
        });
      }
    });
  });

  // Also process seasonal data for key years
  var seasons = ['monsoon', 'winter', 'summer'];
  years.evaluate(function(yearList) {
    yearList.forEach(function(year) {
      seasons.forEach(function(season) {
        try {
          var seasonalData = processSeasonalWaterExtent(year, season);
          exportSeasonalWaterCSV(seasonalData, year, season);

          utils.logProcessing('Completed seasonal surface water processing', {
            year: year,
            season: season
          });

        } catch (error) {
          utils.logProcessing('Error processing seasonal surface water', {
            year: year,
            season: season,
            error: error.message
          });
        }
      });
    });
  });
}

// Export main functions
exports.loadGSWData = loadGSWData;
exports.createMonthlyWaterExtent = createMonthlyWaterExtent;
exports.createSeasonalWaterExtent = createSeasonalWaterExtent;
exports.computeWaterExtentAnomalies = computeWaterExtentAnomalies;
exports.aggregateWaterToTalukas = aggregateWaterToTalukas;
exports.processMonthlyWaterExtent = processMonthlyWaterExtent;
exports.processSeasonalWaterExtent = processSeasonalWaterExtent;
exports.createWaterMask = createWaterMask;
exports.exportMonthlyWaterCSV = exportMonthlyWaterCSV;
exports.exportSeasonalWaterCSV = exportSeasonalWaterCSV;
exports.batchProcessSurfaceWater = batchProcessSurfaceWater;