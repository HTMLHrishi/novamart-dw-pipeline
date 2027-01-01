# NovaMart Retail Sales & Inventory Data Warehouse Pipeline

An end-to-end Operational-to-Analytical (OLTP → OLAP) data engineering pipeline built for **NovaMart** using **MySQL**, **Python (OOP)**, and **SQL**.

## Business Objective

NovaMart's operational database handles daily store and online transactions, but running historical trend analysis, regional performance tracking, and customer segmentation directly on the live system degrades performance. This project separates operational and analytical workloads by modeling a normalized 3NF OLTP database (`novamart_oltp`), designing a dimensional Star Schema Data Warehouse (`novamart_dw`), building a modular Object-Oriented Python ETL pipeline, and delivering analytical SQL reporting.

---

## Architecture Overview

```text
novamart_oltp (3NF OLTP)
        │
        ▼  [scripts/generate_data.py — Synthetic Data + Controlled Anomalies]
        │
        ▼  [src/main.py — OOP Python ETL: Extract → Clean/Transform → Load]
        │
novamart_dw (Star Schema OLAP)
        │
        ▼  [sql/03_analytics_queries.sql — Window Functions, CTEs, CASE]
        │
   Business Insights
```

### OLTP EER Diagram (`novamart_oltp`)
![OLTP EER Diagram](docs/oltp_eer_diagram.png)

### Data Warehouse Star Schema (`novamart_dw`)
![DW Star Schema](docs/dw_star_schema.png)

---

## Repository Structure

```text
novamart-dw-pipeline/
├── docs/
│   ├── oltp_eer_diagram.png
│   └── dw_star_schema.png
├── scripts/
│   └── generate_data.py
├── sql/
│   ├── 01_oltp_schema.sql
│   ├── 02_dw_schema.sql
│   └── 03_analytics_queries.sql
├── src/
│   ├── __init__.py
│   ├── db_manager.py
│   ├── base_etl.py
│   ├── dimension_etl.py
│   ├── fact_etl.py
│   └── main.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Tech Stack

- **Database:** MySQL 8.x & MySQL Workbench
- **Language:** Python 3.10+
- **Libraries:** `mysql-connector-python`, `pandas`, `faker`, `python-dotenv`
- **Version Control:** Git & GitHub (Protected `main`, `develop`, and feature branches via Pull Requests)

---

## Key Engineering Highlights

- **3NF Operational Database (`novamart_oltp`):** Six normalized tables (`Categories`, `Stores`, `Products`, `Customers`, `Orders`, `Order_Items`) with primary keys, foreign keys, and referential integrity.
- **Star Schema Data Warehouse (`novamart_dw`):**
  - `Fact_Sales`: Surrogate primary key, indexed foreign keys, and additive measures (`quantity_sold`, `unit_price`, `discount_amount`, `total_revenue`).
  - `Dim_Date`: Pre-populated calendar dimension (2024–2026) via MySQL Recursive CTE.
  - `Dim_Customer`: Slowly Changing Dimension (**SCD Type 2**) tracking historical changes to customer `city` and `loyalty_tier` via `effective_from`, `effective_to`, and `is_current`.
  - `Dim_Product`: Denormalized product catalog integrating category attributes.
  - `Dim_Store`: Store location, region, manager, and store type attributes.
- **Object-Oriented Python ETL (`src/`):**
  - **Abstraction & Inheritance:** `BaseETL` abstract base class (`abc.ABC`) defining `extract()`, `transform()`, and `load()`, extended by `CustomerETL`, `ProductETL`, `StoreETL`, and `SalesETL`.
  - **Encapsulation:** `DatabaseManager` manages credentials from `.env`, MySQL connection pooling, transactions, and cursor lifecycles.
  - **Data Cleansing:** Imputes `NULL` customer emails (`unknown@novamart.local`), trims whitespace and standardizes text to Title Case, deduplicates customer records while remapping order foreign keys, and corrects negative discounts to `0.00`.
  - **Error Handling & Logging:** Custom exceptions (`DatabaseConnectionError`, `TransformationError`) and structured execution metrics written to `etl_pipeline.log`.
- **Analytical SQL (`sql/03_analytics_queries.sql`):**
  1. **Monthly Revenue Growth (MoM %)** using `LAG()` window functions.
  2. **Top Regional Performers** (Top 3 products per category per region) using CTEs and `DENSE_RANK()`.
  3. **Customer Segmentation** (Gold, Silver, Bronze) using conditional aggregation and `CASE` statements.
  4. **Weekend vs. Weekday Performance** comparing order volume, units sold, and Average Order Value (AOV).

---

## Local Setup & Execution Guide

### Prerequisites
- MySQL Server 8.x and MySQL Workbench installed and running
- Python 3.10+ installed

### Step 1: Clone the Repository
```bash
git clone [https://github.com/HTMLHrishi/novamart-dw-pipeline.git](https://github.com/HTMLHrishi/novamart-dw-pipeline.git)
cd novamart-dw-pipeline
```

### Step 2: Create & Activate Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables

Copy `.env.example` to `.env` and fill in your local MySQL credentials:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Update `DB_PASSWORD` (and `DB_HOST`, `DB_PORT`, `DB_USER` if different from defaults) inside `.env`.

### Step 4: Initialize Databases in MySQL Workbench
1. Open and execute `sql/01_oltp_schema.sql` to create the `novamart_oltp` schema and tables.
2. Open and execute `sql/02_dw_schema.sql` to create the `novamart_dw` Star Schema and pre-populate `Dim_Date`.

### Step 5: Generate Synthetic Operational Data
```bash
python scripts/generate_data.py
```
This deterministically (`seed=42`) populates `novamart_oltp` with realistic retail data and controlled anomalies (`NULL` emails, inconsistent casing/whitespace, duplicate customers, and negative discounts).

### Step 6: Run the OOP ETL Pipeline
```bash
python -m src.main
```
Execution metrics (rows extracted, cleaned, loaded, errors, and runtime) are printed to the console and saved to `etl_pipeline.log`.

### Step 7: Run Analytical Queries
Open `sql/03_analytics_queries.sql` in MySQL Workbench and execute it against `novamart_dw` to generate the business reports.
