from django.contrib import admin

from .models import StapleIngredient


@admin.register(StapleIngredient)
class StapleIngredientAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "slug",
        "state_note",
        "quality_tier",
        "calories_per_100g",
        "protein_per_100g",
        "carbs_per_100g",
        "fat_per_100g",
        "protein_calorie_display",
    )
    list_filter = ("quality_tier",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    ordering = ("quality_tier", "name")

    @admin.display(description="Protein per calorie")
    def protein_calorie_display(self, obj):
        ratio = obj.protein_to_calorie_ratio
        if ratio is None:
            return "—"
        return f"{ratio:.4f}"
