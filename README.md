# PantryPilot

PantryPilot compares staple foods by nutrition and price so a shopping list can favor protein, calories, and the stores a person actually uses.

The catalog and baseline prices are in place. The solver and the HTTP API are dependencies only; those apps do not do any work yet. This document describes the project as it exists now and will be updated as features land.

## What it does today

- Stores staple ingredients with nutrition per 100 g and a quality tier.
- Stores grocery chains and a price observation for each staple at each store.
- Serves Django admin for ingredients, stores, and prices.
- Loads a starter set of staples and baseline prices with `seed_staples`. Re-running that command does not duplicate rows or overwrite existing ones.

There is no public web UI, no optimization run, and no flyer import yet. `/admin/` is the only route.

## Tech stack

| Piece | Choice | Role |
| --- | --- | --- |
| Language | Python 3.11 | Application code |
| Web framework | Django 5.2 | Models, admin, management commands |
| API toolkit | Django REST framework 3.18 | Reserved for the future API. Not in `INSTALLED_APPS` yet |
| Optimizer | PuLP 3.3 | Reserved for the shopping-plan solver. Not called yet |
| Config | python-dotenv | Loads `SECRET_KEY` from `.env` |
| Database | SQLite | Local development database (`db.sqlite3`) |

Requirements are listed in `req.txt`.

## Project layout

```
pantryPilot/
├── config/                 Django project (settings, urls, wsgi/asgi)
├── catalog/                Staple ingredients and the seed command
├── pricing/                Stores and price records
├── optimizer/              Placeholder app for the solver
├── manage.py
├── req.txt
├── .env.example            Variable names only. Copy to .env
└── .env                    Local secrets. Gitignored
```

`catalog`, `pricing`, and `optimizer` are installed in `config/settings.py`. `optimizer` has no models yet.

## Data model

Nutrition and prices are both expressed per 100 g so staples with different package sizes can be compared directly.

### `catalog.StapleIngredient`

| Field | Notes |
| --- | --- |
| `name` | Unique |
| `slug` | Unique. Filled from `name` when left blank |
| `quality_tier` | `1` Whole/Minimally Processed, `2` Staple Dairy/Grain, `3` Processed/Budget |
| `calories_per_100g` | Kilocalories |
| `protein_per_100g` | Grams |
| `carbs_per_100g` | Grams |
| `fat_per_100g` | Grams |

`protein_to_calorie_ratio` returns grams of protein per kilocalorie. It is `None` when calories are zero. Admin shows that ratio on the ingredient list.

### `pricing.Store`

| Field | Notes |
| --- | --- |
| `name` | Unique |
| `chain` | Banner or parent chain |
| `store_tier` | `TIER_1_DISCOUNT`, `TIER_2_CONVENTIONAL`, or `TIER_3_SPECIALTY` |
| `is_active_by_default` | Whether a new shopping plan should include this store |

### `pricing.PriceRecord`

| Field | Notes |
| --- | --- |
| `ingredient` | Foreign key to `StapleIngredient` |
| `store` | Foreign key to `Store` |
| `price_per_100g` | Project currency per 100 g |
| `source` | `SEED_BASELINE`, `SHELFALERT_FLYER`, or `USER_OVERRIDE` |
| `is_flyer_deal` | Whether this observation is a flyer price |
| `recorded_at` | Set when the row is created |

Each ingredient can have one `SEED_BASELINE` price per store. Flyer prices and user overrides can accumulate over time.

## Seed data

`python manage.py seed_staples` creates three stores and 18 staples, with one baseline price at each store (54 price rows).

| Store | Chain | Tier | On by default |
| --- | --- | --- | --- |
| ValueMart | ValueCart | Discount | Yes |
| Everyday Grocer | Everyday Foods | Conventional | Yes |
| Harvest Market | Harvest & Co | Specialty | No |

Staples, by quality tier:

- **Whole / minimally processed:** Eggs, Chicken Breast, Potatoes, Bananas, Carrots, Dry Lentils, Canned Tuna, Frozen Spinach
- **Staple dairy / grain:** Whole Milk, Plain Yogurt, Cheddar Cheese, Rolled Oats, White Rice, Whole Wheat Bread, Dry Pasta
- **Processed / budget:** Peanut Butter, Instant Ramen, Beef Hot Dogs

Nutrition figures are approximate USDA values per 100 g. Prices are illustrative retail baselines, not live shelf prices. Existing rows are left as they are, so later edits in admin survive another seed run.

## Getting started

From the project root, on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r req.txt
copy .env.example .env
```

Put a real secret in `.env`. Generate one with:

```powershell
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

`.env` should look like this, with your own value:

```
SECRET_KEY=your-generated-secret
```

Do not commit `.env`. Django raises `ImproperlyConfigured` if `SECRET_KEY` is missing.

Then create the database, an admin user, and the starter catalog:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py seed_staples
.\.venv\Scripts\python.exe manage.py runserver
```

Open [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/) and sign in with the superuser.

## Configuration

| Variable | Required | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | Yes | Django cryptographic signing key. Local only |

`DEBUG` is `True` and `ALLOWED_HOSTS` is empty. That is local development setup, not a deployment configuration.

## Admin

| Model | Useful filters |
| --- | --- |
| Staple ingredient | Quality tier |
| Store | Tier, active by default, chain |
| Price record | Source, flyer deal, store tier, store |

Price records use autocomplete for ingredient and store. The price list is ordered with the newest observation first.

## Current status

Built:

- Django project `config` with `catalog`, `pricing`, and `optimizer`
- Ingredient, store, and price models, plus migrations
- Admin registration
- Idempotent staple and baseline-price seed
- `SECRET_KEY` loaded from `.env`

Not built yet:

- Optimizer models and a PuLP shopping-plan solve
- REST API (Django REST framework is installed only)
- ShelfAlert flyer ingestion (`SHELFALERT_FLYER` is a price source, not a pipeline)
- User price overrides in a UI (`USER_OVERRIDE` is a price source, not a flow)
- Accounts beyond Django's built-in user and admin
- Tests beyond the empty app test modules
- Production settings, static-file hosting, and a non-SQLite database

## Development notes

- Keep nutrition and money fields non-negative. Both models use a minimum-value validator.
- Compare foods per 100 g. Do not mix package price and per-100 g nutrition.
- Add a new baseline staple in `catalog/management/commands/seed_staples.py` with `get_or_create`, keyed by slug for ingredients, store name for stores, and ingredient + store + `SEED_BASELINE` for prices.
- `db.sqlite3`, `.venv/`, and `.env` are gitignored.
