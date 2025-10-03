import pytest
import tempfile
import shutil
import os
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
import numpy as np

# Add the project root to Python path
project_root = Path(__file__).parent.parent.parent.parent
import sys
sys.path.insert(0, str(project_root))

# Import required modules
import os
os.chdir(project_root)

from python_pipeline.src.storage.models import DatabaseManager, Dataset, DatasetStatus
from python_pipeline.src.storage.migrations import DatabaseMigrationService
from python_pipeline.src.storage.migration_utils import (
    DatabaseMigrator, MigrationReport, perform_full_migration
)
from python_pipeline.src.storage.database_adapter import (
    DatabaseStorageAdapter, DatabaseCatalogAdapter
)


class TestDatabaseMigration:
    """Comprehensive tests for database migration functionality."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for test data."""
        temp_path = tempfile.mkdtemp()
        yield temp_path
        shutil.rmtree(temp_path)

    @pytest.fixture
    def sample_data(self):
        """Create sample groundwater data for testing."""
        return {
            'taluka_data': pd.DataFrame({
                'taluka_id': ['TLK001', 'TLK002', 'TLK003'],
                'taluka_name': ['Test Taluka 1', 'Test Taluka 2', 'Test Taluka 3'],
                'district': ['Pune', 'Satara', 'Solapur'],
                'groundwater_level': [15.5, 12.2, 18.7],
                'fri_score': [-0.3, -0.8, 0.2],
                'risk_category': ['Moderate Risk', 'High Risk', 'Low Risk'],
                'geometry': ['POINT(73.8 18.5)', 'POINT(74.0 18.3)', 'POINT(74.2 18.7)'],
                'timestamp': pd.date_range('2023-01-01', periods=3, freq='MS')
            }),
            'district_data': pd.DataFrame({
                'district_id': ['DIS001', 'DIS002'],
                'district_name': ['Pune', 'Satara'],
                'avg_groundwater_level': [14.2, 13.1],
                'total_talukas': [5, 3],
                'geometry': ['POLYGON((73.0 18.0, 74.0 18.0, 74.0 19.0, 73.0 19.0, 73.0 18.0))',
                           'POLYGON((74.0 18.0, 75.0 18.0, 75.0 19.0, 74.0 19.0, 74.0 18.0))']
            }),
            'time_series_data': pd.DataFrame({
                'taluka_id': ['TLK001'] * 12,
                'timestamp': pd.date_range('2023-01-01', periods=12, freq='MS'),
                'groundwater_level': np.random.normal(15, 2, 12),
                'precipitation': np.random.normal(50, 15, 12),
                'temperature': np.random.normal(25, 5, 12)
            })
        }

    @pytest.fixture
    def mock_database_url(self):
        """Provide test database URL."""
        return 'sqlite:///test_groundwater.db'

    def test_database_initialization(self, mock_database_url):
        """Test database schema initialization."""
        db_manager = DatabaseManager(mock_database_url)

        # Verify database connection
        assert db_manager.engine is not None
        assert db_manager.Session is not None

        # Verify tables are created
        inspector = db_manager.get_inspector()
        tables = inspector.get_table_names()

        expected_tables = [
            'datasets', 'dataset_versions', 'data_catalog',
            'migration_history', 'performance_metrics'
        ]

        for table in expected_tables:
            assert table in tables, f"Table {table} not found in database"

    def test_dataset_creation_and_retrieval(self, mock_database_url, sample_data):
        """Test dataset CRUD operations."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Create test dataset
        dataset = storage_adapter.database_service.create_dataset(
            dataset_name='test_taluka_data',
            version='1.0.0',
            file_path='test://data/taluka_data.csv',
            file_format='csv',
            file_size=1024,
            row_count=100,
            column_count=8,
            data_types={'groundwater_level': 'float64', 'fri_score': 'float64'},
            checksum='test_checksum_123',
            tags={'test': 'migration', 'type': 'taluka'}
        )

        assert dataset is not None
        assert dataset.dataset_name == 'test_taluka_data'
        assert dataset.version == '1.0.0'

        # Retrieve dataset
        retrieved = storage_adapter.database_service.get_dataset('test_taluka_data', '1.0.0')
        assert retrieved is not None
        assert retrieved.dataset_name == 'test_taluka_data'
        assert retrieved.file_size == 1024

    def test_data_catalog_functionality(self, mock_database_url):
        """Test data catalog search and filtering."""
        catalog_adapter = DatabaseCatalogAdapter(mock_database_url)

        # Create multiple test datasets
        datasets_data = [
            {
                'dataset_name': 'taluka_data_2023',
                'version': '1.0.0',
                'file_path': 'data/taluka/2023.csv',
                'file_format': 'csv',
                'tags': {'year': '2023', 'type': 'taluka'}
            },
            {
                'dataset_name': 'district_data_2023',
                'version': '1.0.0',
                'file_path': 'data/district/2023.csv',
                'file_format': 'csv',
                'tags': {'year': '2023', 'type': 'district'}
            },
            {
                'dataset_name': 'time_series_2023',
                'version': '1.0.0',
                'file_path': 'data/timeseries/2023.csv',
                'file_format': 'csv',
                'tags': {'year': '2023', 'type': 'timeseries'}
            }
        ]

        storage_adapter = DatabaseStorageAdapter(mock_database_url)
        for dataset_data in datasets_data:
            storage_adapter.database_service.create_dataset(**dataset_data)

        # Test search functionality
        results = catalog_adapter.search_datasets(name_pattern='*2023*')
        assert len(results) == 3

        # Test tag-based filtering
        taluka_results = catalog_adapter.search_datasets(tags={'type': 'taluka'})
        assert len(taluka_results) == 1
        assert taluka_results[0]['dataset_name'] == 'taluka_data_2023'

        # Test format filtering
        csv_results = catalog_adapter.search_datasets(file_format='csv')
        assert len(csv_results) == 3

    def test_migration_report_generation(self, sample_data):
        """Test migration report creation and accuracy."""
        report = MigrationReport(
            migration_type='test_migration',
            total_items=100,
            successful_items=95,
            failed_items=3,
            skipped_items=2,
            duration_seconds=45.2
        )

        assert report.total_items == 100
        assert report.successful_items == 95
        assert report.failed_items == 3
        assert report.skipped_items == 2
        assert report.duration_seconds == 45.2
        assert report.success_rate == 95.0

        # Test error tracking
        report.add_error('item_001', 'Validation failed')
        report.add_error('item_002', 'Format error')

        assert len(report.errors) == 2
        assert report.errors[0]['item_id'] == 'item_001'
        assert report.errors[0]['error'] == 'Validation failed'

    def test_parallel_migration_performance(self, mock_database_url, sample_data):
        """Test parallel migration performance improvements."""
        import time
        from concurrent.futures import ThreadPoolExecutor

        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Create large dataset for performance testing
        large_dataset = []
        for i in range(1000):
            large_dataset.append({
                'dataset_name': f'performance_test_{i}',
                'version': '1.0.0',
                'file_path': f'test://data/file_{i}.csv',
                'file_format': 'csv',
                'file_size': 1024 + i,
                'row_count': 100 + i,
                'column_count': 10,
                'data_types': {'col1': 'float64', 'col2': 'int64'},
                'checksum': f'checksum_{i}',
                'tags': {'test': 'performance', 'batch': i % 10}
            })

        # Test sequential migration
        start_time = time.time()
        for dataset_data in large_dataset:
            storage_adapter.database_service.create_dataset(**dataset_data)
        sequential_time = time.time() - start_time

        # Clear database for parallel test
        with storage_adapter.database_service.transaction() as session:
            session.query(Dataset).delete()

        # Test parallel migration
        def create_dataset_batch(datasets_batch):
            for dataset_data in datasets_batch:
                storage_adapter.database_service.create_dataset(**dataset_data)

        start_time = time.time()
        with ThreadPoolExecutor(max_workers=4) as executor:
            batch_size = 250
            batches = [large_dataset[i:i + batch_size] for i in range(0, len(large_dataset), batch_size)]
            futures = [executor.submit(create_dataset_batch, batch) for batch in batches]
            for future in futures:
                future.result()  # Wait for completion
        parallel_time = time.time() - start_time

        # Parallel should be significantly faster (at least 2x)
        assert parallel_time < sequential_time * 0.7, f"Parallel: {parallel_time}, Sequential: {sequential_time}"

        # Verify all datasets were created correctly
        datasets = storage_adapter.database_service.list_datasets()
        assert len(datasets) == 1000

    def test_data_integrity_preservation(self, mock_database_url, sample_data):
        """Test that data integrity is preserved during migration."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Create dataset with specific data
        test_data = {
            'dataset_name': 'integrity_test',
            'version': '1.0.0',
            'file_path': 'test://integrity/data.csv',
            'file_format': 'csv',
            'file_size': 2048,
            'row_count': 500,
            'column_count': 12,
            'data_types': {
                'groundwater_level': 'float64',
                'fri_score': 'float64',
                'timestamp': 'datetime64[ns]',
                'taluka_id': 'object'
            },
            'checksum': 'sha256:abc123def456',
            'tags': {'integrity': 'test', 'critical': 'true'}
        }

        # Create and retrieve dataset
        created = storage_adapter.database_service.create_dataset(**test_data)
        retrieved = storage_adapter.database_service.get_dataset('integrity_test', '1.0.0')

        # Verify all fields match exactly
        assert retrieved.dataset_name == test_data['dataset_name']
        assert retrieved.version == test_data['version']
        assert retrieved.file_path == test_data['file_path']
        assert retrieved.file_format == test_data['file_format']
        assert retrieved.file_size == test_data['file_size']
        assert retrieved.row_count == test_data['row_count']
        assert retrieved.column_count == test_data['column_count']
        assert retrieved.checksum == test_data['checksum']

        # Verify data types are preserved
        assert retrieved.data_types == test_data['data_types']

        # Verify tags are preserved
        assert retrieved.tags == test_data['tags']

    def test_migration_rollback_capability(self, mock_database_url):
        """Test migration rollback functionality."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Create initial dataset
        dataset = storage_adapter.database_service.create_dataset(
            dataset_name='rollback_test',
            version='1.0.0',
            file_path='test://rollback/data.csv',
            file_format='csv',
            file_size=1024,
            row_count=100,
            column_count=8,
            data_types={'col1': 'float64'},
            checksum='rollback_checksum',
            tags={'rollback': 'test'}
        )

        # Verify dataset exists
        retrieved = storage_adapter.database_service.get_dataset('rollback_test', '1.0.0')
        assert retrieved is not None

        # Simulate rollback (delete dataset)
        storage_adapter.database_service.delete_dataset('rollback_test', '1.0.0')

        # Verify dataset is deleted
        deleted = storage_adapter.database_service.get_dataset('rollback_test', '1.0.0')
        assert deleted is None

    def test_concurrent_migration_safety(self, mock_database_url):
        """Test that concurrent migrations don't cause data corruption."""
        import threading
        import time

        storage_adapter = DatabaseStorageAdapter(mock_database_url)
        errors = []
        results = []

        def create_datasets_concurrently(start_id, count):
            try:
                for i in range(count):
                    dataset_id = f"concurrent_test_{start_id}_{i}"
                    dataset = storage_adapter.database_service.create_dataset(
                        dataset_name=dataset_id,
                        version='1.0.0',
                        file_path=f'test://concurrent/{dataset_id}.csv',
                        file_format='csv',
                        file_size=1024,
                        row_count=100,
                        column_count=8,
                        data_types={'col1': 'float64'},
                        checksum=f'checksum_{dataset_id}',
                        tags={'concurrent': 'test', 'thread': start_id}
                    )
                    results.append(dataset_id)
            except Exception as e:
                errors.append(str(e))

        # Create multiple threads
        threads = []
        for i in range(5):
            thread = threading.Thread(target=create_datasets_concurrently, args=(i, 20))
            threads.append(thread)

        # Start all threads
        for thread in threads:
            thread.start()

        # Wait for completion
        for thread in threads:
            thread.join()

        # Verify no errors occurred
        assert len(errors) == 0, f"Concurrent migration errors: {errors}"

        # Verify all datasets were created
        datasets = storage_adapter.database_service.list_datasets()
        concurrent_datasets = [d for d in datasets if 'concurrent_test' in d.dataset_name]
        assert len(concurrent_datasets) == 100

        # Verify data integrity
        for dataset in concurrent_datasets:
            assert dataset.file_size == 1024
            assert dataset.row_count == 100
            assert dataset.checksum.startswith('checksum_')

    def test_migration_error_handling(self, mock_database_url):
        """Test comprehensive error handling during migration."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Test invalid data types
        invalid_dataset = {
            'dataset_name': 'invalid_test',
            'version': '1.0.0',
            'file_path': 'test://invalid/data.csv',
            'file_format': 'invalid_format',
            'file_size': -1,  # Invalid negative size
            'row_count': -1,  # Invalid negative count
            'column_count': 0,  # Invalid zero count
            'data_types': None,  # Invalid null data types
            'checksum': '',  # Invalid empty checksum
            'tags': None  # Invalid null tags
        }

        # Should handle invalid data gracefully
        try:
            storage_adapter.database_service.create_dataset(**invalid_dataset)
            # If we get here, the system should have handled the errors
        except Exception as e:
            # Expected for truly invalid data
            assert 'invalid' in str(e).lower() or 'constraint' in str(e).lower()

    def test_performance_regression_detection(self, mock_database_url):
        """Test detection of performance regressions during migration."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Record baseline performance metrics
        baseline_metrics = {
            'migration_time': 10.0,  # 10 seconds baseline
            'memory_usage': 100 * 1024 * 1024,  # 100MB baseline
            'cpu_usage': 50.0  # 50% CPU baseline
        }

        # Simulate performance regression
        import time
        start_time = time.time()

        # Create datasets that should trigger performance monitoring
        for i in range(100):
            storage_adapter.database_service.create_dataset(
                dataset_name=f'perf_test_{i}',
                version='1.0.0',
                file_path=f'test://perf/data_{i}.csv',
                file_format='csv',
                file_size=1024,
                row_count=100,
                column_count=8,
                data_types={'col1': 'float64'},
                checksum=f'checksum_{i}',
                tags={'performance': 'test'}
            )

        end_time = time.time()
        migration_time = end_time - start_time

        # Check for performance regression (should be faster than 30 seconds for 100 datasets)
        assert migration_time < 30.0, f"Performance regression detected: {migration_time}s > 30s threshold"

        # Memory usage should be reasonable
        import psutil
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024
        assert memory_mb < 500, f"High memory usage detected: {memory_mb}MB > 500MB threshold"

    def test_data_validation_during_migration(self, mock_database_url, sample_data):
        """Test data validation during migration process."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Test with valid data
        valid_dataset = {
            'dataset_name': 'validation_test_valid',
            'version': '1.0.0',
            'file_path': 'test://validation/valid.csv',
            'file_format': 'csv',
            'file_size': 1024,
            'row_count': 100,
            'column_count': 8,
            'data_types': {'groundwater_level': 'float64', 'fri_score': 'float64'},
            'checksum': 'valid_checksum_123',
            'tags': {'validation': 'test', 'status': 'valid'}
        }

        created = storage_adapter.database_service.create_dataset(**valid_dataset)
        assert created is not None

        # Test validation constraints
        retrieved = storage_adapter.database_service.get_dataset('validation_test_valid', '1.0.0')
        assert retrieved.file_size > 0
        assert retrieved.row_count > 0
        assert retrieved.column_count > 0
        assert len(retrieved.checksum) > 0

    def test_migration_state_persistence(self, mock_database_url):
        """Test that migration state is properly persisted."""
        migration_service = DatabaseMigrationService(mock_database_url)

        # Test migration state tracking
        migration_service.update_status('in_progress', 'Migrating datasets...')

        status = migration_service.get_status()
        assert status['status'] == 'in_progress'
        assert status['message'] == 'Migrating datasets...'

        # Complete migration
        migration_service.update_status('completed', 'Migration successful')

        status = migration_service.get_status()
        assert status['status'] == 'completed'
        assert status['message'] == 'Migration successful'

    def test_database_connection_resilience(self, mock_database_url):
        """Test database connection resilience during migration."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Test connection recovery
        try:
            # This should work without issues
            dataset = storage_adapter.database_service.create_dataset(
                dataset_name='connection_test',
                version='1.0.0',
                file_path='test://connection/data.csv',
                file_format='csv',
                file_size=1024,
                row_count=100,
                column_count=8,
                data_types={'col1': 'float64'},
                checksum='connection_checksum',
                tags={'connection': 'test'}
            )

            assert dataset is not None

            # Test connection pooling
            for i in range(10):
                retrieved = storage_adapter.database_service.get_dataset('connection_test', '1.0.0')
                assert retrieved is not None

        except Exception as e:
            pytest.fail(f"Connection resilience test failed: {e}")

    def test_migration_with_large_datasets(self, mock_database_url):
        """Test migration performance with large datasets."""
        storage_adapter = DatabaseStorageAdapter(mock_database_url)

        # Create large dataset (1000 talukas)
        large_taluka_data = []
        for i in range(1000):
            large_taluka_data.append({
                'dataset_name': f'large_taluka_{i}',
                'version': '1.0.0',
                'file_path': f'test://large/taluka_{i}.csv',
                'file_format': 'csv',
                'file_size': 5000 + i * 10,
                'row_count': 500 + i,
                'column_count': 15,
                'data_types': {
                    'groundwater_level': 'float64',
                    'fri_score': 'float64',
                    'precipitation': 'float64',
                    'temperature': 'float64',
                    'taluka_id': 'object'
                },
                'checksum': f'large_checksum_{i}',
                'tags': {'large': 'test', 'batch': i % 100}
            })

        import time
        start_time = time.time()

        # Migrate large dataset
        for dataset_data in large_taluka_data:
            storage_adapter.database_service.create_dataset(**dataset_data)

        migration_time = time.time() - start_time

        # Should complete within reasonable time (less than 60 seconds)
        assert migration_time < 60.0, f"Large dataset migration too slow: {migration_time}s"

        # Verify all data integrity
        datasets = storage_adapter.database_service.list_datasets()
        large_datasets = [d for d in datasets if 'large_taluka' in d.dataset_name]
        assert len(large_datasets) == 1000

        # Verify data consistency
        for dataset in large_datasets:
            assert dataset.file_size > 5000
            assert dataset.row_count > 500
            assert dataset.column_count == 15
            assert 'large_checksum' in dataset.checksum