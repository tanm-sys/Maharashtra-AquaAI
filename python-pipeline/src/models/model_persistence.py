"""
Model Persistence for Groundwater Downscaling

This module provides comprehensive model persistence capabilities including
model versioning, artifact management, metadata storage, and compression.
"""

import os
import logging
import warnings
import shutil
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union, Any, BinaryIO
from datetime import datetime, timedelta
import json
import pickle
import gzip
import lz4.frame
import zstandard as zstd
import hashlib
import tempfile

import numpy as np
import pandas as pd
import xgboost as xgb
import joblib
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager


class ModelPersistence:
    """
    Comprehensive model persistence for groundwater prediction models.

    Features:
    - Model versioning and artifact management
    - Metadata storage for reproducibility
    - Model compression for storage efficiency
    - Model registry and catalog management
    - Backup and recovery capabilities
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model persistence manager.

        Args:
            config: Persistence configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelPersistence')
        self.storage_manager = StorageManager()

        # Model storage configuration
        self.model_base_path = Path(self.config.data.model_path) / "xgboost_models"
        self.model_base_path.mkdir(parents=True, exist_ok=True)

        # Compression configuration
        self.compression_config = self.config.data.compression
        self.compression_enabled = self.compression_config.enabled
        self.compression_algorithm = self.compression_config.algorithm
        self.compression_level = self.compression_config.level

        # Model registry
        self.model_registry = {}
        self._load_model_registry()

        # Performance tracking
        self.persistence_metrics = {
            'models_saved': 0,
            'models_loaded': 0,
            'total_size_saved': 0,
            'total_size_loaded': 0,
            'compression_ratio': 0.0
        }

        self.logger.info("ModelPersistence initialized with configuration")

    def save_model(
        self,
        model_artifact: Dict[str, Any],
        model_name: str,
        model_type: str = 'xgboost',
        version: Optional[str] = None,
        compression: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        create_backup: bool = True
    ) -> Dict[str, Any]:
        """
        Save trained model with comprehensive metadata and versioning.

        Args:
            model_artifact: Model artifact from training
            model_name: Name for the model
            model_type: Type of model (xgboost, ensemble, etc.)
            version: Version string (auto-generated if None)
            compression: Compression algorithm (uses config default if None)
            metadata: Additional metadata to store
            create_backup: Whether to create backup of existing model

        Returns:
            Dictionary containing save results and metadata
        """
        self.logger.info(f"Saving model: {model_name}")

        start_time = datetime.now()

        # Generate version if not provided
        if version is None:
            version = self._generate_version(model_name)

        # Set compression method
        if compression is None:
            compression = self.compression_algorithm

        # Create model directory structure
        model_dir = self._create_model_directory(model_name, version)

        # Prepare comprehensive metadata
        comprehensive_metadata = self._prepare_model_metadata(
            model_artifact, model_name, model_type, version, metadata
        )

        # Save model components
        save_results = {}

        try:
            # Save main model
            model_path = model_dir / "model.pkl"
            compressed_model_path = self._save_compressed_model(
                model_artifact, model_path, compression
            )
            save_results['model'] = str(compressed_model_path)

            # Save metadata
            metadata_path = model_dir / "metadata.json"
            with open(metadata_path, 'w') as f:
                json.dump(comprehensive_metadata, f, indent=2, default=str)
            save_results['metadata'] = str(metadata_path)

            # Save feature information
            if 'feature_names' in model_artifact:
                features_path = model_dir / "features.json"
                features_info = {
                    'feature_names': model_artifact['feature_names'],
                    'n_features': len(model_artifact['feature_names']),
                    'feature_metadata': model_artifact.get('feature_metadata', {})
                }
                with open(features_path, 'w') as f:
                    json.dump(features_info, f, indent=2)
                save_results['features'] = str(features_path)

            # Save performance plots if available
            plots_path = self._save_performance_plots(model_artifact, model_dir)
            if plots_path:
                save_results['plots'] = plots_path

            # Save scaler if available
            scaler_path = self._save_scaler(model_artifact, model_dir)
            if scaler_path:
                save_results['scaler'] = scaler_path

            # Create model archive for easy distribution
            archive_path = self._create_model_archive(model_dir, model_name, version)
            if archive_path:
                save_results['archive'] = str(archive_path)

            # Update model registry
            self._update_model_registry(model_name, version, comprehensive_metadata)

            # Create backup if requested and model exists
            if create_backup and self.model_exists(model_name):
                backup_path = self._create_backup(model_name, version)
                save_results['backup'] = str(backup_path)

            # Update persistence metrics
            self._update_persistence_metrics(start_time, compressed_model_path, model_path)

            # Clean up old models if needed
            self._cleanup_old_models(model_name)

            save_metadata = {
                'model_name': model_name,
                'version': version,
                'model_type': model_type,
                'save_timestamp': datetime.now().isoformat(),
                'compression': compression,
                'file_paths': save_results,
                'model_size_mb': self._get_directory_size(model_dir) / (1024 * 1024),
                'success': True
            }

            self.logger.info(f"Model {model_name} v{version} saved successfully")

            return save_metadata

        except Exception as e:
            self.logger.error(f"Failed to save model {model_name}: {e}")
            raise

    def load_model(
        self,
        model_name: str,
        version: Optional[str] = None,
        load_metadata: bool = True,
        verify_integrity: bool = True
    ) -> Dict[str, Any]:
        """
        Load trained model with metadata and integrity verification.

        Args:
            model_name: Name of the model to load
            version: Specific version to load (latest if None)
            load_metadata: Whether to load comprehensive metadata
            verify_integrity: Whether to verify model integrity

        Returns:
            Dictionary containing loaded model artifact
        """
        self.logger.info(f"Loading model: {model_name}")

        start_time = datetime.now()

        # Find model path
        if version is None:
            version = self._get_latest_version(model_name)

        model_dir = self.model_base_path / model_name / version

        if not model_dir.exists():
            available_versions = self._get_available_versions(model_name)
            raise FileNotFoundError(
                f"Model {model_name} version {version} not found. "
                f"Available versions: {available_versions}"
            )

        # Load model components
        try:
            # Load main model
            model_path = model_dir / "model.pkl"
            if not model_path.exists():
                # Try compressed version
                compressed_extensions = ['.pkl.gz', '.pkl.lz4', '.pkl.zst']
                model_path = None
                for ext in compressed_extensions:
                    candidate_path = model_dir / f"model{ext}"
                    if candidate_path.exists():
                        model_path = candidate_path
                        break

                if model_path is None:
                    raise FileNotFoundError(f"No model file found in {model_dir}")

            model_artifact = self._load_compressed_model(model_path)

            # Load metadata if requested
            if load_metadata:
                metadata_path = model_dir / "metadata.json"
                if metadata_path.exists():
                    with open(metadata_path, 'r') as f:
                        loaded_metadata = json.load(f)
                    model_artifact['loaded_metadata'] = loaded_metadata

            # Load features information
            features_path = model_dir / "features.json"
            if features_path.exists():
                with open(features_path, 'r') as f:
                    features_info = json.load(f)
                model_artifact['features_info'] = features_info

            # Load scaler if available
            scaler_path = model_dir / "scaler.pkl"
            if scaler_path.exists():
                with open(scaler_path, 'rb') as f:
                    model_artifact['scaler'] = pickle.load(f)

            # Verify integrity if requested
            if verify_integrity:
                integrity_status = self._verify_model_integrity(model_artifact, model_dir)
                if not integrity_status['valid']:
                    warnings.warn(f"Model integrity check failed: {integrity_status['warnings']}")

            # Update persistence metrics
            self._update_load_metrics(start_time, model_path)

            self.logger.info(f"Model {model_name} v{version} loaded successfully")

            return model_artifact

        except Exception as e:
            self.logger.error(f"Failed to load model {model_name}: {e}")
            raise

    def list_models(self, model_name: Optional[str] = None) -> Dict[str, Any]:
        """
        List available models and their versions.

        Args:
            model_name: Specific model name to list (all models if None)

        Returns:
            Dictionary containing model information
        """
        if model_name:
            model_dirs = [self.model_base_path / model_name]
        else:
            model_dirs = [d for d in self.model_base_path.iterdir() if d.is_dir()]

        models_info = {}

        for model_dir in model_dirs:
            if not model_dir.exists():
                continue

            model_name = model_dir.name
            versions = []

            for version_dir in model_dir.iterdir():
                if version_dir.is_dir():
                    version_info = self._get_version_info(version_dir)
                    if version_info:
                        versions.append(version_info)

            # Sort versions by creation date
            versions.sort(key=lambda x: x['created_at'], reverse=True)

            models_info[model_name] = {
                'versions': versions,
                'latest_version': versions[0] if versions else None,
                'total_versions': len(versions),
                'total_size_mb': sum(v['size_mb'] for v in versions)
            }

        return models_info

    def delete_model(
        self,
        model_name: str,
        version: Optional[str] = None,
        create_backup: bool = True
    ) -> Dict[str, Any]:
        """
        Delete model and optionally create backup.

        Args:
            model_name: Name of model to delete
            version: Specific version to delete (all versions if None)
            create_backup: Whether to create backup before deletion

        Returns:
            Dictionary containing deletion results
        """
        self.logger.info(f"Deleting model: {model_name} version: {version}")

        deletion_results = {
            'model_name': model_name,
            'versions_deleted': [],
            'backups_created': [],
            'total_size_freed_mb': 0,
            'success': True
        }

        try:
            if version is None:
                # Delete all versions
                model_path = self.model_base_path / model_name
                if model_path.exists():
                    if create_backup:
                        backup_path = self._create_backup(model_name)
                        deletion_results['backups_created'].append(str(backup_path))

                    # Calculate size before deletion
                    deletion_results['total_size_freed_mb'] = self._get_directory_size(model_path) / (1024 * 1024)

                    shutil.rmtree(model_path)
                    deletion_results['versions_deleted'].append('all_versions')

                    # Remove from registry
                    if model_name in self.model_registry:
                        del self.model_registry[model_name]
            else:
                # Delete specific version
                model_path = self.model_base_path / model_name / version
                if model_path.exists():
                    if create_backup:
                        backup_path = self._create_backup(model_name, version)
                        deletion_results['backups_created'].append(str(backup_path))

                    # Calculate size before deletion
                    size_freed = self._get_directory_size(model_path) / (1024 * 1024)
                    deletion_results['total_size_freed_mb'] = size_freed

                    shutil.rmtree(model_path)
                    deletion_results['versions_deleted'].append(version)

                    # Remove from registry
                    if model_name in self.model_registry:
                        if version in self.model_registry[model_name]['versions']:
                            del self.model_registry[model_name]['versions'][version]

            # Save updated registry
            self._save_model_registry()

            self.logger.info(f"Model {model_name} deletion completed")

            return deletion_results

        except Exception as e:
            self.logger.error(f"Failed to delete model {model_name}: {e}")
            deletion_results['success'] = False
            deletion_results['error'] = str(e)
            raise

    def export_model(
        self,
        model_name: str,
        version: Optional[str] = None,
        export_format: str = 'archive',
        export_path: Optional[str] = None,
        include_metadata: bool = True
    ) -> str:
        """
        Export model for deployment or sharing.

        Args:
            model_name: Name of model to export
            version: Version to export (latest if None)
            export_format: Export format ('archive', 'docker', 'onnx')
            export_path: Custom export path (auto-generated if None)
            include_metadata: Whether to include comprehensive metadata

        Returns:
            Path to exported model
        """
        self.logger.info(f"Exporting model {model_name} in {export_format} format")

        # Load model
        model_artifact = self.load_model(model_name, version, load_metadata=True)

        if export_format == 'archive':
            return self._export_as_archive(model_artifact, model_name, export_path, include_metadata)
        elif export_format == 'docker':
            return self._export_as_docker(model_artifact, model_name, export_path, include_metadata)
        elif export_format == 'onnx':
            return self._export_as_onnx(model_artifact, model_name, export_path, include_metadata)
        else:
            raise ValueError(f"Unknown export format: {export_format}")

    def model_exists(self, model_name: str, version: Optional[str] = None) -> bool:
        """Check if model exists."""
        if version is None:
            model_path = self.model_base_path / model_name
            return model_path.exists() and any(model_path.iterdir())
        else:
            model_path = self.model_base_path / model_name / version
            return model_path.exists()

    def get_model_info(self, model_name: str, version: Optional[str] = None) -> Dict[str, Any]:
        """Get comprehensive information about a model."""
        if not self.model_exists(model_name):
            raise FileNotFoundError(f"Model {model_name} not found")

        if version is None:
            version = self._get_latest_version(model_name)

        model_dir = self.model_base_path / model_name / version

        # Load metadata
        metadata_path = model_dir / "metadata.json"
        if metadata_path.exists():
            with open(metadata_path, 'r') as f:
                metadata = json.load(f)
        else:
            metadata = {}

        # Get file information
        file_info = self._get_model_file_info(model_dir)

        return {
            'model_name': model_name,
            'version': version,
            'metadata': metadata,
            'file_info': file_info,
            'exists': True
        }

    def _create_model_directory(self, model_name: str, version: str) -> Path:
        """Create model directory structure."""
        model_dir = self.model_base_path / model_name / version
        model_dir.mkdir(parents=True, exist_ok=True)

        # Create subdirectories
        (model_dir / "plots").mkdir(exist_ok=True)
        (model_dir / "backups").mkdir(exist_ok=True)

        return model_dir

    def _generate_version(self, model_name: str) -> str:
        """Generate version string for model."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # Add short hash for uniqueness
        hash_input = f"{model_name}_{timestamp}"
        short_hash = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        return f"{timestamp}_{short_hash}"

    def _prepare_model_metadata(
        self,
        model_artifact: Dict[str, Any],
        model_name: str,
        model_type: str,
        version: str,
        additional_metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Prepare comprehensive model metadata."""
        # Base metadata from model artifact
        base_metadata = model_artifact.get('training_metadata', {})

        # Add persistence metadata
        persistence_metadata = {
            'model_name': model_name,
            'model_type': model_type,
            'version': version,
            'persistence_timestamp': datetime.now().isoformat(),
            'persistence_version': '1.0',
            'compression_enabled': self.compression_enabled,
            'compression_algorithm': self.compression_algorithm,
            'maharashtra_gwm_version': self.config.system.version
        }

        # Combine metadata
        comprehensive_metadata = {
            **base_metadata,
            **persistence_metadata
        }

        if additional_metadata:
            comprehensive_metadata.update(additional_metadata)

        return comprehensive_metadata

    def _save_compressed_model(
        self,
        model_artifact: Dict[str, Any],
        model_path: Path,
        compression: str
    ) -> Path:
        """Save model with compression."""
        if not self.compression_enabled or compression == 'none':
            # Save uncompressed
            with open(model_path, 'wb') as f:
                pickle.dump(model_artifact, f)
            return model_path

        # Save with compression
        if compression == 'gzip':
            compressed_path = model_path.with_suffix('.pkl.gz')
            with gzip.open(compressed_path, 'wb', compresslevel=self.compression_level) as f:
                pickle.dump(model_artifact, f)
        elif compression == 'lz4':
            compressed_path = model_path.with_suffix('.pkl.lz4')
            with lz4.frame.open(compressed_path, 'wb', compression_level=self.compression_level) as f:
                pickle.dump(model_artifact, f)
        elif compression == 'zstd':
            compressed_path = model_path.with_suffix('.pkl.zst')
            ctx = zstd.ZstdCompressor(level=self.compression_level)
            with open(compressed_path, 'wb') as f:
                with ctx.stream_writer(f) as compressor:
                    pickle.dump(model_artifact, compressor)
        else:
            raise ValueError(f"Unknown compression algorithm: {compression}")

        return compressed_path

    def _load_compressed_model(self, model_path: Path) -> Dict[str, Any]:
        """Load compressed model."""
        if model_path.suffix == '.gz':
            with gzip.open(model_path, 'rb') as f:
                return pickle.load(f)
        elif model_path.suffix == '.lz4':
            with lz4.frame.open(model_path, 'rb') as f:
                return pickle.load(f)
        elif model_path.suffix == '.zst':
            ctx = zstd.ZstdDecompressor()
            with open(model_path, 'rb') as f:
                with ctx.stream_reader(f) as decompressor:
                    return pickle.load(decompressor)
        else:
            # Assume uncompressed pickle
            with open(model_path, 'rb') as f:
                return pickle.load(f)

    def _save_performance_plots(self, model_artifact: Dict[str, Any], model_dir: Path) -> Optional[str]:
        """Save performance plots if available."""
        # This would save matplotlib figures, seaborn plots, etc.
        # For now, return None as plots are handled separately
        return None

    def _save_scaler(self, model_artifact: Dict[str, Any], model_dir: Path) -> Optional[str]:
        """Save feature scaler if available."""
        scaler = model_artifact.get('scaler')
        if scaler is not None:
            scaler_path = model_dir / "scaler.pkl"
            with open(scaler_path, 'wb') as f:
                pickle.dump(scaler, f)
            return str(scaler_path)
        return None

    def _create_model_archive(self, model_dir: Path, model_name: str, version: str) -> Optional[str]:
        """Create compressed archive of model directory."""
        try:
            archive_name = f"{model_name}_v{version}.tar.gz"
            archive_path = self.model_base_path / "archives" / archive_name

            # Create archives directory
            (self.model_base_path / "archives").mkdir(exist_ok=True)

            # Create tar.gz archive
            shutil.make_archive(
                str(archive_path.with_suffix('')),
                'gztar',
                model_dir.parent,
                model_dir.name
            )

            return str(archive_path)
        except Exception as e:
            self.logger.warning(f"Failed to create model archive: {e}")
            return None

    def _update_model_registry(self, model_name: str, version: str, metadata: Dict[str, Any]) -> None:
        """Update model registry with new model information."""
        if model_name not in self.model_registry:
            self.model_registry[model_name] = {
                'versions': {},
                'created_at': datetime.now().isoformat()
            }

        self.model_registry[model_name]['versions'][version] = {
            'metadata': metadata,
            'registered_at': datetime.now().isoformat(),
            'size_mb': metadata.get('model_size_mb', 0)
        }

        self.model_registry[model_name]['latest_version'] = version
        self.model_registry[model_name]['updated_at'] = datetime.now().isoformat()

        # Save registry
        self._save_model_registry()

    def _load_model_registry(self) -> None:
        """Load model registry from disk."""
        registry_path = self.model_base_path / "model_registry.json"

        if registry_path.exists():
            try:
                with open(registry_path, 'r') as f:
                    self.model_registry = json.load(f)
            except Exception as e:
                self.logger.warning(f"Failed to load model registry: {e}")
                self.model_registry = {}

    def _save_model_registry(self) -> None:
        """Save model registry to disk."""
        registry_path = self.model_base_path / "model_registry.json"

        try:
            with open(registry_path, 'w') as f:
                json.dump(self.model_registry, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"Failed to save model registry: {e}")

    def _get_latest_version(self, model_name: str) -> str:
        """Get latest version of a model."""
        if model_name not in self.model_registry:
            available_versions = self._get_available_versions(model_name)
            if not available_versions:
                raise FileNotFoundError(f"No versions found for model {model_name}")
            return max(available_versions)

        return self.model_registry[model_name].get('latest_version', '')

    def _get_available_versions(self, model_name: str) -> List[str]:
        """Get list of available versions for a model."""
        model_path = self.model_base_path / model_name

        if not model_path.exists():
            return []

        versions = []
        for item in model_path.iterdir():
            if item.is_dir():
                versions.append(item.name)

        return sorted(versions, reverse=True)

    def _get_version_info(self, version_dir: Path) -> Optional[Dict[str, Any]]:
        """Get information about a specific version."""
        try:
            # Load metadata
            metadata_path = version_dir / "metadata.json"
            if not metadata_path.exists():
                return None

            with open(metadata_path, 'r') as f:
                metadata = json.load(f)

            # Get size
            size_mb = self._get_directory_size(version_dir) / (1024 * 1024)

            return {
                'version': version_dir.name,
                'created_at': metadata.get('training_date', ''),
                'size_mb': round(size_mb, 2),
                'model_type': metadata.get('model_type', 'unknown'),
                'performance': metadata.get('performance_metrics', {})
            }
        except Exception as e:
            self.logger.warning(f"Failed to get version info for {version_dir}: {e}")
            return None

    def _get_directory_size(self, path: Path) -> int:
        """Get total size of directory in bytes."""
        total_size = 0

        try:
            for dirpath, dirnames, filenames in os.walk(path):
                for filename in filenames:
                    filepath = Path(dirpath) / filename
                    if filepath.exists():
                        total_size += filepath.stat().st_size
        except Exception as e:
            self.logger.warning(f"Failed to calculate directory size for {path}: {e}")

        return total_size

    def _get_model_file_info(self, model_dir: Path) -> Dict[str, Any]:
        """Get file information for model directory."""
        file_info = {}

        try:
            for filepath in model_dir.rglob('*'):
                if filepath.is_file():
                    stat = filepath.stat()
                    file_info[filepath.name] = {
                        'size_bytes': stat.st_size,
                        'modified_time': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        'path': str(filepath.relative_to(model_dir))
                    }
        except Exception as e:
            self.logger.warning(f"Failed to get file info for {model_dir}: {e}")

        return file_info

    def _create_backup(self, model_name: str, version: Optional[str] = None) -> str:
        """Create backup of model before deletion or update."""
        source_path = self.model_base_path / model_name
        if version:
            source_path = source_path / version

        if not source_path.exists():
            raise FileNotFoundError(f"Cannot create backup: {source_path} does not exist")

        # Create backup directory
        backup_dir = self.model_base_path / "backups"
        backup_dir.mkdir(exist_ok=True)

        # Generate backup name
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if version:
            backup_name = f"{model_name}_{version}_backup_{timestamp}"
        else:
            backup_name = f"{model_name}_full_backup_{timestamp}"

        backup_path = backup_dir / backup_name

        # Create backup
        shutil.copytree(source_path, backup_path)

        self.logger.info(f"Backup created: {backup_path}")
        return str(backup_path)

    def _cleanup_old_models(self, model_name: str, keep_versions: int = 5) -> None:
        """Clean up old model versions, keeping only the most recent ones."""
        model_path = self.model_base_path / model_name

        if not model_path.exists():
            return

        versions = self._get_available_versions(model_name)

        if len(versions) > keep_versions:
            # Sort versions by modification time
            version_paths = []
            for version in versions:
                version_path = model_path / version
                mtime = version_path.stat().st_mtime
                version_paths.append((version_path, mtime))

            # Sort by modification time (newest first)
            version_paths.sort(key=lambda x: x[1], reverse=True)

            # Delete old versions
            for old_version_path, _ in version_paths[keep_versions:]:
                try:
                    shutil.rmtree(old_version_path)
                    self.logger.info(f"Cleaned up old model version: {old_version_path.name}")
                except Exception as e:
                    self.logger.warning(f"Failed to cleanup {old_version_path}: {e}")

    def _verify_model_integrity(self, model_artifact: Dict[str, Any], model_dir: Path) -> Dict[str, Any]:
        """Verify model integrity and completeness."""
        integrity_status = {
            'valid': True,
            'warnings': [],
            'checks': {}
        }

        # Check if model loads correctly
        try:
            model = model_artifact['model']
            if not hasattr(model, 'predict'):
                integrity_status['valid'] = False
                integrity_status['warnings'].append("Model object missing predict method")
        except:
            integrity_status['valid'] = False
            integrity_status['warnings'].append("Model object corrupted or incomplete")

        # Check metadata completeness
        required_metadata = ['model_name', 'version', 'training_date']
        for field in required_metadata:
            if field not in model_artifact.get('training_metadata', {}):
                integrity_status['warnings'].append(f"Missing metadata field: {field}")

        # Check file completeness
        required_files = ['model.pkl', 'metadata.json']
        for file in required_files:
            if not (model_dir / file).exists():
                # Check for compressed alternatives
                found = False
                for ext in ['.gz', '.lz4', '.zst']:
                    if (model_dir / f"model{ext}").exists():
                        found = True
                        break

                if not found:
                    integrity_status['warnings'].append(f"Required file missing: {file}")

        return integrity_status

    def _update_persistence_metrics(self, start_time: datetime, compressed_path: Path, original_path: Path) -> None:
        """Update persistence performance metrics."""
        save_time = (datetime.now() - start_time).total_seconds()

        # Calculate compression ratio
        if original_path.exists() and compressed_path.exists():
            original_size = original_path.stat().st_size
            compressed_size = compressed_path.stat().st_size
            compression_ratio = compressed_size / original_size if original_size > 0 else 1.0
        else:
            compression_ratio = 1.0

        self.persistence_metrics['models_saved'] += 1
        self.persistence_metrics['total_size_saved'] += compressed_path.stat().st_size
        self.persistence_metrics['compression_ratio'] = (
            self.persistence_metrics['compression_ratio'] * 0.9 + compression_ratio * 0.1
        )

    def _update_load_metrics(self, start_time: datetime, model_path: Path) -> None:
        """Update load performance metrics."""
        self.persistence_metrics['models_loaded'] += 1
        self.persistence_metrics['total_size_loaded'] += model_path.stat().st_size

    def _export_as_archive(self, model_artifact: Dict[str, Any], model_name: str, export_path: Optional[str], include_metadata: bool) -> str:
        """Export model as compressed archive."""
        if export_path is None:
            export_path = f"{model_name}_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.tar.gz"

        # Create temporary directory for export
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            # Save model to temp directory
            temp_model_path = temp_path / "model.pkl"
            with open(temp_model_path, 'wb') as f:
                pickle.dump(model_artifact, f)

            # Save metadata if requested
            if include_metadata:
                metadata_path = temp_path / "metadata.json"
                with open(metadata_path, 'w') as f:
                    json.dump(model_artifact.get('training_metadata', {}), f, indent=2, default=str)

            # Create archive
            shutil.make_archive(export_path[:-7], 'gztar', temp_path, '.')

        return export_path

    def _export_as_docker(self, model_artifact: Dict[str, Any], model_name: str, export_path: Optional[str], include_metadata: bool) -> str:
        """Export model as Docker image (simplified)."""
        # This would create a Dockerfile and build context
        # For now, return archive export
        return self._export_as_archive(model_artifact, model_name, export_path, include_metadata)

    def _export_as_onnx(self, model_artifact: Dict[str, Any], model_name: str, export_path: Optional[str], include_metadata: bool) -> str:
        """Export model as ONNX format (if supported)."""
        # XGBoost doesn't directly support ONNX export
        # This would require additional conversion steps
        # For now, return archive export
        return self._export_as_archive(model_artifact, model_name, export_path, include_metadata)

    def get_persistence_metrics(self) -> Dict[str, Any]:
        """Get persistence performance metrics."""
        return self.persistence_metrics.copy()

    def cleanup_cache(self) -> None:
        """Clean up temporary files and cache."""
        # Clean up any temporary files
        temp_dirs = ['tmp', 'temp', '.cache']

        for temp_dir in temp_dirs:
            temp_path = self.model_base_path / temp_dir
            if temp_path.exists():
                try:
                    shutil.rmtree(temp_path)
                    self.logger.info(f"Cleaned up cache directory: {temp_path}")
                except Exception as e:
                    self.logger.warning(f"Failed to cleanup {temp_path}: {e}")

    def validate_storage_integrity(self) -> Dict[str, Any]:
        """Validate integrity of entire model storage."""
        validation_results = {
            'total_models': 0,
            'total_versions': 0,
            'total_size_mb': 0,
            'corrupted_models': [],
            'missing_files': [],
            'validation_timestamp': datetime.now().isoformat()
        }

        # Check all models
        for model_dir in self.model_base_path.iterdir():
            if model_dir.is_dir() and model_dir.name != 'archives' and model_dir.name != 'backups':
                validation_results['total_models'] += 1

                for version_dir in model_dir.iterdir():
                    if version_dir.is_dir():
                        validation_results['total_versions'] += 1

                        # Check model integrity
                        try:
                            model_artifact = self.load_model(model_dir.name, version_dir.name, verify_integrity=True)
                            size_mb = self._get_directory_size(version_dir) / (1024 * 1024)
                            validation_results['total_size_mb'] += size_mb
                        except Exception as e:
                            validation_results['corrupted_models'].append({
                                'model': model_dir.name,
                                'version': version_dir.name,
                                'error': str(e)
                            })

        return validation_results