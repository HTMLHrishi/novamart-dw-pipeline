import os
import random
from datetime import datetime, timedelta
from dotenv import load_dotenv
from faker import Faker
import mysql.connector

load_dotenv()

Faker.seed(42)
random.seed(42)
fake = Faker()

CATEGORIES = [
    ("Electronics", "Phones, laptops, accessories, and smart devices"),
    ("Apparel", "Men's, women's, and kids' clothing"),
    ("Home & Kitchen", "Appliances, cookware, and home decor"),
    ("Groceries", "Packaged foods, beverages, and pantry staples"),
    ("Sports", "Fitness equipment, outdoor gear, and sportswear"),
    ("Beauty", "Skincare, haircare, and personal care items"),
    ("Books", "Fiction, non-fiction, and educational books"),
    ("Toys", "Board games, puzzles, and kids' toys"),
]

REGIONS = ["North", "South", "East", "West"]
STORE_TYPES = ["Flagship", "Express", "Online"]
LOYALTY_TIERS = ["Standard", "Silver", "Gold"]


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", 3306)),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("OLTP_DB", "novamart_oltp"),
    )


def messy_text(text: str) -> str:
    """Inject ~10% whitespace and casing anomaly."""
    if random.random() < 0.10:
        variant = random.choice([text.lower(), text.upper(), text.swapcase()])
        return f"  {variant}  "
    return text


def generate_stores(n: int = 12):
    stores = []
    for i in range(1, n + 1):
        region = REGIONS[(i - 1) % len(REGIONS)]
        store_type = random.choice(STORE_TYPES)
        city = fake.city()
        name = f"NovaMart {city} {store_type}"
        stores.append((name, city, region, fake.name(), store_type))
    return stores


def generate_products(category_ids, n: int = 75):
    products = []
    for _ in range(n):
        base_name = f"{fake.word().capitalize()} {fake.word().capitalize()} Pro"
        name = messy_text(base_name)
        cat_id = random.choice(category_ids)
        price = round(random.uniform(5.00, 1200.00), 2)
        stock = random.randint(10, 500)
        products.append((name, cat_id, price, stock))
    return products


def generate_customers(n: int = 250):
    customers = []
    for _ in range(n):
        name = messy_text(fake.name())
        email = None if random.random() < 0.08 else fake.email()
        city = fake.city()
        tier = random.choice(LOYALTY_TIERS)
        signup = fake.date_between(start_date="-3y", end_date="-1y")
        customers.append((name, email, city, tier, signup))

    dup_count = max(1, int(n * 0.03))
    duplicates = random.sample(customers, k=dup_count)
    customers.extend(duplicates)
    return customers


def generate_orders(customer_ids, store_ids, n: int = 800):
    start_dt = datetime(2025, 1, 1)
    end_dt = datetime(2026, 6, 30)
    span_seconds = int((end_dt - start_dt).total_seconds())

    orders = []
    for _ in range(n):
        cust_id = random.choice(customer_ids)
        store_id = random.choice(store_ids)
        order_dt = start_dt + timedelta(seconds=random.randint(0, span_seconds))
        status = random.choices(
            ["Completed", "Pending", "Cancelled"], weights=[0.85, 0.10, 0.05]
        )[0]
        orders.append((cust_id, store_id, order_dt, status))
    return orders


def generate_order_items(order_ids, product_rows):
    items = []
    for order_id in order_ids:
        num_items = random.randint(1, 5)
        chosen = random.sample(product_rows, k=num_items)
        for product_id, unit_price in chosen:
            qty = random.randint(1, 10)
            max_discount = float(unit_price) * qty * 0.20
            discount = round(random.uniform(0.0, max_discount), 2)
            if random.random() < 0.02:
                discount = -round(random.uniform(1.00, 25.00), 2)
            items.append((order_id, product_id, qty, float(unit_price), discount))
    return items


def main():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.executemany(
            "INSERT INTO Categories (category_name, description) VALUES (%s, %s)",
            CATEGORIES,
        )
        conn.commit()
        cursor.execute("SELECT category_id FROM Categories")
        category_ids = [r[0] for r in cursor.fetchall()]

        stores = generate_stores(12)
        cursor.executemany(
            "INSERT INTO Stores (store_name, city, region, manager, store_type) VALUES (%s, %s, %s, %s, %s)",
            stores,
        )
        conn.commit()
        cursor.execute("SELECT store_id FROM Stores")
        store_ids = [r[0] for r in cursor.fetchall()]

        products = generate_products(category_ids, 75)
        cursor.executemany(
            "INSERT INTO Products (product_name, category_id, unit_price, stock_qty) VALUES (%s, %s, %s, %s)",
            products,
        )
        conn.commit()
        cursor.execute("SELECT product_id, unit_price FROM Products")
        product_rows = cursor.fetchall()

        customers = generate_customers(250)
        cursor.executemany(
            "INSERT INTO Customers (full_name, email, city, loyalty_tier, signup_date) VALUES (%s, %s, %s, %s, %s)",
            customers,
        )
        conn.commit()
        cursor.execute("SELECT customer_id FROM Customers")
        customer_ids = [r[0] for r in cursor.fetchall()]

        orders = generate_orders(customer_ids, store_ids, 800)
        cursor.executemany(
            "INSERT INTO Orders (customer_id, store_id, order_date, status) VALUES (%s, %s, %s, %s)",
            orders,
        )
        conn.commit()
        cursor.execute("SELECT order_id FROM Orders")
        order_ids = [r[0] for r in cursor.fetchall()]

        order_items = generate_order_items(order_ids, product_rows)
        cursor.executemany(
            """INSERT INTO Order_Items
               (order_id, product_id, quantity, unit_price, discount_amount)
               VALUES (%s, %s, %s, %s, %s)""",
            order_items,
        )
        conn.commit()

        print("Synthetic data generation complete!")
        for tbl in ["Categories", "Stores", "Products", "Customers", "Orders", "Order_Items"]:
            cursor.execute(f"SELECT COUNT(*) FROM {tbl}")
            print(f"  {tbl}: {cursor.fetchone()[0]} rows")

        cursor.execute("SELECT COUNT(*) FROM Customers WHERE email IS NULL")
        print(f"  Anomalies -> NULL emails: {cursor.fetchone()[0]}")
        cursor.execute("SELECT COUNT(*) FROM Order_Items WHERE discount_amount < 0")
        print(f"  Anomalies -> Negative discounts: {cursor.fetchone()[0]}")

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()