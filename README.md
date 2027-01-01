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