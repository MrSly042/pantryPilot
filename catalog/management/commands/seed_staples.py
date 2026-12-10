"""Load pantry staples and baseline prices from data/staples_seed.csv.

Macros are USDA per-100 g values for the form in state_note. price_per_100g
is a realistic Canadian budget price, in CAD, for that same form. The price
is stored as one SEED_BASELINE row on each default store so every tier has a
fallback. Re-running updates rows that differ and does not touch flyer prices
or user overrides.
"""

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from catalog.models import StapleIngredient
from pricing.models import PriceRecord, Store

CSV_PATH = Path(settings.BASE_DIR) / "data" / "staples_seed.csv"

REQUIRED_COLUMNS = (
    "slug",
    "name",
    "state_note",
    "quality_tier",
    "calories_per_100g",
    "protein_per_100g",
    "carbs_per_100g",
    "fat_per_100g",
    "price_per_100g",
)

DECIMAL_FIELDS = (
    "calories_per_100g",
    "protein_per_100g",
    "carbs_per_100g",
    "fat_per_100g",
    "price_per_100g",
)

STORES = (
    {
        "name": "ValueMart",
        "chain": "ValueCart",
        "store_tier": Store.Tier.TIER_1_DISCOUNT,
        "is_active_by_default": True,
    },
    {
        "name": "Everyday Grocer",
        "chain": "Everyday Foods",
        "store_tier": Store.Tier.TIER_2_CONVENTIONAL,
        "is_active_by_default": True,
    },
    {
        "name": "Harvest Market",
        "chain": "Harvest & Co",
        "store_tier": Store.Tier.TIER_3_SPECIALTY,
        "is_active_by_default": False,
    },
)


class Command(BaseCommand):
    help = "Create or update staple ingredients and baseline store prices from data/staples_seed.csv."

    def handle(self, *args, **options):
        rows = self._read_rows()
        stores, stores_created = self._sync_stores()

        ingredients_created = 0
        ingredients_updated = 0
        ingredients_unchanged = 0
        prices_created = 0
        prices_updated = 0
        prices_unchanged = 0

        for row in rows:
            ingredient, status = self._sync_ingredient(row)
            if status == "created":
                ingredients_created += 1
            elif status == "updated":
                ingredients_updated += 1
            else:
                ingredients_unchanged += 1

            for store in stores:
                price_status = self._sync_baseline_price(
                    ingredient,
                    store,
                    row["price_per_100g"],
                )
                if price_status == "created":
                    prices_created += 1
                elif price_status == "updated":
                    prices_updated += 1
                else:
                    prices_unchanged += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete. "
                f"Ingredients: {ingredients_created} created, "
                f"{ingredients_updated} updated, "
                f"{ingredients_unchanged} unchanged "
                f"({len(rows)} in CSV). "
                f"Stores: {stores_created} created, {len(stores)} ready. "
                f"Baseline prices: {prices_created} created, "
                f"{prices_updated} updated, "
                f"{prices_unchanged} unchanged."
            )
        )

    def _read_rows(self):
        if not CSV_PATH.exists():
            raise CommandError(f"Missing seed file: {CSV_PATH}")

        with CSV_PATH.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = reader.fieldnames or []
            missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
            if missing:
                raise CommandError(
                    "Seed CSV is missing columns: " + ", ".join(missing)
                )

            rows = []
            seen_slugs = set()
            for line_number, raw in enumerate(reader, start=2):
                row = {
                    column: (raw.get(column) or "").strip()
                    for column in REQUIRED_COLUMNS
                }
                if not any(row.values()):
                    continue
                if not row["slug"] or not row["name"]:
                    raise CommandError(
                        f"Line {line_number}: slug and name are required."
                    )
                if row["slug"] in seen_slugs:
                    raise CommandError(f"Line {line_number}: duplicate slug {row['slug']}.")
                seen_slugs.add(row["slug"])

                try:
                    quality_tier = int(row["quality_tier"])
                except ValueError as exc:
                    raise CommandError(
                        f"Line {line_number}: quality_tier must be an integer."
                    ) from exc
                if quality_tier not in StapleIngredient.QualityTier.values:
                    raise CommandError(
                        f"Line {line_number}: quality_tier must be 1, 2, or 3."
                    )

                parsed = {
                    "slug": row["slug"],
                    "name": row["name"],
                    "state_note": row["state_note"],
                    "quality_tier": quality_tier,
                }
                for field in DECIMAL_FIELDS:
                    try:
                        parsed[field] = Decimal(row[field])
                    except InvalidOperation as exc:
                        raise CommandError(
                            f"Line {line_number}: {field} must be a decimal."
                        ) from exc
                    if parsed[field] < 0:
                        raise CommandError(
                            f"Line {line_number}: {field} cannot be negative."
                        )
                rows.append(parsed)
        return rows

    def _sync_stores(self):
        stores = []
        created_count = 0
        for spec in STORES:
            store, created = Store.objects.get_or_create(
                name=spec["name"],
                defaults={
                    "chain": spec["chain"],
                    "store_tier": spec["store_tier"],
                    "is_active_by_default": spec["is_active_by_default"],
                },
            )
            stores.append(store)
            created_count += int(created)
        return stores, created_count

    def _sync_ingredient(self, row):
        defaults = {
            "name": row["name"],
            "state_note": row["state_note"],
            "quality_tier": row["quality_tier"],
            "calories_per_100g": row["calories_per_100g"],
            "protein_per_100g": row["protein_per_100g"],
            "carbs_per_100g": row["carbs_per_100g"],
            "fat_per_100g": row["fat_per_100g"],
        }
        ingredient, created = StapleIngredient.objects.get_or_create(
            slug=row["slug"],
            defaults=defaults,
        )
        if created:
            return ingredient, "created"
        if self._apply(ingredient, defaults):
            return ingredient, "updated"
        return ingredient, "unchanged"

    def _sync_baseline_price(self, ingredient, store, price):
        record, created = PriceRecord.objects.get_or_create(
            ingredient=ingredient,
            store=store,
            source=PriceRecord.Source.SEED_BASELINE,
            defaults={
                "price_per_100g": price,
                "is_flyer_deal": False,
            },
        )
        if created:
            return "created"

        price_changed = record.price_per_100g != price
        if not price_changed and not record.is_flyer_deal:
            return "unchanged"

        record.price_per_100g = price
        record.is_flyer_deal = False
        update_fields = ["price_per_100g", "is_flyer_deal"]
        if price_changed:
            record.recorded_at = timezone.now()
            update_fields.append("recorded_at")
        record.save(update_fields=update_fields)
        return "updated"

    def _apply(self, instance, defaults):
        changed_fields = []
        for field, value in defaults.items():
            if getattr(instance, field) != value:
                setattr(instance, field, value)
                changed_fields.append(field)
        if changed_fields:
            instance.save(update_fields=changed_fields)
        return changed_fields
