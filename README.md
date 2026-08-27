# Aforro — Backend Developer Assignment (Round-2)

A modular, production-ready Django REST Framework backend module designed for e-commerce inventory management, order processing with atomic concurrency safety, high-performance product search, Redis-backed caching and rate limiting, and asynchronous task processing with Celery.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Architecture & Project Structure](#architecture--project-structure)
3. [Setup & Installation](#setup--installation)
   - [Running with Docker Compose (Recommended)](#running-with-docker-compose-recommended)
   - [Local Development Setup](#local-development-setup)
4. [Dummy Data Generator](#dummy-data-generator)
5. [API Reference & Sample Requests](#api-reference--sample-requests)
   - [1. Order Creation (`POST /orders/`)](#1-order-creation-post-orders)
   - [2. Order Listing (`GET /stores/<store_id>/orders/`)](#2-order-listing-get-storesstore_idorders)
   - [3. Inventory Listing (`GET /stores/<store_id>/inventory/`)](#3-inventory-listing-get-storesstore_idinventory)
   - [4. Product Search API (`GET /api/search/products/`)](#4-product-search-api-get-apisearchproducts)
   - [5. Autocomplete Suggestions API (`GET /api/search/suggest/`)](#5-autocomplete-suggestions-api-get-apisearchsuggest)
6. [Engineering Highlights & Core Technical Decisions](#engineering-highlights--core-technical-decisions)
   - [Order & Inventory Handling & Database Consistency](#order--inventory-handling--database-consistency)
   - [Search & Autocomplete Ranking Logic](#search--autocomplete-ranking-logic)
   - [Redis Caching Strategy & Invalidation](#redis-caching-strategy--invalidation)
   - [Rate Limiting (20 req/min)](#rate-limiting-20-reqmin)
   - [Celery Asynchronous Workflow](#celery-asynchronous-workflow)
7. [Scalability Considerations & Trade-offs](#scalability-considerations--trade-offs)
8. [Running Tests](#running-tests)

---

## Project Overview

This backend module powers core e-commerce capabilities:
- **Product & Category Management**: Hierarchical catalog with optimized query capabilities.
- **Store & Inventory Management**: Per-store stock tracking with unique constraints and non-blocking reads.
- **Transactional Order Processing**: Multi-item stock checks and deductions wrapped in ACID transactions with row-level locks (`select_for_update`).
- **Product Search & Autocomplete**: Multi-field full-text/keyword search, filters (price, category, store availability), pagination, and prefix-prioritized suggestions.
- **Asynchronous Task Processing**: Celery + Redis for notifications, search preprocessing, and periodic inventory aggregation.
- **Redis Integration**: High-throughput caching with signal-based cache invalidation and token-bucket/sliding rate limiting.

---

## Architecture & Project Structure

The project adheres to Django best practices using a domain-driven `apps/` namespace:

```text
├── apps/
│   ├── products/          # Category & Product models, serializers, views, seed command
│   ├── stores/            # Store & Inventory models, store inventory APIs
│   ├── orders/            # Order & OrderItem models, order creation view, Celery tasks
│   └── search/            # Search & Suggestion APIs, ranking logic
├── config/                # Django project config, Celery app initialization, settings, URLs
├── core/                  # Shared utilities, pagination metadata, custom throttling, signals
├── tests/                 # Comprehensive test suite (models, orders, inventory, search, tasks)
├── Dockerfile             # Multi-stage/lean Python 3.11 image
├── docker-compose.yml     # Orchestration (Django, PostgreSQL, Redis, Celery Worker, Celery Beat)
├── entrypoint.sh          # Container health wait-for-db script
├── manage.py
├── requirements.txt
└── README.md
```

---

## Setup & Installation

### Running with Docker Compose (Recommended)

1. **Clone the repository and prepare environment variables**:
   ```bash
   cp .env.example .env
   ```

2. **Start the containers (PostgreSQL, Redis, Django Web, Celery Worker, Celery Beat)**:
   ```bash
   docker-compose up --build -d
   ```

3. **Apply database migrations**:
   ```bash
   docker-compose exec web python manage.py migrate
   ```

4. **Seed the database with dummy data**:
   ```bash
   docker-compose exec web python manage.py seed_data
   ```

5. **Access the services**:
   - API Server: `http://localhost:8000/`
   - Admin Panel: `http://localhost:8000/admin/`

---

### Local Development Setup

1. **Create and activate a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables**:
   Create a `.env` file from `.env.example`. SQLite3 (`db.sqlite3`) is used out of the box with zero external database setup required.

4. **Run migrations and seed data**:
   ```bash
   python manage.py migrate
   python manage.py seed_data
   ```

5. **Start Django Dev Server & Celery Worker**:
   ```bash
   # Terminal 1: Django server
   python manage.py runserver 0.0.0.0:8000

   # Terminal 2: Celery worker
   celery -A config worker --loglevel=info

   # Terminal 3: Celery beat (periodic scheduler)
   celery -A config beat --loglevel=info
   ```

---

## Dummy Data Generator

A custom management command is provided to populate the database with realistic test data using `Faker`:

```bash
python manage.py seed_data
```

**Features**:
- Generates **15+ Categories** (minimum 10 required).
- Generates **1200+ Products** (minimum 1000 required).
- Generates **25+ Stores** (minimum 20 required).
- Generates **350–500 Products per Store** in Inventory (minimum 300 required).
- Utilizes batch `bulk_create` (1000 items/batch) inside a single transaction for sub-second seeding.

---

## API Reference & Sample Requests

### 1. Order Creation (`POST /orders/`)
Creates an order with atomic stock validation and deduction.

#### Sample Request
```bash
curl -X POST http://localhost:8000/orders/ \
  -H "Content-Type: application/json" \
  -d '{
    "store_id": 1,
    "items": [
      {
        "product_id": 10,
        "quantity_requested": 2
      },
      {
        "product_id": 15,
        "quantity_requested": 1
      }
    ]
  }'
```

#### Success Response (`201 Created` - CONFIRMED):
```json
{
  "id": 101,
  "store": 1,
  "store_name": "Acme Superstore - Downtown Branch",
  "status": "CONFIRMED",
  "created_at": "2026-08-27T10:15:30Z",
  "items": [
    {
      "id": 201,
      "product_id": 10,
      "product_title": "Organic Almond Milk",
      "price": "4.99",
      "quantity_requested": 2
    },
    {
      "id": 202,
      "product_id": 15,
      "product_title": "Whole Grain Bread",
      "price": "3.50",
      "quantity_requested": 1
    }
  ],
  "total_items": 3
}
```

#### Insufficient Stock Response (`200 OK` - REJECTED):
```json
{
  "id": 102,
  "store": 1,
  "store_name": "Acme Superstore - Downtown Branch",
  "status": "REJECTED",
  "created_at": "2026-08-27T10:16:00Z",
  "items": [
    {
      "id": 203,
      "product_id": 10,
      "product_title": "Organic Almond Milk",
      "price": "4.99",
      "quantity_requested": 500
    }
  ],
  "total_items": 500
}
```

---

### 2. Order Listing (`GET /stores/<store_id>/orders/`)
Returns all orders belonging to a given store, sorted by newest first, with calculated total item quantities and zero N+1 queries.

#### Sample Request
```bash
curl -X GET http://localhost:8000/stores/1/orders/
```

#### Response (`200 OK`):
```json
{
  "store_id": 1,
  "store_name": "Acme Superstore - Downtown Branch",
  "orders": [
    {
      "order_id": 102,
      "status": "REJECTED",
      "created_at": "2026-08-27T10:16:00Z",
      "total_number_of_items": 500
    },
    {
      "order_id": 101,
      "status": "CONFIRMED",
      "created_at": "2026-08-27T10:15:30Z",
      "total_number_of_items": 3
    }
  ]
}
```

---

### 3. Inventory Listing (`GET /stores/<store_id>/inventory/`)
Returns all inventory items for a store sorted alphabetically by product title. Cached in Redis with automatic invalidation.

#### Sample Request
```bash
curl -X GET http://localhost:8000/stores/1/inventory/
```

#### Response (`200 OK`):
```json
{
  "store_id": 1,
  "store_name": "Acme Superstore - Downtown Branch",
  "cached": false,
  "inventory": [
    {
      "product_id": 10,
      "product_title": "Organic Almond Milk",
      "price": "4.99",
      "category_name": "Dairy & Eggs",
      "quantity": 48
    },
    {
      "product_id": 15,
      "product_title": "Whole Grain Bread",
      "price": "3.50",
      "category_name": "Bakery & Bread",
      "quantity": 29
    }
  ]
}
```

---

### 4. Product Search API (`GET /api/search/products/`)
Full-text / multi-field keyword search with filters, sorting, store-specific stock quantity annotation, and pagination metadata.

#### Sample Request
```bash
curl -X GET "http://localhost:8000/api/search/products/?q=apple&category=Groceries&min_price=1.00&max_price=10.00&store_id=1&in_stock=true&sort=relevance"
```

#### Response (`200 OK`):
```json
{
  "count": 42,
  "total_pages": 3,
  "current_page": 1,
  "page_size": 20,
  "next": "http://localhost:8000/api/search/products/?page=2&q=apple...",
  "previous": null,
  "results": [
    {
      "id": 105,
      "title": "Fresh Gala Apple",
      "description": "Crisp and sweet red gala apples",
      "price": "2.49",
      "category_name": "Groceries",
      "store_inventory_quantity": 85
    }
  ]
}
```

---

### 5. Autocomplete Suggestions API (`GET /api/search/suggest/`)
Fast, lightweight endpoint returning top 10 matching product titles. Prioritizes prefix matches over general substring matches. Rate-limited to 20 requests per minute per IP.

#### Sample Request
```bash
curl -X GET "http://localhost:8000/api/search/suggest/?q=app"
```

#### Response (`200 OK`):
```json
{
  "query": "app",
  "suggestions": [
    "Apple Cider Vinegar",
    "Apple Gala Fresh",
    "Applesauce Unsweetened",
    "Pineapple Juice",
    "Red Apple Preserves"
  ],
  "count": 5,
  "cached": false
}
```

#### Validation Error (< 3 characters):
```json
{
  "error": "Minimum 3 characters required for suggestions.",
  "query": "ap",
  "suggestions": [],
  "count": 0
}
```

---

## Engineering Highlights & Core Technical Decisions

### Order & Inventory Handling & Database Consistency
1. **Concurrency & Race Condition Prevention**:
   - High-concurrency e-commerce order placement can lead to stock over-allocation (selling more units than available).
   - To prevent this, the order placement logic uses **Row-Level Locking** via `select_for_update()` inside a strict `transaction.atomic()` block.
   - Rows in the `Inventory` table for the requested products at the specific `store_id` are locked immediately upon read until the transaction finishes.
2. **All-or-Nothing Stock Deduction**:
   - If even a single item in the cart has insufficient stock, the entire cart is marked `REJECTED`, and zero inventory is decremented.
   - `OrderItem` records are still persisted to retain a historic audit trail of what the user attempted to purchase.
3. **Transaction-Safe Async Dispatching**:
   - We utilize `transaction.on_commit(lambda: send_order_confirmation.delay(order.id))` to ensure that the Celery message is dispatched **only after** PostgreSQL commits the transaction. This prevents Celery workers from encountering uncommitted database state.

---

### Search & Autocomplete Ranking Logic
1. **Autocomplete Prefix Prioritization**:
   - Uses Django's `Case(When(title__istartswith=q, then=Value(1)), default=Value(2))` annotation.
   - Results starting with `q` are ranked first, followed by results containing `q` anywhere in the title, and finally alphabetically sorted, capped at 10 items.
2. **Relevance Sorting in Product Search**:
   - Ranks exact matches first (`1`), prefix matches second (`2`), substring title matches third (`3`), and category matches fourth (`4`).
3. **Store Inventory Subquery**:
   - Avoids N+1 queries when fetching products with `store_id` by executing a correlated `Subquery` with `Coalesce` directly in the database engine.

---

### Redis Caching Strategy & Invalidation
- **Inventory Listing Caching**: Store inventory is cached under `store_inventory:<store_id>` for 300 seconds.
- **Cache Invalidation**: Automated Django post-save and post-delete signal handlers trigger on `Inventory`, `Product`, and `Category` mutations, ensuring no stale data is served.
- **Autocomplete Caching**: Normalized queries are cached under `suggest:<query>` for 180 seconds.

---

### Rate Limiting (20 req/min)
- Configured via custom DRF throttle `SuggestRateThrottle` scoped to 20 requests per minute per IP / user.
- Utilizes the Redis cache engine for thread-safe sliding rate limiting.

---

### Celery Asynchronous Workflow
1. **Order Confirmation Task**: `apps.orders.tasks.send_order_confirmation` asynchronously formats order receipts and notifies downstream systems.
2. **Periodic Inventory Summary**: `apps.orders.tasks.generate_daily_inventory_summary` runs daily via Celery Beat, aggregating store inventory levels, out-of-stock SKUs, and low-stock alerts.
3. **Search Index Preprocessing**: `apps.orders.tasks.preprocess_products_for_search` periodically warms Redis suggestion caches for top-selling items.

---

## Scalability Considerations & Trade-offs

| Component | Current Implementation | Scaling for 100x Growth (10M+ rows) |
|---|---|---|
| **Search** | Django ORM + PostgreSQL `icontains` & Subqueries | Elasticsearch / Meilisearch / Typesense with asynchronous index synchronization via Celery or CDC (Debezium). |
| **Inventory Concurrency** | PostgreSQL `select_for_update()` | Redis Lua atomic decrements with write-behind queue to DB, or partitioned inventory tables. |
| **Caching** | Redis key-value cache with signal invalidation | Multi-tier caching (Edge/Cloudflare + Local memory LRU + Redis cluster) with stale-while-revalidate pattern. |
| **Database Read Replicas** | Single master DB | Django multi-database routing directing read queries (`GET /stores/inventory`, search) to read replicas. |

---

## Running Tests

Execute the automated test suite using `pytest`:

```bash
pytest
```
