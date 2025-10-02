"""
Pipeline Orchestrator for Maharashtra Groundwater Monitoring Pipeline

This module provides main pipeline execution and coordination, error handling and logging,
progress tracking and status reporting, and modular step execution with dependency management.
"""

import os
import time
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import json
import traceback
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from ..config.pipeline_config import get_config, PipelineConfig
from ..ingestion.data_loader import DataLoader, GEEDataLoader
from ..validation.data_validator import DataValidator, ValidationReport
from ..preprocessing.data_preprocessor import DataPreprocessor
from ..storage.storage_manager import StorageManager
from ..storage.data_catalog import DataCatalog, DatasetStatus, QualityMetrics, DataQuality


class PipelineStatus(Enum):
    """Pipeline execution status."""

    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'
    PAUSED = 'paused'


class StepStatus(Enum):
    """Individual step execution status."""

    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    SKIPPED = 'skipped'


@dataclass
class PipelineStep:
    """Definition of a pipeline step."""

    name: str
    function: Callable
    dependencies: List[str]
    required: bool = True
    retry_count: int = 0
    max_retries: int = 3
    timeout: Optional[int] = None
    description: Optional[str] = None


@dataclass
class StepExecution:
    """Execution information for a pipeline step."""

    step_name: str
    status: StepStatus
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: Optional[float] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    output: Any = None


@dataclass
class PipelineExecution:
    """Information about a complete pipeline execution."""

    execution_id: str
    start_time: datetime
    end_time: Optional[datetime]
    status: PipelineStatus
    steps: Dict[str, StepExecution]
    error_message: Optional[str]
    metadata: Dict[str, Any]
    duration: Optional[float] = None


class ProgressTracker:
    """Track pipeline execution progress."""

    def __init__(self):
        """Initialize progress tracker."""
        self.current_step = None
        self.step_progress = {}
        self.start_time = None
        self.logger = logging.getLogger('ProgressTracker')

    def start_pipeline(self) -> None:
        """Mark pipeline execution as started."""
        self.start_time = time.time()

    def start_step(self, step_name: str) -> None:
        """Mark step as started."""
        self.current_step = step_name
        self.step_progress[step_name] = {
            'start_time': time.time(),
            'status': 'running'
        }
        self.logger.info(f"Started step: {step_name}")

    def complete_step(self, step_name: str, success: bool = True, error: Optional[str] = None) -> None:
        """Mark step as completed."""
        if step_name in self.step_progress:
            self.step_progress[step_name].update({
                'end_time': time.time(),
                'status': 'completed' if success else 'failed',
                'error': error
            })

        if success:
            self.logger.info(f"Completed step: {step_name}")
        else:
            self.logger.error(f"Failed step {step_name}: {error}")

    def get_progress_summary(self) -> Dict[str, Any]:
        """Get summary of current progress."""
        completed_steps = sum(1 for step in self.step_progress.values() if step['status'] == 'completed')
        failed_steps = sum(1 for step in self.step_progress.values() if step['status'] == 'failed')
        total_steps = len(self.step_progress)

        return {
            'current_step': self.current_step,
            'completed_steps': completed_steps,
            'failed_steps': failed_steps,
            'total_steps': total_steps,
            'progress_percentage': (completed_steps / total_steps * 100) if total_steps > 0 else 0,
            'elapsed_time': time.time() - (self.start_time or time.time()),
            'step_details': self.step_progress
        }


class PipelineOrchestrator:
    """
    Main pipeline orchestrator that coordinates all pipeline operations.

    Manages step execution, dependencies, error handling, progress tracking,
    and integration with all pipeline components.
    """

    def __init__(self, config: Optional[PipelineConfig] = None):
        """
        Initialize pipeline orchestrator.

        Args:
            config: Pipeline configuration (loads default if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('PipelineOrchestrator')

        # Initialize pipeline components
        self.data_loader = DataLoader()
        self.gee_loader = GEEDataLoader(self.config.gee_export_path)
        self.data_validator = DataValidator()
        self.data_preprocessor = DataPreprocessor()
        self.storage_manager = StorageManager()
        self.data_catalog = DataCatalog(self.storage_manager)

        # Pipeline state
        self.current_execution = None
        self.progress_tracker = ProgressTracker()
        self._execution_history = []

        # Define pipeline steps
        self._define_pipeline_steps()

    def _define_pipeline_steps(self) -> None:
        """Define the standard pipeline steps."""
        self.pipeline_steps = {
            'load_gee_data': PipelineStep(
                name='load_gee_data',
                function=self._load_gee_data,
                dependencies=[],
                required=True,
                description='Load data from Google Earth Engine exports'
            ),
            'validate_data': PipelineStep(
                name='validate_data',
                function=self._validate_data,
                dependencies=['load_gee_data'],
                required=True,
                description='Validate loaded data for integrity and quality'
            ),
            'preprocess_data': PipelineStep(
                name='preprocess_data',
                function=self._preprocess_data,
                dependencies=['validate_data'],
                required=True,
                description='Preprocess and clean data'
            ),
            'store_processed_data': PipelineStep(
                name='store_processed_data',
                function=self._store_processed_data,
                dependencies=['preprocess_data'],
                required=True,
                description='Store processed data with metadata'
            ),
            'update_catalog': PipelineStep(
                name='update_catalog',
                function=self._update_catalog,
                dependencies=['store_processed_data'],
                required=True,
                description='Update data catalog with new datasets'
            )
        }

    def run_pipeline(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        steps: Optional[List[str]] = None,
        continue_on_error: bool = False,
        dry_run: bool = False
    ) -> PipelineExecution:
        """
        Run the complete pipeline.

        Args:
            datasets: List of dataset names to process (None for all available)
            start_date: Start date for data processing
            end_date: End date for data processing
            steps: Specific steps to run (None for all steps)
            continue_on_error: Whether to continue on step failures
            dry_run: Whether to run in dry-run mode

        Returns:
            PipelineExecution object with execution details
        """
        # Create execution record
        execution_id = f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.current_execution = PipelineExecution(
            execution_id=execution_id,
            start_time=datetime.now(),
            end_time=None,
            status=PipelineStatus.RUNNING,
            steps={},
            error_message=None,
            metadata={
                'datasets': datasets,
                'start_date': start_date,
                'end_date': end_date,
                'steps': steps,
                'dry_run': dry_run
            }
        )

        self.progress_tracker.start_pipeline()

        try:
            # Determine which steps to run
            steps_to_run = steps or list(self.pipeline_steps.keys())

            # Execute steps in dependency order
            execution_order = self._resolve_execution_order(steps_to_run)

            for step_name in execution_order:
                if step_name not in self.pipeline_steps:
                    continue

                step = self.pipeline_steps[step_name]

                # Execute step
                step_execution = self._execute_step(
                    step, datasets, start_date, end_date, dry_run
                )

                self.current_execution.steps[step_name] = step_execution

                # Handle step failure
                if step_execution.status == StepStatus.FAILED:
                    if not continue_on_error and step.required:
                        self.current_execution.status = PipelineStatus.FAILED
                        self.current_execution.error_message = step_execution.error_message
                        break

            # Update final status
            if self.current_execution.status == PipelineStatus.RUNNING:
                self.current_execution.status = PipelineStatus.COMPLETED

        except Exception as e:
            self.current_execution.status = PipelineStatus.FAILED
            self.current_execution.error_message = str(e)
            self.logger.error(f"Pipeline execution failed: {e}")
            self.logger.error(traceback.format_exc())

        finally:
            # Record execution end
            self.current_execution.end_time = datetime.now()
            if self.current_execution.start_time:
                self.current_execution.duration = (
                    self.current_execution.end_time - self.current_execution.start_time
                ).total_seconds()

            # Add to execution history
            self._execution_history.append(self.current_execution)

            # Clean up old executions (keep last 10)
            if len(self._execution_history) > 10:
                self._execution_history = self._execution_history[-10:]

        self.logger.info(f"Pipeline execution {execution_id} completed with status: {self.current_execution.status.value}")
        return self.current_execution

    def _resolve_execution_order(self, steps: List[str]) -> List[str]:
        """Resolve step execution order based on dependencies."""
        # Simple topological sort for pipeline steps
        execution_order = []
        remaining_steps = set(steps)
        processed_steps = set()

        while remaining_steps:
            # Find steps with no unresolved dependencies
            ready_steps = []
            for step_name in remaining_steps:
                step = self.pipeline_steps[step_name]
                if all(dep in processed_steps for dep in step.dependencies):
                    ready_steps.append(step_name)

            if not ready_steps:
                # Circular dependency or missing dependency
                raise ValueError(f"Cannot resolve execution order for steps: {remaining_steps}")

            # Add ready steps to execution order
            execution_order.extend(ready_steps)
            processed_steps.update(ready_steps)
            remaining_steps -= set(ready_steps)

        return execution_order

    def _execute_step(
        self,
        step: PipelineStep,
        datasets: Optional[List[str]],
        start_date: Optional[str],
        end_date: Optional[str],
        dry_run: bool
    ) -> StepExecution:
        """Execute a single pipeline step."""
        step_execution = StepExecution(
            step_name=step.name,
            status=StepStatus.RUNNING,
            start_time=datetime.now()
        )

        self.progress_tracker.start_step(step.name)

        try:
            # Execute step function
            if dry_run:
                # Simulate execution for dry run
                time.sleep(0.1)
                result = {'dry_run': True, 'step': step.name}
            else:
                result = step.function(
                    datasets=datasets,
                    start_date=start_date,
                    end_date=end_date
                )

            step_execution.status = StepStatus.COMPLETED
            step_execution.output = result

        except Exception as e:
            step_execution.status = StepStatus.FAILED
            step_execution.error_message = str(e)
            self.logger.error(f"Step {step.name} failed: {e}")

        finally:
            step_execution.end_time = datetime.now()
            if step_execution.start_time:
                step_execution.duration = (
                    step_execution.end_time - step_execution.start_time
                ).total_seconds()

            self.progress_tracker.complete_step(
                step.name,
                step_execution.status == StepStatus.COMPLETED,
                step_execution.error_message
            )

        return step_execution

    def _load_gee_data(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Load data from Google Earth Engine exports."""
        self.logger.info("Loading GEE data...")

        # Get available datasets if not specified
        if datasets is None:
            available_datasets = self.gee_loader.get_available_datasets()
            datasets = list(available_datasets.keys())

        loaded_data = {}

        for dataset_name in datasets:
            try:
                self.logger.info(f"Loading dataset: {dataset_name}")
                data = self.gee_loader.load_gee_dataset(
                    dataset_name,
                    start_date=start_date,
                    end_date=end_date
                )
                loaded_data[dataset_name] = data

            except Exception as e:
                self.logger.error(f"Failed to load dataset {dataset_name}: {e}")
                if not self.config.continue_on_error:
                    raise

        return {
            'loaded_datasets': list(loaded_data.keys()),
            'data_count': len(loaded_data),
            'datasets': loaded_data
        }

    def _validate_data(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Validate loaded data."""
        self.logger.info("Validating data...")

        # Get loaded data from previous step
        if not hasattr(self, '_pipeline_data') or 'load_gee_data' not in self._pipeline_data:
            raise ValueError("No data available for validation. Run load_gee_data first.")

        loaded_datasets = self._pipeline_data['load_gee_data']['datasets']
        validation_reports = {}

        for dataset_name, data in loaded_datasets.items():
            if datasets and dataset_name not in datasets:
                continue

            try:
                self.logger.info(f"Validating dataset: {dataset_name}")
                report = self.data_validator.validate_dataset(data, dataset_name)
                validation_reports[dataset_name] = report

            except Exception as e:
                self.logger.error(f"Failed to validate dataset {dataset_name}: {e}")
                if not self.config.continue_on_error:
                    raise

        return {
            'validated_datasets': list(validation_reports.keys()),
            'reports': validation_reports,
            'overall_status': self._get_overall_validation_status(validation_reports)
        }

    def _preprocess_data(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Preprocess and clean data."""
        self.logger.info("Preprocessing data...")

        # Get loaded data from previous step
        if not hasattr(self, '_pipeline_data') or 'load_gee_data' not in self._pipeline_data:
            raise ValueError("No data available for preprocessing. Run load_gee_data first.")

        loaded_datasets = self._pipeline_data['load_gee_data']['datasets']
        processed_data = {}

        for dataset_name, data in loaded_datasets.items():
            if datasets and dataset_name not in datasets:
                continue

            try:
                self.logger.info(f"Preprocessing dataset: {dataset_name}")

                # Apply preprocessing operations
                processed, results = self.data_preprocessor.preprocess_dataset(
                    data,
                    operations=['handle_missing', 'align_temporal', 'detect_anomalies']
                )

                processed_data[dataset_name] = {
                    'data': processed,
                    'preprocessing_results': results
                }

            except Exception as e:
                self.logger.error(f"Failed to preprocess dataset {dataset_name}: {e}")
                if not self.config.continue_on_error:
                    raise

        return {
            'processed_datasets': list(processed_data.keys()),
            'datasets': processed_data
        }

    def _store_processed_data(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Store processed data."""
        self.logger.info("Storing processed data...")

        # Get processed data from previous step
        if not hasattr(self, '_pipeline_data') or 'preprocess_data' not in self._pipeline_data:
            raise ValueError("No processed data available for storage. Run preprocess_data first.")

        processed_datasets = self._pipeline_data['preprocess_data']['datasets']
        storage_results = {}

        for dataset_name, processed_info in processed_datasets.items():
            if datasets and dataset_name not in datasets:
                continue

            try:
                data = processed_info['data']
                self.logger.info(f"Storing dataset: {dataset_name}")

                # Store dataset
                metadata = self.storage_manager.store_dataset(
                    data,
                    dataset_name,
                    file_format='parquet',
                    compression='gzip',
                    tags={
                        'processed_date': datetime.now().isoformat(),
                        'pipeline_version': self.config.version
                    }
                )

                storage_results[dataset_name] = metadata

            except Exception as e:
                self.logger.error(f"Failed to store dataset {dataset_name}: {e}")
                if not self.config.continue_on_error:
                    raise

        return {
            'stored_datasets': list(storage_results.keys()),
            'metadata': storage_results
        }

    def _update_catalog(
        self,
        datasets: Optional[List[str]] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """Update data catalog with new datasets."""
        self.logger.info("Updating data catalog...")

        # Get storage metadata from previous step
        if not hasattr(self, '_pipeline_data') or 'store_processed_data' not in self._pipeline_data:
            raise ValueError("No storage metadata available. Run store_processed_data first.")

        storage_metadata = self._pipeline_data['store_processed_data']['metadata']
        catalog_entries = {}

        for dataset_name, metadata in storage_metadata.items():
            if datasets and dataset_name not in datasets:
                continue

            try:
                # Create quality metrics from validation results
                quality_metrics = None
                if hasattr(self, '_pipeline_data') and 'validate_data' in self._pipeline_data:
                    validation_reports = self._pipeline_data['validate_data']['reports']
                    if dataset_name in validation_reports:
                        report = validation_reports[dataset_name]
                        quality_metrics = self._create_quality_metrics(report)

                # Register in catalog
                entry = self.data_catalog.register_dataset(
                    metadata=metadata,
                    status=DatasetStatus.PROCESSED,
                    quality_metrics=quality_metrics,
                    tags={
                        'pipeline_execution': self.current_execution.execution_id,
                        'processing_date': datetime.now().isoformat()
                    }
                )

                catalog_entries[dataset_name] = entry

            except Exception as e:
                self.logger.error(f"Failed to update catalog for dataset {dataset_name}: {e}")
                if not self.config.continue_on_error:
                    raise

        return {
            'catalog_entries': list(catalog_entries.keys()),
            'entries': catalog_entries
        }

    def _create_quality_metrics(self, validation_report: ValidationReport) -> QualityMetrics:
        """Create quality metrics from validation report."""
        # Calculate overall quality score
        if validation_report.total_checks > 0:
            overall_score = validation_report.passed_checks / validation_report.total_checks
        else:
            overall_score = 0.0

        # Determine quality level
        if overall_score >= 0.95:
            quality_level = DataQuality.EXCELLENT
        elif overall_score >= 0.85:
            quality_level = DataQuality.GOOD
        elif overall_score >= 0.70:
            quality_level = DataQuality.FAIR
        else:
            quality_level = DataQuality.POOR

        return QualityMetrics(
            completeness_score=0.95,  # Would calculate from actual data
            accuracy_score=overall_score,
            consistency_score=overall_score,
            timeliness_score=0.90,  # Would calculate based on data freshness
            overall_score=overall_score,
            quality_level=quality_level,
            validation_errors=[r.message for r in validation_report.results if not r.passed],
            last_validation=validation_report.validation_time,
            validation_status=validation_report.overall_status
        )

    def _get_overall_validation_status(self, validation_reports: Dict[str, ValidationReport]) -> str:
        """Get overall validation status across all datasets."""
        if not validation_reports:
            return 'unknown'

        status_counts = {'valid': 0, 'warning': 0, 'invalid': 0}

        for report in validation_reports.values():
            status_counts[report.overall_status] += 1

        if status_counts['invalid'] > 0:
            return 'invalid'
        elif status_counts['warning'] > 0:
            return 'warning'
        else:
            return 'valid'

    def get_execution_history(self) -> List[PipelineExecution]:
        """Get pipeline execution history."""
        return self._execution_history.copy()

    def get_current_status(self) -> Dict[str, Any]:
        """Get current pipeline status."""
        if not self.current_execution:
            return {'status': 'no_active_execution'}

        progress_summary = self.progress_tracker.get_progress_summary()

        return {
            'execution_id': self.current_execution.execution_id,
            'status': self.current_execution.status.value,
            'start_time': self.current_execution.start_time.isoformat(),
            'current_step': progress_summary['current_step'],
            'progress_percentage': progress_summary['progress_percentage'],
            'elapsed_time': progress_summary['elapsed_time'],
            'step_details': progress_summary['step_details']
        }

    def cancel_execution(self) -> bool:
        """Cancel current pipeline execution."""
        if not self.current_execution:
            return False

        if self.current_execution.status in [PipelineStatus.COMPLETED, PipelineStatus.FAILED, PipelineStatus.CANCELLED]:
            return False

        self.current_execution.status = PipelineStatus.CANCELLED
        self.current_execution.end_time = datetime.now()

        self.logger.info(f"Cancelled execution {self.current_execution.execution_id}")
        return True


# Convenience functions
def run_pipeline(
    datasets: Optional[List[str]] = None,
    **kwargs
) -> PipelineExecution:
    """Convenience function to run pipeline with default orchestrator."""
    orchestrator = PipelineOrchestrator()
    return orchestrator.run_pipeline(datasets, **kwargs)


def get_pipeline_status() -> Dict[str, Any]:
    """Convenience function to get current pipeline status."""
    orchestrator = PipelineOrchestrator()
    return orchestrator.get_current_status()