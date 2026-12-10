"""Minimum-cost grocery basket that hits a macro budget."""

import pulp

GRAMS_PER_UNIT = 100.0


def optimize_shopping_list(
    resolved_items,
    target_protein_g,
    target_calories,
    max_budget=None,
    max_grams_per_item=2500,
    min_quality_tier_1_share=0.6,
    min_quality_tier_1_and_2_share=None,
    max_calorie_multiplier=1.15,
):
    """Choose gram amounts that meet the targets at the lowest cost.

    Each decision variable ``units_{slug}`` is the number of 100 g portions.
    Only items with ``price_per_100g`` greater than zero are purchasable.
    The objective is total cost. Protein and calories have a floor, calories
    also have a ceiling, and ``max_budget`` is applied only when it is not
    ``None``.

    Quality floors are calorie shares from 0 to 1. ``min_quality_tier_1_share``
    is the whole-food floor (tier 1). ``min_quality_tier_1_and_2_share`` is the
    staple floor for tiers 1 and 2 together. Pass ``None`` to skip that floor.
    Tier 3 has no floor; it only fills calories the other floors leave open.
    The staple floor cannot be lower than the whole-food floor.
    """
    tier_1_share = _share("min_quality_tier_1_share", min_quality_tier_1_share)
    staple_share = _share(
        "min_quality_tier_1_and_2_share",
        min_quality_tier_1_and_2_share,
        allow_none=True,
    )
    if staple_share is not None and staple_share < tier_1_share:
        raise ValueError(
            "The staple floor cannot be below the whole-food floor. "
            "Whole foods already count toward the tier 1 and tier 2 share."
        )
    problem = pulp.LpProblem("PantryPilot_Optimizer", pulp.LpMinimize)
    selected = _purchasable_items(resolved_items, max_grams_per_item)

    cost_terms = []
    protein_terms = []
    calorie_terms = []
    carb_terms = []
    fat_terms = []
    tier_1_calorie_terms = []
    tier_2_calorie_terms = []

    for item, variable, price in selected:
        protein = _number(item.get("protein_per_100g")) or 0.0
        calories = _number(item.get("calories_per_100g")) or 0.0
        carbs = _number(item.get("carbs_per_100g")) or 0.0
        fat = _number(item.get("fat_per_100g")) or 0.0
        cost_terms.append(price * variable)
        protein_terms.append(protein * variable)
        calorie_terms.append(calories * variable)
        carb_terms.append(carbs * variable)
        fat_terms.append(fat * variable)
        tier = _quality_tier(item)
        if tier == 1:
            tier_1_calorie_terms.append(calories * variable)
        elif tier == 2:
            tier_2_calorie_terms.append(calories * variable)

    total_cost = pulp.lpSum(cost_terms)
    total_protein = pulp.lpSum(protein_terms)
    total_calories = pulp.lpSum(calorie_terms)
    tier_1_calories = pulp.lpSum(tier_1_calorie_terms)
    staple_calories = tier_1_calories + pulp.lpSum(tier_2_calorie_terms)
    problem += total_cost
    problem += total_protein >= float(target_protein_g), "min_protein"
    problem += total_calories >= float(target_calories), "min_calories"
    problem += (
        total_calories <= float(target_calories) * float(max_calorie_multiplier),
        "max_calories",
    )
    if max_budget is not None:
        problem += total_cost <= float(max_budget), "max_budget"
    if tier_1_share > 0:
        problem += (
            tier_1_calories >= tier_1_share * total_calories,
            "min_tier_1_calorie_share",
        )
    if staple_share:
        problem += (
            staple_calories >= staple_share * total_calories,
            "min_tier_1_and_2_calorie_share",
        )

    problem.solve(pulp.PULP_CBC_CMD(msg=False))
    status = pulp.LpStatus.get(problem.status, str(problem.status))
    return _result(status, selected)


def _purchasable_items(resolved_items, max_grams_per_item):
    upper = float(max_grams_per_item) / GRAMS_PER_UNIT
    selected = []
    seen = set()
    for item in resolved_items:
        slug = item.get("slug")
        price = _number(item.get("price_per_100g"))
        if not slug or slug in seen or price is None or price <= 0:
            continue
        seen.add(slug)
        variable = pulp.LpVariable(
            f"units_{slug}",
            lowBound=0,
            upBound=upper,
            cat="Continuous",
        )
        selected.append((item, variable, price))
    return selected


def _result(status, selected):
    if status != "Optimal":
        return {
            "status": status,
            "total_cost": 0.0,
            "total_protein": 0.0,
            "total_calories": 0.0,
            "total_carbs": 0.0,
            "total_fat": 0.0,
            "tier_1_calorie_share": 0.0,
            "tier_2_calorie_share": 0.0,
            "tier_1_and_2_calorie_share": 0.0,
            "tier_3_calorie_share": 0.0,
            "items": [],
        }

    items = []
    total_cost = 0.0
    total_protein = 0.0
    total_calories = 0.0
    total_carbs = 0.0
    total_fat = 0.0
    tier_1_calories = 0.0
    tier_2_calories = 0.0
    tier_3_calories = 0.0

    for item, variable, price in selected:
        units = variable.varValue
        if units is None:
            continue
        grams = float(units) * GRAMS_PER_UNIT
        if grams <= 1:
            continue
        protein = (_number(item.get("protein_per_100g")) or 0.0) * float(units)
        calories = (_number(item.get("calories_per_100g")) or 0.0) * float(units)
        carbs = (_number(item.get("carbs_per_100g")) or 0.0) * float(units)
        fat = (_number(item.get("fat_per_100g")) or 0.0) * float(units)
        cost = price * float(units)
        tier = _quality_tier(item)
        if tier == 1:
            tier_1_calories += calories
        elif tier == 2:
            tier_2_calories += calories
        elif tier == 3:
            tier_3_calories += calories
        total_cost += cost
        total_protein += protein
        total_calories += calories
        total_carbs += carbs
        total_fat += fat
        items.append(
            {
                "slug": item.get("slug"),
                "name": item.get("name") or item.get("slug"),
                "state_note": item.get("state_note") or "",
                "grams": round(grams, 1),
                "cost": round(cost, 2),
                "protein": round(protein, 1),
                "calories": round(calories, 1),
                "carbs": round(carbs, 1),
                "fat": round(fat, 1),
                "store_name": item.get("store_name"),
                "price_source": item.get("price_source", item.get("source")),
                "is_stale": bool(item.get("is_stale")),
            }
        )

    items.sort(key=lambda row: (-row["cost"], row["name"]))

    def _portion(calories):
        if not total_calories:
            return 0.0
        return round(calories / total_calories, 4)

    return {
        "status": status,
        "total_cost": round(total_cost, 2),
        "total_protein": round(total_protein, 1),
        "total_calories": round(total_calories, 1),
        "total_carbs": round(total_carbs, 1),
        "total_fat": round(total_fat, 1),
        "tier_1_calorie_share": _portion(tier_1_calories),
        "tier_2_calorie_share": _portion(tier_2_calories),
        "tier_1_and_2_calorie_share": _portion(tier_1_calories + tier_2_calories),
        "tier_3_calorie_share": _portion(tier_3_calories),
        "items": items,
    }


def _share(name, value, allow_none=False):
    if value is None and allow_none:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number from 0 to 1.") from exc
    if number < 0 or number > 1:
        raise ValueError(f"{name} must be between 0 and 1.")
    return number


def _number(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _quality_tier(item):
    try:
        return int(item.get("quality_tier"))
    except (TypeError, ValueError):
        return None
