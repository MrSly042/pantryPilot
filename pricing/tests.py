from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from catalog.models import StapleIngredient
from pricing.models import PriceRecord, Store
from pricing.services import get_resolved_prices


class GetResolvedPricesTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.discount = Store.objects.create(
            name="ValueMart",
            chain="ValueCart",
            store_tier=Store.Tier.TIER_1_DISCOUNT,
            is_active_by_default=True,
        )
        self.conventional = Store.objects.create(
            name="Everyday Grocer",
            chain="Everyday Foods",
            store_tier=Store.Tier.TIER_2_CONVENTIONAL,
            is_active_by_default=True,
        )
        self.oats = self._ingredient("Rolled Oats", "rolled-oats", "13.15")
        self.rice = self._ingredient("White Rice", "white-rice", "7.13")

    def test_latest_user_override_beats_cheaper_flyer_and_baseline(self):
        self._price(self.oats, self.discount, PriceRecord.Source.SEED_BASELINE, "0.20")
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.15",
            flyer=True,
        )
        self._price(
            self.oats,
            self.conventional,
            PriceRecord.Source.USER_OVERRIDE,
            "0.50",
            recorded_at=self.now - timedelta(days=1),
        )
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.USER_OVERRIDE,
            "0.40",
            recorded_at=self.now - timedelta(days=3),
        )

        item = self._item("rolled-oats")

        self.assertEqual(item["source"], PriceRecord.Source.USER_OVERRIDE)
        self.assertEqual(item["store_name"], "Everyday Grocer")
        self.assertEqual(item["price_per_100g"], Decimal("0.50"))
        self.assertFalse(item["is_stale"])
        self.assertEqual(item["protein_per_dollar"], Decimal("26.30"))

    def test_old_user_override_still_wins_and_is_marked_stale(self):
        self._price(self.oats, self.discount, PriceRecord.Source.SEED_BASELINE, "0.20")
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.USER_OVERRIDE,
            "0.30",
            recorded_at=self.now - timedelta(days=20),
        )

        item = self._item("rolled-oats")

        self.assertEqual(item["source"], PriceRecord.Source.USER_OVERRIDE)
        self.assertEqual(item["price_per_100g"], Decimal("0.30"))
        self.assertTrue(item["is_stale"])

    def test_lowest_recent_flyer_beats_baseline(self):
        self._price(self.oats, self.discount, PriceRecord.Source.SEED_BASELINE, "0.10")
        self._price(
            self.oats,
            self.conventional,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.25",
            flyer=True,
        )
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.18",
            flyer=True,
            recorded_at=self.now - timedelta(days=2),
        )

        item = self._item("rolled-oats")

        self.assertEqual(item["source"], PriceRecord.Source.SHELFALERT_FLYER)
        self.assertEqual(item["store_name"], "ValueMart")
        self.assertEqual(item["price_per_100g"], Decimal("0.18"))
        self.assertFalse(item["is_stale"])

    def test_stale_flyer_falls_through_to_baseline(self):
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.SEED_BASELINE,
            "0.36",
            recorded_at=self.now - timedelta(days=30),
        )
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.10",
            flyer=True,
            recorded_at=self.now - timedelta(days=15),
        )

        item = self._item("rolled-oats")

        self.assertEqual(item["source"], PriceRecord.Source.SEED_BASELINE)
        self.assertEqual(item["price_per_100g"], Decimal("0.36"))
        self.assertTrue(item["is_stale"])

    def test_include_tiers_ignores_other_stores(self):
        self._price(
            self.oats,
            self.discount,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.10",
            flyer=True,
        )
        self._price(
            self.oats,
            self.conventional,
            PriceRecord.Source.SHELFALERT_FLYER,
            "0.22",
            flyer=True,
        )

        item = self._item("rolled-oats", include_tiers=[Store.Tier.TIER_2_CONVENTIONAL])

        self.assertEqual(item["store_name"], "Everyday Grocer")
        self.assertEqual(item["price_per_100g"], Decimal("0.22"))

    def test_ingredient_without_a_price_is_included_and_stale(self):
        item = self._item("white-rice")

        self.assertEqual(item["name"], "White Rice")
        self.assertIsNone(item["source"])
        self.assertIsNone(item["store_name"])
        self.assertIsNone(item["price_per_100g"])
        self.assertIsNone(item["protein_per_dollar"])
        self.assertTrue(item["is_stale"])

    def _item(self, slug, include_tiers=None):
        matches = [
            item
            for item in get_resolved_prices(include_tiers=include_tiers)
            if item["slug"] == slug
        ]
        self.assertEqual(len(matches), 1)
        return matches[0]

    def _ingredient(self, name, slug, protein):
        return StapleIngredient.objects.create(
            name=name,
            slug=slug,
            quality_tier=StapleIngredient.QualityTier.DAIRY_GRAIN,
            calories_per_100g=Decimal("100.00"),
            protein_per_100g=Decimal(protein),
            carbs_per_100g=Decimal("1.00"),
            fat_per_100g=Decimal("1.00"),
        )

    def _price(self, ingredient, store, source, price, recorded_at=None, flyer=False):
        record = PriceRecord.objects.create(
            ingredient=ingredient,
            store=store,
            source=source,
            price_per_100g=Decimal(price),
            is_flyer_deal=flyer,
        )
        if recorded_at is not None:
            PriceRecord.objects.filter(pk=record.pk).update(recorded_at=recorded_at)
        return record
