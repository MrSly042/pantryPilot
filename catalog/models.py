from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify

NON_NEGATIVE = MinValueValidator(Decimal("0"))


class StapleIngredient(models.Model):
    """A pantry staple with nutrition stated per 100 g."""

    class QualityTier(models.IntegerChoices):
        WHOLE = 1, "Whole/Minimally Processed"
        DAIRY_GRAIN = 2, "Staple Dairy/Grain"
        PROCESSED = 3, "Processed/Budget"

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    state_note = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text="Form these per-100 g values describe, such as raw, dry, or drained.",
    )
    quality_tier = models.PositiveSmallIntegerField(choices=QualityTier.choices)
    calories_per_100g = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[NON_NEGATIVE],
        help_text="Kilocalories per 100 g.",
    )
    protein_per_100g = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[NON_NEGATIVE],
        help_text="Grams of protein per 100 g.",
    )
    carbs_per_100g = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[NON_NEGATIVE],
        help_text="Grams of carbohydrate per 100 g.",
    )
    fat_per_100g = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[NON_NEGATIVE],
        help_text="Grams of fat per 100 g.",
    )

    class Meta:
        ordering = ["quality_tier", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    @property
    def protein_to_calorie_ratio(self):
        """Grams of protein per kilocalorie, or None when calories are zero."""
        if not self.calories_per_100g:
            return None
        return self.protein_per_100g / self.calories_per_100g
