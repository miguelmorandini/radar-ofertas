from decimal import Decimal

from app.services.extraction.unit_pricing import (
    format_display_unit,
    normalize_offer_prices,
    to_base_quantity,
)


def test_to_base_quantity_and_display() -> None:
    qty, unit = to_base_quantity(5, "kg")
    assert (qty, unit) == (5000.0, "g")
    assert format_display_unit(qty, unit) == "5 kg"

    qty_ml, unit_ml = to_base_quantity(1.5, "l")
    assert (qty_ml, unit_ml) == (1500.0, "ml")
    assert format_display_unit(qty_ml, unit_ml) == "1.5 L"


def test_brahma_pack_12_units_normalization() -> None:
    # Amarelinha p.4: Cerveja Brahma Pack c/ 12 Un 350ml = R$ 35,88 (R$ 2,99/un)
    eff_reg, eff_cond, unit_val, unit_basis = normalize_offer_prices(
        regular_price=35.88,
        conditional_price=None,
        package_quantity=350,
        package_unit="ml",
        pack_count=12,
        regular_price_is_pack_total=True,
    )
    assert eff_reg == Decimal("2.99")
    assert eff_cond is None
    assert unit_basis == "l"
    assert unit_val == Decimal("8.5429")


def test_combo_5_units_bono_normalization() -> None:
    # Amarelinha p.2: Biscoito Bono 90g: R$ 2,49 un | Na compra de 5 un: R$ 10,00
    eff_reg, eff_cond, unit_val, unit_basis = normalize_offer_prices(
        regular_price=2.49,
        conditional_price=10.00,
        package_quantity=90,
        package_unit="g",
        condition_min_qty=5,
        conditional_price_is_bundle_total=True,
    )
    assert eff_reg == Decimal("2.49")
    assert eff_cond == Decimal("2.00")
    assert unit_basis == "kg"
    # 2.00 / 0.09 kg = 22.2222 / kg
    assert unit_val == Decimal("22.2222")


def test_presunto_per_100g_normalization() -> None:
    # Simoni p.1: Presunto Sadia (cada 100g) R$ 2,59 -> R$ 25,90/kg
    eff_reg, _, unit_val, unit_basis = normalize_offer_prices(
        regular_price=2.59,
        conditional_price=None,
        package_quantity=100,
        package_unit="g",
    )
    assert eff_reg == Decimal("2.59")
    assert unit_basis == "kg"
    assert unit_val == Decimal("25.9000")


def test_club_price_amarelinha() -> None:
    # Acem Bovino Kg: 39.90 regular, 36.90 no Cartao Amarelinha
    eff_reg, eff_cond, unit_val, unit_basis = normalize_offer_prices(
        regular_price=39.90,
        conditional_price=36.90,
        package_quantity=1,
        package_unit="kg",
    )
    assert eff_reg == Decimal("39.90")
    assert eff_cond == Decimal("36.90")
    assert unit_basis == "kg"
    assert unit_val == Decimal("36.9000")
