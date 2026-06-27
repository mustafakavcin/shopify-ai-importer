# 🛍️ Shopify AI Product Importer

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![n8n](https://img.shields.io/badge/n8n-workflow-EA4B71?logo=n8n&logoColor=white)
![Claude](https://img.shields.io/badge/Claude-Haiku-blueviolet?logo=anthropic&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

> **Supplier CSV → Data Cleaning → AI Descriptions → Shopify Import**
>
> An end-to-end automation pipeline that ingests raw supplier CSVs, cleans and normalizes product data, generates SEO-optimized English descriptions using Claude AI, and outputs a Shopify-ready import file.

---

## ✨ Features

- 🧹 **Smart data cleaning** — title normalization, category auto-detection, color standardization
- 🤖 **AI description generation** — Claude Haiku writes compelling, SEO-friendly 2-3 sentence product descriptions
- ⚡ **Batch processing** — up to 500 products per run with automatic SKU deduplication
- 🔁 **Visual automation** — every pipeline step is a visible, editable n8n node
- 📋 **Error reporting** — missing prices, invalid fields, and API errors written to a separate JSON report
- 🐳 **One-command setup** — Docker Compose runs n8n + FastAPI together

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                        n8n UI                           │
│                  localhost:5678                         │
└───────────────────────┬─────────────────────────────────┘
                        │
          ┌─────────────▼──────────────┐
          │     Webhook / Manual       │
          │         Trigger            │
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │         Parse CSV          │  ← binary upload or test data
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │    Clean & Map Fields      │  ← column mapping
          │                            │     title normalization
          │                            │     color / category detection
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │    Split Into Batches      │  ← 10 products per batch
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │       FastAPI Service      │  ← localhost:8000
          │    POST /process-batch     │     SKU deduplication
          │                            │     price validation
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │      Claude Haiku API      │  ← English SEO description
          │   claude-haiku-4-5-...     │     2-3 sentences per product
          └─────────────┬──────────────┘
                        │
          ┌─────────────▼──────────────┐
          │      Build Shopify CSV     │  ← Shopify column schema
          └──────┬──────────────┬──────┘
                 │              │
    ┌────────────▼───┐   ┌──────▼──────────┐
    │  shopify.csv   │   │ error_report.json│
    │  (import ready)│   │ (flagged rows)   │
    └────────────────┘   └─────────────────┘
```

---

## 🔄 How n8n and FastAPI Work Together

**n8n** is the visual orchestrator. It provides a UI for uploading CSVs, chains each processing step as a node, handles retries, and can be triggered manually or via webhook from any external system (Shopify, a form, a scheduler, another workflow).

**FastAPI** is the AI logic layer. It handles SKU deduplication, price validation, data normalization, and calls the Claude Haiku API to generate product descriptions. n8n's HTTP Request node posts batches of products here, then collects the enriched results to assemble the final Shopify CSV.

---

## 🚀 Quick Start

### Requirements
- Docker & Docker Compose
- Anthropic API Key → [console.anthropic.com](https://console.anthropic.com)

```bash
git clone https://github.com/mustafakavcin/shopify-ai-importer
cd shopify-ai-importer

cp .env.example .env
# Open .env and set your ANTHROPIC_API_KEY

docker compose up --build
```

| Service | URL |
|---|---|
| n8n UI | http://localhost:5678 |
| FastAPI Docs | http://localhost:8000/docs |

### Import the Workflow

1. Open n8n → top right → **Settings → Import Workflow**
2. Select `workflow.json`
3. Click **Execute** — runs with built-in sample data

---

## 📡 API Endpoints

### `POST /generate-description`
Generate a description for a single product.

```json
{
  "sku": "APP-001",
  "name": "Classic Cotton T-Shirt",
  "category": "shirt",
  "brand": "UrbanWear",
  "price": 29.99,
  "stock": 100,
  "color": "White",
  "size": "M",
  "material": "Cotton"
}
```

**Response:**
```json
{
  "sku": "APP-001",
  "description": "Crafted from 100% premium cotton, this classic tee offers all-day comfort with a clean, versatile look. Perfect for casual wear or layering, it's a wardrobe essential available in a crisp white finish.",
  "cleaned_name": "Classic Cotton T-Shirt",
  "cleaned_category": "Tops & T-Shirts",
  "cleaned_color": "White",
  "error": null
}
```

### `POST /process-batch`
Process up to 500 products with automatic SKU deduplication.

```json
{ "products": [ ...ProductInput ] }
```

### `GET /health`
```json
{ "status": "ok" }
```

---

## 📥 Supplier CSV Format

`SKU` and `Name` are required. All other columns are optional:

| Column | Description |
|---|---|
| `SKU` | Unique product identifier |
| `Name` | Product name |
| `Category` | Product category (auto-detected if missing) |
| `Brand` | Brand name (defaults to `Generic`) |
| `Price` | Price in USD — rows with missing/zero price are flagged |
| `Stock` | Inventory quantity (defaults to `0`) |
| `Color` | Color (abbreviations expanded: `blk → Black`, `nvy → Navy`) |
| `Size` | Size or dimensions |
| `Material` | Material or fabric |
| `Description` | Extra info passed to the AI |

---

## 🧹 Data Cleaning Rules

| Rule | Detail |
|---|---|
| Title normalization | Title Case applied, extra whitespace removed |
| Category detection | Keywords matched to 20+ standard categories |
| Brand | Defaults to `Generic` if blank |
| Stock | Defaults to `0` if blank |
| Color | Abbreviations expanded (`blk → Black`, `nvy → Navy`, `brn → Brown`, etc.) |
| Price | Missing or `0` rows are flagged in the error report |
| SKU deduplication | First occurrence wins; duplicates silently dropped |

---

## 📤 Shopify Output Columns

```
Handle | Title | Body (HTML) | Vendor | Product Category | Type | Tags |
Published | Option1 Name | Option1 Value | Variant SKU |
Variant Inventory Qty | Variant Price | Status
```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env`:

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | Claude API key |
| `N8N_HOST` | — | Default: `localhost` |
| `N8N_BASIC_AUTH_ACTIVE` | — | Enable n8n login screen (default: false) |
| `N8N_BASIC_AUTH_USER` | — | n8n username |
| `N8N_BASIC_AUTH_PASSWORD` | — | n8n password |

---

## 📁 Project Structure

```
shopify-ai-importer/
├── main.py              # FastAPI service — Claude integration, data cleaning
├── workflow.json        # n8n workflow (importable via UI)
├── Dockerfile           # FastAPI image
├── docker-compose.yml   # n8n + FastAPI together
├── requirements.txt     # Python dependencies
└── .env.example         # Environment variable template
```

---

## 📄 License

MIT
