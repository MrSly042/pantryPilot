"""Solve a 7-day sample basket from the current resolved prices."""

import argparse

from django.core.management.base import BaseCommand, CommandError

from optimizer.solver import optimize_shopping_list
from pricing.services import get_resolved_prices

DAYS = 7
PROTEIN_PER_DAY_G = 160
CALORIES_PER_DAY = 2800

# Calorie floors. Tier 3 (processed) never has one; it only fills what is left.
QUALITY_PRESETS = {
    "value": {
        "label": "Value",
        "blurb": "Keeps some whole foods and leaves more room for cheaper processed foods.",
        "whole_foods": 0.40,
        "staples": 0.70,
    },
    "balanced": {
        "label": "Balanced",
        "blurb": "At least 60% of calories from whole foods. Processed foods can fill the rest.",
        "whole_foods": 0.60,
        "staples": None,
    },
    "quality": {
        "label": "Quality",
        "blurb": "Mostly whole foods, with very little processed food.",
        "whole_foods": 0.75,
        "staples": 0.95,
    },
}


class Command(BaseCommand):
    help = "Solve a 7-day protein and calorie basket from current staple prices."

    def add_arguments(self, parser):
        parser.add_argument(
            "--budget",
            type=float,
            default=None,
            help="Optional maximum spend in CAD for the 7-day list.",
        )
        parser.add_argument(
            "--quality",
            choices=tuple(QUALITY_PRESETS),
            default="balanced",
            help=(
                "value = cheaper, more processed food allowed; "
                "balanced = 60%% of calories from whole foods (default); "
                "quality = mostly whole foods."
            ),
        )
        parser.add_argument(
            "--whole-foods",
            type=_percent,
            default=None,
            help=(
                "Override: minimum percent of calories from whole or minimally "
                "processed foods (tier 1). Example: 70."
            ),
        )
        parser.add_argument(
            "--staples",
            type=_percent,
            default=None,
            help=(
                "Override: minimum percent of calories from whole foods plus "
                "dairy and grains (tiers 1 and 2). Processed foods have no floor. "
                "Example: 90."
            ),
        )

    def handle(self, *args, **options):
        target_protein_g = PROTEIN_PER_DAY_G * DAYS
        target_calories = CALORIES_PER_DAY * DAYS
        budget = options["budget"]
        preset = QUALITY_PRESETS[options["quality"]]
        whole_foods = (
            preset["whole_foods"]
            if options["whole_foods"] is None
            else options["whole_foods"]
        )
        staples = preset["staples"] if options["staples"] is None else options["staples"]
        custom = options["whole_foods"] is not None or options["staples"] is not None
        if staples is not None and staples < whole_foods:
            raise CommandError(
                "The staple percentage cannot be below the whole-food percentage. "
                "Whole foods already count toward staples, and processed foods "
                "cannot be given their own floor."
            )

        try:
            result = optimize_shopping_list(
                get_resolved_prices(),
                target_protein_g=target_protein_g,
                target_calories=target_calories,
                max_budget=budget,
                min_quality_tier_1_share=whole_foods,
                min_quality_tier_1_and_2_share=staples,
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self._print_summary(
            result,
            target_protein_g,
            target_calories,
            budget,
            preset,
            whole_foods,
            staples,
            custom,
        )
        self._print_items(result["items"])

    def _print_summary(
        self,
        result,
        target_protein_g,
        target_calories,
        budget,
        preset,
        whole_foods,
        staples,
        custom,
    ):
        calorie_cap = round(target_calories * 1.15)
        budget_text = "no cap" if budget is None else f"${budget:.2f} CAD"
        quality_label = preset["label"]
        if custom:
            quality_label = f"{quality_label}, with your percentages"
        self.stdout.write("PantryPilot 7-day shopping list")
        self.stdout.write(
            f"Targets: {target_protein_g:g} g protein, "
            f"{target_calories:g} kcal "
            f"(cap {calorie_cap:g}), budget {budget_text}"
        )
        self.stdout.write(f"Quality: {quality_label}")
        if not custom:
            self.stdout.write(preset["blurb"])
        self.stdout.write(f"Whole-food floor: {_floor_text(whole_foods)}")
        self.stdout.write(f"Staple floor (whole foods + dairy/grain): {_floor_text(staples)}")
        self.stdout.write("Processed foods have no floor. They fill the calories left over.")
        self.stdout.write(f"Status: {result['status']}")
        if result["status"] != "Optimal":
            self.stdout.write(
                "No basket met every constraint. Lower a quality floor, or raise the budget."
            )
        self.stdout.write(f"Total cost: ${result['total_cost']:.2f} CAD")
        self.stdout.write(f"Protein: {result['total_protein']:.1f} g")
        self.stdout.write(f"Calories: {result['total_calories']:.1f} kcal")
        self.stdout.write(f"Carbs: {result['total_carbs']:.1f} g")
        self.stdout.write(f"Fat: {result['total_fat']:.1f} g")
        self.stdout.write(
            "Calorie mix: "
            f"whole foods {result['tier_1_calorie_share'] * 100:.1f}%, "
            f"dairy/grain {result['tier_2_calorie_share'] * 100:.1f}%, "
            f"processed {result['tier_3_calorie_share'] * 100:.1f}%"
        )
        self.stdout.write("")

    def _print_items(self, items):
        if not items:
            self.stdout.write("Grocery list: empty")
            return

        self.stdout.write(
            f"{'Item':<28} {'Form':<36} {'Grams':>8} {'Cost':>8} "
            f"{'Protein':>8} {'Calories':>9}  Store / source"
        )
        for item in items:
            stale = " stale" if item["is_stale"] else ""
            source = item["price_source"] or "unknown"
            store = item["store_name"] or "unknown store"
            cost = f"${item['cost']:.2f}"
            self.stdout.write(
                f"{item['name']:<28} {item['state_note']:<36} "
                f"{item['grams']:>8.1f} {cost:>8} "
                f"{item['protein']:>8.1f} {item['calories']:>9.1f}  "
                f"{store} / {source}{stale}"
            )


def _percent(value):
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError("Use a percent from 0 to 100.") from exc
    if number < 0 or number > 100:
        raise argparse.ArgumentTypeError("Use a percent from 0 to 100.")
    return number / 100.0


def _floor_text(share):
    if share is None or share <= 0:
        return "none"
    return f"{share * 100:.0f}% of calories"
