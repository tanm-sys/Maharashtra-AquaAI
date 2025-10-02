"""
Configuration Manager for Maharashtra Groundwater Monitoring Pipeline

This module provides centralized configuration management for all pipeline parameters,
dataset specifications, validation rules, and environment-specific settings.
"""

import os
import yaml
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union, Any
from pathlib import Path
import json


@dataclass
class DatasetConfig:
    """Configuration for individual datasets."""

    name: str
    data_type: str  # 'csv', 'geojson', 'cog', 'parquet'
    temporal_resolution: str  # 'monthly', 'daily', 'yearly'
    spatial_resolution: Optional[str] = None
    expected_columns: List[str] = field(default_factory=list)
    required_columns: List[str] = field(default_factory=list)
    data_range: Dict[str, Dict[str, float]] = field(default_factory=dict)
    geometry_column: Optional[str] = None
    time_column: Optional[str] = None
    value_columns: List[str] = field(default_factory=list)
    compression: Optional[str] = None
    chunk_size: Optional[int] = None


@dataclass
class ValidationConfig:
    """Configuration for data validation rules."""

    completeness_threshold: float = 0.95
    outlier_threshold: float = 3.0
    missing_data_strategy: str = 'interpolate'  # 'interpolate', 'drop', 'fill'
    spatial_tolerance: float = 0.001  # degrees
    temporal_gap_threshold: int = 3  # months
    range_checks: Dict[str, Dict[str, float]] = field(default_factory=dict)
    geometry_validation: bool = True
    crs_validation: str = 'EPSG:4326'


@dataclass
class ProcessingConfig:
    """Configuration for data processing parameters."""

    max_memory_usage: str = '4GB'
    chunk_size: int = 10000
    parallel_processing: bool = False
    n_workers: Optional[int] = None
    cache_enabled: bool = True
    cache_dir: Optional[str] = None
    temp_dir: Optional[str] = None
    compression_level: int = 6
    progress_bar: bool = True


@dataclass
class StorageConfig:
    """Configuration for data storage settings."""

    base_path: str = './data'
    archive_path: str = './archive'
    temp_path: str = './temp'
    max_storage_size: str = '100GB'
    retention_days: int = 365
    compression_format: str = 'gzip'
    use_parquet: bool = True
    versioning_enabled: bool = True
    catalog_enabled: bool = True


@dataclass
class LoggingConfig:
    """Configuration for logging settings."""

    level: str = 'INFO'
    format: str = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    file_path: Optional[str] = None
    max_file_size: str = '10MB'
    backup_count: int = 5
    enable_console: bool = True
    enable_file: bool = True


@dataclass
class PipelineConfig:
    """Main configuration class for the entire pipeline."""

    # Core settings
    project_name: str = 'maharashtra-groundwater-monitor'
    version: str = '1.0.0'
    environment: str = 'development'  # 'development', 'staging', 'production'

    # Dataset configurations
    datasets: Dict[str, DatasetConfig] = field(default_factory=dict)

    # Processing configurations
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    # Pipeline settings
    continue_on_error: bool = False
    dry_run: bool = False
    verbose: bool = False

    # GEE Export settings
    gee_export_path: str = './gee_exports'
    gee_asset_path: str = 'projects/earthengine-legacy/assets/maharashtra-groundwater'

    # API settings
    api_timeout: int = 300
    retry_attempts: int = 3
    retry_delay: int = 5


class ConfigurationManager:
    """
    Centralized configuration manager for the Maharashtra Groundwater Monitoring Pipeline.

    Handles loading, validation, and management of all pipeline configuration parameters.
    Supports multiple configuration sources and environment-specific overrides.
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the configuration manager.

        Args:
            config_path: Path to the configuration file. If None, uses default paths.
        """
        self.config_path = config_path or self._find_config_file()
        self._config = None
        self._loaded_files = []
        self.logger = self._setup_logger()

    def _find_config_file(self) -> str:
        """Find the configuration file in standard locations."""
        search_paths = [
            'python-pipeline/config/pipeline_config.yaml',
            'config/pipeline_config.yaml',
            'pipeline_config.yaml',
            os.path.expanduser('~/.maharashtra-groundwater/config.yaml')
        ]

        for path in search_paths:
            if os.path.exists(path):
                return path

        # Return default path if none found
        return 'python-pipeline/config/pipeline_config.yaml'

    def _setup_logger(self) -> logging.Logger:
        """Set up logger for configuration management."""
        logger = logging.getLogger('config_manager')
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        return logger

    def load_config(self, reload: bool = False) -> PipelineConfig:
        """
        Load configuration from file and environment variables.

        Args:
            reload: Force reload of configuration file

        Returns:
            PipelineConfig object with loaded configuration
        """
        if self._config is not None and not reload:
            return self._config

        self.logger.info(f"Loading configuration from {self.config_path}")

        # Load base configuration from file
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                config_data = yaml.safe_load(f)
                self._loaded_files.append(self.config_path)
        else:
            self.logger.warning(f"Configuration file not found: {self.config_path}")
            config_data = {}

        # Apply environment variable overrides
        config_data = self._apply_environment_overrides(config_data)

        # Create configuration object
        self._config = self._create_config_object(config_data)

        # Validate configuration
        self._validate_config(self._config)

        self.logger.info("Configuration loaded successfully")
        return self._config

    def _apply_environment_overrides(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply environment variable overrides to configuration."""
        # Environment variable mapping
        env_mapping = {
            'PIPELINE_ENVIRONMENT': 'environment',
            'PIPELINE_LOG_LEVEL': 'logging.level',
            'PIPELINE_DATA_PATH': 'storage.base_path',
            'PIPELINE_MAX_MEMORY': 'processing.max_memory_usage',
            'PIPELINE_PARALLEL': 'processing.parallel_processing',
            'PIPELINE_DRY_RUN': 'dry_run',
            'PIPELINE_VERBOSE': 'verbose'
        }

        for env_var, config_path in env_mapping.items():
            if env_var in os.environ:
                self._set_nested_value(config_data, config_path, os.environ[env_var])

        return config_data

    def _set_nested_value(self, data: Dict[str, Any], path: str, value: Any) -> None:
        """Set a nested dictionary value using dot notation path."""
        keys = path.split('.')
        current = data

        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]

        # Convert string values to appropriate types
        if isinstance(value, str):
            if value.lower() in ('true', 'false'):
                value = value.lower() == 'true'
            elif value.isdigit():
                value = int(value)
            elif value.replace('.', '', 1).isdigit():
                value = float(value)

        current[keys[-1]] = value

    def _create_config_object(self, config_data: Dict[str, Any]) -> PipelineConfig:
        """Create PipelineConfig object from configuration data."""
        # Set defaults
        pipeline_config = PipelineConfig()

        # Update with loaded configuration
        if 'project' in config_data:
            project_data = config_data['project']
            pipeline_config.project_name = project_data.get('name', pipeline_config.project_name)
            pipeline_config.version = project_data.get('version', pipeline_config.version)
            pipeline_config.environment = project_data.get('environment', pipeline_config.environment)

        # Load dataset configurations
        if 'datasets' in config_data:
            for name, dataset_data in config_data['datasets'].items():
                dataset_config = self._create_dataset_config(name, dataset_data)
                pipeline_config.datasets[name] = dataset_config

        # Load validation configuration
        if 'validation' in config_data:
            pipeline_config.validation = self._create_validation_config(config_data['validation'])

        # Load processing configuration
        if 'processing' in config_data:
            pipeline_config.processing = self._create_processing_config(config_data['processing'])

        # Load storage configuration
        if 'storage' in config_data:
            pipeline_config.storage = self._create_storage_config(config_data['storage'])

        # Load logging configuration
        if 'logging' in config_data:
            pipeline_config.logging = self._create_logging_config(config_data['logging'])

        # Load pipeline settings
        if 'pipeline' in config_data:
            pipeline_data = config_data['pipeline']
            pipeline_config.continue_on_error = pipeline_data.get('continue_on_error', pipeline_config.continue_on_error)
            pipeline_config.dry_run = pipeline_data.get('dry_run', pipeline_config.dry_run)
            pipeline_config.verbose = pipeline_data.get('verbose', pipeline_config.verbose)

        # Load GEE settings
        if 'gee' in config_data:
            gee_data = config_data['gee']
            pipeline_config.gee_export_path = gee_data.get('export_path', pipeline_config.gee_export_path)
            pipeline_config.gee_asset_path = gee_data.get('asset_path', pipeline_config.gee_asset_path)

        return pipeline_config

    def _create_dataset_config(self, name: str, data: Dict[str, Any]) -> DatasetConfig:
        """Create DatasetConfig object from configuration data."""
        return DatasetConfig(
            name=name,
            data_type=data.get('data_type', 'csv'),
            temporal_resolution=data.get('temporal_resolution', 'monthly'),
            spatial_resolution=data.get('spatial_resolution'),
            expected_columns=data.get('expected_columns', []),
            required_columns=data.get('required_columns', []),
            data_range=data.get('data_range', {}),
            geometry_column=data.get('geometry_column'),
            time_column=data.get('time_column'),
            value_columns=data.get('value_columns', []),
            compression=data.get('compression'),
            chunk_size=data.get('chunk_size')
        )

    def _create_validation_config(self, data: Dict[str, Any]) -> ValidationConfig:
        """Create ValidationConfig object from configuration data."""
        return ValidationConfig(
            completeness_threshold=data.get('completeness_threshold', 0.95),
            outlier_threshold=data.get('outlier_threshold', 3.0),
            missing_data_strategy=data.get('missing_data_strategy', 'interpolate'),
            spatial_tolerance=data.get('spatial_tolerance', 0.001),
            temporal_gap_threshold=data.get('temporal_gap_threshold', 3),
            range_checks=data.get('range_checks', {}),
            geometry_validation=data.get('geometry_validation', True),
            crs_validation=data.get('crs_validation', 'EPSG:4326')
        )

    def _create_processing_config(self, data: Dict[str, Any]) -> ProcessingConfig:
        """Create ProcessingConfig object from configuration data."""
        return ProcessingConfig(
            max_memory_usage=data.get('max_memory_usage', '4GB'),
            chunk_size=data.get('chunk_size', 10000),
            parallel_processing=data.get('parallel_processing', False),
            n_workers=data.get('n_workers'),
            cache_enabled=data.get('cache_enabled', True),
            cache_dir=data.get('cache_dir'),
            temp_dir=data.get('temp_dir'),
            compression_level=data.get('compression_level', 6),
            progress_bar=data.get('progress_bar', True)
        )

    def _create_storage_config(self, data: Dict[str, Any]) -> StorageConfig:
        """Create StorageConfig object from configuration data."""
        return StorageConfig(
            base_path=data.get('base_path', './data'),
            archive_path=data.get('archive_path', './archive'),
            temp_path=data.get('temp_path', './temp'),
            max_storage_size=data.get('max_storage_size', '100GB'),
            retention_days=data.get('retention_days', 365),
            compression_format=data.get('compression_format', 'gzip'),
            use_parquet=data.get('use_parquet', True),
            versioning_enabled=data.get('versioning_enabled', True),
            catalog_enabled=data.get('catalog_enabled', True)
        )

    def _create_logging_config(self, data: Dict[str, Any]) -> LoggingConfig:
        """Create LoggingConfig object from configuration data."""
        return LoggingConfig(
            level=data.get('level', 'INFO'),
            format=data.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
            file_path=data.get('file_path'),
            max_file_size=data.get('max_file_size', '10MB'),
            backup_count=data.get('backup_count', 5),
            enable_console=data.get('enable_console', True),
            enable_file=data.get('enable_file', True)
        )

    def _validate_config(self, config: PipelineConfig) -> None:
        """Validate the loaded configuration for consistency and completeness."""
        errors = []

        # Validate dataset configurations
        for name, dataset in config.datasets.items():
            if not dataset.name:
                errors.append(f"Dataset {name}: name is required")
            if dataset.data_type not in ['csv', 'geojson', 'cog', 'parquet']:
                errors.append(f"Dataset {name}: invalid data_type '{dataset.data_type}'")
            if not dataset.temporal_resolution:
                errors.append(f"Dataset {name}: temporal_resolution is required")

        # Validate validation configuration
        if not (0 <= config.validation.completeness_threshold <= 1):
            errors.append("completeness_threshold must be between 0 and 1")
        if config.validation.outlier_threshold <= 0:
            errors.append("outlier_threshold must be positive")

        # Validate storage paths
        if not config.storage.base_path:
            errors.append("storage.base_path is required")

        if errors:
            error_msg = f"Configuration validation failed:\n" + "\n".join(f"  - {error}" for error in errors)
            raise ValueError(error_msg)

    def get_config(self) -> PipelineConfig:
        """Get the current configuration."""
        if self._config is None:
            return self.load_config()
        return self._config

    def get_dataset_config(self, dataset_name: str) -> DatasetConfig:
        """Get configuration for a specific dataset."""
        config = self.get_config()
        if dataset_name not in config.datasets:
            raise ValueError(f"Dataset '{dataset_name}' not found in configuration")
        return config.datasets[dataset_name]

    def update_config(self, updates: Dict[str, Any]) -> None:
        """Update configuration with new values."""
        if self._config is None:
            self.load_config()

        # Apply updates to configuration object
        for key, value in updates.items():
            if hasattr(self._config, key):
                setattr(self._config, key, value)
            else:
                # Handle nested attributes
                self._set_nested_value(self._config.__dict__, key, value)

    def save_config(self, path: Optional[str] = None) -> None:
        """Save current configuration to file."""
        if self._config is None:
            raise ValueError("No configuration loaded to save")

        save_path = path or self.config_path

        # Convert configuration to dictionary
        config_dict = self._config_to_dict(self._config)

        # Ensure directory exists
        os.makedirs(os.path.dirname(save_path), exist_ok=True)

        # Save to file
        with open(save_path, 'w') as f:
            yaml.dump(config_dict, f, default_flow_style=False, indent=2)

        self.logger.info(f"Configuration saved to {save_path}")

    def _config_to_dict(self, config: PipelineConfig) -> Dict[str, Any]:
        """Convert PipelineConfig object to dictionary for serialization."""
        config_dict = {
            'project': {
                'name': config.project_name,
                'version': config.version,
                'environment': config.environment
            },
            'datasets': {},
            'validation': {
                'completeness_threshold': config.validation.completeness_threshold,
                'outlier_threshold': config.validation.outlier_threshold,
                'missing_data_strategy': config.validation.missing_data_strategy,
                'spatial_tolerance': config.validation.spatial_tolerance,
                'temporal_gap_threshold': config.validation.temporal_gap_threshold,
                'range_checks': config.validation.range_checks,
                'geometry_validation': config.validation.geometry_validation,
                'crs_validation': config.validation.crs_validation
            },
            'processing': {
                'max_memory_usage': config.processing.max_memory_usage,
                'chunk_size': config.processing.chunk_size,
                'parallel_processing': config.processing.parallel_processing,
                'n_workers': config.processing.n_workers,
                'cache_enabled': config.processing.cache_enabled,
                'cache_dir': config.processing.cache_dir,
                'temp_dir': config.processing.temp_dir,
                'compression_level': config.processing.compression_level,
                'progress_bar': config.processing.progress_bar
            },
            'storage': {
                'base_path': config.storage.base_path,
                'archive_path': config.storage.archive_path,
                'temp_path': config.storage.temp_path,
                'max_storage_size': config.storage.max_storage_size,
                'retention_days': config.storage.retention_days,
                'compression_format': config.storage.compression_format,
                'use_parquet': config.storage.use_parquet,
                'versioning_enabled': config.storage.versioning_enabled,
                'catalog_enabled': config.storage.catalog_enabled
            },
            'logging': {
                'level': config.logging.level,
                'format': config.logging.format,
                'file_path': config.logging.file_path,
                'max_file_size': config.logging.max_file_size,
                'backup_count': config.logging.backup_count,
                'enable_console': config.logging.enable_console,
                'enable_file': config.logging.enable_file
            },
            'pipeline': {
                'continue_on_error': config.continue_on_error,
                'dry_run': config.dry_run,
                'verbose': config.verbose
            },
            'gee': {
                'export_path': config.gee_export_path,
                'asset_path': config.gee_asset_path
            }
        }

        # Add dataset configurations
        for name, dataset in config.datasets.items():
            config_dict['datasets'][name] = {
                'data_type': dataset.data_type,
                'temporal_resolution': dataset.temporal_resolution,
                'spatial_resolution': dataset.spatial_resolution,
                'expected_columns': dataset.expected_columns,
                'required_columns': dataset.required_columns,
                'data_range': dataset.data_range,
                'geometry_column': dataset.geometry_column,
                'time_column': dataset.time_column,
                'value_columns': dataset.value_columns,
                'compression': dataset.compression,
                'chunk_size': dataset.chunk_size
            }

        return config_dict

    def get_config_summary(self) -> Dict[str, Any]:
        """Get a summary of the current configuration."""
        config = self.get_config()

        return {
            'project': config.project_name,
            'version': config.version,
            'environment': config.environment,
            'datasets_count': len(config.datasets),
            'datasets': list(config.datasets.keys()),
            'validation_enabled': True,
            'processing_parallel': config.processing.parallel_processing,
            'storage_path': config.storage.base_path,
            'log_level': config.logging.level
        }


# Global configuration manager instance
_config_manager = None


def get_config_manager(config_path: Optional[str] = None) -> ConfigurationManager:
    """Get the global configuration manager instance."""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigurationManager(config_path)
    return _config_manager


def get_config() -> PipelineConfig:
    """Get the current pipeline configuration."""
    return get_config_manager().get_config()


def init_config(config_path: Optional[str] = None) -> None:
    """Initialize the global configuration manager."""
    global _config_manager
    _config_manager = ConfigurationManager(config_path)