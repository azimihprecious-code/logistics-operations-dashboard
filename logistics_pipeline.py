import random
import sqlite3
from datetime import datetime, timedelta
import pandas as pd

random.seed(42)

regions = ["North", "South", "East", "West", "Central"]
modes = ["Standard", "Express", "Same-Day", "Freight"]
carriers = ["SwiftLog", "ApexTransit", "MetroHaul", "PrimeParcel", None]
categories = ["Electronics", "Apparel", "Home & Kitchen", "Health", "Groceries"]
statuses = ["Delivered", "Delivered", "Delivered", "Delivered", "In Transit", "Delayed", "Returned"]

start_date = datetime(2026, 1, 1)
rows = []

for i in range(1, 1501):
    order_id = f"ORD-{10000 + i}"
    order_dt = start_date + timedelta(days=random.randint(0, 300))
    promised = random.choice([2, 3, 5, 7, 10])
    mode = random.choice(modes)
    region = random.choice(regions)
    carrier = random.choice(carriers)
    category = random.choice(categories)
    status = random.choice(statuses)
    value = round(random.uniform(18.0, 450.0), 2)

    dispatch_lag = random.randint(0, 4)
    transit_days = max(1, promised + random.randint(-2, 5))
    ship_dt = order_dt + timedelta(days=dispatch_lag)
    delivery_dt = ship_dt + timedelta(days=transit_days) if status == "Delivered" else None

    if i % 35 == 0:
        order_str = order_dt.strftime("%d/%m/%Y")
    elif i % 40 == 0:
        region = f"  {region} "
        order_str = order_dt.strftime("%Y-%m-%d")
    else:
        order_str = order_dt.strftime("%Y-%m-%d")

    if i % 50 == 0 and delivery_dt is not None:
        delivery_dt = ship_dt - timedelta(days=1)

    if i % 60 == 0:
        value = -abs(value)

    row = {
        "order_id": order_id,
        "order_date": order_str,
        "ship_date": ship_dt.strftime("%Y-%m-%d"),
        "delivery_date": delivery_dt.strftime("%Y-%m-%d") if delivery_dt else None,
        "promised_days": promised,
        "region": region,
        "shipping_mode": mode,
        "carrier": carrier,
        "product_category": category,
        "order_value": value,
        "delivery_status": status,
    }
    rows.append(row)

    if i % 120 == 0:
        rows.append(row.copy())

raw_df = pd.DataFrame(rows)
raw_df.to_csv("raw_logistics.csv", index=False)
print(f"Raw rows generated: {len(raw_df)}")

df = raw_df.copy()

before_dups = len(df)
df = df.drop_duplicates()
print(f"Removed {before_dups - len(df)} duplicate rows")

for col in ["order_id", "region", "shipping_mode", "product_category", "delivery_status"]:
    df[col] = df[col].astype(str).str.strip()

df["carrier"] = df["carrier"].fillna("Unassigned").astype(str).str.strip()
df.loc[df["carrier"] == "", "carrier"] = "Unassigned"

df["order_date"] = pd.to_datetime(df["order_date"], format="mixed", errors="coerce")
df["ship_date"] = pd.to_datetime(df["ship_date"], format="mixed", errors="coerce")
df["delivery_date"] = pd.to_datetime(df["delivery_date"], format="mixed", errors="coerce")

bad_dates = df["delivery_date"].notna() & (df["delivery_date"] < df["ship_date"])
df.loc[bad_dates, "delivery_date"] = df.loc[bad_dates, "ship_date"] + pd.Timedelta(days=1)
print(f"Repaired {bad_dates.sum()} inverted delivery dates")

neg_vals = df["order_value"] < 0
df.loc[neg_vals, "order_value"] = df.loc[neg_vals, "order_value"].abs()
print(f"Corrected {neg_vals.sum()} negative order values")

df["dispatch_lag_days"] = (df["ship_date"] - df["order_date"]).dt.days
df["total_delivery_days"] = (df["delivery_date"] - df["order_date"]).dt.days
df["is_late"] = (df["total_delivery_days"] > df["promised_days"]).astype(int)

export_df = df.copy()
for col in ["order_date", "ship_date", "delivery_date"]:
    export_df[col] = export_df[col].dt.strftime("%Y-%m-%d")

export_df.to_csv("clean_logistics.csv", index=False)
print(f"Clean rows saved to clean_logistics.csv: {len(export_df)}")

conn = sqlite3.connect("logistics.db")
export_df.to_sql("shipments", conn, if_exists="replace", index=False)

queries = {
    "1. Headline KPIs": """
        SELECT
            COUNT(*) AS total_orders,
            ROUND(AVG(JULIANDAY(delivery_date) - JULIANDAY(order_date)), 2) AS avg_total_days,
            ROUND(AVG(JULIANDAY(delivery_date) - JULIANDAY(ship_date)), 2) AS avg_transit_days,
            ROUND(
                100.0 * SUM(CASE WHEN (JULIANDAY(delivery_date) - JULIANDAY(order_date)) <= promised_days THEN 1 ELSE 0 END) / COUNT(*),
                2
            ) AS on_time_rate_pct
        FROM shipments
        WHERE delivery_status = 'Delivered';
    """,
    "2. Carrier Performance": """
        SELECT
            carrier,
            COUNT(*) AS delivered_orders,
            ROUND(
                100.0 * SUM(CASE WHEN (JULIANDAY(delivery_date) - JULIANDAY(order_date)) > promised_days THEN 1 ELSE 0 END) / COUNT(*),
                2
            ) AS late_rate_pct,
            ROUND(
                AVG(
                    CASE
                        WHEN (JULIANDAY(delivery_date) - JULIANDAY(order_date)) > promised_days
                        THEN (JULIANDAY(delivery_date) - JULIANDAY(order_date)) - promised_days
                    END
                ),
                2
            ) AS avg_days_late_when_delayed
        FROM shipments
        WHERE delivery_status = 'Delivered'
        GROUP BY carrier
        ORDER BY late_rate_pct DESC, avg_days_late_when_delayed DESC;
    """,
    "3. Regional & Mode Bottlenecks": """
        SELECT
            region,
            shipping_mode,
            COUNT(*) AS total_shipments,
            ROUND(AVG(JULIANDAY(ship_date) - JULIANDAY(order_date)), 2) AS avg_dispatch_lag_days,
            ROUND(AVG(JULIANDAY(delivery_date) - JULIANDAY(ship_date)), 2) AS avg_transit_days
        FROM shipments
        WHERE delivery_date IS NOT NULL
        GROUP BY region, shipping_mode
        ORDER BY avg_dispatch_lag_days DESC, avg_transit_days DESC
        LIMIT 10;
    """,
    "4. Order Value by Status": """
        SELECT
            delivery_status,
            COUNT(*) AS order_count,
            ROUND(SUM(order_value), 2) AS total_order_value,
            ROUND(
                100.0 * SUM(order_value) / SUM(SUM(order_value)) OVER (),
                2
            ) AS share_of_value_pct
        FROM shipments
        GROUP BY delivery_status
        ORDER BY total_order_value DESC;
    """,
    "5. Monthly Trend": """
        SELECT
            STRFTIME('%Y-%m', order_date) AS order_month,
            COUNT(*) AS total_orders,
            ROUND(AVG(JULIANDAY(delivery_date) - JULIANDAY(order_date)), 2) AS avg_delivery_days,
            ROUND(
                100.0 * SUM(CASE WHEN (JULIANDAY(delivery_date) - JULIANDAY(order_date)) > promised_days THEN 1 ELSE 0 END) / COUNT(*),
                2
            ) AS late_rate_pct
        FROM shipments
        WHERE delivery_status = 'Delivered'
        GROUP BY order_month
        ORDER BY order_month;
    """,
}

for title, sql in queries.items():
    print(f"\n--- {title} ---")
    res_df = pd.read_sql_query(sql, conn)
    print(res_df.to_string(index=False))

conn.close()
