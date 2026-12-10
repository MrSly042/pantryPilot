from django.contrib import admin

from .models import PriceRecord, Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "chain", "store_tier", "is_active_by_default")
    list_filter = ("store_tier", "is_active_by_default", "chain")
    search_fields = ("name", "chain")
    ordering = ("store_tier", "name")


@admin.register(PriceRecord)
class PriceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "ingredient",
        "store",
        "price_per_100g",
        "source",
        "is_flyer_deal",
        "recorded_at",
    )
    list_filter = ("source", "is_flyer_deal", "store__store_tier", "store")
    search_fields = ("ingredient__name", "store__name", "store__chain")
    list_select_related = ("ingredient", "store")
    autocomplete_fields = ("ingredient", "store")
    date_hierarchy = "recorded_at"
    ordering = ("-recorded_at",)
