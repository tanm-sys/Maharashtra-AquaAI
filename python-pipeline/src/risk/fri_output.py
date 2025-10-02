"""
FRI Output Generator for Farmer Risk Index (FRI) computation.

This module generates various output formats including GeoJSON, CSV time-series,
metadata exports, and summary reports for FRI computation results.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
import logging
import json
import geojson
from datetime import datetime
import os

@dataclass
class OutputConfig:
    """Configuration for FRI output generation."""
    output_formats: List[str] = None  # 'geojson', 'csv', 'json', 'parquet'
    include_metadata: bool = True
    include_components: bool = True
    include_uncertainty: bool = True
    compression: str = 'infer'  # 'infer', 'gzip', 'bz2', 'xz'
    decimal_precision: int = 3
    chunk_size: int = 10000  # For large file processing

    def __post_init__(self):
        if self.output_formats is None:
            self.output_formats = ['geojson', 'csv']

@dataclass
class OutputResult:
    """Result container for output generation."""
    files_generated: List[str]
    output_metadata: Dict[str, Dict[str, str]]
    generation_summary: Dict[str, Union[str, int, float]]
    export_errors: List[str]

class FRIOutputGenerator:
    """
    Output generator for FRI computation results.

    Generates multiple output formats including GeoJSON for mapping applications,
    CSV for time-series analysis, and JSON for metadata and configuration export.
    """

    def __init__(self, config: Optional[OutputConfig] = None):
        """
        Initialize the FRI Output Generator.

        Args:
            config: Output generation configuration
        """
        self.config = config or OutputConfig()
        self.logger = logging.getLogger(__name__)
        self._output_history = []

    def generate_outputs(self, fri_data: pd.DataFrame,
                        output_dir: str,
                        base_filename: str = 'fri_results',
                        metadata: Optional[Dict] = None,
                        component_data: Optional[Dict[str, pd.DataFrame]] = None) -> OutputResult:
        """
        Generate all configured output formats.

        Args:
            fri_data: DataFrame with FRI computation results
            output_dir: Directory to save output files
            base_filename: Base filename for output files
            metadata: Optional metadata dictionary
            component_data: Optional component data for detailed outputs

        Returns:
            OutputResult with generation summary and file information
        """
        self.logger.info(f"Generating FRI outputs in {output_dir}")

        # Create output directory if it doesn't exist
        os.makedirs(output_dir, exist_ok=True)

        files_generated = []
        output_metadata = {}
        export_errors = []

        # Generate each requested output format
        for format_type in self.config.output_formats:
            try:
                if format_type == 'geojson':
                    file_path = self._generate_geojson_output(
                        fri_data, output_dir, base_filename, metadata
                    )
                    files_generated.append(file_path)
                    output_metadata[format_type] = self._get_file_metadata(file_path)

                elif format_type == 'csv':
                    file_paths = self._generate_csv_outputs(
                        fri_data, output_dir, base_filename, metadata, component_data
                    )
                    files_generated.extend(file_paths)
                    for path in file_paths:
                        output_metadata[os.path.basename(path)] = self._get_file_metadata(path)

                elif format_type == 'json':
                    file_path = self._generate_json_output(
                        fri_data, output_dir, base_filename, metadata, component_data
                    )
                    files_generated.append(file_path)
                    output_metadata[format_type] = self._get_file_metadata(file_path)

                elif format_type == 'parquet':
                    file_path = self._generate_parquet_output(
                        fri_data, output_dir, base_filename, metadata
                    )
                    files_generated.append(file_path)
                    output_metadata[format_type] = self._get_file_metadata(file_path)

            except Exception as e:
                error_msg = f"Error generating {format_type} output: {e}"
                self.logger.error(error_msg)
                export_errors.append(error_msg)

        # Generate summary
        generation_summary = self._generate_summary(fri_data, files_generated, export_errors)

        # Store in history
        self._output_history.append({
            'timestamp': pd.Timestamp.now(),
            'output_dir': output_dir,
            'base_filename': base_filename,
            'files_generated': files_generated.copy(),
            'summary': generation_summary.copy()
        })

        return OutputResult(
            files_generated=files_generated,
            output_metadata=output_metadata,
            generation_summary=generation_summary,
            export_errors=export_errors
        )

    def _generate_geojson_output(self, fri_data: pd.DataFrame, output_dir: str,
                               base_filename: str, metadata: Optional[Dict] = None) -> str:
        """Generate GeoJSON output for mapping applications."""
        filename = f"{base_filename}.geojson"
        filepath = os.path.join(output_dir, filename)

        # Create GeoJSON features
        features = []

        for idx, row in fri_data.iterrows():
            # Create GeoJSON properties
            properties = {}

            # Add FRI score and risk category
            if 'fri_score' in row:
                properties['fri_score'] = round(row['fri_score'], self.config.decimal_precision)
            if 'risk_category' in row:
                properties['risk_category'] = row['risk_category']
            if 'risk_level' in row:
                properties['risk_level'] = int(row['risk_level'])

            # Add trend information if available
            if 'trend_direction' in row:
                properties['trend_direction'] = row['trend_direction']

            # Add uncertainty bounds if available
            if self.config.include_uncertainty:
                uncertainty_cols = [col for col in fri_data.columns if 'uncertainty' in col.lower() or 'confidence' in col.lower()]
                for col in uncertainty_cols:
                    if col in row:
                        properties[col] = round(row[col], self.config.decimal_precision)

            # Add component scores if available
            if self.config.include_components:
                component_cols = [col for col in fri_data.columns if 'contribution' in col.lower() or 'component' in col.lower()]
                for col in component_cols:
                    if col in row:
                        properties[col] = round(row[col], self.config.decimal_precision)

            # Add metadata
            if metadata:
                properties['metadata'] = metadata

            # Create GeoJSON feature (assuming point geometry for taluka centroids)
            # In a real implementation, you would have actual geometry data
            feature = geojson.Feature(
                geometry=geojson.Point((0, 0)),  # Placeholder - replace with actual geometry
                properties=properties
            )
            features.append(feature)

        # Create FeatureCollection
        feature_collection = geojson.FeatureCollection(features)

        # Add metadata to the FeatureCollection
        if metadata:
            feature_collection['metadata'] = metadata

        # Write to file
        with open(filepath, 'w') as f:
            geojson.dump(feature_collection, f, indent=2)

        self.logger.info(f"GeoJSON output generated: {filepath}")
        return filepath

    def _generate_csv_outputs(self, fri_data: pd.DataFrame, output_dir: str,
                            base_filename: str, metadata: Optional[Dict] = None,
                            component_data: Optional[Dict[str, pd.DataFrame]] = None) -> List[str]:
        """Generate CSV outputs including main data and components."""
        files_generated = []

        # Main FRI results CSV
        main_filename = f"{base_filename}_main.csv"
        main_filepath = os.path.join(output_dir, main_filename)

        # Prepare data for CSV export
        csv_data = fri_data.copy()

        # Round numeric columns for cleaner output
        numeric_cols = csv_data.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            if col in csv_data.columns:
                csv_data[col] = csv_data[col].round(self.config.decimal_precision)

        # Export main data
        csv_data.to_csv(main_filepath, index=False)
        files_generated.append(main_filepath)

        # Component data CSVs
        if self.config.include_components and component_data:
            for component_name, component_df in component_data.items():
                component_filename = f"{base_filename}_{component_name}.csv"
                component_filepath = os.path.join(output_dir, component_filename)

                # Round numeric columns
                component_csv_data = component_df.copy()
                component_numeric_cols = component_csv_data.select_dtypes(include=[np.number]).columns
                for col in component_numeric_cols:
                    if col in component_csv_data.columns:
                        component_csv_data[col] = component_csv_data[col].round(self.config.decimal_precision)

                component_csv_data.to_csv(component_filepath, index=False)
                files_generated.append(component_filepath)

        # Time series CSV (if temporal data exists)
        if 'date' in fri_data.columns:
            ts_filepath = self._generate_time_series_csv(fri_data, output_dir, base_filename)
            if ts_filepath:
                files_generated.append(ts_filepath)

        self.logger.info(f"CSV outputs generated: {len(files_generated)} files")
        return files_generated

    def _generate_time_series_csv(self, fri_data: pd.DataFrame, output_dir: str,
                                base_filename: str) -> Optional[str]:
        """Generate time series CSV for temporal analysis."""
        if 'date' not in fri_data.columns:
            return None

        # Pivot data for time series format
        try:
            # Create pivot table with date as index and spatial units as columns
            pivot_cols = [col for col in fri_data.columns if col not in ['date', 'taluka_id']]

            if pivot_cols:
                ts_data = fri_data.pivot_table(
                    index='date',
                    columns='taluka_id',
                    values=pivot_cols,
                    aggfunc='first'  # Use first value if multiple entries
                )

                # Flatten column names for CSV
                ts_data.columns = [f"{col[0]}_{col[1]}" for col in ts_data.columns]
                ts_data = ts_data.reset_index()

                # Export time series
                ts_filename = f"{base_filename}_timeseries.csv"
                ts_filepath = os.path.join(output_dir, ts_filename)
                ts_data.to_csv(ts_filepath, index=False)

                return ts_filepath

        except Exception as e:
            self.logger.warning(f"Could not generate time series CSV: {e}")

        return None

    def _generate_json_output(self, fri_data: pd.DataFrame, output_dir: str,
                            base_filename: str, metadata: Optional[Dict] = None,
                            component_data: Optional[Dict[str, pd.DataFrame]] = None) -> str:
        """Generate comprehensive JSON output."""
        filename = f"{base_filename}_complete.json"
        filepath = os.path.join(output_dir, filename)

        # Prepare complete output data
        output_data = {
            'fri_results': self._dataframe_to_dict(fri_data),
            'export_timestamp': datetime.now().isoformat(),
            'record_count': len(fri_data),
            'columns': list(fri_data.columns)
        }

        # Add metadata if available
        if metadata:
            output_data['metadata'] = metadata

        # Add component data if requested
        if self.config.include_components and component_data:
            output_data['components'] = {
                name: self._dataframe_to_dict(df)
                for name, df in component_data.items()
            }

        # Add summary statistics
        output_data['summary_statistics'] = self._calculate_summary_statistics(fri_data)

        # Write to file
        with open(filepath, 'w') as f:
            json.dump(output_data, f, indent=2, default=str)

        self.logger.info(f"JSON output generated: {filepath}")
        return filepath

    def _generate_parquet_output(self, fri_data: pd.DataFrame, output_dir: str,
                               base_filename: str, metadata: Optional[Dict] = None) -> str:
        """Generate Parquet output for efficient storage."""
        filename = f"{base_filename}.parquet"
        filepath = os.path.join(output_dir, filename)

        # Export to Parquet format
        fri_data.to_parquet(filepath, compression=self.config.compression, index=False)

        # Add metadata as Parquet metadata if possible
        if metadata:
            # Note: In a real implementation, you might want to use parquet metadata
            metadata_filepath = filepath.replace('.parquet', '_metadata.json')
            with open(metadata_filepath, 'w') as f:
                json.dump(metadata, f, indent=2, default=str)

        self.logger.info(f"Parquet output generated: {filepath}")
        return filepath

    def _dataframe_to_dict(self, df: pd.DataFrame) -> Dict:
        """Convert DataFrame to dictionary for JSON serialization."""
        # Convert to records and handle datetime serialization
        records = df.to_dict('records')

        # Convert any non-serializable types
        for record in records:
            for key, value in record.items():
                if pd.isna(value):
                    record[key] = None
                elif isinstance(value, (pd.Timestamp, np.datetime64)):
                    record[key] = str(value)
                elif isinstance(value, (np.integer, np.int64)):
                    record[key] = int(value)
                elif isinstance(value, (np.floating, np.float64)):
                    record[key] = round(float(value), self.config.decimal_precision)

        return {
            'data': records,
            'columns': list(df.columns),
            'dtypes': {col: str(df[col].dtype) for col in df.columns}
        }

    def _calculate_summary_statistics(self, fri_data: pd.DataFrame) -> Dict:
        """Calculate summary statistics for the dataset."""
        summary = {}

        # Overall statistics
        if 'fri_score' in fri_data.columns:
            fri_scores = fri_data['fri_score'].dropna()
            if len(fri_scores) > 0:
                summary['fri_score'] = {
                    'count': int(len(fri_scores)),
                    'mean': round(float(fri_scores.mean()), self.config.decimal_precision),
                    'std': round(float(fri_scores.std()), self.config.decimal_precision),
                    'min': round(float(fri_scores.min()), self.config.decimal_precision),
                    'max': round(float(fri_scores.max()), self.config.decimal_precision),
                    'median': round(float(fri_scores.median()), self.config.decimal_precision)
                }

        # Risk category distribution
        if 'risk_category' in fri_data.columns:
            category_counts = fri_data['risk_category'].value_counts()
            summary['risk_categories'] = {
                category: int(count) for category, count in category_counts.items()
            }

        # Spatial statistics (if taluka_id exists)
        if 'taluka_id' in fri_data.columns:
            spatial_stats = fri_data.groupby('taluka_id')['fri_score'].agg(['mean', 'std', 'count']).round(self.config.decimal_precision)
            summary['spatial_statistics'] = spatial_stats.to_dict()

        return summary

    def _get_file_metadata(self, filepath: str) -> Dict[str, str]:
        """Get metadata for generated file."""
        try:
            stat = os.stat(filepath)
            return {
                'filepath': filepath,
                'size_bytes': str(stat.st_size),
                'creation_time': str(datetime.fromtimestamp(stat.st_ctime)),
                'modification_time': str(datetime.fromtimestamp(stat.st_mtime))
            }
        except Exception as e:
            return {'filepath': filepath, 'error': str(e)}

    def _generate_summary(self, fri_data: pd.DataFrame, files_generated: List[str],
                         export_errors: List[str]) -> Dict[str, Union[str, int, float]]:
        """Generate summary of output generation process."""
        summary = {
            'total_files_generated': len(files_generated),
            'total_records_processed': len(fri_data),
            'output_formats': self.config.output_formats,
            'export_timestamp': datetime.now().isoformat(),
            'decimal_precision': self.config.decimal_precision,
            'compression_used': self.config.compression
        }

        # Add error summary
        if export_errors:
            summary['errors_encountered'] = len(export_errors)
            summary['error_messages'] = export_errors
        else:
            summary['errors_encountered'] = 0

        # Add data summary
        if 'fri_score' in fri_data.columns:
            fri_scores = fri_data['fri_score'].dropna()
            if len(fri_scores) > 0:
                summary.update({
                    'fri_score_range': f"{fri_scores.min():.2f} - {fri_scores.max():.2f}",
                    'mean_fri_score': round(float(fri_scores.mean()), 2),
                    'records_with_fri_scores': len(fri_scores)
                })

        return summary

    def generate_risk_report(self, fri_data: pd.DataFrame, output_dir: str,
                           report_title: str = 'FRI Risk Assessment Report') -> str:
        """
        Generate a human-readable risk assessment report.

        Args:
            fri_data: DataFrame with FRI results
            output_dir: Directory to save report
            report_title: Title for the report

        Returns:
            Path to generated report file
        """
        report_filepath = os.path.join(output_dir, 'fri_risk_report.txt')

        with open(report_filepath, 'w') as f:
            f.write("=" * 80 + "\n")
            f.write(f"{report_title}\n")
            f.write(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 80 + "\n\n")

            # Executive Summary
            f.write("EXECUTIVE SUMMARY\n")
            f.write("-" * 20 + "\n")

            if 'fri_score' in fri_data.columns:
                fri_scores = fri_data['fri_score'].dropna()
                if len(fri_scores) > 0:
                    f.write(f"Total Records Analyzed: {len(fri_data)}\n")
                    f.write(f"Valid FRI Scores: {len(fri_scores)}\n")
                    f.write(f"Mean FRI Score: {fri_scores.mean():.2f}\n")
                    f.write(f"FRI Score Range: {fri_scores.min():.2f} - {fri_scores.max():.2f}\n\n")

            # Risk Distribution
            if 'risk_category' in fri_data.columns:
                f.write("RISK DISTRIBUTION\n")
                f.write("-" * 20 + "\n")
                category_counts = fri_data['risk_category'].value_counts()
                for category, count in category_counts.items():
                    percentage = (count / len(fri_data)) * 100
                    f.write(f"{category}: {count} ({percentage:.1f}%)\n")
                f.write("\n")

            # Recommendations
            f.write("KEY RECOMMENDATIONS\n")
            f.write("-" * 20 + "\n")

            if 'risk_category' in fri_data.columns:
                high_risk_count = (fri_data['risk_category'] == 'High Risk').sum()
                critical_risk_count = (fri_data['risk_category'] == 'Critical Risk').sum()

                if critical_risk_count > 0:
                    f.write(f"• CRITICAL: {critical_risk_count} areas require immediate attention\n")
                if high_risk_count > 0:
                    f.write(f"• HIGH PRIORITY: {high_risk_count} areas need urgent water management\n")
                if critical_risk_count == 0 and high_risk_count == 0:
                    f.write("• Overall risk levels are within acceptable ranges\n")

            f.write("\n")
            f.write("=" * 80 + "\n")
            f.write("End of Report\n")
            f.write("=" * 80 + "\n")

        self.logger.info(f"Risk report generated: {report_filepath}")
        return report_filepath

    def get_output_summary(self) -> Dict:
        """Get summary of output generator configuration and history."""
        return {
            'config': {
                'output_formats': self.config.output_formats,
                'include_metadata': self.config.include_metadata,
                'include_components': self.config.include_components,
                'include_uncertainty': self.config.include_uncertainty,
                'decimal_precision': self.config.decimal_precision
            },
            'generation_history_length': len(self._output_history),
            'last_generation': self._output_history[-1] if self._output_history else None
        }