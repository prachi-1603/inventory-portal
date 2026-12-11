from datetime import datetime
from typing import List
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel, Field, ConfigDict
import pandas as pd
import database
from fastapi.responses import FileResponse

app = FastAPI(title="Inventory & Sales Management API", version="1.0.0")
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
# ... other imports ...

app = FastAPI(title="Inventory & Sales Management API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def serve_frontend():
    return FileResponse("index.html")


# ... rest of your routes (@app.post("/products/"), etc.) ...
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db():
    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- Schemas ---

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(..., min_length=1, max_length=80)
    price: float = Field(..., gt=0)
    stock: int = Field(..., ge=0)


class RestockRequest(BaseModel):
    quantity: int = Field(..., gt=0)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    price: float
    stock: int
    created_at: datetime


class SaleCreate(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class SaleResponse(BaseModel):
    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: float
    total_amount: float
    timestamp: datetime


# --- Product Endpoints ---

@app.post("/products/", response_model=ProductResponse, status_code=201)
def add_product(item: ProductCreate, db: Session = Depends(get_db)):
    clean_name = item.name.strip()
    clean_category = item.category.strip()
    if not clean_name or not clean_category:
        raise HTTPException(status_code=400, detail="Product name and category cannot be blank")

    db_item = database.Product(
        name=clean_name,
        category=clean_category,
        price=round(item.price, 2),
        stock=item.stock,
    )
    try:
        db.add(db_item)
        db.commit()
        db.refresh(db_item)
        return db_item
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=f"Product '{clean_name}' already exists")


@app.get("/products/", response_model=List[ProductResponse])
def get_products(db: Session = Depends(get_db)):
    return db.query(database.Product).order_by(database.Product.id.asc()).all()


@app.patch("/products/{product_id}/restock", response_model=ProductResponse)
def restock_product(product_id: int, payload: RestockRequest, db: Session = Depends(get_db)):
    product = db.query(database.Product).filter(database.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    product.stock += payload.quantity
    db.commit()
    db.refresh(product)
    return product


@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(database.Product).filter(database.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    db.delete(product)
    db.commit()
    return {"message": f"Deleted product '{product.name}'"}


# --- Sales Endpoints ---

@app.post("/sales/", status_code=201)
def record_sale(sale: SaleCreate, db: Session = Depends(get_db)):
    product = db.query(database.Product).filter(database.Product.id == sale.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if product.stock < sale.quantity:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock for '{product.name}' (available: {product.stock})",
        )

    product.stock -= sale.quantity
    new_sale = database.Sale(
        product_id=product.id,
        quantity=sale.quantity,
        unit_price=product.price,
    )
    db.add(new_sale)
    db.commit()
    db.refresh(new_sale)

    return {
        "message": "Sale recorded",
        "sale_id": new_sale.id,
        "product_name": product.name,
        "quantity_sold": sale.quantity,
        "total_amount": round(sale.quantity * product.price, 2),
        "remaining_stock": product.stock,
    }


@app.get("/sales/", response_model=List[SaleResponse])
def get_sales(db: Session = Depends(get_db)):
    rows = (
        db.query(database.Sale, database.Product.name)
        .join(database.Product, database.Sale.product_id == database.Product.id)
        .order_by(database.Sale.timestamp.desc())
        .limit(25)
        .all()
    )
    return [
        SaleResponse(
            id=sale.id,
            product_id=sale.product_id,
            product_name=product_name,
            quantity=sale.quantity,
            unit_price=sale.unit_price,
            total_amount=round(sale.quantity * sale.unit_price, 2),
            timestamp=sale.timestamp,
        )
        for sale, product_name in rows
    ]


# --- Analytics Endpoints (Pandas) ---

def _build_inventory_df(db: Session) -> pd.DataFrame:
    products = db.query(database.Product).all()
    if not products:
        return pd.DataFrame(
            columns=["id", "name", "category", "price", "stock", "quantity_sold", "revenue", "status"]
        )

    prod_df = pd.DataFrame(
        [
            {
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "price": float(p.price),
                "stock": int(p.stock),
            }
            for p in products
        ]
    )

    sales = db.query(database.Sale).all()
    if sales:
        sales_df = pd.DataFrame(
            [
                {
                    "product_id": s.product_id,
                    "quantity": int(s.quantity),
                    "line_total": float(s.quantity) * float(s.unit_price),
                }
                for s in sales
            ]
        )
        agg = (
            sales_df.groupby("product_id", as_index=False)
            .agg(quantity_sold=("quantity", "sum"), revenue=("line_total", "sum"))
        )
        merged = pd.merge(prod_df, agg, left_on="id", right_on="product_id", how="left").drop(
            columns=["product_id"]
        )
        merged["quantity_sold"] = merged["quantity_sold"].fillna(0).astype(int)
        merged["revenue"] = merged["revenue"].fillna(0.0).round(2)
    else:
        merged = prod_df.copy()
        merged["quantity_sold"] = 0
        merged["revenue"] = 0.0

    merged["status"] = merged.apply(
        lambda row: "CRITICAL" if row["stock"] <= 5 or row["stock"] < row["quantity_sold"] else "HEALTHY",
        axis=1,
    )
    return merged


@app.get("/analytics/low-stock")
def low_stock_insights(db: Session = Depends(get_db)):
    df = _build_inventory_df(db)
    if df.empty:
        return []
    # Keep "quantity" key so existing consumers continue working seamlessly
    df = df.rename(columns={"quantity_sold": "quantity"})
    return df[["id", "name", "category", "price", "stock", "quantity", "revenue", "status"]].to_dict(
        orient="records"
    )


@app.get("/analytics/summary")
def analytics_summary(db: Session = Depends(get_db)):
    df = _build_inventory_df(db)
    if df.empty:
        return {
            "total_products": 0,
            "total_units_in_stock": 0,
            "inventory_value": 0.0,
            "total_units_sold": 0,
            "total_revenue": 0.0,
            "critical_items": 0,
        }

    return {
        "total_products": int(len(df)),
        "total_units_in_stock": int(df["stock"].sum()),
        "inventory_value": round(float((df["stock"] * df["price"]).sum()), 2),
        "total_units_sold": int(df["quantity_sold"].sum()),
        "total_revenue": round(float(df["revenue"].sum()), 2),
        "critical_items": int((df["status"] == "CRITICAL").sum()),
    }