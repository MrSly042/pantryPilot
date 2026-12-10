from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from optimizer.solver import optimize_shopping_list


def _item(slug, name, tier, calories, protein, carbs, fat, price):
    return {
        "slug": slug,
        "name": name,
        "state_note": "test form",
        "quality_tier": tier,
        "calories_per_100g": calories,
        "protein_per_100g": protein,
        "carbs_per_100g": carbs,
        "fat_per_100g": fat,
        "price_per_100g": price,
        "store_name": "ValueMart",
        "source": "SEED_BASELINE",
        "is_stale": False,
    }


class QualityKnobCommandTests(TestCase):
    def test_value_preset_prints_the_lower_whole_food_floor(self):
        output = StringIO()
        call_command("test_optimize", "--quality", "value", stdout=output)
        text = output.getvalue()
        self.assertIn("Quality: Value", text)
        self.assertIn("Whole-food floor: 40% of calories", text)
        self.assertIn("Staple floor (whole foods + dairy/grain): 70% of calories", text)

    def test_staple_percent_below_whole_foods_is_rejected(self):
        with self.assertRaises(CommandError):
            call_command(
                "test_optimize",
                "--whole-foods",
                "80",
                "--staples",
                "70",
            )


class OptimizeShoppingListTests(TestCase):
    def test_minimum_cost_meets_macros_and_tier_share(self):
        whole = _item("whole-food", "Whole Food", 1, 200, 10, 10, 5, 2)
        budget = _item("budget-food", "Budget Food", 3, 200, 10, 20, 2, 0.5)
        free = _item("free-food", "Free Food", 1, 500, 50, 0, 0, 0)

        result = optimize_shopping_list(
            [whole, budget, free],
            target_protein_g=50,
            target_calories=1000,
        )

        self.assertEqual(result["status"], "Optimal")
        by_slug = {item["slug"]: item for item in result["items"]}
        self.assertEqual(set(by_slug), {"whole-food", "budget-food"})
        self.assertAlmostEqual(by_slug["whole-food"]["grams"], 300, delta=0.2)
        self.assertAlmostEqual(by_slug["budget-food"]["grams"], 200, delta=0.2)
        self.assertAlmostEqual(result["total_cost"], 7.0, delta=0.05)
        self.assertAlmostEqual(result["total_protein"], 50, delta=0.2)
        self.assertAlmostEqual(result["total_calories"], 1000, delta=1)
        self.assertAlmostEqual(result["total_carbs"], 70, delta=0.5)
        self.assertAlmostEqual(result["total_fat"], 19, delta=0.5)
        self.assertGreaterEqual(result["tier_1_calorie_share"], 0.6)
        self.assertEqual(by_slug["whole-food"]["price_source"], "SEED_BASELINE")
        self.assertEqual(by_slug["whole-food"]["store_name"], "ValueMart")

    def test_budget_below_the_minimum_cost_is_infeasible(self):
        whole = _item("whole-food", "Whole Food", 1, 200, 10, 10, 5, 2)
        budget = _item("budget-food", "Budget Food", 3, 200, 10, 20, 2, 0.5)

        result = optimize_shopping_list(
            [whole, budget],
            target_protein_g=50,
            target_calories=1000,
            max_budget=6,
        )

        self.assertEqual(result["status"], "Infeasible")
        self.assertEqual(result["items"], [])

    def test_staple_floor_replaces_cheap_processed_food_with_dairy_or_grain(self):
        foods = _price_ladder()

        loose = optimize_shopping_list(foods, target_protein_g=50, target_calories=1000)
        tighter = optimize_shopping_list(
            foods,
            target_protein_g=50,
            target_calories=1000,
            min_quality_tier_1_and_2_share=0.9,
        )

        self.assertAlmostEqual(loose["total_cost"], 6.6, delta=0.05)
        self.assertAlmostEqual(loose["tier_3_calorie_share"], 0.4, delta=0.02)
        self.assertGreater(tighter["total_cost"], loose["total_cost"])
        self.assertGreaterEqual(tighter["tier_1_and_2_calorie_share"], 0.9)
        self.assertLessEqual(tighter["tier_3_calorie_share"], 0.1)
        self.assertIn("staple", {item["slug"] for item in tighter["items"]})

    def test_lower_whole_food_floor_can_cost_less(self):
        foods = _price_ladder()
        value = optimize_shopping_list(
            foods,
            target_protein_g=50,
            target_calories=1000,
            min_quality_tier_1_share=0.4,
            min_quality_tier_1_and_2_share=0.7,
        )

        self.assertEqual(value["status"], "Optimal")
        self.assertAlmostEqual(value["total_cost"], 5.65, delta=0.05)
        self.assertGreaterEqual(value["tier_1_calorie_share"], 0.4)
        self.assertGreaterEqual(value["tier_1_and_2_calorie_share"], 0.7)

    def test_staple_floor_cannot_be_below_the_whole_food_floor(self):
        with self.assertRaises(ValueError):
            optimize_shopping_list(
                _price_ladder(),
                target_protein_g=50,
                target_calories=1000,
                min_quality_tier_1_share=0.8,
                min_quality_tier_1_and_2_share=0.5,
            )


def _price_ladder():
    return [
        _item("whole", "Whole", 1, 200, 10, 0, 0, 2.0),
        _item("staple", "Staple", 2, 200, 10, 0, 0, 0.8),
        _item("processed", "Processed", 3, 200, 10, 0, 0, 0.3),
    ]
