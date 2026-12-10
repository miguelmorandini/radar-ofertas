from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.schemas.extraction import ExtractedOffer
from app.services.matching.product_matcher import ProductMatcher


def _make_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine)()


def test_matcher_creates_and_matches_exact_same_size() -> None:
    db = _make_session()
    matcher = ProductMatcher()

    first = ExtractedOffer(
        raw_title="Arroz Branco Tipo 1 Tio João 5kg",
        normalized_name="Arroz Branco Tipo 1",
        brand="Tio João",
        category="mercearia",
        package_quantity=5,
        package_unit="kg",
        regular_price=25.99,
        confidence=0.95,
    )
    res1 = matcher.match_or_create(db, first)
    assert res1.review_status == "approved"
    assert res1.product is not None

    second = ExtractedOffer(
        raw_title="ARROZ TP1 TIO JOAO 5000G",
        normalized_name="Arroz Branco Tipo 1",
        brand="Tio Joao",
        category="mercearia",
        package_quantity=5000,
        package_unit="g",
        regular_price=24.90,
        confidence=0.96,
    )
    res2 = matcher.match_or_create(db, second)
    assert res2.review_status == "approved"
    assert res2.product is not None
    assert res2.product.id == res1.product.id


def test_matcher_never_merges_different_package_sizes() -> None:
    db = _make_session()
    matcher = ProductMatcher()

    p5kg = ExtractedOffer(
        raw_title="Arroz Branco Tio João 5kg",
        normalized_name="Arroz Branco Tipo 1",
        brand="Tio João",
        category="mercearia",
        package_quantity=5,
        package_unit="kg",
        regular_price=25.99,
        confidence=0.95,
    )
    res1 = matcher.match_or_create(db, p5kg)

    p1kg = ExtractedOffer(
        raw_title="Arroz Branco Tio João 1kg",
        normalized_name="Arroz Branco Tipo 1",
        brand="Tio João",
        category="mercearia",
        package_quantity=1,
        package_unit="kg",
        regular_price=6.49,
        confidence=0.95,
    )
    res2 = matcher.match_or_create(db, p1kg)
    assert res2.product is not None
    assert res2.product.id != res1.product.id


def test_matcher_flags_low_extraction_confidence_for_review() -> None:
    db = _make_session()
    matcher = ProductMatcher()

    blurry = ExtractedOffer(
        raw_title="Café ??? 500g",
        normalized_name="Café Torrado e Moído",
        brand=None,
        category="mercearia",
        package_quantity=500,
        package_unit="g",
        regular_price=19.90,
        confidence=0.58,
        needs_review_reason="Marca ilegível na imagem",
    )
    res = matcher.match_or_create(db, blurry)
    assert res.review_status == "pending_review"
    assert res.product is None
    assert res.review_reason == "Marca ilegível na imagem"


def test_matcher_separates_distinct_meat_cuts() -> None:
    db = _make_session()
    matcher = ProductMatcher()

    file_frango = ExtractedOffer(
        raw_title="Filé de Peito de Frango Congelado Lar 1kg",
        normalized_name="Filé de Frango Congelado",
        brand="Lar",
        category="acougue",
        package_quantity=1,
        package_unit="kg",
        regular_price=17.99,
        confidence=0.95,
    )
    res1 = matcher.match_or_create(db, file_frango)
    assert res1.review_status == "approved"

    asa_frango = ExtractedOffer(
        raw_title="Asa de Frango Congelada kg",
        normalized_name="Asa de Frango Congelada",
        brand=None,
        category="acougue",
        package_quantity=1,
        package_unit="kg",
        regular_price=15.99,
        confidence=0.95,
    )
    res2 = matcher.match_or_create(db, asa_frango)
    assert res2.review_status == "approved"
    assert res2.product is not None
    assert res2.product.id != res1.product.id
