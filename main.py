import os
import re
from typing import Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import anthropic

app = FastAPI(title="Shopify AI Product Description Generator", version="1.0.0")
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

CATEGORY_MAP = {
    "shirt": "Tops & T-Shirts",
    "tshirt": "Tops & T-Shirts",
    "tee": "Tops & T-Shirts",
    "hoodie": "Hoodies & Sweatshirts",
    "jacket": "Jackets & Coats",
    "coat": "Jackets & Coats",
    "pants": "Pants & Trousers",
    "jeans": "Pants & Trousers",
    "dress": "Dresses",
    "skirt": "Skirts",
    "shoe": "Shoes & Footwear",
    "sneaker": "Shoes & Footwear",
    "boot": "Shoes & Footwear",
    "bag": "Bags & Accessories",
    "backpack": "Bags & Accessories",
    "watch": "Watches & Jewelry",
    "ring": "Watches & Jewelry",
    "necklace": "Watches & Jewelry",
    "phone": "Electronics",
    "laptop": "Electronics",
    "tablet": "Electronics",
    "headphone": "Electronics",
    "earphone": "Electronics",
    "sofa": "Furniture",
    "chair": "Furniture",
    "desk": "Furniture",
    "lamp": "Home Decor",
    "rug": "Home Decor",
    "curtain": "Home Decor",
    "towel": "Bath & Bedding",
    "pillow": "Bath & Bedding",
    "blanket": "Bath & Bedding",
    "sheet": "Bath & Bedding",
}

COLOR_NORM = {
    "wht": "White",
    "blk": "Black",
    "red": "Red",
    "blu": "Blue",
    "grn": "Green",
    "ylw": "Yellow",
    "prp": "Purple",
    "pnk": "Pink",
    "org": "Orange",
    "gry": "Gray",
    "brn": "Brown",
    "nvy": "Navy",
    "bei": "Beige",
    "cre": "Cream",
    "slv": "Silver",
    "gld": "Gold",
}


class ProductInput(BaseModel):
    sku: str
    name: str
    category: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    color: Optional[str] = None
    size: Optional[str] = None
    material: Optional[str] = None
    extra_info: Optional[str] = None


class ProductOutput(ProductInput):
    description: str
    cleaned_name: str
    cleaned_category: str
    cleaned_brand: str
    cleaned_stock: int
    cleaned_color: Optional[str]
    error: Optional[str] = None


class BatchRequest(BaseModel):
    products: list[ProductInput]


class BatchResponse(BaseModel):
    results: list[ProductOutput]
    total: int
    success_count: int
    error_count: int


def normalize_title(text: str) -> str:
    if not text:
        return text
    text = re.sub(r"\s+", " ", text.strip())
    return " ".join(w.capitalize() for w in text.split())


def guess_category(name: str, raw_category: Optional[str]) -> str:
    if raw_category and raw_category.strip():
        for key, val in CATEGORY_MAP.items():
            if key in raw_category.lower():
                return val
        return raw_category.strip().title()
    for key, val in CATEGORY_MAP.items():
        if key in name.lower():
            return val
    return "General"


def normalize_color(color: Optional[str]) -> Optional[str]:
    if not color:
        return None
    c = color.lower().strip()
    for key, val in COLOR_NORM.items():
        if key in c:
            return val
    return color.strip().title()


def validate_price(price: Optional[float]) -> tuple[Optional[float], Optional[str]]:
    if price is None:
        return None, "Price missing"
    if price <= 0:
        return None, f"Invalid price: {price}"
    return price, None


def clean_product(product: ProductInput) -> dict:
    cleaned_name = normalize_title(product.name)
    cleaned_category = guess_category(product.name, product.category)
    cleaned_brand = product.brand.strip().title() if product.brand else "Generic"
    cleaned_stock = product.stock if product.stock is not None else 0
    cleaned_color = normalize_color(product.color)
    price, price_error = validate_price(product.price)
    return {
        "cleaned_name": cleaned_name,
        "cleaned_category": cleaned_category,
        "cleaned_brand": cleaned_brand,
        "cleaned_stock": cleaned_stock,
        "cleaned_color": cleaned_color,
        "validated_price": price,
        "price_error": price_error,
    }


def call_claude(product: ProductInput, cleaned: dict) -> str:
    parts = [f"Product: {cleaned['cleaned_name']}"]
    if cleaned["cleaned_category"] != "General":
        parts.append(f"Category: {cleaned['cleaned_category']}")
    if cleaned["cleaned_brand"] != "Generic":
        parts.append(f"Brand: {cleaned['cleaned_brand']}")
    if cleaned["cleaned_color"]:
        parts.append(f"Color: {cleaned['cleaned_color']}")
    if product.size:
        parts.append(f"Size: {product.size}")
    if product.material:
        parts.append(f"Material: {product.material}")
    if product.extra_info:
        parts.append(f"Additional info: {product.extra_info}")

    prompt = (
        "You are an e-commerce copywriter. Based on the product details below, "
        "write a compelling, SEO-friendly product description in 2-3 sentences for a Shopify product page. "
        "The description should be natural, persuasive, and highlight key benefits. "
        "Output only the description text, no title or extra formatting.\n\n"
        + "\n".join(parts)
    )

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()


@app.post("/generate-description", response_model=ProductOutput)
def generate_single(product: ProductInput):
    cleaned = clean_product(product)
    error = cleaned.get("price_error")
    try:
        description = call_claude(product, cleaned)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Claude API error: {e}")
    return ProductOutput(
        **product.model_dump(),
        description=description,
        cleaned_name=cleaned["cleaned_name"],
        cleaned_category=cleaned["cleaned_category"],
        cleaned_brand=cleaned["cleaned_brand"],
        cleaned_stock=cleaned["cleaned_stock"],
        cleaned_color=cleaned["cleaned_color"],
        error=error,
    )


@app.post("/process-batch", response_model=BatchResponse)
def process_batch(request: BatchRequest):
    seen_skus: set[str] = set()
    unique_products: list[ProductInput] = []
    for p in request.products:
        if p.sku not in seen_skus:
            seen_skus.add(p.sku)
            unique_products.append(p)

    results: list[ProductOutput] = []
    success_count = 0
    error_count = 0

    for product in unique_products:
        cleaned = clean_product(product)
        error = cleaned.get("price_error")
        description = ""
        try:
            description = call_claude(product, cleaned)
            success_count += 1
        except Exception as e:
            error = f"Description error: {e}"
            error_count += 1
        results.append(
            ProductOutput(
                **product.model_dump(),
                description=description,
                cleaned_name=cleaned["cleaned_name"],
                cleaned_category=cleaned["cleaned_category"],
                cleaned_brand=cleaned["cleaned_brand"],
                cleaned_stock=cleaned["cleaned_stock"],
                cleaned_color=cleaned["cleaned_color"],
                error=error,
            )
        )

    return BatchResponse(
        results=results,
        total=len(unique_products),
        success_count=success_count,
        error_count=error_count,
    )


@app.get("/health")
def health():
    return {"status": "ok"}
