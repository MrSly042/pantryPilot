"""Load pantry staples and one baseline price per store.

Nutrition figures are approximate USDA values per 100 g. Prices are
illustrative retail baselines in project currency per 100 g. Re-running
this command does not duplicate rows or overwrite existing records.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils.text import slugify

from catalog.models import StapleIngredient
from pricing.models import PriceRecord, Store

STORES = [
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
]

# prices: ValueMart, Everyday Grocer, Harvest Market
STAPLES = [
    {
        "name": "Eggs",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "143.00",
        "protein_per_100g": "12.56",
        "carbs_per_100g": "0.72",
        "fat_per_100g": "9.51",
        "prices": ("0.48", "0.65", "1.05"),
    },
    {
        "name": "Chicken Breast",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "120.00",
        "protein_per_100g": "22.50",
        "carbs_per_100g": "0.00",
        "fat_per_100g": "2.62",
        "prices": ("1.10", "1.45", "2.40"),
    },
    {
        "name": "Potatoes",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "77.00",
        "protein_per_100g": "2.05",
        "carbs_per_100g": "17.49",
        "fat_per_100g": "0.09",
        "prices": ("0.18", "0.26", "0.45"),
    },
    {
        "name": "Bananas",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "89.00",
        "protein_per_100g": "1.09",
        "carbs_per_100g": "22.84",
        "fat_per_100g": "0.33",
        "prices": ("0.16", "0.22", "0.38"),
    },
    {
        "name": "Carrots",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "41.00",
        "protein_per_100g": "0.93",
        "carbs_per_100g": "9.58",
        "fat_per_100g": "0.24",
        "prices": ("0.14", "0.20", "0.36"),
    },
    {
        "name": "Dry Lentils",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "352.00",
        "protein_per_100g": "24.63",
        "carbs_per_100g": "63.35",
        "fat_per_100g": "1.06",
        "prices": ("0.28", "0.38", "0.62"),
    },
    {
        "name": "Canned Tuna",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "116.00",
        "protein_per_100g": "25.51",
        "carbs_per_100g": "0.00",
        "fat_per_100g": "0.82",
        "prices": ("0.95", "1.25", "1.90"),
    },
    {
        "name": "Frozen Spinach",
        "quality_tier": StapleIngredient.QualityTier.WHOLE,
        "calories_per_100g": "29.00",
        "protein_per_100g": "3.63",
        "carbs_per_100g": "4.21",
        "fat_per_100g": "0.57",
        "prices": ("0.35", "0.48", "0.80"),
    },
    {
        "name": "Whole Milk",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "61.00",
        "protein_per_100g": "3.15",
        "carbs_per_100g": "4.80",
        "fat_per_100g": "3.25",
        "prices": ("0.14", "0.18", "0.32"),
    },
    {
        "name": "Plain Yogurt",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "61.00",
        "protein_per_100g": "3.47",
        "carbs_per_100g": "4.66",
        "fat_per_100g": "3.25",
        "prices": ("0.28", "0.42", "0.75"),
    },
    {
        "name": "Cheddar Cheese",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "403.00",
        "protein_per_100g": "22.87",
        "carbs_per_100g": "1.28",
        "fat_per_100g": "33.14",
        "prices": ("1.15", "1.55", "2.40"),
    },
    {
        "name": "Rolled Oats",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "379.00",
        "protein_per_100g": "13.15",
        "carbs_per_100g": "67.70",
        "fat_per_100g": "6.52",
        "prices": ("0.32", "0.46", "0.78"),
    },
    {
        "name": "White Rice",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "365.00",
        "protein_per_100g": "7.13",
        "carbs_per_100g": "79.95",
        "fat_per_100g": "0.66",
        "prices": ("0.18", "0.28", "0.48"),
    },
    {
        "name": "Whole Wheat Bread",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "247.00",
        "protein_per_100g": "12.95",
        "carbs_per_100g": "41.29",
        "fat_per_100g": "4.20",
        "prices": ("0.38", "0.55", "0.95"),
    },
    {
        "name": "Dry Pasta",
        "quality_tier": StapleIngredient.QualityTier.DAIRY_GRAIN,
        "calories_per_100g": "371.00",
        "protein_per_100g": "13.04",
        "carbs_per_100g": "74.67",
        "fat_per_100g": "1.51",
        "prices": ("0.22", "0.32", "0.55"),
    },
    {
        "name": "Peanut Butter",
        "quality_tier": StapleIngredient.QualityTier.PROCESSED,
        "calories_per_100g": "588.00",
        "protein_per_100g": "25.09",
        "carbs_per_100g": "19.56",
        "fat_per_100g": "50.39",
        "prices": ("0.55", "0.75", "1.25"),
    },
    {
        "name": "Instant Ramen",
        "quality_tier": StapleIngredient.QualityTier.PROCESSED,
        "calories_per_100g": "436.00",
        "protein_per_100g": "9.00",
        "carbs_per_100g": "60.26",
        "fat_per_100g": "17.30",
        "prices": ("0.22", "0.35", "0.60"),
    },
    {
        "name": "Beef Hot Dogs",
        "quality_tier": StapleIngredient.QualityTier.PROCESSED,
        "calories_per_100g": "322.00",
        "protein_per_100g": "11.69",
        "carbs_per_100g": "2.74",
        "fat_per_100g": "29.03",
        "prices": ("0.70", "0.95", "1.50"),
    },
]


class Command(BaseCommand):
    help = "Load staple ingredients and baseline store prices. Safe to run more than once."

    def handle(self, *args, **options):
        stores = []
        stores_created = 0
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
            stores_created += int(created)

        ingredients_created = 0
        prices_created = 0
        for spec in STAPLES:
            ingredient, created = StapleIngredient.objects.get_or_create(
                slug=slugify(spec["name"]),
                defaults={
                    "name": spec["name"],
                    "quality_tier": spec["quality_tier"],
                    "calories_per_100g": Decimal(spec["calories_per_100g"]),
                    "protein_per_100g": Decimal(spec["protein_per_100g"]),
                    "carbs_per_100g": Decimal(spec["carbs_per_100g"]),
                    "fat_per_100g": Decimal(spec["fat_per_100g"]),
                },
            )
            ingredients_created += int(created)

            for store, price in zip(stores, spec["prices"], strict=True):
                _, price_created = PriceRecord.objects.get_or_create(
                    ingredient=ingredient,
                    store=store,
                    source=PriceRecord.Source.SEED_BASELINE,
                    defaults={
                        "price_per_100g": Decimal(price),
                        "is_flyer_deal": False,
                    },
                )
                prices_created += int(price_created)

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete. "
                f"Staples created: {ingredients_created} "
                f"(total {StapleIngredient.objects.count()}). "
                f"Stores created: {stores_created} "
                f"(total {Store.objects.count()}). "
                f"Baseline prices created: {prices_created} "
                f"(total {PriceRecord.objects.filter(source=PriceRecord.Source.SEED_BASELINE).count()})."
            )
        )
