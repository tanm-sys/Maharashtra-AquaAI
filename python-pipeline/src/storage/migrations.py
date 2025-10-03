"""
Database Migration Support for Maharashtra Groundwater Monitoring System

This module provides database migration capabilities using Alembic for schema evolution,
version control, and safe database upgrades/downgrades.
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any, List
import logging
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker

from .models import Base, DatabaseManager


class MigrationManager:
    """
    Database migration manager using Alembic.

    Handles schema versioning, migrations, and database upgrades/downgrades.
    """

    def __init__(self, database_url: str, migrations_path: Optional[str] = None):
        """
        Initialize migration manager.

        Args:
            database_url: SQLAlchemy database URL
            migrations_path: Path to store migration files (default: ./migrations)
        """
        self.database_url = database_url
        self.migrations_path = Path(migrations_path or './migrations')
        self.migrations_path.mkdir(parents=True, exist_ok=True)

        # Initialize Alembic configuration
        self.alembic_cfg = self._create_alembic_config()

        # Set up logging
        self.logger = logging.getLogger('MigrationManager')

    def _create_alembic_config(self) -> Config:
        """Create Alembic configuration."""
        # Create alembic.ini content
        alembic_ini_content = self._get_alembic_ini_content()

        alembic_ini_path = self.migrations_path / 'alembic.ini'
        with open(alembic_ini_path, 'w') as f:
            f.write(alembic_ini_content)

        # Create env.py content
        env_py_content = self._get_env_py_content()
        env_py_path = self.migrations_path / 'env.py'
        with open(env_py_path, 'w') as f:
            f.write(env_py_content)

        # Create initial migration
        if not (self.migrations_path / 'versions').exists():
            self.migrations_path.joinpath('versions').mkdir(exist_ok=True)

        # Create Alembic Config object
        config = Config(str(alembic_ini_path))
        config.set_main_option('script_location', str(self.migrations_path))
        config.set_main_option('sqlalchemy.url', self.database_url)

        return config

    def _get_alembic_ini_content(self) -> str:
        """Get alembic.ini configuration content."""
        return """
# A generic, single database configuration.

[alembic]
# path to migration scripts
script_location = {script_location}

# template used to generate migration file names; The default value is %%(rev)s_%%(slug)s
# Uncomment the line below if you want the files to be prepended with date and time
# see https://alembic.sqlalchemy.org/en/latest/tutorial.html#editing-the-ini-file for all available tokens
# file_template = %%(year)d_%%(month).2d_%%(day).2d_%%(hour).2d%%(minute).2d_%%(rev)s_%%(slug)s

# sys.path path, will be prepended to sys.path if present.
# defaults to the current working directory.
prepend_sys_path = .

# timezone to use when rendering the date within the migration file as well as the filename.
# If specified, requires the python-dateutil library that most platforms have pre-installed.
# Leave blank for localtime. The literal 'utc' value is also accepted.
# timezone = UTC

# the output encoding used when revision files are written from script.py.mako
output_encoding = utf-8

# Logging configuration
[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %%(levelname)-5.5s [%%(name)s] %%(message)s
datefmt = %%H:%%M:%%S
""".format(script_location=self.migrations_path)

    def _get_env_py_content(self) -> str:
        """Get env.py content for Alembic."""
        return '''
"""
Alembic environment script for database migrations.
"""

from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import logging

# Import models
from python_pipeline.src.storage.models import Base

# this is the Alembic Config object, which provides access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
fileConfig(config.config_file_name)

# Set up logging for this script
logger = logging.getLogger('alembic.env')

# add your model's MetaData object here for 'autogenerate' support
target_metadata = Base.metadata

def run_migrations_offline():
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={{"paramstyle": "named"}},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
'''

    def initialize_database(self) -> bool:
        """
        Initialize database with current schema.

        Returns:
            True if successful
        """
        try:
            # Create database manager to initialize schema
            db_manager = DatabaseManager(self.database_url)

            # Stamp the database with initial revision
            command.stamp(self.alembic_cfg, 'head')

            self.logger.info("Database initialized successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to initialize database: {e}")
            return False

    def create_migration(self, message: str, autogenerate: bool = True) -> Optional[str]:
        """
        Create a new migration.

        Args:
            message: Migration message
            autogenerate: Whether to autogenerate migration from model changes

        Returns:
            Migration revision ID if successful, None otherwise
        """
        try:
            # Generate migration
            command.revision(
                self.alembic_cfg,
                message=message,
                autogenerate=autogenerate
            )

            # Get the latest migration file
            versions_dir = self.migrations_path / 'versions'
            migration_files = list(versions_dir.glob('*_*.py'))
            if migration_files:
                latest_migration = max(migration_files, key=lambda f: f.stat().st_mtime)
                revision_id = latest_migration.stem.split('_')[0]
                self.logger.info(f"Created migration {revision_id}: {message}")
                return revision_id

        except Exception as e:
            self.logger.error(f"Failed to create migration: {e}")

        return None

    def upgrade_database(self, revision: str = 'head') -> bool:
        """
        Upgrade database to specified revision.

        Args:
            revision: Target revision ('head' for latest)

        Returns:
            True if successful
        """
        try:
            command.upgrade(self.alembic_cfg, revision)
            self.logger.info(f"Database upgraded to revision {revision}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to upgrade database: {e}")
            return False

    def downgrade_database(self, revision: str) -> bool:
        """
        Downgrade database to specified revision.

        Args:
            revision: Target revision

        Returns:
            True if successful
        """
        try:
            command.downgrade(self.alembic_cfg, revision)
            self.logger.info(f"Database downgraded to revision {revision}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to downgrade database: {e}")
            return False

    def get_current_revision(self) -> Optional[str]:
        """
        Get current database revision.

        Returns:
            Current revision ID or None if not found
        """
        try:
            engine = create_engine(self.database_url)
            with engine.connect() as connection:
                context = MigrationContext.configure(connection)
                return context.get_current_revision()

        except Exception as e:
            self.logger.error(f"Failed to get current revision: {e}")
            return None

    def get_available_revisions(self) -> List[str]:
        """
        Get list of available migration revisions.

        Returns:
            List of revision IDs
        """
        try:
            # Get migration script directory
            from alembic.script import ScriptDirectory
            script_dir = ScriptDirectory.from_config(self.alembic_cfg)

            # Get all revisions
            revisions = list(script_dir.walk_revisions())
            return [rev.revision for rev in revisions]

        except Exception as e:
            self.logger.error(f"Failed to get available revisions: {e}")
            return []

    def check_migration_status(self) -> Dict[str, Any]:
        """
        Check migration status of the database.

        Returns:
            Dictionary with migration status information
        """
        try:
            current_rev = self.get_current_revision()
            available_revs = self.get_available_revisions()

            if not available_revs:
                return {'status': 'no_migrations', 'message': 'No migrations found'}

            latest_rev = max(available_revs)

            if current_rev is None:
                status = 'not_initialized'
                message = 'Database not initialized with migrations'
            elif current_rev == latest_rev:
                status = 'up_to_date'
                message = f'Database is up to date at revision {current_rev}'
            else:
                status = 'outdated'
                message = f'Database at revision {current_rev}, latest is {latest_rev}'

            return {
                'status': status,
                'message': message,
                'current_revision': current_rev,
                'latest_revision': latest_rev,
                'available_revisions': available_revs,
                'pending_migrations': len(available_revs) - (available_revs.index(current_rev) + 1) if current_rev else len(available_revs)
            }

        except Exception as e:
            self.logger.error(f"Failed to check migration status: {e}")
            return {'status': 'error', 'message': str(e)}


class DatabaseMigrationService:
    """
    High-level service for database migration operations.

    Provides a simplified interface for common migration tasks.
    """

    def __init__(self, database_url: str = None, migrations_path: str = None):
        """
        Initialize migration service.

        Args:
            database_url: Database URL (uses config default if None)
            migrations_path: Migrations directory path
        """
        if database_url is None:
            # Get database URL from configuration
            from ..config.pipeline_config import get_config
            config = get_config()
            db_config = config.get('database', {})
            database_url = db_config.get('url', 'sqlite:///groundwater_monitor.db')

        self.migration_manager = MigrationManager(database_url, migrations_path)
        self.logger = logging.getLogger('DatabaseMigrationService')

    def setup_database(self) -> bool:
        """
        Set up database with initial schema and migrations.

        Returns:
            True if successful
        """
        try:
            # Initialize database schema
            success = self.migration_manager.initialize_database()

            if success:
                self.logger.info("Database setup completed successfully")
                return True
            else:
                self.logger.error("Database setup failed")
                return False

        except Exception as e:
            self.logger.error(f"Database setup error: {e}")
            return False

    def migrate_database(self, target_revision: str = 'head') -> bool:
        """
        Migrate database to target revision.

        Args:
            target_revision: Target revision ('head' for latest)

        Returns:
            True if successful
        """
        try:
            # Check current status
            status = self.migration_manager.check_migration_status()

            if status['status'] == 'up_to_date' and target_revision == 'head':
                self.logger.info("Database is already up to date")
                return True

            # Perform migration
            success = self.migration_manager.upgrade_database(target_revision)

            if success:
                self.logger.info(f"Database migration to {target_revision} completed")
                return True
            else:
                self.logger.error("Database migration failed")
                return False

        except Exception as e:
            self.logger.error(f"Database migration error: {e}")
            return False

    def rollback_database(self, target_revision: str) -> bool:
        """
        Rollback database to target revision.

        Args:
            target_revision: Target revision to rollback to

        Returns:
            True if successful
        """
        try:
            success = self.migration_manager.downgrade_database(target_revision)

            if success:
                self.logger.info(f"Database rollback to {target_revision} completed")
                return True
            else:
                self.logger.error("Database rollback failed")
                return False

        except Exception as e:
            self.logger.error(f"Database rollback error: {e}")
            return False

    def get_status(self) -> Dict[str, Any]:
        """
        Get database migration status.

        Returns:
            Dictionary with status information
        """
        return self.migration_manager.check_migration_status()

    def create_migration_script(self, message: str) -> Optional[str]:
        """
        Create a new migration script.

        Args:
            message: Migration message

        Returns:
            Migration revision ID if successful
        """
        return self.migration_manager.create_migration(message)


# Convenience functions
def setup_database(database_url: str = None) -> bool:
    """Set up database with initial schema."""
    service = DatabaseMigrationService(database_url)
    return service.setup_database()


def migrate_database(database_url: str = None, target_revision: str = 'head') -> bool:
    """Migrate database to target revision."""
    service = DatabaseMigrationService(database_url)
    return service.migrate_database(target_revision)


def get_migration_status(database_url: str = None) -> Dict[str, Any]:
    """Get database migration status."""
    service = DatabaseMigrationService(database_url)
    return service.get_status()


# Export migration classes and functions
__all__ = [
    'MigrationManager',
    'DatabaseMigrationService',
    'setup_database',
    'migrate_database',
    'get_migration_status'
]