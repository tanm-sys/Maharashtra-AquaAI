/**
 * SMAP Soil Moisture Processing for Maharashtra Groundwater Monitoring
 *
 * Processes NASA SMAP soil moisture data for drought monitoring and groundwater
 * recharge assessment. Computes monthly anomalies and integrates with other
 * datasets for comprehensive drought indicators.
 *
 * Dataset: NASA_USDA/HSL/SMAP10KM_soil_moisture
 * Output: Monthly soil moisture anomalies at taluka level
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');

// Configuration constants
var SMAP_DATASET = 'NASA_USDA/HSL/SMAP10KM_soil_moisture';
var OUTPUT_FOLDER = 'maharashtra_smap_soil_moisture';
var BASELINE_START_YEAR = 2015;  // SMAP mission start
var BASELINE_END_YEAR = 2020;

/**
 * Load SMAP soil moisture data for a specific period
 * @param {ee.Date} startDate - Start date for data loading
 * @param {ee.Date} endDate - End date for data loading
 * @return {ee.ImageCollection} SMAP soil moisture data
 */
function loadSMAPData(startDate, endDate) {
  var smap = ee.ImageCollection(SMAP_DATASET)
    .filterDate(startDate, endDate)
    .select(['ssm', 'susm', 'smp']);  // Surface soil moisture, subsurface, soil moisture profile

  utils.logProcessing('Loaded SMAP data', {
    dataset: SMAP_DATASET,
    start_date: startDate.format('YYYY-MM-dd'),
    end_date: endDate.format('YYYY-MM-dd'),
    image_count: smap.size().getInfo()
  });

  return smap;
}

/**
 * Apply quality filtering to SMAP data
 * @param {ee.Image} smapImage - SMAP image to filter
 * @return {ee.Image} Quality-filtered SMAP image
 */
function applySMAPQualityFilter(smapImage) {
  // SMAP retrieval quality indicators
  var retrieval_qual_flag = smapImage.select('retrieval_qual_flag');

  // Filter for recommended quality (flag values 0-8 indicate good quality)
  var qualityMask = retrieval_qual_flag.lte(8);

  // Apply quality mask to soil moisture bands
  var filtered = smapImage.select(['ssm', 'susm', 'smp'])
    .updateMask(qualityMask);

  return smapImage.addBands(filtered, ['ssm_filtered', 'susm_filtered', 'smp_filtered'], true);
}

/**
 * Compute monthly soil moisture composites from SMAP data
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.Image} Monthly soil moisture composite
 */
function computeMonthlySoilMoisture(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var smapData = loadSMAPData(startDate, endDate);

  if (smapData.size().getInfo() === 0) {
    utils.logProcessing('No SMAP data available', { year: year, month: month });
    return null;
  }

  // Apply quality filtering
  var filteredData = smapData.map(applySMAPQualityFilter);

  // Create monthly composites for each soil moisture product
  var surfaceComposite = filteredData.select('ssm_filtered').mean()
    .rename('surface_soil_moisture_mm');

  var subsurfaceComposite = filteredData.select('susm_filtered').mean()
    .rename('subsurface_soil_moisture_mm');

  var profileComposite = filteredData.select('smp_filtered').mean()
    .rename('profile_soil_moisture_mm');

  // Combine all products
  var monthlyComposite = ee.Image.cat([surfaceComposite, subsurfaceComposite, profileComposite])
    .set('system:time_start', startDate.millis())
    .set('year', year)
    .set('month', month)
    .set('sensor', 'SMAP')
    .set('processing_level', 'L3_MONTHLY');

  utils.logProcessing('Computed monthly soil moisture composite', {
    year: year,
    month: month,
    image_count: filteredData.size().getInfo()
  });

  return monthlyComposite;
}

/**
 * Compute soil moisture anomalies relative to baseline period
 * @param {ee.Image} soilMoistureImage - Monthly soil moisture composite
 * @return {ee.Image} Soil moisture image with anomaly bands
 */
function computeSoilMoistureAnomalies(soilMoistureImage) {
  var year = soilMoistureImage.get('year');
  var month = soilMoistureImage.get('month');

  utils.logProcessing('Computing soil moisture anomalies', {
    year: year,
    month: month
  });

  // Load baseline data for the same month across multiple years
  var baselineImages = [];

  for (var baselineYear = BASELINE_START_YEAR; baselineYear <= BASELINE_END_YEAR; baselineYear++) {
    var baselineComposite = computeMonthlySoilMoisture(baselineYear, month);
    if (baselineComposite) {
      baselineImages.push(baselineComposite.select(['surface_soil_moisture_mm', 'subsurface_soil_moisture_mm', 'profile_soil_moisture_mm']));
    }
  }

  if (baselineImages.length === 0) {
    utils.logProcessing('No baseline data available for anomalies', {
      year: year,
      month: month
    });
    return soilMoistureImage;
  }

  var baselineCollection = ee.ImageCollection(baselineImages);

  // Compute baseline means for each product
  var baselineMeans = baselineCollection.mean();

  var surfaceBaseline = baselineMeans.select('surface_soil_moisture_mm');
  var subsurfaceBaseline = baselineMeans.select('subsurface_soil_moisture_mm');
  var profileBaseline = baselineMeans.select('profile_soil_moisture_mm');

  // Compute anomalies for each product
  var surfaceAnomaly = soilMoistureImage.select('surface_soil_moisture_mm')
    .subtract(surfaceBaseline)
    .rename('surface_soil_moisture_anomaly_mm');

  var subsurfaceAnomaly = soilMoistureImage.select('subsurface_soil_moisture_mm')
    .subtract(subsurfaceBaseline)
    .rename('subsurface_soil_moisture_anomaly_mm');

  var profileAnomaly = soilMoistureImage.select('profile_soil_moisture_mm')
    .subtract(profileBaseline)
    .rename('profile_soil_moisture_anomaly_mm');

  // Compute percent anomalies
  var surfacePercentAnomaly = soilMoistureImage.select('surface_soil_moisture_mm')
    .subtract(surfaceBaseline)
    .divide(surfaceBaseline)
    .multiply(100)
    .rename('surface_soil_moisture_anomaly_percent');

  var subsurfacePercentAnomaly = soilMoistureImage.select('subsurface_soil_moisture_mm')
    .subtract(subsurfaceBaseline)
    .divide(subsurfaceBaseline)
    .multiply(100)
    .rename('subsurface_soil_moisture_anomaly_percent');

  var profilePercentAnomaly = soilMoistureImage.select('profile_soil_moisture_mm')
    .subtract(profileBaseline)
    .divide(profileBaseline)
    .multiply(100)
    .rename('profile_soil_moisture_anomaly_percent');

  return soilMoistureImage.addBands([
    surfaceAnomaly, subsurfaceAnomaly, profileAnomaly,
    surfacePercentAnomaly, subsurfacePercentAnomaly, profilePercentAnomaly
  ]);
}

/**
 * Aggregate soil moisture data to taluka level
 * @param {ee.Image} soilMoistureImage - Soil moisture image to aggregate
 * @param {ee.FeatureCollection} talukas - Maharashtra taluka boundaries
 * @return {ee.FeatureCollection} Taluka-level aggregated soil moisture
 */
function aggregateSoilMoistureToTalukas(soilMoistureImage, talukas) {
  utils.logProcessing('Aggregating soil moisture to talukas', {
    image_date: soilMoistureImage.date().format('YYYY-MM-dd'),
    taluka_count: talukas.size().getInfo()
  });

  // Use mean reducer for soil moisture (volumetric water content)
  return utils.aggregateToTalukas(
    soilMoistureImage,
    talukas,
    '.*_soil_moisture_.*',
    ee.Reducer.mean(),
    10000  // 10km scale for SMAP native resolution
  );
}

/**
 * Process monthly soil moisture for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.FeatureCollection} Monthly taluka-level soil moisture data
 */
function processMonthlySoilMoisture(year, month) {
  utils.logProcessing('Processing monthly soil moisture', {
    year: year,
    month: month
  });

  // Compute monthly composite
  var monthlyComposite = computeMonthlySoilMoisture(year, month);

  if (!monthlyComposite) {
    utils.logProcessing('No soil moisture data available for processing', {
      year: year,
      month: month
    });
    return null;
  }

  // Compute anomalies
  var soilMoistureAnomalies = computeSoilMoistureAnomalies(monthlyComposite);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaSoilMoisture = aggregateSoilMoistureToTalukas(soilMoistureAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaSoilMoisture.map(function(feature) {
    var surfaceMoisture = feature.get('surface_soil_moisture_mm_mean');
    var surfaceAnomaly = feature.get('surface_soil_moisture_anomaly_mm_mean');
    var subsurfaceMoisture = feature.get('subsurface_soil_moisture_mm_mean');
    var subsurfaceAnomaly = feature.get('subsurface_soil_moisture_anomaly_mm_mean');
    var profileMoisture = feature.get('profile_soil_moisture_mm_mean');
    var profileAnomaly = feature.get('profile_soil_moisture_anomaly_mm_mean');

    return feature
      .set('surface_soil_moisture_mm', surfaceMoisture)
      .set('surface_soil_moisture_anomaly_mm', surfaceAnomaly)
      .set('subsurface_soil_moisture_mm', subsurfaceMoisture)
      .set('subsurface_soil_moisture_anomaly_mm', subsurfaceAnomaly)
      .set('profile_soil_moisture_mm', profileMoisture)
      .set('profile_soil_moisture_anomaly_mm', profileAnomaly)
      .set('soil_moisture_category', categorizeSoilMoisture(surfaceMoisture))
      .set('drought_condition', categorizeDroughtCondition(surfaceAnomaly))
      .set('data_source', 'NASA_USDA_HSL_SMAP10KM')
      .set('processing_level', 'L3_MONTHLY')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '10km')
      .set('temporal_resolution', 'monthly');
  });

  return enrichedResults;
}

/**
 * Categorize soil moisture conditions for agricultural assessment
 * @param {ee.Number} surfaceMoisture - Surface soil moisture in mm
 * @return {ee.String} Soil moisture category
 */
function categorizeSoilMoisture(surfaceMoisture) {
  var moisture = ee.Number(surfaceMoisture);

  return ee.Algorithms.If(
    moisture.lt(5), 'very_dry',
    ee.Algorithms.If(
      moisture.lt(10), 'dry',
      ee.Algorithms.If(
        moisture.lt(20), 'moderate',
        ee.Algorithms.If(
          moisture.lt(30), 'wet',
          'very_wet'
        )
      )
    )
  );
}

/**
 * Categorize drought conditions based on soil moisture anomalies
 * @param {ee.Number} surfaceAnomaly - Surface soil moisture anomaly in mm
 * @return {ee.String} Drought condition category
 */
function categorizeDroughtCondition(surfaceAnomaly) {
  var anomaly = ee.Number(surfaceAnomaly);

  return ee.Algorithms.If(
    anomaly.lt(-10), 'severe_drought',
    ee.Algorithms.If(
      anomaly.lt(-5), 'moderate_drought',
      ee.Algorithms.If(
        anomaly.lt(-2), 'mild_drought',
        ee.Algorithms.If(
          anomaly.lt(2), 'normal',
          ee.Algorithms.If(
            anomaly.lt(5), 'above_normal',
            'much_above_normal'
          )
        )
      )
    )
  );
}

/**
 * Compute integrated drought indicator combining soil moisture with other datasets
 * @param {ee.FeatureCollection} soilMoistureData - Taluka soil moisture data
 * @param {ee.FeatureCollection} rainfallData - Corresponding rainfall data
 * @param {ee.FeatureCollection} ndviData - Corresponding NDVI data
 * @return {ee.FeatureCollection} Integrated drought indicators
 */
function computeIntegratedDroughtIndicator(soilMoistureData, rainfallData, ndviData) {
  utils.logProcessing('Computing integrated drought indicators', {
    soil_moisture_features: soilMoistureData.size().getInfo(),
    rainfall_features: rainfallData ? rainfallData.size().getInfo() : 0,
    ndvi_features: ndviData ? ndviData.size().getInfo() : 0
  });

  // This would require spatial joins between the datasets
  // For now, return soil moisture data with drought categorization

  var integratedResults = soilMoistureData.map(function(feature) {
    var surfaceAnomaly = feature.get('surface_soil_moisture_anomaly_mm_mean');

    return feature
      .set('integrated_drought_indicator', categorizeDroughtCondition(surfaceAnomaly))
      .set('drought_severity_score', computeDroughtSeverityScore(surfaceAnomaly));
  });

  return integratedResults;
}

/**
 * Compute drought severity score for prioritization
 * @param {ee.Number} soilMoistureAnomaly - Soil moisture anomaly in mm
 * @return {ee.Number} Drought severity score (0-100, higher = more severe)
 */
function computeDroughtSeverityScore(soilMoistureAnomaly) {
  var anomaly = ee.Number(soilMoistureAnomaly);

  // Convert anomaly to severity score (negative anomaly = drought)
  var severityScore = anomaly.multiply(-1).min(50);  // Cap at 50 for extreme cases

  return ee.Algorithms.If(
    anomaly.gte(0),  // No drought condition
    ee.Number(0),
    severityScore
  );
}

/**
 * Export monthly soil moisture data as CSV
 * @param {ee.FeatureCollection} soilMoistureData - Taluka soil moisture data to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlySoilMoistureCSV(soilMoistureData, year, month) {
  if (!soilMoistureData) {
    utils.logProcessing('Skipping CSV export - no data available', {
      year: year,
      month: month
    });
    return;
  }

  var filename = 'smap_soil_moisture_' + year + '_' + String(month).padStart(2, '0');

  var metadata = utils.createExportMetadata('SMAP_SOIL_MOISTURE', ee.Date.fromYMD(year, month, 15), {
    year: year,
    month: month,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    dataset: SMAP_DATASET,
    aggregation_level: 'taluka',
    products: 'surface_subsurface_profile',
    units: 'mm'
  });

  var enrichedData = soilMoistureData.map(function(feature) {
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
    return 'SMAP_' + filename;
  }, 3, 5000);

  utils.logProcessing('Soil moisture CSV export started', {
    filename: filename,
    feature_count: enrichedData.size().getInfo()
  });
}

/**
 * Export monthly soil moisture as Cloud-Optimized GeoTIFF
 * @param {ee.Image} soilMoistureImage - Soil moisture composite to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlySoilMoistureCOG(soilMoistureImage, year, month) {
  var filename = 'smap_soil_moisture_' + year + '_' + String(month).padStart(2, '0');

  var exportConfig = {
    image: soilMoistureImage.select('surface_soil_moisture_mm'),
    description: filename + '_cog',
    folder: OUTPUT_FOLDER,
    fileFormat: 'GeoTIFF',
    formatOptions: {
      cloudOptimized: true,
      compression: 'LZW'
    },
    region: boundaries.createMaharashtraUnion(boundaries.getMaharashtraTalukas(false)),
    scale: 10000,
    crs: 'EPSG:4326',
    maxPixels: 1e13
  };

  utils.retryTask(function() {
    Export.image.toDrive(exportConfig);
    return 'SMAP_COG_' + filename;
  }, 3, 5000);

  utils.logProcessing('Soil moisture COG export started', {
    filename: filename,
    scale: 10000
  });
}

/**
 * Batch process soil moisture data for multiple months
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessSoilMoisture(startYear, endYear) {
  utils.logProcessing('Starting soil moisture batch processing', {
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
        var monthlyData = processMonthlySoilMoisture(year, month);

        if (monthlyData) {
          exportMonthlySoilMoistureCSV(monthlyData, year, month);

          // Export COG for drought monitoring months (pre-monsoon and monsoon)
          if (month >= 3 && month <= 10) {
            var monthlyComposite = computeMonthlySoilMoisture(year, month);
            if (monthlyComposite) {
              var monthlyAnomalies = computeSoilMoistureAnomalies(monthlyComposite);
              exportMonthlySoilMoistureCOG(monthlyAnomalies, year, month);
            }
          }

          utils.logProcessing('Completed soil moisture processing for month', {
            year: year,
            month: month
          });
        }

      } catch (error) {
        utils.logProcessing('Error processing soil moisture for month', {
          year: year,
          month: month,
          error: error.message
        });
      }
    });
  });
}

// Export main functions
exports.loadSMAPData = loadSMAPData;
exports.applySMAPQualityFilter = applySMAPQualityFilter;
exports.computeMonthlySoilMoisture = computeMonthlySoilMoisture;
exports.computeSoilMoistureAnomalies = computeSoilMoistureAnomalies;
exports.aggregateSoilMoistureToTalukas = aggregateSoilMoistureToTalukas;
exports.processMonthlySoilMoisture = processMonthlySoilMoisture;
exports.computeIntegratedDroughtIndicator = computeIntegratedDroughtIndicator;
exports.exportMonthlySoilMoistureCSV = exportMonthlySoilMoistureCSV;
exports.exportMonthlySoilMoistureCOG = exportMonthlySoilMoistureCOG;
exports.batchProcessSoilMoisture = batchProcessSoilMoisture;