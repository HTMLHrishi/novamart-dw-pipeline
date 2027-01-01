import logging
import os
from contextlib import contextmanager
from dotenv import load_dotenv
from mysql.connector import Error as MySQLError
from mysql.connector import pooling

load_dotenv()
logger = logging.getLogger(__name__)


class ETLError(Exception):
    """Base exception for all ETL pipeline errors."""


class DatabaseConnectionError(ETLError):
    """Raised when connecting to or pooling with MySQL fails."""


class TransformationError(ETLError):
    """Raised when a data cleansing or transformation step fails."""


class DatabaseManager:
    """Encapsulates DB credentials, connection pooling, transactions, and cursor lifecycles."""

    def __init__(self, database: str, pool_name: str, pool_size: int = 5):
        self._database = database
        self._host = os.getenv("DB_HOST", "localhost")
        self._port = int(os.getenv("DB_PORT", 3306))
        self._user = os.getenv("DB_USER", "root")
        self._password = os.getenv("DB_PASSWORD", "")

        try:
            self._pool = pooling.MySQLConnectionPool(
                pool_name=pool_name,
                pool_size=pool_size,
                pool_reset_session=True,
                host=self._host,
                port=self._port,
                user=self._user,
                password=self._password,
                database=self._database,
            )
            logger.info("Initialized connection pool '%s' for database '%s'.", pool_name, database)
        except MySQLError as exc:
            logger.error("Failed to create connection pool for '%s': %s", database, exc)
            raise DatabaseConnectionError(
                f"Could not connect to database '{database}': {exc}"
            ) from exc

    @contextmanager
    def get_connection(self):
        """Yields a pooled connection and handles commit/rollback safely."""
        conn = None
        try:
            conn = self._pool.get_connection()
            yield conn
            if conn.is_connected():
                conn.commit()
        except MySQLError as exc:
            if conn and conn.is_connected():
                conn.rollback()
            raise DatabaseConnectionError(f"Database operation failed: {exc}") from exc
        finally:
            if conn and conn.is_connected():
                conn.close()

    @contextmanager
    def get_cursor(self, dictionary: bool = False):
        """Yields a cursor wrapped in a managed pooled connection."""
        with self.get_connection() as conn:
            cursor = conn.cursor(dictionary=dictionary)
            try:
                yield cursor
            finally:
                cursor.close()