from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

NON_NEGATIVE = MinValueValidator(Decimal("0"))


class Store(models.Model):
    """A grocery store the optimizer can price against."""

    class Tier(models.TextChoices):
        TIER_1_DISCOUNT = "TIER_1_DISCOUNT", "Tier 1 — Discount"
        TIER_2_CONVENTIONAL = "TIER_2_CONVENTIONAL", "Tier 2 — Conventional"
        TIER_3_SPECIALTY = "TIER_3_SPECIALTY", "Tier 3 — Specialty"

    name = models.CharField(max_length=120, unique=True)
    chain = models.CharField(max_length=120)
    store_tier = models.CharField(max_length=32, choices=Tier.choices)
    is_active_by_default = models.BooleanField(
        default=True,
        help_text="Include this store in a new shopping plan unless the user turns it off.",
    )

    class Meta:
        ordering = ["store_tier", "name"]

    def __str__(self):
        return self.name


class PriceRecord(models.Model):
    """A price observation for one staple at one store."""

    class Source(models.TextChoices):
        SEED_BASELINE = "SEED_BASELINE", "Seed baseline"
        SHELFALERT_FLYER = "SHELFALERT_FLYER", "ShelfAlert flyer"
        USER_OVERRIDE = "USER_OVERRIDE", "User override"

    ingredient = models.ForeignKey(
        "catalog.StapleIngredient",
        on_delete=models.CASCADE,
        related_name="price_records",
    )
    store = models.ForeignKey(
        "pricing.Store",
        on_delete=models.CASCADE,
        related_name="price_records",
    )
    price_per_100g = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[NON_NEGATIVE],
        help_text="Price in project currency per 100 g.",
    )
    source = models.CharField(max_length=32, choices=Source.choices)
    is_flyer_deal = models.BooleanField(default=False)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["ingredient", "store"],
                condition=models.Q(source="SEED_BASELINE"),
                name="unique_baseline_price_per_store",
            ),
        ]

    def __str__(self):
        return f"{self.ingredient} @ {self.store}: {self.price_per_100g}/100g"
