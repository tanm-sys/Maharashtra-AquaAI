"""
Geospatial Utilities for Maharashtra Groundwater Monitoring Pipeline

This module provides common geospatial operations, transformations, coordinate system
handling, spatial indexing, and geometry validation utilities for the pipeline.
"""

import geopandas as gpd
import pandas as pd
import numpy as np
import rasterio as rio
from rasterio.transform import from_bounds
from shapely.geometry import Point, Polygon, MultiPolygon, shape
from shapely.ops import unary_union
import pyproj
from typing import Union, List, Tuple, Optional, Dict, Any
import warnings
import logging
from pathlib import Path
import json


class CoordinateSystem:
    """Coordinate system definitions and transformations."""

    # Common CRS definitions
    WGS84 = "EPSG:4326"  # GPS/GNSS coordinates
    UTM_43N = "EPSG:32643"  # UTM Zone 43N (covers most of Maharashtra)
    UTM_44N = "EPSG:32644"  # UTM Zone 44N (eastern Maharashtra)
    WEB_MERCATOR = "EPSG:3857"  # Web Mercator (common in web maps)

    # Maharashtra-specific definitions
    MAHARASHTRA_STATE = "EPSG:4326"  # State boundary in WGS84
    MAHARASHTRA_UTM = "EPSG:32643"  # Primary UTM zone for Maharashtra

    @staticmethod
    def get_maharashtra_extent() -> Tuple[float, float, float, float]:
        """Get the approximate bounding box for Maharashtra state."""
        return (72.6, 17.0, 80.9, 22.1)  # (min_lon, min_lat, max_lon, max_lat)

    @staticmethod
    def get_utm_zone(lon: float) -> str:
        """Get appropriate UTM zone for a longitude in Maharashtra."""
        if lon < 76.5:
            return CoordinateSystem.UTM_43N
        else:
            return CoordinateSystem.UTM_44N


class GeometryValidator:
    """Geometry validation and repair utilities."""

    @staticmethod
    def validate_geometry(geom: Any) -> bool:
        """
        Validate if a geometry is valid.

        Args:
            geom: Shapely geometry object

        Returns:
            True if geometry is valid, False otherwise
        """
        try:
            return geom.is_valid if geom is not None else False
        except Exception:
            return False

    @staticmethod
    def repair_geometry(geom: Any) -> Any:
        """
        Attempt to repair an invalid geometry.

        Args:
            geom: Shapely geometry object

        Returns:
            Repaired geometry or None if repair fails
        """
        try:
            if geom is None or not geom.is_valid:
                return None

            # Try buffer(0) to fix self-intersections
            repaired = geom.buffer(0)
            return repaired if repaired.is_valid else None

        except Exception:
            return None

    @staticmethod
    def check_crs_consistency(gdfs: List[gpd.GeoDataFrame]) -> bool:
        """
        Check if all GeoDataFrames have consistent CRS.

        Args:
            gdfs: List of GeoDataFrames to check

        Returns:
            True if all have same CRS, False otherwise
        """
        if not gdfs:
            return True

        first_crs = gdfs[0].crs
        return all(gdf.crs == first_crs for gdf in gdfs)

    @staticmethod
    def ensure_crs(gdf: gpd.GeoDataFrame, target_crs: str) -> gpd.GeoDataFrame:
        """
        Ensure GeoDataFrame has the specified CRS.

        Args:
            gdf: Input GeoDataFrame
            target_crs: Target CRS to convert to

        Returns:
            GeoDataFrame with target CRS
        """
        if gdf.crs is None:
            gdf = gdf.set_crs(target_crs)
        elif str(gdf.crs) != target_crs:
            gdf = gdf.to_crs(target_crs)

        return gdf


class SpatialOperations:
    """Common spatial operations and transformations."""

    @staticmethod
    def clip_to_maharashtra(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Clip geometries to Maharashtra state boundary.

        Args:
            gdf: Input GeoDataFrame

        Returns:
            Clipped GeoDataFrame
        """
        maharashtra_bounds = CoordinateSystem.get_maharashtra_extent()
        maharashtra_poly = Polygon([
            (maharashtra_bounds[0], maharashtra_bounds[1]),
            (maharashtra_bounds[2], maharashtra_bounds[1]),
            (maharashtra_bounds[2], maharashtra_bounds[3]),
            (maharashtra_bounds[0], maharashtra_bounds[3])
        ])

        return gpd.clip(gdf, maharashtra_poly)

    @staticmethod
    def calculate_area_hectares(gdf: gpd.GeoDataFrame, column_name: str = 'area_ha') -> gpd.GeoDataFrame:
        """
        Calculate area in hectares for geometries.

        Args:
            gdf: Input GeoDataFrame
            column_name: Name for area column

        Returns:
            GeoDataFrame with area column added
        """
        # Ensure we're in a projected CRS for accurate area calculation
        if gdf.crs and 'EPSG:4326' in str(gdf.crs):
            gdf = gdf.to_crs(CoordinateSystem.MAHARASHTRA_UTM)

        gdf[column_name] = gdf.geometry.area / 10000  # Convert m² to hectares
        return gdf

    @staticmethod
    def create_spatial_index(gdf: gpd.GeoDataFrame) -> Any:
        """
        Create spatial index for efficient spatial queries.

        Args:
            gdf: Input GeoDataFrame

        Returns:
            Spatial index object
        """
        return gdf.sindex

    @staticmethod
    def spatial_join_within_distance(
        left_gdf: gpd.GeoDataFrame,
        right_gdf: gpd.GeoDataFrame,
        distance: float
    ) -> gpd.GeoDataFrame:
        """
        Perform spatial join for geometries within specified distance.

        Args:
            left_gdf: Left GeoDataFrame
            right_gdf: Right GeoDataFrame
            distance: Distance threshold in meters

        Returns:
            Joined GeoDataFrame
        """
        # Ensure same CRS
        if left_gdf.crs != right_gdf.crs:
            right_gdf = right_gdf.to_crs(left_gdf.crs)

        # Create buffers for distance-based join
        left_buffered = left_gdf.copy()
        left_buffered.geometry = left_gdf.geometry.buffer(distance)

        return gpd.sjoin(left_buffered, right_gdf, how='inner', predicate='intersects')


class RasterUtils:
    """Utilities for raster data operations."""

    @staticmethod
    def get_raster_bounds(raster_path: Union[str, Path]) -> Tuple[float, float, float, float]:
        """
        Get bounding box from raster file.

        Args:
            raster_path: Path to raster file

        Returns:
            Bounding box as (min_lon, min_lat, max_lon, max_lat)
        """
        with rio.open(raster_path) as src:
            bounds = src.bounds
            return (bounds.left, bounds.bottom, bounds.right, bounds.top)

    @staticmethod
    def raster_to_polygons(
        raster_path: Union[str, Path],
        band: int = 1,
        nodata_value: Optional[float] = None
    ) -> gpd.GeoDataFrame:
        """
        Convert raster to polygon features.

        Args:
            raster_path: Path to raster file
            band: Band number to process
            nodata_value: NoData value to exclude

        Returns:
            GeoDataFrame with polygon features
        """
        with rio.open(raster_path) as src:
            # Read raster data
            data = src.read(band)

            # Create mask for valid data
            if nodata_value is not None:
                mask = data != nodata_value
            else:
                mask = data == data  # All valid data

            # Get unique values
            unique_values = np.unique(data[mask])

            # Create polygons for each unique value
            polygons = []
            values = []

            for value in unique_values:
                if np.isnan(value):
                    continue

                # Create binary mask for this value
                value_mask = (data == value) & mask

                # Polygonize
                from rasterio.features import shapes
                for geom, _ in shapes(data, mask=value_mask, transform=src.transform):
                    polygons.append(shape(geom))
                    values.append(value)

        # Create GeoDataFrame
        gdf = gpd.GeoDataFrame({'value': values, 'geometry': polygons})
        gdf.crs = src.crs

        return gdf

    @staticmethod
    def sample_raster_at_points(
        raster_path: Union[str, Path],
        points_gdf: gpd.GeoDataFrame,
        band: int = 1
    ) -> gpd.GeoDataFrame:
        """
        Sample raster values at point locations.

        Args:
            raster_path: Path to raster file
            points_gdf: Points to sample at
            band: Band number to sample

        Returns:
            GeoDataFrame with sampled values
        """
        with rio.open(raster_path) as src:
            # Ensure points are in same CRS as raster
            if points_gdf.crs != src.crs:
                points_gdf = points_gdf.to_crs(src.crs)

            # Sample raster at point coordinates
            coords = [(x, y) for x, y in zip(points_gdf.geometry.x, points_gdf.geometry.y)]
            values = []

            for coord in coords:
                try:
                    value = src.sample([coord], band)[0][0]
                    values.append(value)
                except Exception:
                    values.append(np.nan)

        # Add sampled values to GeoDataFrame
        result_gdf = points_gdf.copy()
        result_gdf['sampled_value'] = values

        return result_gdf


class DataFrameUtils:
    """Utilities for GeoDataFrame operations."""

    @staticmethod
    def add_geometry_centroid(gdf: gpd.GeoDataFrame, column_name: str = 'centroid') -> gpd.GeoDataFrame:
        """
        Add centroid coordinates to GeoDataFrame.

        Args:
            gdf: Input GeoDataFrame
            column_name: Name for centroid column

        Returns:
            GeoDataFrame with centroid column
        """
        centroids = gdf.geometry.centroid
        gdf[column_name] = centroids
        return gdf

    @staticmethod
    def add_bounding_box(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Add bounding box coordinates to GeoDataFrame.

        Args:
            gdf: Input GeoDataFrame

        Returns:
            GeoDataFrame with bbox columns (minx, miny, maxx, maxy)
        """
        bounds = gdf.geometry.bounds
        gdf['bbox_minx'] = bounds['minx']
        gdf['bbox_miny'] = bounds['miny']
        gdf['bbox_maxx'] = bounds['maxx']
        gdf['bbox_maxy'] = bounds['maxy']
        return gdf

    @staticmethod
    def filter_by_geometry_type(gdf: gpd.GeoDataFrame, geom_type: str) -> gpd.GeoDataFrame:
        """
        Filter GeoDataFrame by geometry type.

        Args:
            gdf: Input GeoDataFrame
            geom_type: Geometry type ('Point', 'Polygon', 'LineString', etc.)

        Returns:
            Filtered GeoDataFrame
        """
        return gdf[gdf.geometry.type == geom_type]

    @staticmethod
    def explode_multigeometries(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Explode MultiGeometry objects into individual geometries.

        Args:
            gdf: Input GeoDataFrame

        Returns:
            GeoDataFrame with exploded geometries
        """
        return gdf.explode(index_parts=False).reset_index(drop=True)


class ValidationUtils:
    """Geospatial validation utilities."""

    @staticmethod
    def validate_taluka_coverage(
        data_gdf: gpd.GeoDataFrame,
        taluka_gdf: gpd.GeoDataFrame,
        coverage_threshold: float = 0.8
    ) -> Dict[str, Any]:
        """
        Validate that data covers taluka boundaries adequately.

        Args:
            data_gdf: Data GeoDataFrame
            taluka_gdf: Taluka boundaries GeoDataFrame
            coverage_threshold: Minimum coverage ratio required

        Returns:
            Validation results dictionary
        """
        results = {
            'total_talukas': len(taluka_gdf),
            'covered_talukas': 0,
            'coverage_ratio': 0.0,
            'missing_talukas': [],
            'validation_passed': False
        }

        # Ensure same CRS
        if data_gdf.crs != taluka_gdf.crs:
            taluka_gdf = taluka_gdf.to_crs(data_gdf.crs)

        # Find intersections
        intersections = gpd.overlay(data_gdf, taluka_gdf, how='intersection')

        if not intersections.empty:
            # Calculate coverage for each taluka
            taluka_coverage = {}
            for idx, taluka in taluka_gdf.iterrows():
                taluka_id = taluka.get('taluka_id', idx)
                taluka_geom = taluka.geometry

                # Find intersecting data geometries
                intersecting = data_gdf[data_gdf.intersects(taluka_geom)]

                if not intersecting.empty:
                    # Calculate intersection area
                    intersection = unary_union(intersecting.geometry)
                    coverage_area = intersection.intersection(taluka_geom).area
                    taluka_area = taluka_geom.area
                    coverage_ratio = coverage_area / taluka_area if taluka_area > 0 else 0

                    taluka_coverage[taluka_id] = coverage_ratio

            # Summarize results
            covered_talukas = [tid for tid, ratio in taluka_coverage.items() if ratio >= coverage_threshold]
            results['covered_talukas'] = len(covered_talukas)
            results['coverage_ratio'] = len(covered_talukas) / len(taluka_gdf) if len(taluka_gdf) > 0 else 0
            results['missing_talukas'] = [tid for tid, ratio in taluka_coverage.items() if ratio < coverage_threshold]
            results['validation_passed'] = results['coverage_ratio'] >= coverage_threshold

        return results

    @staticmethod
    def check_geometry_validity(gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Check validity of all geometries in GeoDataFrame.

        Args:
            gdf: Input GeoDataFrame

        Returns:
            Validation results dictionary
        """
        results = {
            'total_geometries': len(gdf),
            'valid_geometries': 0,
            'invalid_geometries': 0,
            'empty_geometries': 0,
            'invalid_indices': []
        }

        for idx, row in gdf.iterrows():
            geom = row.geometry

            if geom is None or geom.is_empty:
                results['empty_geometries'] += 1
            elif geom.is_valid:
                results['valid_geometries'] += 1
            else:
                results['invalid_geometries'] += 1
                results['invalid_indices'].append(idx)

        return results


class TransformationUtils:
    """Coordinate and geometry transformation utilities."""

    @staticmethod
    def transform_coordinates(
        gdf: gpd.GeoDataFrame,
        source_crs: str,
        target_crs: str
    ) -> gpd.GeoDataFrame:
        """
        Transform coordinate system of GeoDataFrame.

        Args:
            gdf: Input GeoDataFrame
            source_crs: Source CRS
            target_crs: Target CRS

        Returns:
            Transformed GeoDataFrame
        """
        if gdf.crs is None:
            gdf = gdf.set_crs(source_crs)

        return gdf.to_crs(target_crs)

    @staticmethod
    def simplify_geometries(
        gdf: gpd.GeoDataFrame,
        tolerance: float,
        preserve_topology: bool = True
    ) -> gpd.GeoDataFrame:
        """
        Simplify geometries to reduce complexity.

        Args:
            gdf: Input GeoDataFrame
            tolerance: Simplification tolerance
            preserve_topology: Whether to preserve topology

        Returns:
            Simplified GeoDataFrame
        """
        result_gdf = gdf.copy()
        result_gdf.geometry = gdf.geometry.simplify(tolerance, preserve_topology=preserve_topology)
        return result_gdf

    @staticmethod
    def densify_geometries(
        gdf: gpd.GeoDataFrame,
        distance: float
    ) -> gpd.GeoDataFrame:
        """
        Densify geometries by adding vertices.

        Args:
            gdf: Input GeoDataFrame
            distance: Maximum distance between vertices

        Returns:
            Densified GeoDataFrame
        """
        result_gdf = gdf.copy()

        def densify_line(geom):
            if geom.geom_type == 'LineString':
                return geom.interpolate(distance)
            elif geom.geom_type in ['Polygon', 'MultiPolygon']:
                # Densify exterior and interior rings
                if geom.geom_type == 'Polygon':
                    exterior = geom.exterior.interpolate(distance)
                    interiors = [interior.interpolate(distance) for interior in geom.interiors]
                    return Polygon(exterior, interiors)
                else:  # MultiPolygon
                    return MultiPolygon([
                        TransformationUtils.densify_line(Polygon(poly.exterior, poly.interiors)).geoms[0]
                        if poly.geom_type == 'Polygon' else poly
                        for poly in geom.geoms
                    ])
            return geom

        result_gdf.geometry = gdf.geometry.apply(densify_line)
        return result_gdf


class GeospatialUtils:
    """
    Main geospatial utilities class providing high-level operations.

    This class serves as the main interface for geospatial operations in the pipeline,
    combining functionality from all the specialized utility classes.
    """

    def __init__(self):
        """Initialize geospatial utilities."""
        self.logger = logging.getLogger('geospatial_utils')

    def validate_and_prepare_data(
        self,
        gdf: gpd.GeoDataFrame,
        target_crs: str = CoordinateSystem.MAHARASHTRA_UTM,
        repair_geometries: bool = True
    ) -> gpd.GeoDataFrame:
        """
        Validate and prepare geospatial data for processing.

        Args:
            gdf: Input GeoDataFrame
            target_crs: Target coordinate system
            repair_geometries: Whether to repair invalid geometries

        Returns:
            Validated and prepared GeoDataFrame
        """
        self.logger.info(f"Validating and preparing {len(gdf)} geometries")

        # Check geometry validity
        validity_results = ValidationUtils.check_geometry_validity(gdf)

        if validity_results['invalid_geometries'] > 0:
            self.logger.warning(f"Found {validity_results['invalid_geometries']} invalid geometries")

            if repair_geometries:
                self.logger.info("Attempting to repair invalid geometries")
                repaired_geometries = []

                for idx, row in gdf.iterrows():
                    if idx in validity_results['invalid_indices']:
                        repaired = GeometryValidator.repair_geometry(row.geometry)
                        if repaired is not None:
                            repaired_geometries.append((idx, repaired))
                        else:
                            self.logger.error(f"Could not repair geometry at index {idx}")
                    else:
                        repaired_geometries.append((idx, row.geometry))

                # Update geometries
                for idx, geom in repaired_geometries:
                    gdf.at[idx, 'geometry'] = geom

        # Ensure correct CRS
        gdf = GeometryValidator.ensure_crs(gdf, target_crs)

        # Add useful columns
        gdf = DataFrameUtils.add_bounding_box(gdf)
        gdf = DataFrameUtils.add_geometry_centroid(gdf)

        self.logger.info("Data validation and preparation completed")
        return gdf

    def calculate_spatial_statistics(
        self,
        gdf: gpd.GeoDataFrame,
        value_column: str,
        taluka_gdf: Optional[gpd.GeoDataFrame] = None
    ) -> Dict[str, Any]:
        """
        Calculate spatial statistics for the data.

        Args:
            gdf: Input GeoDataFrame with data values
            value_column: Column containing values to analyze
            taluka_gdf: Optional taluka boundaries for zonal statistics

        Returns:
            Dictionary with spatial statistics
        """
        stats = {
            'total_features': len(gdf),
            'total_area': gdf.geometry.area.sum() / 10000,  # hectares
            'mean_value': gdf[value_column].mean(),
            'std_value': gdf[value_column].std(),
            'min_value': gdf[value_column].min(),
            'max_value': gdf[value_column].max(),
            'median_value': gdf[value_column].median()
        }

        # Add spatial distribution statistics
        if gdf.crs and 'EPSG:4326' in str(gdf.crs):
            # Calculate centroid statistics
            centroids = gdf.geometry.centroid
            stats['centroid_bounds'] = {
                'min_lon': centroids.x.min(),
                'max_lon': centroids.x.max(),
                'min_lat': centroids.y.min(),
                'max_lat': centroids.y.max()
            }

        # Add zonal statistics if taluka boundaries provided
        if taluka_gdf is not None:
            zonal_stats = self._calculate_zonal_statistics(gdf, value_column, taluka_gdf)
            stats['zonal'] = zonal_stats

        return stats

    def _calculate_zonal_statistics(
        self,
        data_gdf: gpd.GeoDataFrame,
        value_column: str,
        zones_gdf: gpd.GeoDataFrame
    ) -> Dict[str, Any]:
        """Calculate zonal statistics for data within zones."""
        # Ensure same CRS
        if data_gdf.crs != zones_gdf.crs:
            zones_gdf = zones_gdf.to_crs(data_gdf.crs)

        # Spatial join to assign zones to data points
        joined = gpd.sjoin(data_gdf, zones_gdf, how='left', predicate='within')

        # Calculate statistics by zone
        zonal_stats = {}
        for zone_id in zones_gdf.index:
            zone_data = joined[joined.index_right == zone_id]
            if not zone_data.empty:
                zonal_stats[f'zone_{zone_id}'] = {
                    'count': len(zone_data),
                    'mean': zone_data[value_column].mean(),
                    'std': zone_data[value_column].std(),
                    'min': zone_data[value_column].min(),
                    'max': zone_data[value_column].max()
                }

        return zonal_stats


# Convenience functions for common operations
def load_geodata(file_path: Union[str, Path], **kwargs) -> gpd.GeoDataFrame:
    """Load geospatial data from file."""
    return gpd.read_file(file_path, **kwargs)


def save_geodata(gdf: gpd.GeoDataFrame, file_path: Union[str, Path], **kwargs) -> None:
    """Save geospatial data to file."""
    gdf.to_file(file_path, **kwargs)


def create_point_grid(bounds: Tuple[float, float, float, float], spacing: float) -> gpd.GeoDataFrame:
    """
    Create a regular grid of points within bounds.

    Args:
        bounds: (min_lon, min_lat, max_lon, max_lat)
        spacing: Spacing between points in degrees

    Returns:
        GeoDataFrame with point grid
    """
    min_lon, min_lat, max_lon, max_lat = bounds

    # Create grid coordinates
    lon_coords = np.arange(min_lon, max_lon + spacing, spacing)
    lat_coords = np.arange(min_lat, max_lat + spacing, spacing)

    # Create point geometries
    points = []
    for lon in lon_coords:
        for lat in lat_coords:
            points.append(Point(lon, lat))

    # Create GeoDataFrame
    gdf = gpd.GeoDataFrame(geometry=points, crs=CoordinateSystem.WGS84)
    gdf['longitude'] = [p.x for p in gdf.geometry]
    gdf['latitude'] = [p.y for p in gdf.geometry]

    return gdf