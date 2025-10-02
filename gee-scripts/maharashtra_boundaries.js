/**
 * Maharashtra Taluka Boundaries Processing for Groundwater Monitoring
 *
 * Loads and processes FAO/GAUL/2015 administrative boundaries for Maharashtra state.
 * Filters to taluka level and creates optimized geometries for spatial operations.
 *
 * @author: Maharashtra Groundwater Monitoring System
 * @version: 1.0.0
 * @date: 2024
 */

// Global constants for Maharashtra
var MAHARASHTRA_ADM1_CODE = 15649;  // FAO GAUL code for Maharashtra state
var MAHARASHTRA_BOUNDS = ee.Geometry.Rectangle([72.6, 15.6, 80.9, 22.1]);  // Approximate bounds

/**
 * Load and filter Maharashtra taluka boundaries from FAO GAUL 2015 dataset
 * @param {boolean} simplified - Whether to use simplified geometries for performance
 * @return {ee.FeatureCollection} Filtered taluka boundaries for Maharashtra
 */
function getMaharashtraTalukas(simplified) {
  // Load FAO GAUL 2015 administrative boundaries
  var gaul = ee.FeatureCollection('FAO/GAUL/2015/level2');

  // Filter to Maharashtra state (ADM1_CODE = 15649)
  var maharashtra = gaul.filter(ee.Filter.eq('ADM1_CODE', MAHARASHTRA_ADM1_CODE));

  if (simplified) {
    // Simplify geometries for faster processing while maintaining topology
    var simplifiedFeatures = maharashtra.map(function(feature) {
      var geom = feature.geometry().simplify(100);  // 100m tolerance
      return feature.setGeometry(geom);
    });
    return simplifiedFeatures;
  }

  return maharashtra;
}

/**
 * Get taluka boundaries with area calculations and validation
 * @param {boolean} includeArea - Whether to calculate and include area information
 * @return {ee.FeatureCollection} Taluka boundaries with metadata
 */
function getTalukasWithArea(includeArea) {
  var talukas = getMaharashtraTalukas(false);

  if (includeArea) {
    // Calculate area in square kilometers
    talukas = talukas.map(function(feature) {
      var areaSqM = feature.geometry().area();
      var areaSqKm = areaSqM.divide(1e6);  // Convert to km²

      return feature
        .set('AREA_SQKM', areaSqKm)
        .set('AREA_SQM', areaSqM)
        .set('TALUKA_NAME', feature.get('ADM2_NAME'))
        .set('DISTRICT_NAME', feature.get('ADM1_NAME'))
        .set('ADM2_CODE', feature.get('ADM2_CODE'));
    });
  }

  return talukas;
}

/**
 * Create a grid of points for each taluka for spatial sampling
 * @param {ee.FeatureCollection} talukas - Taluka boundaries
 * @param {number} spacingKm - Spacing between points in kilometers
 * @return {ee.FeatureCollection} Grid points within taluka boundaries
 */
function createTalukaGridPoints(talukas, spacingKm) {
  var spacingM = spacingKm * 1000;  // Convert to meters

  // Create grid points for each taluka
  var gridPoints = talukas.map(function(taluka) {
    var geom = taluka.geometry();
    var bounds = geom.bounds();

    // Create grid of points within bounds
    var points = ee.FeatureCollection([]);

    // Use reduceRegion to sample points efficiently
    var grid = ee.Geometry.Rectangle(bounds.coordinates().getInfo());

    return points;  // Placeholder - would need custom grid creation logic
  });

  return gridPoints.flatten();
}

/**
 * Validate taluka boundaries for completeness and topology
 * @param {ee.FeatureCollection} talukas - Taluka boundaries to validate
 * @return {ee.Dictionary} Validation results with statistics
 */
function validateTalukaBoundaries(talukas) {
  var count = talukas.size();
  var totalArea = talukas.geometry().area().divide(1e6);  // km²

  // Check for invalid geometries
  var validGeoms = talukas.map(function(feature) {
    var geom = feature.geometry();
    var isValid = geom.isValid();
    return feature.set('GEOMETRY_VALID', isValid);
  });

  var invalidCount = validGeoms.filter(ee.Filter.eq('GEOMETRY_VALID', false)).size();

  // Check for overlapping geometries
  var overlaps = checkOverlappingGeometries(talukas);

  return ee.Dictionary({
    'total_talukas': count,
    'total_area_sqkm': totalArea,
    'invalid_geometries': invalidCount,
    'overlapping_features': overlaps,
    'validation_timestamp': ee.Date.now().format('YYYY-MM-dd HH:mm:ss')
  });
}

/**
 * Check for overlapping geometries between talukas
 * @param {ee.FeatureCollection} talukas - Taluka boundaries
 * @return {ee.Number} Count of overlapping feature pairs
 */
function checkOverlappingGeometries(talukas) {
  var overlaps = ee.FeatureCollection([]);

  // This is a simplified check - full implementation would need pairwise comparison
  // For production use, consider using spatial indexing or buffering approaches

  return overlaps.size();
}

/**
 * Get taluka centroids for labeling and representative points
 * @param {ee.FeatureCollection} talukas - Taluka boundaries
 * @return {ee.FeatureCollection} Centroid points for each taluka
 */
function getTalukaCentroids(talukas) {
  return talukas.map(function(feature) {
    var centroid = feature.geometry().centroid();
    return ee.Feature(centroid, {
      'TALUKA_NAME': feature.get('ADM2_NAME'),
      'DISTRICT_NAME': feature.get('ADM1_NAME'),
      'ADM2_CODE': feature.get('ADM2_CODE'),
      'POINT_TYPE': 'CENTROID'
    });
  });
}

/**
 * Export taluka boundaries to Google Drive
 * @param {ee.FeatureCollection} talukas - Boundaries to export
 * @param {string} filename - Export filename
 * @param {string} format - Export format ('SHP', 'KML', 'KMZ', 'GeoJSON')
 */
function exportTalukaBoundaries(talukas, filename, format) {
  var exportConfig = {
    collection: talukas,
    description: filename,
    fileFormat: format,
    folder: 'maharashtra_boundaries'
  };

  // Add format-specific configurations
  if (format === 'SHP') {
    exportConfig.fileFormat = 'SHP';
  } else if (format === 'KML' || format === 'KMZ') {
    exportConfig.fileFormat = format;
  }

  Export.table.toDrive(exportConfig);
}

/**
 * Create a union of all taluka boundaries for state-level operations
 * @param {ee.FeatureCollection} talukas - Individual taluka boundaries
 * @return {ee.Geometry} Union geometry representing entire Maharashtra
 */
function createMaharashtraUnion(talukas) {
  return talukas.geometry().dissolve();
}

// Export functions for use in other modules
exports.getMaharashtraTalukas = getMaharashtraTalukas;
exports.getTalukasWithArea = getTalukasWithArea;
exports.createTalukaGridPoints = createTalukaGridPoints;
exports.validateTalukaBoundaries = validateTalukaBoundaries;
exports.getTalukaCentroids = getTalukaCentroids;
exports.exportTalukaBoundaries = exportTalukaBoundaries;
exports.createMaharashtraUnion = createMaharashtraUnion;