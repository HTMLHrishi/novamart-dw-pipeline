-- ============================================================
-- NovaMart OLTP Schema (3NF)
-- File: sql/01_oltp_schema.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS novamart_oltp;
USE novamart_oltp;

DROP TABLE IF EXISTS Order_Items;
DROP TABLE IF EXISTS Orders;
DROP TABLE IF EXISTS Customers;
DROP TABLE IF EXISTS Products;
DROP TABLE IF EXISTS Stores;
DROP TABLE IF EXISTS Categories;

-- 1. Categories
CREATE TABLE Categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description   VARCHAR(255)
) ENGINE=InnoDB;

-- 2. Stores
CREATE TABLE Stores (
    store_id   INT AUTO_INCREMENT PRIMARY KEY,
    store_name VARCHAR(120) NOT NULL,
    city       VARCHAR(100) NOT NULL,
    region     ENUM('North', 'South', 'East', 'West') NOT NULL,
    manager    VARCHAR(100) NOT NULL,
    store_type ENUM('Flagship', 'Express', 'Online') NOT NULL
) ENGINE=InnoDB;

-- 3. Products
CREATE TABLE Products (
    product_id   INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    category_id  INT NOT NULL,
    unit_price   DECIMAL(10, 2) NOT NULL,
    stock_qty    INT NOT NULL DEFAULT 0,
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES Categories(category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_product_price CHECK (unit_price >= 0),
    CONSTRAINT chk_product_stock CHECK (stock_qty >= 0)
) ENGINE=InnoDB;

-- 4. Customers
-- Note: email UNIQUE constraint is intentionally omitted so controlled
-- duplicate records (~3%) and NULL emails (~8%) can be tested by ETL.
CREATE TABLE Customers (
    customer_id  INT AUTO_INCREMENT PRIMARY KEY,
    full_name    VARCHAR(150) NOT NULL,
    email        VARCHAR(150) NULL,
    city         VARCHAR(100) NOT NULL,
    loyalty_tier ENUM('Standard', 'Silver', 'Gold') NOT NULL DEFAULT 'Standard',
    signup_date  DATE NOT NULL
) ENGINE=InnoDB;

-- 5. Orders
CREATE TABLE Orders (
    order_id    INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    store_id    INT NOT NULL,
    order_date  DATETIME NOT NULL,
    status      ENUM('Completed', 'Pending', 'Cancelled') NOT NULL DEFAULT 'Completed',
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_store
        FOREIGN KEY (store_id) REFERENCES Stores(store_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- 6. Order_Items
-- Note: CHECK (discount_amount >= 0) is intentionally omitted so controlled
-- negative discount anomalies (~2%) can be injected and handled by ETL.
CREATE TABLE Order_Items (
    order_item_id   INT AUTO_INCREMENT PRIMARY KEY,
    order_id        INT NOT NULL,
    product_id      INT NOT NULL,
    quantity        INT NOT NULL,
    unit_price      DECIMAL(10, 2) NOT NULL,
    discount_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES Orders(order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES Products(product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_quantity CHECK (quantity > 0),
    CONSTRAINT chk_item_price CHECK (unit_price >= 0)
) ENGINE=InnoDB;