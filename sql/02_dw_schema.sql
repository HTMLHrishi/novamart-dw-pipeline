-- ============================================================
-- NovaMart Data Warehouse Star Schema (OLAP)
-- File: sql/02_dw_schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS novamart_dw;
USE novamart_dw;

DROP TABLE IF EXISTS Fact_Sales;
DROP TABLE IF EXISTS Dim_Date;
DROP TABLE IF EXISTS Dim_Customer;
DROP TABLE IF EXISTS Dim_Product;
DROP TABLE IF EXISTS Dim_Store;

-- 1. Dim_Date (Calendar Dimension)
CREATE TABLE Dim_Date (
    date_key   INT PRIMARY KEY,
    full_date  DATE NOT NULL UNIQUE,
    day        TINYINT NOT NULL,
    month      TINYINT NOT NULL,
    quarter    TINYINT NOT NULL,
    year       SMALLINT NOT NULL,
    is_weekend BOOLEAN NOT NULL
) ENGINE=InnoDB;

-- 2. Dim_Customer (SCD Type 2)
CREATE TABLE Dim_Customer (
    customer_key   INT AUTO_INCREMENT PRIMARY KEY,
    customer_id    INT NOT NULL,
    full_name      VARCHAR(150) NOT NULL,
    email          VARCHAR(150) NOT NULL,
    city           VARCHAR(100) NOT NULL,
    loyalty_tier   ENUM('Standard', 'Silver', 'Gold') NOT NULL,
    effective_from DATE NOT NULL,
    effective_to   DATE NULL,
    is_current     BOOLEAN NOT NULL DEFAULT TRUE,
    INDEX idx_dim_customer_natural (customer_id, is_current)
) ENGINE=InnoDB;

-- 3. Dim_Product (Denormalized with Category hierarchy)
CREATE TABLE Dim_Product (
    product_key          INT AUTO_INCREMENT PRIMARY KEY,
    product_id           INT NOT NULL UNIQUE,
    product_name         VARCHAR(150) NOT NULL,
    category_id          INT NOT NULL,
    category_name        VARCHAR(100) NOT NULL,
    category_description VARCHAR(255),
    unit_price           DECIMAL(10, 2) NOT NULL
) ENGINE=InnoDB;

-- 4. Dim_Store
CREATE TABLE Dim_Store (
    store_key  INT AUTO_INCREMENT PRIMARY KEY,
    store_id   INT NOT NULL UNIQUE,
    store_name VARCHAR(120) NOT NULL,
    city       VARCHAR(100) NOT NULL,
    region     ENUM('North', 'South', 'East', 'West') NOT NULL,
    manager    VARCHAR(100) NOT NULL,
    store_type ENUM('Flagship', 'Express', 'Online') NOT NULL
) ENGINE=InnoDB;

-- 5. Fact_Sales
CREATE TABLE Fact_Sales (
    sales_key       INT AUTO_INCREMENT PRIMARY KEY,
    order_id        INT NOT NULL,
    date_key        INT NOT NULL,
    customer_key    INT NOT NULL,
    product_key     INT NOT NULL,
    store_key       INT NOT NULL,
    quantity_sold   INT NOT NULL,
    unit_price      DECIMAL(10, 2) NOT NULL,
    discount_amount DECIMAL(10, 2) NOT NULL,
    total_revenue   DECIMAL(12, 2) NOT NULL,
    INDEX idx_fact_date (date_key),
    INDEX idx_fact_customer (customer_key),
    INDEX idx_fact_product (product_key),
    INDEX idx_fact_store (store_key),
    CONSTRAINT fk_fact_date
        FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key),
    CONSTRAINT fk_fact_customer
        FOREIGN KEY (customer_key) REFERENCES Dim_Customer(customer_key),
    CONSTRAINT fk_fact_product
        FOREIGN KEY (product_key) REFERENCES Dim_Product(product_key),
    CONSTRAINT fk_fact_store
        FOREIGN KEY (store_key) REFERENCES Dim_Store(store_key)
) ENGINE=InnoDB;

-- Pre-populate Dim_Date (2024-01-01 to 2026-12-31)
SET @@cte_max_recursion_depth = 2000;

INSERT INTO Dim_Date (date_key, full_date, day, month, quarter, year, is_weekend)
WITH RECURSIVE date_series AS (
    SELECT DATE('2024-01-01') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM date_series
    WHERE dt < '2026-12-31'
)
SELECT
    CAST(DATE_FORMAT(dt, '%Y%m%d') AS UNSIGNED) AS date_key,
    dt                                          AS full_date,
    DAY(dt)                                     AS day,
    MONTH(dt)                                   AS month,
    QUARTER(dt)                                 AS quarter,
    YEAR(dt)                                    AS year,
    CASE WHEN DAYOFWEEK(dt) IN (1, 7) THEN TRUE ELSE FALSE END AS is_weekend
FROM date_series;
FROM date_series;