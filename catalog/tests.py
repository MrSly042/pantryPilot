from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from catalog.models import StapleIngredient
from pricing.models import PriceRecord, Store


class SeedStaplesTests(TestCase):
    def test_seed_loads_csv_and_is_idempotent(self):
        first = StringIO()
        call_command("seed_staples", stdout=first)

        self.assertEqual(StapleIngredient.objects.count(), 35)
        self.assertEqual(Store.objects.count(), 3)
        self.assertEqual(
            PriceRecord.objects.filter(source=PriceRecord.Source.SEED_BASELINE).count(),
            105,
        )
        self.assertIn("35 created", first.getvalue())

        breast = StapleIngredient.objects.get(slug="chicken-breast")
        self.assertEqual(breast.name, "Chicken Breast")
        self.assertEqual(breast.state_note, "raw, skinless, boneless")
        self.assertEqual(breast.quality_tier, StapleIngredient.QualityTier.WHOLE)
        self.assertEqual(breast.protein_per_100g, Decimal("22.50"))
        self.assertEqual(
            PriceRecord.objects.get(
                ingredient=breast,
                store__name="ValueMart",
                source=PriceRecord.Source.SEED_BASELINE,
            ).price_per_100g,
            Decimal("1.49"),
        )

        breast.calories_per_100g = Decimal("1.00")
        breast.save(update_fields=["calories_per_100g"])
        bananas = StapleIngredient.objects.get(slug="bananas")
        value_mart = Store.objects.get(name="ValueMart")
        PriceRecord.objects.create(
            ingredient=bananas,
            store=value_mart,
            source=PriceRecord.Source.USER_OVERRIDE,
            price_per_100g=Decimal("0.10"),
        )

        second = StringIO()
        call_command("seed_staples", stdout=second)

        breast.refresh_from_db()
        self.assertEqual(breast.calories_per_100g, Decimal("120.00"))
        self.assertEqual(StapleIngredient.objects.count(), 35)
        self.assertEqual(
            PriceRecord.objects.filter(source=PriceRecord.Source.SEED_BASELINE).count(),
            105,
        )
        self.assertEqual(
            PriceRecord.objects.get(
                ingredient=bananas,
                store=value_mart,
                source=PriceRecord.Source.USER_OVERRIDE,
            ).price_per_100g,
            Decimal("0.10"),
        )
        self.assertIn("0 created", second.getvalue())
        self.assertIn("1 updated", second.getvalue())
