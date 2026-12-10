from datetime import date, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models.domain import Flyer, Offer, Product, Supermarket
from app.schemas.api import BasketItemInput, BasketOptimizeRequest
from app.services.optimizer.basket_optimizer import optimize_basket


def test_basket_optimizer_coverage_and_two_market_split() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()

    today = date.today()
    m1 = Supermarket(name="Simoni", slug="simoni", city="Dobrada")
    m2 = Supermarket(name="Amarelinha", slug="amarelinha", city="Dobrada")
    m3 = Supermarket(name="Bom Bife", slug="bom-bife", city="Dobrada")
    db.add_all([m1, m2, m3])
    db.flush()

    p_arroz = Product(canonical_name="Arroz 5kg", category="mercearia", base_quantity=5000, base_unit="g", display_unit="5 kg")
    p_cafe = Product(canonical_name="Café 500g", category="mercearia", base_quantity=500, base_unit="g", display_unit="500 g")
    p_leite = Product(canonical_name="Leite 1L", category="frios_laticinios", base_quantity=1000, base_unit="ml", display_unit="1 L")
    db.add_all([p_arroz, p_cafe, p_leite])
    db.flush()

    f1 = Flyer(supermarket_id=m1.id, source_type="seed", source_post_id="f1", valid_from=today, valid_until=today + timedelta(days=5))
    f2 = Flyer(supermarket_id=m2.id, source_type="seed", source_post_id="f2", valid_from=today, valid_until=today + timedelta(days=5))
    f3 = Flyer(supermarket_id=m3.id, source_type="seed", source_post_id="f3", valid_from=today, valid_until=today + timedelta(days=5))
    db.add_all([f1, f2, f3])
    db.flush()

    # Simoni: Arroz 25.00, Café 19.00 (missing Leite)
    db.add_all([
        Offer(flyer_id=f1.id, supermarket_id=m1.id, product_id=p_arroz.id, raw_title="Arroz", normalized_name="Arroz 5kg", regular_price=25.00, valid_from=today, valid_until=today + timedelta(days=5)),
        Offer(flyer_id=f1.id, supermarket_id=m1.id, product_id=p_cafe.id, raw_title="Café", normalized_name="Café 500g", regular_price=19.00, valid_from=today, valid_until=today + timedelta(days=5)),
        # Amarelinha: Arroz 22.00 (clube 20.00), Leite 5.50 (missing Café)
        Offer(flyer_id=f2.id, supermarket_id=m2.id, product_id=p_arroz.id, raw_title="Arroz", normalized_name="Arroz 5kg", regular_price=22.00, conditional_price=20.00, condition_type="club", condition_label="Clube", valid_from=today, valid_until=today + timedelta(days=5)),
        Offer(flyer_id=f2.id, supermarket_id=m2.id, product_id=p_leite.id, raw_title="Leite", normalized_name="Leite 1L", regular_price=5.50, valid_from=today, valid_until=today + timedelta(days=5)),
        # Bom Bife: Leite 4.90, Café 20.50 (missing Arroz)
        Offer(flyer_id=f3.id, supermarket_id=m3.id, product_id=p_leite.id, raw_title="Leite", normalized_name="Leite 1L", regular_price=4.90, valid_from=today, valid_until=today + timedelta(days=5)),
        Offer(flyer_id=f3.id, supermarket_id=m3.id, product_id=p_cafe.id, raw_title="Café", normalized_name="Café 500g", regular_price=20.50, valid_from=today, valid_until=today + timedelta(days=5)),
    ])
    db.commit()

    res = optimize_basket(
        db,
        BasketOptimizeRequest(
            items=[
                BasketItemInput(product_id=p_arroz.id, quantity=1),
                BasketItemInput(product_id=p_cafe.id, quantity=2),
                BasketItemInput(product_id=p_leite.id, quantity=1),
            ],
            include_club_prices=True,
            reference_date=today,
        ),
    )

    # Best overall sum: Arroz Amarelinha (20.00) + 2x Café Simoni (38.00) + Leite Bom Bife (4.90) = 62.90
    assert res.cheapest_overall_sum == 62.90
    assert res.recommended_two_market_split is not None
    # Simoni + Amarelinha covers all 3 items: 20.00 + 38.00 + 5.50 = 63.50
    # Amarelinha + Bom Bife covers all 3 items: 20.00 + 41.00 + 4.90 = 65.90
    assert res.recommended_two_market_split.covered_items == 3
    assert res.recommended_two_market_split.total_price == 63.50
