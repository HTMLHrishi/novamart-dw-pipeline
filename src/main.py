import logging
import os
import sys
import time
from dotenv import load_dotenv

# Ensure project root is on sys.path when invoked directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.db_manager import DatabaseManager
from src.dimension_etl import CustomerETL, ProductETL, StoreETL
from src.fact_etl import SalesETL

load_dotenv()


def configure_logging() -> str:
    log_file = os.getenv("LOG_FILE", "etl_pipeline.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, mode="w", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
    return log_file


def main():
    log_file = configure_logging()
    logger = logging.getLogger("NovaMartETL")
    pipeline_start = time.perf_counter()

    logger.info("=== NovaMart Data Warehouse ETL Pipeline Started ===")

    oltp_db = DatabaseManager(
        database=os.getenv("OLTP_DB", "novamart_oltp"),
        pool_name="oltp_pool",
    )
    dw_db = DatabaseManager(
        database=os.getenv("DW_DB", "novamart_dw"),
        pool_name="dw_pool",
    )

    # 1. Load Dimensions
    customer_etl = CustomerETL(oltp_db, dw_db)
    customer_etl.run()

    product_etl = ProductETL(oltp_db, dw_db)
    product_etl.run()

    store_etl = StoreETL(oltp_db, dw_db)
    store_etl.run()

    # 2. Load Fact Table (passing dedup map so orders for merged customers resolve cleanly)
    sales_etl = SalesETL(oltp_db, dw_db, customer_id_map=customer_etl.customer_id_map)
    sales_etl.run()

    total_time = round(time.perf_counter() - pipeline_start, 4)
    logger.info("=== Pipeline Completed Successfully in %.4fs | Log: %s ===", total_time, log_file)


if __name__ == "__main__":
    main()