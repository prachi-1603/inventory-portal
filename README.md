# Inventory & Sales Management System

A full-stack **Inventory & Sales Management Portal** built with **FastAPI**, **SQLAlchemy (SQLite)**, **Pandas**, and **Bootstrap 5**. It enables businesses to manage product catalogs, log real-time sales transactions, restock inventory, and monitor demand-driven low-stock alerts through a clean web dashboard and REST API.

---

## Key Features

- **Product Catalog Management:** Add new products with category, pricing, and initial stock validation, plus one-click restocking and deletion.
- **Automated Sales Tracking:** Log sales using a live product selector with automatic stock deduction, insufficient-stock protection, and historical unit-price capture.
- **Pandas Demand & Stock Analytics:** Dynamically merges inventory and sales records to calculate total units sold, product-level revenue, total stock valuation, and `CRITICAL` vs. `HEALTHY` stock status.
- **Interactive Dashboard & API Docs:** Responsive Bootstrap 5 frontend paired with interactive OpenAPI/Swagger documentation at `/docs`.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, Pydantic
- **Database & ORM:** SQLite, SQLAlchemy
- **Data Analytics:** Pandas
- **Frontend:** HTML5, Vanilla JavaScript (Fetch API), Bootstrap 5

---

## Project Structure

```text
inventory-portal/
├── requirements.txt   # Python dependencies
├── database.py        # SQLAlchemy engine, session, and Product/Sale models
├── main.py            # FastAPI routes, Pydantic schemas, and Pandas analytics
├── index.html         # Bootstrap 5 dashboard UI
├── inventory.db       # Auto-generated SQLite database on first run
└── README.md          # Project documentation
