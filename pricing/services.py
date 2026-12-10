"""Resolve the price PantryPilot should use for each staple."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone

from catalog.models import StapleIngredient
from pricing.models import PriceRecord

CENTS = Decimal("0.01")


def get_resolved_prices(include_tiers=None, stale_days=14):
    """Return the effective price per 100 g for every staple.

    Priority, highest first:

    1. Latest ``USER_OVERRIDE``.
    2. Lowest ``SHELFALERT_FLYER`` recorded within ``stale_days``.
    3. Lowest ``SEED_BASELINE``.

    ``include_tiers`` limits every step to those store tiers. ``None`` allows
    every tier. A chosen price is stale when its ``recorded_at`` is older than
    ``stale_days``. An old user override still wins, and it is marked stale.
    Flyers outside the window are skipped.

    Each dict includes ``slug``, ``name``, ``state_note``, ``quality_tier``,
    per-100 g macros, ``is_stale``, ``source``, ``store_name``,
    ``price_per_100g``, and ``protein_per_dollar``. ``protein_per_dollar`` is
    grams of protein per dollar for the resolved price. Missing prices leave
    the price fields empty and ``is_stale`` true.
    """
    if isinstance(include_tiers, str):
        include_tiers = [include_tiers]

    now = timezone.now()
    cutoff = now - timedelta(days=stale_days)
    records_by_ingredient = _records_by_ingredient(include_tiers)

    resolved = []
    for ingredient in StapleIngredient.objects.order_by("name"):
        chosen = _choose_price(records_by_ingredient.get(ingredient.id, []), cutoff)
        resolved.append(_as_item(ingredient, chosen, cutoff))
    return resolved


def _records_by_ingredient(include_tiers):
    queryset = PriceRecord.objects.select_related("store")
    if include_tiers is not None:
        queryset = queryset.filter(store__store_tier__in=list(include_tiers))

    grouped = defaultdict(list)
    for record in queryset:
        grouped[record.ingredient_id].append(record)
    return grouped


def _choose_price(records, cutoff):
    overrides = [
        record
        for record in records
        if record.source == PriceRecord.Source.USER_OVERRIDE
    ]
    if overrides:
        return max(overrides, key=lambda record: (record.recorded_at, record.pk))

    flyers = [
        record
        for record in records
        if record.source == PriceRecord.Source.SHELFALERT_FLYER
        and record.recorded_at >= cutoff
    ]
    if flyers:
        return min(flyers, key=_lowest_then_newest)

    baselines = [
        record
        for record in records
        if record.source == PriceRecord.Source.SEED_BASELINE
    ]
    if baselines:
        return min(baselines, key=_lowest_then_newest)
    return None


def _lowest_then_newest(record):
    return (record.price_per_100g, -record.recorded_at.timestamp(), record.pk)


def _as_item(ingredient, record, cutoff):
    item = {
        "slug": ingredient.slug,
        "name": ingredient.name,
        "state_note": ingredient.state_note,
        "quality_tier": ingredient.quality_tier,
        "calories_per_100g": ingredient.calories_per_100g,
        "protein_per_100g": ingredient.protein_per_100g,
        "carbs_per_100g": ingredient.carbs_per_100g,
        "fat_per_100g": ingredient.fat_per_100g,
        "is_stale": True,
        "source": None,
        "store_name": None,
        "price_per_100g": None,
        "protein_per_dollar": None,
    }
    if record is None:
        return item

    item.update(
        {
            "is_stale": record.recorded_at < cutoff,
            "source": record.source,
            "store_name": record.store.name,
            "price_per_100g": record.price_per_100g,
            "protein_per_dollar": _protein_per_dollar(ingredient, record.price_per_100g),
        }
    )
    return item


def _protein_per_dollar(ingredient, price_per_100g):
    if not price_per_100g:
        return None
    return (ingredient.protein_per_100g / price_per_100g).quantize(
        CENTS,
        rounding=ROUND_HALF_UP,
    )
