/**
 * NDVI Composite Generation for Maharashtra Groundwater Monitoring
 *
 * Generates monthly cloud-free NDVI composites using MODIS and Sentinel-2 data.
 * Primary processing with MODIS/061/MOD13Q1 and high-resolution enhancement
 * with COPERNICUS/S2 data for improved spatial resolution.
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Import required modules
var boundaries = require('users/mgp/gee-scripts/maharashtra_boundaries');
var utils = require('users/mgp/gee-scripts/utils');

// Configuration constants
var MODIS_DATASET = 'MODIS/061/MOD13Q1';
var SENTINEL2_DATASET = 'COPERNICUS/S2_SR_HARMONIZED';
var OUTPUT_FOLDER = 'maharashtra_ndvi_composites';
var BASELINE_START_YEAR = 2000;
var BASELINE_END_YEAR = 2020;

/**
 * Load MODIS NDVI data for a specific month
 * @param {number} year - Year to load data for
 * @param {number} month - Month to load data for (1-12)
 * @return {ee.ImageCollection} MODIS NDVI images for the month
 */
function loadMODISData(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var modis = ee.ImageCollection(MODIS_DATASET)
    .filterDate(startDate, endDate)
    .select(['NDVI', 'pixel_qa']);

  utils.logProcessing('Loaded MODIS data', {
    year: year,
    month: month,
    image_count: modis.size().getInfo()
  });

  return modis;
}

/**
 * Load Sentinel-2 data for high-resolution enhancement
 * @param {number} year - Year to load data for
 * @param {number} month - Month to load data for (1-12)
 * @return {ee.ImageCollection} Sentinel-2 images for the month
 */
function loadSentinel2Data(year, month) {
  var startDate = ee.Date.fromYMD(year, month, 1);
  var endDate = startDate.advance(1, 'month');

  var s2 = ee.ImageCollection(SENTINEL2_DATASET)
    .filterDate(startDate, endDate)
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))  // Filter cloudy images
    .select(['B4', 'B8', 'QA60']);  // Red, NIR, and cloud mask bands

  utils.logProcessing('Loaded Sentinel-2 data', {
    year: year,
    month: month,
    image_count: s2.size().getInfo()
  });

  return s2;
}

/**
 * Apply cloud masking to MODIS data using pixel QA
 * @param {ee.Image} modisImage - MODIS image to mask
 * @return {ee.Image} Cloud-masked MODIS image
 */
function applyMODISCloudMask(modisImage) {
  var qa = modisImage.select('pixel_qa');

  // MODIS pixel QA bits for cloud masking
  var cloudMask = qa.bitwiseAnd(ee.Number(2).pow(10)).neq(0);  // Bit 10: Adjacent cloud
  var shadowMask = qa.bitwiseAnd(ee.Number(2).pow(11)).neq(0);  // Bit 11: Shadow

  // Combine masks and apply
  var mask = cloudMask.or(shadowMask).not();
  var maskedImage = modisImage.select('NDVI').updateMask(mask);

  return modisImage.addBands(maskedImage.rename('NDVI_clean'));
}

/**
 * Apply cloud masking to Sentinel-2 data using QA60 band
 * @param {ee.Image} s2Image - Sentinel-2 image to mask
 * @return {ee.Image} Cloud-masked Sentinel-2 image
 */
function applySentinel2CloudMask(s2Image) {
  var qa = s2Image.select('QA60');

  // Sentinel-2 cloud confidence bits
  var cloudConfidence = qa.bitwiseAnd(ee.Number(3).lshift(10)).rightShift(10);

  // Keep only high confidence clear pixels (confidence = 0)
  var clearMask = cloudConfidence.eq(0);

  // Calculate NDVI from red and NIR bands
  var red = s2Image.select('B4').multiply(0.0001);  // Scale factor
  var nir = s2Image.select('B8').multiply(0.0001);  // Scale factor
  var ndvi = nir.subtract(red).divide(nir.add(red)).rename('NDVI');

  // Apply mask
  var maskedNdvi = ndvi.updateMask(clearMask);

  return s2Image.addBands(maskedNdvi.rename('NDVI_clean'));
}

/**
 * Create monthly MODIS NDVI composite
 * @param {number} year - Year for composite
 * @param {number} month - Month for composite (1-12)
 * @return {ee.Image} Monthly MODIS NDVI composite
 */
function createMODISComposite(year, month) {
  var modisData = loadMODISData(year, month);

  if (modisData.size().getInfo() === 0) {
    utils.logProcessing('No MODIS data available', { year: year, month: month });
    return null;
  }

  // Apply cloud masking
  var maskedData = modisData.map(applyMODISCloudMask);

  // Create composite using median (robust to outliers and clouds)
  var composite = maskedData.select('NDVI_clean').median()
    .set('system:time_start', ee.Date.fromYMD(year, month, 15).millis())
    .set('year', year)
    .set('month', month)
    .set('sensor', 'MODIS')
    .set('composite_method', 'median')
    .set('spatial_resolution', '250m');

  // Scale NDVI from MODIS scale (0-10000) to standard (-1 to 1)
  var scaledNdvi = composite.select('NDVI_clean')
    .multiply(0.0001)
    .rename('NDVI_scaled');

  return composite.addBands(scaledNdvi);
}

/**
 * Create monthly Sentinel-2 NDVI composite for high-resolution areas
 * @param {number} year - Year for composite
 * @param {number} month - Month for composite (1-12)
 * @return {ee.Image} Monthly Sentinel-2 NDVI composite
 */
function createSentinel2Composite(year, month) {
  var s2Data = loadSentinel2Data(year, month);

  if (s2Data.size().getInfo() === 0) {
    utils.logProcessing('No Sentinel-2 data available', { year: year, month: month });
    return null;
  }

  // Apply cloud masking and calculate NDVI
  var processedData = s2Data.map(applySentinel2CloudMask);

  // Create composite using median
  var composite = processedData.select('NDVI_clean').median()
    .set('system:time_start', ee.Date.fromYMD(year, month, 15).millis())
    .set('year', year)
    .set('month', month)
    .set('sensor', 'Sentinel-2')
    .set('composite_method', 'median')
    .set('spatial_resolution', '10m');

  return composite;
}

/**
 * Create hybrid MODIS/Sentinel-2 composite for improved resolution
 * @param {number} year - Year for composite
 * @param {number} month - Month for composite (1-12)
 * @return {ee.Image} Hybrid NDVI composite
 */
function createHybridComposite(year, month) {
  var modisComposite = createMODISComposite(year, month);
  var s2Composite = createSentinel2Composite(year, month);

  if (!modisComposite || !s2Composite) {
    utils.logProcessing('Insufficient data for hybrid composite', {
      year: year,
      month: month,
      modis_available: modisComposite !== null,
      s2_available: s2Composite !== null
    });
    return modisComposite || s2Composite;  // Return whichever is available
  }

  // Resample Sentinel-2 to MODIS resolution for comparison
  var s2Resampled = s2Composite.select('NDVI_clean')
    .resample('bilinear')
    .reproject({
      crs: modisComposite.projection(),
      scale: 250
    });

  // Create quality masks based on data availability
  var modisMask = modisComposite.select('NDVI_clean').mask().neq(0);
  var s2Mask = s2Resampled.select('NDVI_clean').mask().neq(0);

  // Use Sentinel-2 where available and high quality, MODIS otherwise
  var hybridNdvi = ee.Image(ee.Algorithms.If(
    s2Mask,
    s2Resampled.select('NDVI_clean'),
    modisComposite.select('NDVI_clean')
  )).rename('NDVI_hybrid');

  return ee.Image.cat([modisComposite, s2Composite, hybridNdvi])
    .set('system:time_start', ee.Date.fromYMD(year, month, 15).millis())
    .set('year', year)
    .set('month', month)
    .set('sensor', 'MODIS_Sentinel2_Hybrid')
    .set('composite_method', 'hybrid_median')
    .set('spatial_resolution', '250m_enhanced');
}

/**
 * Compute NDVI anomalies relative to baseline period
 * @param {ee.Image} ndviImage - NDVI composite image
 * @return {ee.Image} NDVI image with anomaly bands
 */
function computeNDVIAnomalies(ndviImage) {
  var year = ndviImage.get('year');
  var month = ndviImage.get('month');

  utils.logProcessing('Computing NDVI anomalies', {
    year: year,
    month: month
  });

  // Load baseline data for the same month across multiple years
  var baselineImages = [];

  for (var baselineYear = BASELINE_START_YEAR; baselineYear <= BASELINE_END_YEAR; baselineYear++) {
    var baselineComposite = createMODISComposite(baselineYear, month);
    if (baselineComposite) {
      baselineImages.push(baselineComposite.select('NDVI_scaled'));
    }
  }

  if (baselineImages.length === 0) {
    utils.logProcessing('No baseline data available for anomalies', {
      year: year,
      month: month
    });
    return ndviImage;
  }

  var baselineCollection = ee.ImageCollection(baselineImages);
  var baselineMean = baselineCollection.mean()
    .rename('NDVI_baseline_mean');

  // Compute anomaly
  var ndviBand = ndviImage.select('NDVI_scaled');
  var anomaly = ndviBand.subtract(baselineMean)
    .rename('NDVI_anomaly');

  // Compute percent anomaly
  var percentAnomaly = ndviBand.subtract(baselineMean)
    .divide(baselineMean)
    .multiply(100)
    .rename('NDVI_anomaly_percent');

  return ndviImage.addBands([anomaly, percentAnomaly]);
}

/**
 * Aggregate NDVI data to taluka level
 * @param {ee.Image} ndviImage - NDVI image to aggregate
 * @param {ee.FeatureCollection} talukas - Maharashtra taluka boundaries
 * @return {ee.FeatureCollection} Taluka-level aggregated NDVI
 */
function aggregateNDVItoTalukas(ndviImage, talukas) {
  utils.logProcessing('Aggregating NDVI to talukas', {
    image_date: ndviImage.date().format('YYYY-MM-dd'),
    taluka_count: talukas.size().getInfo()
  });

  // Use mean reducer for NDVI (vegetation index)
  return utils.aggregateToTalukas(
    ndviImage,
    talukas,
    'NDVI_.*',
    ee.Reducer.mean(),
    250  // 250m scale for MODIS-based composites
  );
}

/**
 * Process monthly NDVI composite for a specific month
 * @param {number} year - Year to process
 * @param {number} month - Month to process (1-12)
 * @return {ee.FeatureCollection} Monthly taluka-level NDVI data
 */
function processMonthlyNDVI(year, month) {
  utils.logProcessing('Processing monthly NDVI', {
    year: year,
    month: month
  });

  // Create hybrid composite
  var ndviComposite = createHybridComposite(year, month);

  if (!ndviComposite) {
    utils.logProcessing('No NDVI data available for processing', {
      year: year,
      month: month
    });
    return null;
  }

  // Compute anomalies
  var ndviAnomalies = computeNDVIAnomalies(ndviComposite);

  // Load taluka boundaries
  var talukas = boundaries.getTalukasWithArea(true);

  // Aggregate to taluka level
  var talukaNDVI = aggregateNDVItoTalukas(ndviAnomalies, talukas);

  // Add metadata and categorization
  var enrichedResults = talukaNDVI.map(function(feature) {
    var ndviMean = feature.get('NDVI_scaled_mean');
    var ndviAnomaly = feature.get('NDVI_anomaly_mean');
    var ndviPercentAnomaly = feature.get('NDVI_anomaly_percent_mean');

    return feature
      .set('ndvi_mean', ndviMean)
      .set('ndvi_anomaly', ndviAnomaly)
      .set('ndvi_anomaly_percent', ndviPercentAnomaly)
      .set('ndvi_category', categorizeNDVI(ndviMean))
      .set('vegetation_condition', categorizeVegetationCondition(ndviAnomaly))
      .set('data_source', 'MODIS_Sentinel2_Hybrid')
      .set('processing_level', 'L3_MONTHLY_COMPOSITE')
      .set('baseline_period', BASELINE_START_YEAR + '-' + BASELINE_END_YEAR)
      .set('spatial_resolution', '250m_enhanced')
      .set('temporal_resolution', 'monthly');
  });

  return enrichedResults;
}

/**
 * Categorize NDVI values for vegetation assessment
 * @param {ee.Number} ndvi - NDVI value
 * @return {ee.String} NDVI category
 */
function categorizeNDVI(ndvi) {
  var ndviValue = ee.Number(ndvi);

  return ee.Algorithms.If(
    ndviValue.lt(0.1), 'bare_soil',
    ee.Algorithms.If(
      ndviValue.lt(0.3), 'sparse_vegetation',
      ee.Algorithms.If(
        ndviValue.lt(0.5), 'moderate_vegetation',
        ee.Algorithms.If(
          ndviValue.lt(0.7), 'dense_vegetation',
          'very_dense_vegetation'
        )
      )
    )
  );
}

/**
 * Categorize vegetation condition based on NDVI anomalies
 * @param {ee.Number} ndviAnomaly - NDVI anomaly value
 * @return {ee.String} Vegetation condition category
 */
function categorizeVegetationCondition(ndviAnomaly) {
  var anomaly = ee.Number(ndviAnomaly);

  return ee.Algorithms.If(
    anomaly.lt(-0.1), 'degraded',
    ee.Algorithms.If(
      anomaly.lt(-0.05), 'slightly_degraded',
      ee.Algorithms.If(
        anomaly.lt(0.05), 'normal',
        ee.Algorithms.If(
          anomaly.lt(0.1), 'improved',
          'significantly_improved'
        )
      )
    )
  );
}

/**
 * Export monthly NDVI composite as Cloud-Optimized GeoTIFF
 * @param {ee.Image} ndviImage - NDVI composite to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyNDVICOG(ndviImage, year, month) {
  var filename = 'ndvi_composite_' + year + '_' + String(month).padStart(2, '0');

  var exportConfig = {
    image: ndviImage.select('NDVI_scaled'),
    description: filename + '_cog',
    folder: OUTPUT_FOLDER,
    fileFormat: 'GeoTIFF',
    formatOptions: {
      cloudOptimized: true,
      compression: 'LZW'
    },
    region: boundaries.createMaharashtraUnion(boundaries.getMaharashtraTalukas(false)),
    scale: 250,
    crs: 'EPSG:4326',
    maxPixels: 1e13
  };

  utils.retryTask(function() {
    Export.image.toDrive(exportConfig);
    return 'NDVI_COG_' + filename;
  }, 3, 5000);

  utils.logProcessing('NDVI COG export started', {
    filename: filename,
    scale: 250
  });
}

/**
 * Export monthly NDVI data as CSV
 * @param {ee.FeatureCollection} ndviData - Taluka NDVI data to export
 * @param {number} year - Year of data
 * @param {number} month - Month of data
 */
function exportMonthlyNDVICSV(ndviData, year, month) {
  if (!ndviData) {
    utils.logProcessing('Skipping CSV export - no data available', {
      year: year,
      month: month
    });
    return;
  }

  var filename = 'ndvi_monthly_' + year + '_' + String(month).padStart(2, '0');

  var metadata = utils.createExportMetadata('NDVI_MONTHLY_COMPOSITE', ee.Date.fromYMD(year, month, 15), {
    year: year,
    month: month,
    baseline_period: BASELINE_START_YEAR + '-' + BASELINE_END_YEAR,
    sensors: 'MODIS_061_MOD13Q1,COPERNICUS_S2_SR_HARMONIZED',
    aggregation_level: 'taluka',
    composite_method: 'hybrid_median'
  });

  var enrichedData = ndviData.map(function(feature) {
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
    return 'NDVI_' + filename;
  }, 3, 5000);

  utils.logProcessing('NDVI CSV export started', {
    filename: filename,
    feature_count: enrichedData.size().getInfo()
  });
}

/**
 * Batch process NDVI composites for multiple months
 * @param {number} startYear - Start year for batch processing
 * @param {number} endYear - End year for batch processing
 */
function batchProcessNDVI(startYear, endYear) {
  utils.logProcessing('Starting NDVI batch processing', {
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
        var monthlyData = processMonthlyNDVI(year, month);

        if (monthlyData) {
          exportMonthlyNDVICSV(monthlyData, year, month);

          // Export COG for key months (e.g., monsoon season)
          var hybridComposite = createHybridComposite(year, month);
          if (hybridComposite) {
            exportMonthlyNDVICOG(hybridComposite, year, month);
          }

          utils.logProcessing('Completed NDVI processing for month', {
            year: year,
            month: month
          });
        }

      } catch (error) {
        utils.logProcessing('Error processing NDVI for month', {
          year: year,
          month: month,
          error: error.message
        });
      }
    });
  });
}

// Export main functions
exports.loadMODISData = loadMODISData;
exports.loadSentinel2Data = loadSentinel2Data;
exports.applyMODISCloudMask = applyMODISCloudMask;
exports.applySentinel2CloudMask = applySentinel2CloudMask;
exports.createMODISComposite = createMODISComposite;
exports.createSentinel2Composite = createSentinel2Composite;
exports.createHybridComposite = createHybridComposite;
exports.computeNDVIAnomalies = computeNDVIAnomalies;
exports.aggregateNDVItoTalukas = aggregateNDVItoTalukas;
exports.processMonthlyNDVI = processMonthlyNDVI;
exports.exportMonthlyNDVICOG = exportMonthlyNDVICOG;
exports.exportMonthlyNDVICSV = exportMonthlyNDVICSV;
exports.batchProcessNDVI = batchProcessNDVI;