from decimal import ROUND_HALF_UP, Decimal


def to_base_quantity(quantity: float | None, unit: str) -> tuple[float | None, str]:
    """Converts package weight/volume into canonical base unit ('g', 'ml', 'un', 'm')."""
    if quantity is None or quantity <= 0:
        if unit == "dz":
            return 12.0, "un"
        return None, "un" if unit in ("un", "dz") else ("g" if unit in ("g", "kg") else ("ml" if unit in ("ml", "l") else "m"))

    u = unit.lower().strip()
    if u == "kg":
        return round(quantity * 1000.0, 2), "g"
    if u == "g":
        return round(quantity, 2), "g"
    if u == "l":
        return round(quantity * 1000.0, 2), "ml"
    if u == "ml":
        return round(quantity, 2), "ml"
    if u == "dz":
        return round(quantity * 12.0, 2), "un"
    if u == "m":
        return round(quantity, 2), "m"
    return round(quantity, 2), "un"


def format_display_unit(base_quantity: float | None, base_unit: str) -> str:
    if base_quantity is None:
        return base_unit
    if base_unit == "g":
        if base_quantity >= 1000:
            kg = base_quantity / 1000.0
            return f"{kg:g} kg"
        return f"{base_quantity:g} g"
    if base_unit == "ml":
        if base_quantity >= 1000:
            liters = base_quantity / 1000.0
            return f"{liters:g} L"
        return f"{base_quantity:g} ml"
    if base_unit == "m":
        return f"{base_quantity:g} m"
    if base_quantity == 1:
        return "un"
    return f"{base_quantity:g} un"


def normalize_offer_prices(
    *,
    regular_price: float,
    conditional_price: float | None,
    package_quantity: float | None,
    package_unit: str,
    pack_count: int = 1,
    condition_min_qty: int | None = None,
    regular_price_is_pack_total: bool = False,
    conditional_price_is_bundle_total: bool = False,
) -> tuple[Decimal, Decimal | None, Decimal | None, str | None]:
    """
    Normalizes pack/bundle prices into per-unit regular/conditional prices
    and computes canonical unit_price_value (R$/kg, R$/L, R$/m, or R$/un).

    Returns: (effective_regular_price, effective_conditional_price, unit_price_value, unit_price_basis)
    """
    eff_regular = Decimal(str(regular_price))
    if regular_price_is_pack_total and pack_count > 1:
        eff_regular = (eff_regular / Decimal(pack_count)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    eff_conditional: Decimal | None = None
    if conditional_price is not None:
        eff_conditional = Decimal(str(conditional_price))
        divisor = condition_min_qty if (conditional_price_is_bundle_total and condition_min_qty and condition_min_qty > 1) else (
            pack_count if (conditional_price_is_bundle_total and pack_count > 1) else 1
        )
        if divisor > 1:
            eff_conditional = (eff_conditional / Decimal(divisor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Best active reference price for unit price comparison
    best_single_unit_price = min(eff_regular, eff_conditional) if eff_conditional is not None else eff_regular

    # If regular_price was for the whole pack and NOT marked as pack_total, adjust total base qty
    base_qty, base_unit = to_base_quantity(package_quantity, package_unit)
    effective_pack_multiplier = 1 if (regular_price_is_pack_total or pack_count <= 1) else pack_count

    if base_qty is None or base_qty <= 0:
        if package_unit == "dz":
            return eff_regular, eff_conditional, (best_single_unit_price / Decimal(12)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "un"
        return eff_regular, eff_conditional, best_single_unit_price.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP), "un"

    total_base = Decimal(str(base_qty)) * Decimal(effective_pack_multiplier)
    if base_unit == "g":
        # Convert to R$/kg
        unit_val = (best_single_unit_price / (total_base / Decimal(1000))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        return eff_regular, eff_conditional, unit_val, "kg"
    if base_unit == "ml":
        # Convert to R$/L
        unit_val = (best_single_unit_price / (total_base / Decimal(1000))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        return eff_regular, eff_conditional, unit_val, "l"
    if base_unit == "m":
        unit_val = (best_single_unit_price / total_base).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        return eff_regular, eff_conditional, unit_val, "m"

    unit_val = (best_single_unit_price / total_base).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return eff_regular, eff_conditional, unit_val, "un"
