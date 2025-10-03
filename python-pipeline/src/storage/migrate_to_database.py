#!/usr/bin/env python3
"""
Migration Script for Maharashtra Groundwater Monitoring System

This script handles the complete migration from file-based storage to SQLAlchemy ORM.
It can be run as a standalone script or imported as a module.

Usage:
    python -m python_pipeline.src.storage.migrate_to_database --help
    python -m python_pipeline.src.storage.migrate_to_database --dry-run
    python -m python_pipeline.src.storage.migrate_to_database --full-migration
"""

import argparse
import os
import sys
import logging
from pathlib import Path
from typing import Dict, Any

# Add the project root to Python path
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from python_pipeline.src.storage.models import DatabaseManager
from python_pipeline.src.storage.migrations import DatabaseMigrationService
from python_pipeline.src.storage.migration_utils import (
    DatabaseMigrator, MigrationReport, perform_full_migration
)
from python_pipeline.src.storage.database_adapter import (
    DatabaseStorageAdapter, DatabaseCatalogAdapter
)
from python_pipeline.config.pipeline_config import get_config


def setup_logging(verbose: bool = False):
    """Set up logging configuration."""
    level = logging.DEBUG if verbose else logging.INFO

    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('migration.log')
        ]
    )


def get_database_url() -> str:
    """Get database URL from configuration or environment."""
    # First try configuration file
    try:
        config = get_config()
        db_config = config.get('database', {})
        url = db_config.get('url')
        if url:
            return url
    except Exception:
        pass

    # Fall back to environment variable
    url = os.environ.get('DATABASE_URL')
    if url:
        return url

    # Default to SQLite
    return 'sqlite:///groundwater_monitor.db'


def initialize_database(database_url: str) -> bool:
    """
    Initialize database with schema.

    Args:
        database_url: Database URL

    Returns:
        True if successful
    """
    print("🔧 Initializing database schema...")

    try:
        # Create database manager to initialize schema
        db_manager = DatabaseManager(database_url)

        # Run migrations to set up schema
        migration_service = DatabaseMigrationService(database_url)
        success = migration_service.setup_database()

        if success:
            print("✅ Database schema initialized successfully")
            return True
        else:
            print("❌ Failed to initialize database schema")
            return False

    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False


def perform_migration(database_url: str, dry_run: bool = False) -> Dict[str, MigrationReport]:
    """
    Perform data migration from file-based to database storage.

    Args:
        database_url: Database URL
        dry_run: If True, only scan and report without migrating

    Returns:
        Dictionary of migration reports
    """
    if dry_run:
        print("🔍 Performing dry run migration...")
    else:
        print("🚀 Performing full migration...")

    try:
        # Perform migration
        reports = perform_full_migration(database_url, dry_run)

        # Print summary
        print("\n📊 Migration Summary:")
        print("=" * 50)

        total_items = 0
        total_success = 0

        for migration_type, report in reports.items():
            print(f"\n{migration_type.upper()}:")
            print(f"  Total: {report.total_items}")
            print(f"  Successful: {report.successful_items}")
            print(f"  Failed: {report.failed_items}")
            print(f"  Skipped: {report.skipped_items}")
            print(f"  Success Rate: {report.success_rate:.1f}%")
            print(f"  Duration: {report.duration_seconds:.2f}s")

            if report.errors:
                print(f"  Errors: {len(report.errors)}")
                for error in report.errors[:5]:  # Show first 5 errors
                    print(f"    - {error['item_id']}: {error['error']}")

            total_items += report.total_items
            total_success += report.successful_items

        print("\n" + "=" * 50)
        print(f"TOTAL: {total_success}/{total_items} items migrated successfully")

        if total_items > 0:
            overall_success_rate = (total_success / total_items) * 100
            print(f"Overall Success Rate: {overall_success_rate:.1f}%")

        if dry_run:
            print("\n💡 This was a dry run. Use --full-migration to perform actual migration.")
        else:
            print("\n✅ Migration completed!")

        return reports

    except Exception as e:
        print(f"❌ Migration failed: {e}")
        return {}


def validate_migration(reports: Dict[str, MigrationReport]) -> bool:
    """
    Validate migration results.

    Args:
        reports: Migration reports dictionary

    Returns:
        True if migration is considered successful
    """
    if not reports:
        print("❌ No migration reports available for validation")
        return False

    # Check if any migration had critical failures
    critical_failures = 0

    for migration_type, report in reports.items():
        if report.failed_items > 0:
            # Consider it critical if more than 10% failed
            failure_rate = report.failed_items / report.total_items if report.total_items > 0 else 0
            if failure_rate > 0.1:
                critical_failures += 1
                print(f"⚠️  High failure rate for {migration_type}: {failure_rate:.1%}")

    if critical_failures > 0:
        print(f"❌ Migration validation failed: {critical_failures} migration types had high failure rates")
        return False

    print("✅ Migration validation passed")
    return True


def test_database_operations(database_url: str) -> bool:
    """
    Test basic database operations to ensure everything works.

    Args:
        database_url: Database URL

    Returns:
        True if all tests pass
    """
    print("🧪 Testing database operations...")

    try:
        # Test storage adapter
        storage_adapter = DatabaseStorageAdapter(database_url)

        # Create a test dataset
        test_data = {
            'dataset_name': 'test_migration_dataset',
            'version': '1.0.0',
            'file_path': 'test://path',
            'file_format': 'parquet',
            'file_size': 1000,
            'row_count': 100,
            'column_count': 5,
            'data_types': {'col1': 'int64', 'col2': 'float64'},
            'checksum': 'test_checksum',
            'tags': {'test': 'migration'}
        }

        # Test dataset creation
        dataset = storage_adapter.database_service.create_dataset(**test_data)
        if not dataset:
            print("❌ Failed to create test dataset")
            return False

        # Test dataset retrieval
        retrieved = storage_adapter.database_service.get_dataset('test_migration_dataset', '1.0.0')
        if not retrieved:
            print("❌ Failed to retrieve test dataset")
            return False

        # Test catalog adapter
        catalog_adapter = DatabaseCatalogAdapter(database_url)

        # Test search
        results = catalog_adapter.search_datasets(name_pattern='test_migration_dataset')
        if not results:
            print("❌ Failed to search datasets")
            return False

        print("✅ All database operations working correctly")
        return True

    except Exception as e:
        print(f"❌ Database operations test failed: {e}")
        return False


def cleanup_test_data(database_url: str):
    """Clean up test data created during testing."""
    try:
        db_service = DatabaseService(database_url)

        # Remove test dataset
        with db_service.transaction() as session:
            from python_pipeline.src.storage.models import Dataset, DatasetStatus
            session.query(Dataset).filter(
                Dataset.dataset_name == 'test_migration_dataset'
            ).delete()

        print("🧹 Cleaned up test data")

    except Exception as e:
        print(f"⚠️  Failed to cleanup test data: {e}")


def main():
    """Main migration function."""
    parser = argparse.ArgumentParser(
        description='Migrate Maharashtra Groundwater Monitoring System to SQLAlchemy ORM'
    )

    parser.add_argument(
        '--database-url',
        help='Database URL (default: from config or sqlite:///groundwater_monitor.db)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Perform dry run without actually migrating data'
    )

    parser.add_argument(
        '--full-migration',
        action='store_true',
        help='Perform full migration (implies --no-dry-run)'
    )

    parser.add_argument(
        '--validate-only',
        action='store_true',
        help='Only validate existing migration, do not perform migration'
    )

    parser.add_argument(
        '--test-only',
        action='store_true',
        help='Only test database operations, do not perform migration'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )

    parser.add_argument(
        '--skip-init',
        action='store_true',
        help='Skip database initialization (assumes database already exists)'
    )

    args = parser.parse_args()

    # Set up logging
    setup_logging(args.verbose)

    # Get database URL
    database_url = args.database_url or get_database_url()
    print(f"📊 Using database: {database_url.split('://')[0]}://***")

    # Test-only mode
    if args.test_only:
        success = test_database_operations(database_url)
        if success:
            cleanup_test_data(database_url)
            print("✅ Test completed successfully")
            sys.exit(0)
        else:
            print("❌ Test failed")
            sys.exit(1)

    # Initialize database
    if not args.skip_init:
        success = initialize_database(database_url)
        if not success:
            print("❌ Database initialization failed")
            sys.exit(1)

    # Validate-only mode
    if args.validate_only:
        print("🔍 Validating existing migration...")
        migration_service = DatabaseMigrationService(database_url)
        status = migration_service.get_status()

        print(f"Migration Status: {status['status']}")
        print(f"Message: {status['message']}")

        if status['status'] == 'up_to_date':
            print("✅ Migration is up to date")
            sys.exit(0)
        else:
            print("❌ Migration issues found")
            sys.exit(1)

    # Perform migration
    dry_run = args.dry_run and not args.full_migration

    reports = perform_migration(database_url, dry_run)

    if not dry_run:
        # Validate migration results
        validation_success = validate_migration(reports)

        # Test database operations
        test_success = test_database_operations(database_url)

        if validation_success and test_success:
            cleanup_test_data(database_url)
            print("\n🎉 Migration completed successfully!")
            print("The system is now using SQLAlchemy ORM for database operations.")
            sys.exit(0)
        else:
            print("\n⚠️  Migration completed with warnings.")
            print("Please review the issues above before proceeding.")
            sys.exit(1)
    else:
        print("\n💡 Dry run completed. Review the results above.")
        sys.exit(0)


if __name__ == '__main__':
    main()