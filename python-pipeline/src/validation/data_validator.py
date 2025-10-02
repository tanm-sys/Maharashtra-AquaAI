"""
Data Validation Module for Maharashtra Groundwater Monitoring Pipeline

This module provides comprehensive data integrity checks, spatial validation,
temporal consistency validation, and metadata validation for the pipeline.
"""

import pandas as pd
import geopandas as gpd
import numpy as np
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
import json
import warnings

from ..config.pipeline_config import get_config
from ..utils.geospatial_utils import (
    GeospatialUtils, CoordinateSystem, GeometryValidator,
    ValidationUtils, SpatialOperations
)


@dataclass
class ValidationResult:
    """Result of a validation check."""

    check_name: str
    passed: bool
    severity: str  # 'error', 'warning', 'info'
    message: str
    details: Optional[Dict[str, Any]] = None
    affected_rows: Optional[List[int]] = None
    fix_suggestion: Optional[str] = None


@dataclass
class ValidationReport:
    """Comprehensive validation report."""

    dataset_name: str
    validation_time: datetime
    total_checks: int
    passed_checks: int
    failed_checks: int
    warning_checks: int
    results: List[ValidationResult]
    overall_status: str  # 'valid', 'warning', 'invalid'
    summary: Dict[str, Any]

    def add_result(self, result: ValidationResult) -> None:
        """Add a validation result to the report."""
        self.results.append(result)

        if result.passed:
            self.passed_checks += 1
        elif result.severity == 'error':
            self.failed_checks += 1
        elif result.severity == 'warning':
            self.warning_checks += 1

        # Update overall status
        if self.failed_checks > 0:
            self.overall_status = 'invalid'
        elif self.warning_checks > 0:
            self.overall_status = 'warning'
        else:
            self.overall_status = 'valid'


class DataValidator:
    """
    Comprehensive data validator for geospatial and temporal data.

    Performs various validation checks including completeness, range validation,
    spatial integrity, temporal consistency, and metadata validation.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the data validator.

        Args:
            config: Configuration dictionary for validation rules
        """
        self.config = config or {}
        self.logger = logging.getLogger('DataValidator')
        self.geospatial_utils = GeospatialUtils()

        # Load validation thresholds from config
        self.completeness_threshold = self.config.get('completeness_threshold', 0.95)
        self.outlier_threshold = self.config.get('outlier_threshold', 3.0)
        self.spatial_tolerance = self.config.get('spatial_tolerance', 0.001)
        self.temporal_gap_threshold = self.config.get('temporal_gap_threshold', 3)

    def validate_dataset(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        dataset_name: str,
        taluka_boundaries: Optional[gpd.GeoDataFrame] = None,
        **kwargs
    ) -> ValidationReport:
        """
        Perform comprehensive validation on a dataset.

        Args:
            data: DataFrame or GeoDataFrame to validate
            dataset_name: Name of the dataset for reporting
            taluka_boundaries: Optional taluka boundaries for spatial validation
            **kwargs: Additional validation parameters

        Returns:
            ValidationReport with results of all checks
        """
        self.logger.info(f"Starting validation for dataset: {dataset_name}")

        report = ValidationReport(
            dataset_name=dataset_name,
            validation_time=datetime.now(),
            total_checks=0,
            passed_checks=0,
            failed_checks=0,
            warning_checks=0,
            results=[],
            overall_status='valid',
            summary={}
        )

        # Basic data integrity checks
        self._validate_data_integrity(data, report)

        # Data type validation
        self._validate_data_types(data, report)

        # Range and value validation
        self._validate_ranges(data, report)

        # Completeness validation
        self._validate_completeness(data, report)

        # Spatial validation (if geospatial data)
        if isinstance(data, gpd.GeoDataFrame):
            self._validate_spatial(data, report, taluka_boundaries)

        # Temporal validation
        self._validate_temporal(data, report)

        # Metadata validation
        self._validate_metadata(data, report)

        # Custom validation rules
        self._validate_custom_rules(data, report, **kwargs)

        # Generate summary
        report.summary = self._generate_validation_summary(data, report)

        self.logger.info(f"Validation completed for {dataset_name}. "
                        f"Status: {report.overall_status} "
                        f"({report.passed_checks}/{report.total_checks} passed)")

        return report

    def _validate_data_integrity(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate basic data integrity."""
        # Check for duplicate rows
        duplicate_count = data.duplicated().sum()
        result = ValidationResult(
            check_name='duplicate_rows',
            passed=duplicate_count == 0,
            severity='error' if duplicate_count > 0 else 'info',
            message=f"Found {duplicate_count} duplicate rows",
            details={'duplicate_count': duplicate_count}
        )
        report.add_result(result)

        # Check for all-NaN columns
        nan_columns = []
        for col in data.columns:
            if data[col].isna().all():
                nan_columns.append(col)

        result = ValidationResult(
            check_name='all_nan_columns',
            passed=len(nan_columns) == 0,
            severity='warning',
            message=f"Found {len(nan_columns)} columns with all NaN values",
            details={'nan_columns': nan_columns}
        )
        report.add_result(result)

        # Check for mixed data types in columns
        mixed_type_columns = []
        for col in data.columns:
            if col != 'geometry':  # Skip geometry column
                unique_types = set(data[col].dropna().apply(type))
                if len(unique_types) > 1:
                    mixed_type_columns.append(col)

        result = ValidationResult(
            check_name='mixed_data_types',
            passed=len(mixed_type_columns) == 0,
            severity='warning',
            message=f"Found {len(mixed_type_columns)} columns with mixed data types",
            details={'mixed_type_columns': mixed_type_columns}
        )
        report.add_result(result)

    def _validate_data_types(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate data types match expected types."""

        # Check for expected numeric columns
        expected_numeric = self.config.get('expected_numeric_columns', [])
        non_numeric_found = []

        for col in expected_numeric:
            if col in data.columns and not pd.api.types.is_numeric_dtype(data[col]):
                non_numeric_found.append(col)

        result = ValidationResult(
            check_name='expected_numeric_types',
            passed=len(non_numeric_found) == 0,
            severity='error',
            message=f"Found {len(non_numeric_found)} columns expected to be numeric but are not",
            details={'non_numeric_columns': non_numeric_found}
        )
        report.add_result(result)

        # Check for expected datetime columns
        expected_datetime = self.config.get('expected_datetime_columns', [])
        non_datetime_found = []

        for col in expected_datetime:
            if col in data.columns and not pd.api.types.is_datetime64_any_dtype(data[col]):
                non_datetime_found.append(col)

        result = ValidationResult(
            check_name='expected_datetime_types',
            passed=len(non_datetime_found) == 0,
            severity='error',
            message=f"Found {len(non_datetime_found)} columns expected to be datetime but are not",
            details={'non_datetime_columns': non_datetime_found}
        )
        report.add_result(result)

    def _validate_ranges(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate data values are within expected ranges."""

        range_checks = self.config.get('range_checks', {})

        for column, range_config in range_checks.items():
            if column not in data.columns:
                continue

            violations = []
            values = data[column].dropna()

            # Check minimum value
            if 'min' in range_config:
                min_val = range_config['min']
                below_min = values < min_val
                if below_min.any():
                    violations.extend(values[below_min].index.tolist())

            # Check maximum value
            if 'max' in range_config:
                max_val = range_config['max']
                above_max = values > max_val
                if above_max.any():
                    violations.extend(values[above_max].index.tolist())

            result = ValidationResult(
                check_name=f'range_check_{column}',
                passed=len(violations) == 0,
                severity='error',
                message=f"Found {len(violations)} values outside expected range for column {column}",
                details={
                    'violations': len(violations),
                    'range_config': range_config
                },
                affected_rows=violations[:100]  # Limit to first 100 for performance
            )
            report.add_result(result)

        # Check for outliers using IQR method
        numeric_columns = data.select_dtypes(include=[np.number]).columns

        for col in numeric_columns:
            if col == 'geometry':
                continue

            values = data[col].dropna()

            if len(values) < 4:  # Need at least 4 values for IQR
                continue

            Q1 = values.quantile(0.25)
            Q3 = values.quantile(0.75)
            IQR = Q3 - Q1

            lower_bound = Q1 - self.outlier_threshold * IQR
            upper_bound = Q3 + self.outlier_threshold * IQR

            outliers = values[(values < lower_bound) | (values > upper_bound)]

            result = ValidationResult(
                check_name=f'outlier_detection_{col}',
                passed=len(outliers) == 0,
                severity='warning',
                message=f"Found {len(outliers)} potential outliers in column {col}",
                details={
                    'outlier_count': len(outliers),
                    'outlier_threshold': self.outlier_threshold,
                    'lower_bound': lower_bound,
                    'upper_bound': upper_bound
                },
                affected_rows=outliers.index.tolist()[:100]
            )
            report.add_result(result)

    def _validate_completeness(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate data completeness."""

        # Overall completeness
        total_values = data.shape[0] * data.shape[1]
        missing_values = data.isna().sum().sum()
        completeness_ratio = 1 - (missing_values / total_values) if total_values > 0 else 1

        result = ValidationResult(
            check_name='overall_completeness',
            passed=completeness_ratio >= self.completeness_threshold,
            severity='error' if completeness_ratio < self.completeness_threshold else 'info',
            message=f"Overall data completeness: {completeness_ratio:.2%}",
            details={
                'completeness_ratio': completeness_ratio,
                'missing_values': missing_values,
                'total_values': total_values,
                'threshold': self.completeness_threshold
            }
        )
        report.add_result(result)

        # Column-wise completeness
        required_columns = self.config.get('required_columns', [])

        for col in data.columns:
            if col == 'geometry':
                continue

            missing_count = data[col].isna().sum()
            completeness_ratio = 1 - (missing_count / len(data)) if len(data) > 0 else 1

            is_required = col in required_columns
            threshold = self.completeness_threshold if is_required else 0.8

            result = ValidationResult(
                check_name=f'completeness_{col}',
                passed=completeness_ratio >= threshold,
                severity='error' if is_required and completeness_ratio < threshold else 'warning',
                message=f"Column {col} completeness: {completeness_ratio:.2%}",
                details={
                    'column': col,
                    'completeness_ratio': completeness_ratio,
                    'missing_count': missing_count,
                    'is_required': is_required,
                    'threshold': threshold
                }
            )
            report.add_result(result)

    def _validate_spatial(
        self,
        data: gpd.GeoDataFrame,
        report: ValidationReport,
        taluka_boundaries: Optional[gpd.GeoDataFrame] = None
    ) -> None:
        """Validate spatial data integrity."""

        # Check geometry validity
        validity_results = ValidationUtils.check_geometry_validity(data)

        result = ValidationResult(
            check_name='geometry_validity',
            passed=validity_results['invalid_geometries'] == 0,
            severity='error',
            message=f"Found {validity_results['invalid_geometries']} invalid geometries",
            details=validity_results
        )
        report.add_result(result)

        # Check CRS consistency
        if data.crs is None:
            result = ValidationResult(
                check_name='crs_defined',
                passed=False,
                severity='error',
                message="No coordinate reference system defined",
                details={'crs': None}
            )
            report.add_result(result)
        else:
            expected_crs = self.config.get('expected_crs', 'EPSG:4326')
            result = ValidationResult(
                check_name='crs_match',
                passed=str(data.crs) == expected_crs,
                severity='warning',
                message=f"CRS mismatch: expected {expected_crs}, got {data.crs}",
                details={'expected_crs': expected_crs, 'actual_crs': str(data.crs)}
            )
            report.add_result(result)

        # Check spatial coverage if taluka boundaries provided
        if taluka_boundaries is not None:
            coverage_results = ValidationUtils.validate_taluka_coverage(
                data, taluka_boundaries, coverage_threshold=self.completeness_threshold
            )

            result = ValidationResult(
                check_name='taluka_coverage',
                passed=coverage_results['validation_passed'],
                severity='error' if not coverage_results['validation_passed'] else 'info',
                message=f"Taluka coverage: {coverage_results['coverage_ratio']:.2%}",
                details=coverage_results
            )
            report.add_result(result)

        # Check for reasonable coordinate ranges (assuming WGS84)
        if data.crs and 'EPSG:4326' in str(data.crs):
            bounds = data.total_bounds
            reasonable_bounds = CoordinateSystem.get_maharashtra_extent()

            # Check if data falls within reasonable bounds for Maharashtra
            within_bounds = (
                bounds[0] >= reasonable_bounds[0] - 1 and  # min_lon
                bounds[1] >= reasonable_bounds[1] - 1 and  # min_lat
                bounds[2] <= reasonable_bounds[2] + 1 and  # max_lon
                bounds[3] <= reasonable_bounds[3] + 1     # max_lat
            )

            result = ValidationResult(
                check_name='reasonable_coordinates',
                passed=within_bounds,
                severity='warning',
                message="Coordinates may be outside Maharashtra region",
                details={
                    'data_bounds': bounds,
                    'maharashtra_bounds': reasonable_bounds,
                    'within_bounds': within_bounds
                }
            )
            report.add_result(result)

    def _validate_temporal(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate temporal consistency."""

        # Find datetime columns
        datetime_columns = []
        for col in data.columns:
            if pd.api.types.is_datetime64_any_dtype(data[col]):
                datetime_columns.append(col)

        if not datetime_columns:
            # No datetime columns to validate
            return

        for col in datetime_columns:
            # Check for chronological ordering
            if len(data[col].dropna()) > 1:
                sorted_data = data[col].dropna().sort_values()
                is_sorted = (sorted_data == data[col].dropna()).all()

                result = ValidationResult(
                    check_name=f'chronological_order_{col}',
                    passed=is_sorted,
                    severity='warning',
                    message=f"Datetime column {col} is not in chronological order",
                    details={'is_sorted': is_sorted}
                )
                report.add_result(result)

            # Check for temporal gaps
            gaps = self._find_temporal_gaps(data[col].dropna())

            result = ValidationResult(
                check_name=f'temporal_gaps_{col}',
                passed=len(gaps) == 0,
                severity='warning',
                message=f"Found {len(gaps)} temporal gaps in column {col}",
                details={'gaps': gaps, 'gap_threshold': self.temporal_gap_threshold}
            )
            report.add_result(result)

            # Check for duplicate timestamps
            duplicate_timestamps = data[col].duplicated().sum()

            result = ValidationResult(
                check_name=f'duplicate_timestamps_{col}',
                passed=duplicate_timestamps == 0,
                severity='error',
                message=f"Found {duplicate_timestamps} duplicate timestamps in column {col}",
                details={'duplicate_count': duplicate_timestamps}
            )
            report.add_result(result)

    def _find_temporal_gaps(self, datetime_series: pd.Series) -> List[Dict[str, Any]]:
        """Find temporal gaps in datetime series."""
        gaps = []

        if len(datetime_series) < 2:
            return gaps

        # Sort and get differences
        sorted_series = datetime_series.sort_values()
        diffs = sorted_series.diff().dropna()

        # Find gaps larger than threshold
        for idx, diff in diffs.items():
            if pd.Timedelta(diff) > pd.Timedelta(days=self.temporal_gap_threshold * 30):  # Approximate months
                gap_info = {
                    'start_date': sorted_series[sorted_series.index.get_loc(idx) - 1],
                    'end_date': sorted_series[idx],
                    'gap_days': pd.Timedelta(diff).days
                }
                gaps.append(gap_info)

        return gaps

    def _validate_metadata(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> None:
        """Validate dataset metadata."""

        # Check for required metadata attributes
        required_metadata = self.config.get('required_metadata', [])

        for meta_attr in required_metadata:
            has_attr = hasattr(data, meta_attr) or meta_attr in data.attrs

            result = ValidationResult(
                check_name=f'metadata_{meta_attr}',
                passed=has_attr,
                severity='error',
                message=f"Required metadata '{meta_attr}' is missing",
                details={'metadata_attribute': meta_attr, 'has_attribute': has_attr}
            )
            report.add_result(result)

        # Check data shape is reasonable
        if len(data) == 0:
            result = ValidationResult(
                check_name='non_empty_dataset',
                passed=False,
                severity='error',
                message="Dataset is empty",
                details={'row_count': len(data), 'column_count': len(data.columns)}
            )
            report.add_result(result)
        elif len(data) < 10:
            result = ValidationResult(
                check_name='minimum_rows',
                passed=False,
                severity='warning',
                message=f"Dataset has very few rows ({len(data)})",
                details={'row_count': len(data)}
            )
            report.add_result(result)

    def _validate_custom_rules(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport,
        **kwargs
    ) -> None:
        """Apply custom validation rules."""

        custom_validators = self.config.get('custom_validators', [])

        for validator_config in custom_validators:
            validator_name = validator_config.get('name', 'custom_validator')
            validator_func = validator_config.get('function')

            if validator_func and callable(validator_func):
                try:
                    custom_result = validator_func(data, **kwargs)

                    if isinstance(custom_result, ValidationResult):
                        report.add_result(custom_result)
                    else:
                        # Assume it's a tuple (passed, message, details)
                        passed, message, details = custom_result
                        result = ValidationResult(
                            check_name=validator_name,
                            passed=passed,
                            severity='error' if not passed else 'info',
                            message=message,
                            details=details or {}
                        )
                        report.add_result(result)

                except Exception as e:
                    result = ValidationResult(
                        check_name=validator_name,
                        passed=False,
                        severity='error',
                        message=f"Custom validator '{validator_name}' failed: {str(e)}",
                        details={'error': str(e)}
                    )
                    report.add_result(result)

    def _generate_validation_summary(
        self,
        data: Union[pd.DataFrame, gpd.GeoDataFrame],
        report: ValidationReport
    ) -> Dict[str, Any]:
        """Generate summary statistics for validation report."""

        summary = {
            'dataset_shape': data.shape,
            'data_types': data.dtypes.to_dict(),
            'memory_usage': data.memory_usage(deep=True).sum(),
            'validation_duration': None,  # Could be calculated if timing is added
        }

        # Add geospatial summary if applicable
        if isinstance(data, gpd.GeoDataFrame):
            summary.update({
                'crs': str(data.crs),
                'geometry_types': data.geometry.type.value_counts().to_dict(),
                'bounds': list(data.total_bounds) if len(data) > 0 else None
            })

        # Add validation statistics
        summary.update({
            'total_checks': report.total_checks,
            'passed_checks': report.passed_checks,
            'failed_checks': report.failed_checks,
            'warning_checks': report.warning_checks,
            'success_rate': report.passed_checks / report.total_checks if report.total_checks > 0 else 0
        })

        return summary


class BatchValidator:
    """Validator for batch processing of multiple datasets."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize batch validator.

        Args:
            config: Configuration dictionary
        """
        self.config = config or {}
        self.validator = DataValidator(config)
        self.logger = logging.getLogger('BatchValidator')

    def validate_multiple_datasets(
        self,
        datasets: Dict[str, Union[pd.DataFrame, gpd.GeoDataFrame]],
        taluka_boundaries: Optional[gpd.GeoDataFrame] = None,
        **kwargs
    ) -> Dict[str, ValidationReport]:
        """
        Validate multiple datasets.

        Args:
            datasets: Dictionary mapping dataset names to DataFrames
            taluka_boundaries: Optional taluka boundaries for spatial validation
            **kwargs: Additional validation parameters

        Returns:
            Dictionary mapping dataset names to validation reports
        """
        reports = {}

        for dataset_name, data in datasets.items():
            try:
                report = self.validator.validate_dataset(
                    data, dataset_name, taluka_boundaries, **kwargs
                )
                reports[dataset_name] = report

                self.logger.info(f"Validated {dataset_name}: {report.overall_status}")

            except Exception as e:
                self.logger.error(f"Failed to validate {dataset_name}: {e}")

                # Create error report
                error_report = ValidationReport(
                    dataset_name=dataset_name,
                    validation_time=datetime.now(),
                    total_checks=1,
                    passed_checks=0,
                    failed_checks=1,
                    warning_checks=0,
                    results=[],
                    overall_status='invalid',
                    summary={'error': str(e)}
                )

                error_result = ValidationResult(
                    check_name='validation_error',
                    passed=False,
                    severity='error',
                    message=f"Validation failed: {str(e)}",
                    details={'error': str(e)}
                )
                error_report.add_result(error_result)
                reports[dataset_name] = error_report

        return reports

    def generate_batch_summary(self, reports: Dict[str, ValidationReport]) -> Dict[str, Any]:
        """Generate summary for batch validation results."""
        summary = {
            'total_datasets': len(reports),
            'valid_datasets': 0,
            'warning_datasets': 0,
            'invalid_datasets': 0,
            'total_checks': 0,
            'passed_checks': 0,
            'failed_checks': 0,
            'warning_checks': 0,
            'dataset_status': {}
        }

        for dataset_name, report in reports.items():
            summary['dataset_status'][dataset_name] = {
                'status': report.overall_status,
                'passed_checks': report.passed_checks,
                'total_checks': report.total_checks,
                'failed_checks': report.failed_checks
            }

            if report.overall_status == 'valid':
                summary['valid_datasets'] += 1
            elif report.overall_status == 'warning':
                summary['warning_datasets'] += 1
            else:
                summary['invalid_datasets'] += 1

            summary['total_checks'] += report.total_checks
            summary['passed_checks'] += report.passed_checks
            summary['failed_checks'] += report.failed_checks
            summary['warning_checks'] += report.warning_checks

        return summary


# Convenience functions
def validate_data(
    data: Union[pd.DataFrame, gpd.GeoDataFrame],
    dataset_name: str = 'dataset',
    **kwargs
) -> ValidationReport:
    """Convenience function to validate data with default validator."""
    validator = DataValidator()
    return validator.validate_dataset(data, dataset_name, **kwargs)


def validate_multiple_datasets(
    datasets: Dict[str, Union[pd.DataFrame, gpd.GeoDataFrame]],
    **kwargs
) -> Dict[str, ValidationReport]:
    """Convenience function to validate multiple datasets."""
    batch_validator = BatchValidator()
    return batch_validator.validate_multiple_datasets(datasets, **kwargs)