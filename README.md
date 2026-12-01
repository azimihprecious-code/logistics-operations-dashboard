# logistics-operations-dashboard
End-to-end logistics data cleaning, SQLite analysis, and interactive Looker Studio dashboard for 1,500 orders.
# Logistics Operations & Delivery Performance Analysis

(`clean_logistics.csv`), paired with SQLite (`logistics.db`) analytical queries and an interactive Looker Studio / Data Studio dashboard.

Project Highlights
- Dataset Scale & Value:1,500 cleaned order records totaling $348.9K (`348,882.43`) in order value.
- Data Cleaning & Feature Engineering: Removes duplicate rows, standardizes text fields and missing carriers (`Unassigned`), parses mixed date formats, repairs inverted delivery dates, fixes negative order values, and engineers `dispatch_lag_days`, `total_delivery_days`, and `is_late`.
- SQL & Visual Reporting: Runs SQLite queries for headline KPIs, carrier performance, regional/shipping mode bottlenecks, order value by status, and monthly delivery trends, feeding an interactive dashboard.

Interactive Dashboard
- Looker Studio / Data Studio Report: [Logistics Operations Dashboard](https://datastudio.google.com/reporting/75f9cc40-367e-4926-879f-75ce508093dd)

 Tech Stack
- Python (`pandas`, `datetime`, `random`, `sqlite3`)
- SQL (SQLite)
- Dashboarding (Looker Studio / Data Studio)
- Data Hosting (Google Sheets)

 How to Run
1. Run the pipeline script to generate `raw_logistics.csv`, export `clean_logistics.csv`, populate `logistics.db` (`shipments` table), and print the five SQL summary tables:
   ```bash
   python logistics_pipeline.py
