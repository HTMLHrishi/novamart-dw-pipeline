from datetime import date
import logging
import pandas as pd
from src.base_etl import BaseETL
from src.db_manager import TransformationError

logger = logging.getLogger(__name__)


class CustomerETL(BaseETL):
    """Extracts, cleanses, deduplicates, and loads Dim_Customer using SCD Type 2."""

    def __init__(self, source_db, target_db):
        super().__init__(source_db, target_db, name="CustomerETL")
        self.customer_id_map: dict[int, int] = {}

    def extract(self) -> pd.DataFrame:
        query = """
            SELECT customer_id, full_name, email, city, loyalty_tier, signup_date
            FROM Customers
            ORDER BY customer_id
        """
        with self.source_db.get_cursor(dictionary=True) as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
        df = pd.DataFrame(rows)
        self.metrics["rows_extracted"] = len(df)
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            raise TransformationError("No customer records extracted from OLTP.")

        cleaned_count = 0

        # 1. Trim whitespace and standardize casing to Title Case
        original_names = df["full_name"].copy()
        df["full_name"] = df["full_name"].astype(str).str.strip().str.title()
        df["city"] = df["city"].astype(str).str.strip().str.title()
        cleaned_count += int((original_names != df["full_name"]).sum())

        # 2. Handle NULL emails
        null_emails = int(df["email"].isna().sum())
        df["email"] = df["email"].fillna("unknown@novamart.local").astype(str).str.strip().str.lower()
        cleaned_count += null_emails
        logger.info("[CustomerETL] Imputed %d NULL email addresses.", null_emails)

        # 3. Deduplicate on (full_name, email), keeping earliest customer_id
# 3. Deduplicate on (full_name, email), keeping earliest customer_id
        df["dedup_key"] = df["full_name"] + "|" + df["email"]
        canonical_map = df.groupby("dedup_key")["customer_id"].first().to_dict()
        self.customer_id_map = {
            int(cid): int(canonical_map[key])
            for cid, key in zip(df["customer_id"], df["dedup_key"])
        }

        before_dedup = len(df)
        df = df.drop_duplicates(subset=["dedup_key"], keep="first").drop(columns=["dedup_key"])
        dropped = before_dedup - len(df)
        cleaned_count += dropped
        logger.info("[CustomerETL] Deduplicated %d duplicate customer rows.", dropped)

        self.metrics["rows_cleaned"] = cleaned_count
        return df

    def load(self, df: pd.DataFrame) -> int:
        today = date.today()
        loaded = 0

        with self.target_db.get_cursor(dictionary=True) as cursor:
            cursor.execute(
                """
                SELECT customer_key, customer_id, full_name, email, city, loyalty_tier
                FROM Dim_Customer
                WHERE is_current = TRUE
                """
            )
            existing = {row["customer_id"]: row for row in cursor.fetchall()}

            for row in df.itertuples(index=False):
                cid = int(row.customer_id)
                current = existing.get(cid)

                if current is None:
                    # Insert brand new customer
                    cursor.execute(
                        """
                        INSERT INTO Dim_Customer
                        (customer_id, full_name, email, city, loyalty_tier,
                         effective_from, effective_to, is_current)
                        VALUES (%s, %s, %s, %s, %s, %s, NULL, TRUE)
                        """,
                        (cid, row.full_name, row.email, row.city, row.loyalty_tier, today),
                    )
                    loaded += 1
                elif (
                    current["city"] != row.city
                    or current["loyalty_tier"] != row.loyalty_tier
                ):
                    # SCD Type 2: close old version and insert new version
                    cursor.execute(
                        """
                        UPDATE Dim_Customer
                        SET effective_to = %s, is_current = FALSE
                        WHERE customer_key = %s
                        """,
                        (today, current["customer_key"]),
                    )
                    cursor.execute(
                        """
                        INSERT INTO Dim_Customer
                        (customer_id, full_name, email, city, loyalty_tier,
                         effective_from, effective_to, is_current)
                        VALUES (%s, %s, %s, %s, %s, %s, NULL, TRUE)
                        """,
                        (cid, row.full_name, row.email, row.city, row.loyalty_tier, today),
                    )
                    loaded += 1

        return loaded


class ProductETL(BaseETL):
    """Denormalizes Products with Categories and loads Dim_Product."""

    def __init__(self, source_db, target_db):
        super().__init__(source_db, target_db, name="ProductETL")

    def extract(self) -> pd.DataFrame:
        query = """
            SELECT
                p.product_id,
                p.product_name,
                c.category_id,
                c.category_name,
                c.description AS category_description,
                p.unit_price
            FROM Products p
            JOIN Categories c ON p.category_id = c.category_id
        """
        with self.source_db.get_cursor(dictionary=True) as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
        df = pd.DataFrame(rows)
        self.metrics["rows_extracted"] = len(df)
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            raise TransformationError("No product records extracted from OLTP.")

        original_names = df["product_name"].copy()
        df["product_name"] = df["product_name"].astype(str).str.strip().str.title()
        df["category_name"] = df["category_name"].astype(str).str.strip().str.title()
        df["unit_price"] = df["unit_price"].astype(float).round(2)

        cleaned_count = int((original_names != df["product_name"]).sum())
        self.metrics["rows_cleaned"] = cleaned_count
        logger.info("[ProductETL] Standardized %d product names.", cleaned_count)
        return df

    def load(self, df: pd.DataFrame) -> int:
        sql = """
            INSERT INTO Dim_Product
            (product_id, product_name, category_id, category_name, category_description, unit_price)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                product_name = VALUES(product_name),
                category_id = VALUES(category_id),
                category_name = VALUES(category_name),
                category_description = VALUES(category_description),
                unit_price = VALUES(unit_price)
        """
        rows = [
            (
                int(r.product_id),
                r.product_name,
                int(r.category_id),
                r.category_name,
                r.category_description,
                float(r.unit_price),
            )
            for r in df.itertuples(index=False)
        ]
        with self.target_db.get_cursor() as cursor:
            cursor.executemany(sql, rows)
        return len(rows)


class StoreETL(BaseETL):
    """Extracts, cleanses, and loads Dim_Store."""

    def __init__(self, source_db, target_db):
        super().__init__(source_db, target_db, name="StoreETL")

    def extract(self) -> pd.DataFrame:
        query = """
            SELECT store_id, store_name, city, region, manager, store_type
            FROM Stores
        """
        with self.source_db.get_cursor(dictionary=True) as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
        df = pd.DataFrame(rows)
        self.metrics["rows_extracted"] = len(df)
        return df

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            raise TransformationError("No store records extracted from OLTP.")

        for col in ["store_name", "city", "manager"]:
            df[col] = df[col].astype(str).str.strip().str.title()

        self.metrics["rows_cleaned"] = 0
        return df

    def load(self, df: pd.DataFrame) -> int:
        sql = """
            INSERT INTO Dim_Store
            (store_id, store_name, city, region, manager, store_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                store_name = VALUES(store_name),
                city = VALUES(city),
                region = VALUES(region),
                manager = VALUES(manager),
                store_type = VALUES(store_type)
        """
        rows = [
            (
                int(r.store_id),
                r.store_name,
                r.city,
                r.region,
                r.manager,
                r.store_type,
            )
            for r in df.itertuples(index=False)
        ]
        with self.target_db.get_cursor() as cursor:
            cursor.executemany(sql, rows)
        return len(rows)