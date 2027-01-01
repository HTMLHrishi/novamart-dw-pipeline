-- ============================================================
-- NovaMart Analytical SQL Queries
-- File: sql/03_analytics_queries.sql
-- Target Database: novamart_dw
-- ============================================================

USE novamart_dw;

-- ------------------------------------------------------------
-- 1. Monthly Revenue Growth (MoM %) using LAG() Window Function
-- ------------------------------------------------------------
WITH monthly_revenue AS (
    SELECT
        d.year,
        d.month,
        SUM(f.total_revenue) AS revenue
    FROM Fact_Sales f
    JOIN Dim_Date d ON f.date_key = d.date_key
    GROUP BY d.year, d.month
)
SELECT
    year,
    month,
    ROUND(revenue, 2) AS total_revenue,
    ROUND(LAG(revenue) OVER (ORDER BY year, month), 2) AS prev_month_revenue,
    ROUND(
        (revenue - LAG(revenue) OVER (ORDER BY year, month))
        / NULLIF(LAG(revenue) OVER (ORDER BY year, month), 0) * 100,
        2
    ) AS mom_growth_pct
FROM monthly_revenue
ORDER BY year, month;

-- ------------------------------------------------------------
-- 2. Top Regional Performers: Top 3 products per category per region
--    using CTEs and DENSE_RANK()
-- ------------------------------------------------------------
WITH regional_product_sales AS (
    SELECT
        s.region,
        p.category_name,
        p.product_name,
        SUM(f.quantity_sold) AS total_units_sold,
        ROUND(SUM(f.total_revenue), 2) AS total_revenue
    FROM Fact_Sales f
    JOIN Dim_Store s ON f.store_key = s.store_key
    JOIN Dim_Product p ON f.product_key = p.product_key
    GROUP BY s.region, p.category_name, p.product_name
),
ranked_products AS (
    SELECT
        region,
        category_name,
        product_name,
        total_units_sold,
        total_revenue,
        DENSE_RANK() OVER (
            PARTITION BY region, category_name
            ORDER BY total_units_sold DESC, total_revenue DESC
        ) AS sales_rank
    FROM regional_product_sales
)
SELECT
    region,
    category_name,
    sales_rank,
    product_name,
    total_units_sold,
    total_revenue
FROM ranked_products
WHERE sales_rank <= 3
ORDER BY region, category_name, sales_rank;

-- ------------------------------------------------------------
-- 3. Customer Segmentation: Gold / Silver / Bronze tiers
--    based on total lifetime spend using CASE statements
-- ------------------------------------------------------------
WITH customer_spend AS (
    SELECT
        c.customer_key,
        c.customer_id,
        c.full_name,
        c.city,
        COUNT(DISTINCT f.order_id) AS total_orders,
        SUM(f.quantity_sold) AS total_units,
        ROUND(SUM(f.total_revenue), 2) AS lifetime_spend
    FROM Fact_Sales f
    JOIN Dim_Customer c ON f.customer_key = c.customer_key
    WHERE c.is_current = TRUE
    GROUP BY c.customer_key, c.customer_id, c.full_name, c.city
)
SELECT
    customer_id,
    full_name,
    city,
    total_orders,
    total_units,
    lifetime_spend,
    CASE
        WHEN lifetime_spend >= 15000 THEN 'Gold'
        WHEN lifetime_spend >= 5000  THEN 'Silver'
        ELSE 'Bronze'
    END AS spending_tier
FROM customer_spend
ORDER BY lifetime_spend DESC;

-- ------------------------------------------------------------
-- 4. Weekend vs. Weekday Performance
--    Compare order volume, units sold, and Average Order Value (AOV)
-- ------------------------------------------------------------
SELECT
    CASE
        WHEN d.is_weekend = 1 THEN 'Weekend'
        ELSE 'Weekday'
    END AS day_type,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity_sold) AS total_units_sold,
    ROUND(SUM(f.total_revenue), 2) AS total_revenue,
    ROUND(
        SUM(f.total_revenue) / NULLIF(COUNT(DISTINCT f.order_id), 0),
        2
    ) AS avg_order_value
FROM Fact_Sales f
JOIN Dim_Date d ON f.date_key = d.date_key
GROUP BY day_type
ORDER BY day_type;