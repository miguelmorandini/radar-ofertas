"""
Populates the database with realistic historical + current offers inspired by
Supermercado Simoni, Amarelinha Supermercados, and Supermercado Bom Bife.

Usage:
    python -m app.scripts.seed_demo
"""

import shutil
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.models.domain import Flyer, FlyerPage, Offer, PipelineRun, Product, Supermarket
from app.services.extraction.unit_pricing import (
    format_display_unit,
    normalize_offer_prices,
    to_base_quantity,
)


def seed_database(db: Session, today: date | None = None) -> None:
    if db.query(Supermarket).count() > 0:
        return

    ref_today = today or date.today()
    settings = get_settings()
    settings.STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    # Copy sample flyer images into storage if present in ../samples
    samples_dir = Path(__file__).resolve().parents[3] / "samples"
    sample_pages: dict[str, str] = {}
    sample_files = {
        "simoni_p1": ("simoni", "simoni_p1.png"),
        "simoni_p2": ("simoni", "simoni_p2.png"),
        "amarelinha_p1": ("amarelinha", "amarelinha_p1.png"),
        "amarelinha_p2": ("amarelinha", "amarelinha_p2.png"),
        "amarelinha_p3": ("amarelinha", "amarelinha_p3.png"),
        "amarelinha_p4": ("amarelinha", "amarelinha_p4.png"),
        "bom_bife_p1": ("bom-bife", "bom_bife_p1.png"),
    }
    for key, (slug, fname) in sample_files.items():
        src = samples_dir / fname
        if src.is_file():
            dest_dir = settings.STORAGE_DIR / slug
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / fname
            shutil.copy2(src, dest)
            sample_pages[key] = f"{slug}/{fname}"

    # 1. Supermarkets (Matão - SP)
    simoni = Supermarket(
        name="Supermercado Simoni",
        slug="simoni",
        city="Matão - SP",
        instagram_handle="@supermercadosimoni",
        facebook_page="SupermercadoSimoni",
    )
    amarelinha = Supermarket(
        name="Amarelinha Supermercados",
        slug="amarelinha",
        city="Matão - SP",
        instagram_handle="@amarelinha.supermercados",
        website_url="https://www.grupoamarelinha.com.br",
    )
    bom_bife = Supermarket(
        name="Supermercado Bom Bife",
        slug="bom-bife",
        city="Matão - SP",
        instagram_handle="@supermercadobombife",
    )
    paulista = Supermarket(
        name="Paulista Supermercado",
        slug="paulista",
        city="Matão - SP",
        instagram_handle="@paulistasupermercadomatao",
    )
    tenda = Supermarket(
        name="Tenda Atacado",
        slug="tenda",
        city="Matão - SP",
        instagram_handle="@tendaatacadooficial",
    )
    db.add_all([simoni, amarelinha, bom_bife, paulista, tenda])
    db.flush()

    # 2. Canonical Products
    canonical_defs = [
        ("Arroz Branco Tipo 1", "Empório São João", "mercearia", 5.0, "kg"),
        ("Arroz Branco Tipo 1", "Vasconcelo", "mercearia", 5.0, "kg"),
        ("Café Torrado e Moído a Vácuo", "Pilão", "mercearia", 500.0, "g"),
        ("Café Torrado e Moído a Vácuo", "Caboclo", "mercearia", 500.0, "g"),
        ("Leite UHT Integral", "Italac", "frios_laticinios", 1.0, "l"),
        ("Molho de Tomate Tradicional Sachê", "Predilecta", "mercearia", 300.0, "g"),
        ("Azeite de Oliva Extra Virgem", "Gallo", "mercearia", 500.0, "ml"),
        ("Azeite de Oliva Extra Virgem", "Vale Fértil", "mercearia", 500.0, "ml"),
        ("Filé de Peito de Frango Congelado", None, "acougue", 1.0, "kg"),
        ("Acém Bovino", None, "acougue", 1.0, "kg"),
        ("Cerveja Lata 350ml", "Heineken", "bebidas", 350.0, "ml"),
        ("Cerveja Lata 350ml", "Skol", "bebidas", 350.0, "ml"),
        ("Cerveja Chopp Lata 350ml", "Brahma", "bebidas", 350.0, "ml"),
        ("Creme Dental Tripla Ação", "Colgate", "higiene", 90.0, "g"),
        ("Detergente em Pó Lavagem Perfeita", "OMO", "limpeza", 1.6, "kg"),
        ("Leite Condensado Lata", "Moça", "mercearia", 395.0, "g"),
        ("Melancia", None, "hortifruti", 1.0, "kg"),
        ("Banana Prata", None, "hortifruti", 1.0, "kg"),
    ]

    products: dict[str, Product] = {}
    for name, brand, cat, qty, unit in canonical_defs:
        b_qty, b_unit = to_base_quantity(qty, unit)
        prod = Product(
            canonical_name=name,
            brand=brand,
            category=cat,
            base_quantity=b_qty,
            base_unit=b_unit,
            display_unit=format_display_unit(b_qty, b_unit),
        )
        db.add(prod)
        db.flush()
        key = f"{name}|{brand or ''}"
        products[key] = prod

    # 3. Current + 8 weeks of historical flyers for realistic price evolution
    weeks_offsets = [56, 42, 28, 14, 0]

    for idx, days_ago in enumerate(weeks_offsets):
        w_start = ref_today - timedelta(days=days_ago)
        w_end = w_start + timedelta(days=6)
        is_current = days_ago == 0

        f_simoni = Flyer(
            supermarket_id=simoni.id,
            source_type="seed" if not is_current else "apify_ig",
            source_post_id=f"simoni_w{idx}",
            posted_at=datetime.combine(w_start, datetime.min.time(), tzinfo=UTC),
            valid_from=w_start,
            valid_until=w_end,
            status="processed",
        )
        f_amarelinha = Flyer(
            supermarket_id=amarelinha.id,
            source_type="seed" if not is_current else "apify_ig",
            source_post_id=f"amarelinha_w{idx}",
            posted_at=datetime.combine(w_start, datetime.min.time(), tzinfo=UTC),
            valid_from=w_start,
            valid_until=w_start + timedelta(days=3),
            status="processed",
        )
        f_bombife = Flyer(
            supermarket_id=bom_bife.id,
            source_type="seed" if not is_current else "apify_ig",
            source_post_id=f"bombife_w{idx}",
            posted_at=datetime.combine(w_start, datetime.min.time(), tzinfo=UTC),
            valid_from=w_start,
            valid_until=w_start + timedelta(days=2 if is_current else 1),
            status="processed",
        )
        db.add_all([f_simoni, f_amarelinha, f_bombife])
        db.flush()

        p_simoni_1 = p_amarelinha_1 = p_bombife_1 = None
        if is_current:
            if "simoni_p1" in sample_pages:
                p_simoni_1 = FlyerPage(flyer_id=f_simoni.id, page_number=1, image_path=sample_pages["simoni_p1"])
                db.add(p_simoni_1)
            if "amarelinha_p1" in sample_pages:
                p_amarelinha_1 = FlyerPage(flyer_id=f_amarelinha.id, page_number=1, image_path=sample_pages["amarelinha_p1"])
                db.add(p_amarelinha_1)
            if "bom_bife_p1" in sample_pages:
                p_bombife_1 = FlyerPage(flyer_id=f_bombife.id, page_number=1, image_path=sample_pages["bom_bife_p1"])
                db.add(p_bombife_1)
            db.flush()

        # Price delta to simulate realistic market fluctuations across 8 weeks
        sim_delta = [2.0, 1.5, 1.0, 2.5, 0.0][idx]
        ama_delta = [1.8, 0.8, 2.1, 1.2, 0.0][idx]
        bom_delta = [1.2, 2.0, 0.5, 1.5, 0.0][idx]

        def add_offer(
            flyer: Flyer,
            page: FlyerPage | None,
            market: Supermarket,
            prod_key: str,
            raw_title: str,
            reg_price: float,
            orig_price: float | None = None,
            cond_price: float | None = None,
            cond_type: str | None = None,
            cond_label: str | None = None,
            qty: float | None = None,
            unit: str = "un",
            pack_count: int = 1,
            reg_is_pack: bool = False,
        ) -> None:
            prod = products[prod_key]
            q = qty if qty is not None else prod.base_quantity
            u = unit if qty is not None else prod.base_unit
            eff_reg, eff_cond, unit_val, unit_basis = normalize_offer_prices(
                regular_price=reg_price,
                conditional_price=cond_price,
                package_quantity=q,
                package_unit=u,
                pack_count=pack_count,
                regular_price_is_pack_total=reg_is_pack,
            )
            db.add(
                Offer(
                    flyer_id=flyer.id,
                    flyer_page_id=page.id if page else None,
                    supermarket_id=market.id,
                    product_id=prod.id,
                    raw_title=raw_title,
                    normalized_name=prod.canonical_name,
                    brand=prod.brand,
                    category=prod.category,
                    package_quantity=q,
                    package_unit=u,
                    pack_count=pack_count,
                    regular_price=eff_reg,
                    original_price=orig_price,
                    conditional_price=eff_cond,
                    condition_type=cond_type,
                    condition_label=cond_label,
                    unit_price_value=unit_val,
                    unit_price_basis=unit_basis,
                    valid_from=flyer.valid_from,
                    valid_until=flyer.valid_until,
                    extraction_confidence=0.96,
                    match_confidence=0.98,
                    match_method="exact",
                    review_status="approved",
                )
            )

        # Simoni offers
        add_offer(f_simoni, p_simoni_1, simoni, "Arroz Branco Tipo 1|Empório São João", "Arroz Empório São João 5 Kg", 25.99 + sim_delta, qty=5, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Café Torrado e Moído a Vácuo|Caboclo", "Café Caboclo a Vácuo 500 g", 19.90 + (sim_delta * 0.6), qty=500, unit="g")
        add_offer(f_simoni, p_simoni_1, simoni, "Azeite de Oliva Extra Virgem|Vale Fértil", "Azeite Vale Fértil Extra Virgem 500 ml", 22.39 + sim_delta, qty=500, unit="ml")
        add_offer(f_simoni, p_simoni_1, simoni, "Filé de Peito de Frango Congelado|", "Filé de Frango Pct. Congelado - Kg", 16.99 + (sim_delta * 0.5), qty=1, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Acém Bovino|", "Acém, Paleta Bovina (Peça, Pedaço) - Kg", 42.99 + sim_delta, qty=1, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Cerveja Lata 350ml|Heineken", "Cerveja Heineken Lata 350 ml", 4.59 + (sim_delta * 0.15), qty=350, unit="ml")
        add_offer(f_simoni, p_simoni_1, simoni, "Cerveja Lata 350ml|Skol", "Cerveja Skol Lata 350 ml", 2.99 + (sim_delta * 0.1), qty=350, unit="ml")
        add_offer(f_simoni, p_simoni_1, simoni, "Detergente em Pó Lavagem Perfeita|OMO", "Detergente em Pó OMO Lavagem Perfeita - 1,6 Kg", 19.99 + sim_delta, qty=1.6, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Leite Condensado Lata|Moça", "Leite Condensado Moça Lata 395 g", 7.99 + (sim_delta * 0.4), qty=395, unit="g")
        add_offer(f_simoni, p_simoni_1, simoni, "Melancia|", "Melancia kg", 1.99 + (sim_delta * 0.2), qty=1, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Banana Prata|", "Banana Prata kg", 4.99 + (sim_delta * 0.3), qty=1, unit="kg")
        add_offer(f_simoni, p_simoni_1, simoni, "Molho de Tomate Tradicional Sachê|Predilecta", "Molho de Tomate Predilecta Tradicional Sachê 300 g", 1.45 + (sim_delta * 0.1), qty=300, unit="g")

        # Amarelinha offers
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Arroz Branco Tipo 1|Vasconcelo", "Arroz Tipo 1 Vasconcelo 5kg", 22.90 + ama_delta, cond_price=21.90 + ama_delta, cond_type="club", cond_label="No seu App / Cartão", qty=5, unit="kg")
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Acém Bovino|", "Acém Bovino Kg", 39.90 + ama_delta, cond_price=36.90 + ama_delta, cond_type="club", cond_label="No Cartão Amarelinha", qty=1, unit="kg")
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Filé de Peito de Frango Congelado|", "Filé de Peito de Frango Congelado Kg", 17.90 + (ama_delta * 0.5), cond_price=15.90 + (ama_delta * 0.5), cond_type="club", cond_label="No Cartão Amarelinha", qty=1, unit="kg")
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Cerveja Lata 350ml|Heineken", "Cerveja Heineken Puro Malte Lata 350ml", 4.99 + (ama_delta * 0.15), cond_price=4.59 + (ama_delta * 0.15), cond_type="club", cond_label="No Cartão Amarelinha", qty=350, unit="ml")
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Cerveja Chopp Lata 350ml|Brahma", "Cerveja Brahma Chopp Pack c/ 12 Unidades 350ml", 35.88 + (ama_delta * 1.2), qty=350, unit="ml", pack_count=12, reg_is_pack=True)
        add_offer(f_amarelinha, p_amarelinha_1, amarelinha, "Creme Dental Tripla Ação|Colgate", "Creme Dental Colgate Tripla Ação 90g", 7.99 + (ama_delta * 0.3), cond_price=6.99 + (ama_delta * 0.3), cond_type="club", cond_label="No Cartão Amarelinha", qty=90, unit="g")

        # Bom Bife offers
        add_offer(f_bombife, p_bombife_1, bom_bife, "Café Torrado e Moído a Vácuo|Pilão", "Café Vácuo 500g Pilão", 20.99 + (bom_delta * 0.7), orig_price=29.90, qty=500, unit="g")
        add_offer(f_bombife, p_bombife_1, bom_bife, "Leite UHT Integral|Italac", "Leite UHT 1L C/Tampa Integral Italac", 4.99 + (bom_delta * 0.3), orig_price=5.79, qty=1, unit="l")
        add_offer(f_bombife, p_bombife_1, bom_bife, "Azeite de Oliva Extra Virgem|Gallo", "Azeite 500ml Vidro Extra Virgem Gallo", 26.99 + bom_delta, orig_price=39.90, qty=500, unit="ml")
        add_offer(f_bombife, p_bombife_1, bom_bife, "Creme Dental Tripla Ação|Colgate", "Creme Dental 90g Tripla Ação Menta Original Colgate", 4.49 + (bom_delta * 0.25), orig_price=6.99, qty=90, unit="g")
        add_offer(f_bombife, p_bombife_1, bom_bife, "Molho de Tomate Tradicional Sachê|Predilecta", "Molho de Tomate 300g Sachê Salsaretti", 1.79 + (bom_delta * 0.1), orig_price=2.49, qty=300, unit="g")

    # 4. Add 2 realistic pending_review items for /admin demonstration
    latest_amarelinha = db.query(Flyer).filter(Flyer.supermarket_id == amarelinha.id).order_by(Flyer.id.desc()).first()
    if latest_amarelinha:
        db.add(
            Offer(
                flyer_id=latest_amarelinha.id,
                supermarket_id=amarelinha.id,
                product_id=None,
                candidate_product_id=products["Café Torrado e Moído a Vácuo|Caboclo"].id,
                raw_title="Café 3 Corações Tradicional / Extraforte 500g",
                normalized_name="Café Torrado e Moído Tradicional",
                brand="3 Corações",
                category="mercearia",
                package_quantity=500.0,
                package_unit="g",
                pack_count=1,
                regular_price=19.70,
                unit_price_value=39.40,
                unit_price_basis="kg",
                valid_from=ref_today,
                valid_until=ref_today + timedelta(days=3),
                extraction_confidence=0.69,
                match_confidence=0.74,
                match_method="fuzzy",
                review_status="pending_review",
                review_reason="Possível equivalência com 'Café Torrado e Moído a Vácuo (500 g)' — marcas diferentes (3 Corações vs Caboclo)",
            )
        )

    db.add(
        PipelineRun(
            trigger_type="cron",
            adapter_name="apify_instagram",
            status="completed",
            posts_scanned=9,
            flyers_processed=3,
            offers_extracted=24,
            items_flagged_review=1,
            started_at=datetime.now(UTC) - timedelta(hours=3),
            finished_at=datetime.now(UTC) - timedelta(hours=2, minutes=58),
        )
    )
    db.commit()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    print("Seed concluído com sucesso!")


if __name__ == "__main__":
    main()
