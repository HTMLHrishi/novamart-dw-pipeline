from abc import ABC, abstractmethod
import logging
import time
from typing import Any
from src.db_manager import DatabaseManager, ETLError

logger = logging.getLogger(__name__)


class BaseETL(ABC):
    """Abstract base class defining the Extract-Transform-Load contract."""

    def __init__(self, source_db: DatabaseManager, target_db: DatabaseManager, name: str):
        self.source_db = source_db
        self.target_db = target_db
        self.name = name
        self.metrics = {
            "rows_extracted": 0,
            "rows_cleaned": 0,
            "rows_loaded": 0,
            "errors": 0,
            "runtime_seconds": 0.0,
        }

    @abstractmethod
    def extract(self) -> Any:
        """Extract raw data from the source database."""

    @abstractmethod
    def transform(self, data: Any) -> Any:
        """Cleanse, standardize, and reshape the extracted data."""

    @abstractmethod
    def load(self, data: Any) -> int:
        """Load transformed data into the target data warehouse."""

    def run(self) -> dict:
        """Execute the full ETL cycle and record metrics."""
        start_time = time.perf_counter()
        logger.info("[%s] Starting ETL job.", self.name)

        try:
            raw_data = self.extract()
            transformed_data = self.transform(raw_data)
            loaded_count = self.load(transformed_data)
            self.metrics["rows_loaded"] = loaded_count
        except ETLError as exc:
            self.metrics["errors"] += 1
            logger.error("[%s] ETL failed: %s", self.name, exc)
            raise
        except Exception as exc:
            self.metrics["errors"] += 1
            logger.exception("[%s] Unexpected error during ETL: %s", self.name, exc)
            raise
        finally:
            self.metrics["runtime_seconds"] = round(time.perf_counter() - start_time, 4)
            logger.info(
                "[%s] Finished | extracted=%d | cleaned=%d | loaded=%d | errors=%d | runtime=%.4fs",
                self.name,
                self.metrics["rows_extracted"],
                self.metrics["rows_cleaned"],
                self.metrics["rows_loaded"],
                self.metrics["errors"],
                self.metrics["runtime_seconds"],
            )

        return self.metrics