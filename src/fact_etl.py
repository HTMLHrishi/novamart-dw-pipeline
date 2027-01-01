import logging
import pandas as pd
from src.base_etl import BaseETL
from src.db_manager import TransformationError

logger = logging.getLogger(__name__)


class SalesETL(BaseETL):
    """Extracts Orders + Order_Items, maps surrogate keys, cleans discounts, and loads Fact_Sales."""

    def __init__(self, source_db, target_db, customer_id_map: dict[int, int] | None = None):
        super().__init__(source_db, target_db, name="SalesETL")
        self.customer_id_map = customer_id_map or {}

    def extract(self) -> pd.DataFrame:
        query = """
            SELECT
                o.order_id,
                o.customer_id,
                o.store_id,
                o.order_date,
                oi.product_id,
                oi.quantity,
                oi.unit_price,
                oi.discount_amount
            FROM Orders o
            JOIN Order_Items oi ON o.order_id = oi.order_id
        """
        with self.source_db.get_cursor(dictionary=True) as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
        df = pd.DataFrame(rows)
        self.metrics["rows_extracted"] = len(df)
        return df

    def _fetch_surrogate_maps(self) -> tuple[dict, dict, dict]:
        with self.target_db.get_cursor() as cursor:
            cursor.execute(
                "SELECT customer_id, customer_key FROM Dim_Customer WHERE is_current = TRUE"
            )
            cust_map = {int(cid): int(ck) for cid, ck in cursor.fetchall()}

            cursor.execute("SELECT product_id, product_key FROM Dim_Product")
            prod_map = {int(pid): int(pk) for pid, pk in cursor.fetchall()}

            cursor.execute("SELECT store_id, store_key FROM Dim_Store")
            store_map = {int(sid): int(sk) for sid, sk in cursor.fetchall()}

        return cust_map, prod_map, store_map

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            raise TransformationError("No sales records extracted from OLTP.")

        # 1. Clean negative discounts -> 0.00
        df["discount_amount"] = df["discount_amount"].astype(float)
        neg_discounts = int((df["discount_amount"] < 0).sum())
        df.loc[df["discount_amount"] < 0, "discount_amount"] = 0.00
        self.metrics["rows_cleaned"] = neg_discounts
        logger.info("[SalesETL] Corrected %d negative discount values to 0.00.", neg_discounts)

        # 2. Compute derived metric: total_revenue
        df["quantity"] = df["quantity"].astype(int)
        df["unit_price"] = df["unit_price"].astype(float)
        df["total_revenue"] = (
            (df["quantity"] * df["unit_price"]) - df["discount_amount"]
        ).round(2)

        # 3. Map date_key (YYYYMMDD)
        df["date_key"] = pd.to_datetime(df["order_date"]).dt.strftime("%Y%m%d").astype(int)

        # 4. Remap deduplicated customer_id -> canonical customer_id -> surrogate keys
        cust_map, prod_map, store_map = self._fetch_surrogate_maps()
        df["canonical_customer_id"] = df["customer_id"].map(
            lambda x: self.customer_id_map.get(int(x), int(x))
        )
        df["customer_key"] = df["canonical_customer_id"].map(cust_map)
        df["product_key"] = df["product_id"].map(prod_map)
        df["store_key"] = df["store_id"].map(store_map)

        unmapped = df[["customer_key", "product_key", "store_key"]].isna().any(axis=1).sum()
        if unmapped > 0:
            raise TransformationError(
                f"{unmapped} sales rows could not be mapped to dimension surrogate keys."
            )

        return df[
            [
                "order_id",
                "date_key",
                "customer_key",
                "product_key",
                "store_key",
                "quantity",
                "unit_price",
                "discount_amount",
                "total_revenue",
            ]
        ]

    def load(self, df: pd.DataFrame) -> int:
        sql = """
            INSERT INTO Fact_Sales
            (order_id, date_key, customer_key, product_key, store_key,
             quantity_sold, unit_price, discount_amount, total_revenue)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        rows = [
            (
                int(r.order_id),
                int(r.date_key),
                int(r.customer_key),
                int(r.product_key),
                int(r.store_key),
                int(r.quantity),
                float(r.unit_price),
                float(r.discount_amount),
                float(r.total_revenue),
            )
            for r in df.itertuples(index=False)
        ]

        with self.target_db.get_cursor() as cursor:
            # Idempotent reload of Fact_Sales
            cursor.execute("TRUNCATE TABLE Fact_Sales")
            cursor.executemany(sql, rows)

        return len(rows)