from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.database import get_db
from app.models.domain import FlyerPage, Offer, Product, Supermarket
from app.schemas.api import (
    BasketOptimizeRequest,
    BasketOptimizeResponse,
    OfferOut,
    PricePointOut,
    ProductHistoryOut,
    ProductSummaryOut,
    SupermarketOut,
)
from app.services.optimizer.basket_optimizer import optimize_basket

router = APIRouter(tags=["public"])


def _build_image_url(page_id: int | None, page_map: dict[int, FlyerPage]) -> str | None:
    if not page_id or page_id not in page_map:
        return None
    return f"/api/v1/flyers/images/{page_map[page_id].image_path}"


def _offer_to_out(
    offer: Offer,
    ref_date: date,
    avg_by_product: dict[int, float],
    page_map: dict[int, FlyerPage],
) -> OfferOut:
    reg = float(offer.regular_price)
    cond = float(offer.conditional_price) if offer.conditional_price is not None else None
    eff_best = min(reg, cond) if cond is not None else reg
    hist_avg = avg_by_product.get(offer.product_id) if offer.product_id else None
    savings_pct: float | None = None
    if hist_avg and hist_avg > 0:
        savings_pct = round(((hist_avg - eff_best) / hist_avg) * 100.0, 1)

    return OfferOut(
        id=offer.id,
        product_id=offer.product_id,
        supermarket_id=offer.supermarket_id,
        supermarket_name=offer.supermarket.name,
        supermarket_slug=offer.supermarket.slug,
        raw_title=offer.raw_title,
        normalized_name=offer.normalized_name,
        brand=offer.brand,
        category=offer.category,
        package_quantity=offer.package_quantity,
        package_unit=offer.package_unit,
        pack_count=offer.pack_count,
        regular_price=reg,
        original_price=float(offer.original_price) if offer.original_price is not None else None,
        conditional_price=cond,
        condition_type=offer.condition_type,
        condition_min_qty=offer.condition_min_qty,
        condition_label=offer.condition_label,
        unit_price_value=float(offer.unit_price_value) if offer.unit_price_value is not None else None,
        unit_price_basis=offer.unit_price_basis,
        valid_from=offer.valid_from,
        valid_until=offer.valid_until,
        is_active_today=offer.valid_from <= ref_date <= offer.valid_until,
        historical_avg_price=round(hist_avg, 2) if hist_avg else None,
        savings_vs_avg_pct=savings_pct,
        flyer_image_url=_build_image_url(offer.flyer_page_id, page_map),
    )


@router.get("/supermarkets", response_model=list[SupermarketOut])
def list_supermarkets(db: Session = Depends(get_db)) -> list[Supermarket]:
    return db.query(Supermarket).filter(Supermarket.is_active.is_(True)).order_by(Supermarket.name).all()


@router.get("/offers", response_model=list[OfferOut])
def list_offers(
    q: str | None = Query(default=None, description="Busca por nome ou marca"),
    category: str | None = Query(default=None),
    supermarket_id: int | None = Query(default=None),
    only_active: bool = Query(default=True),
    reference_date: date | None = Query(default=None),
    sort: str = Query(default="best_savings", pattern="^(best_savings|lowest_price|lowest_unit_price|recent)$"),
    limit: int = Query(default=120, ge=1, le=300),
    db: Session = Depends(get_db),
) -> list[OfferOut]:
    ref_date = reference_date or date.today()
    query = (
        db.query(Offer)
        .options(joinedload(Offer.supermarket))
        .filter(Offer.review_status == "approved")
    )

    if only_active:
        query = query.filter(Offer.valid_from <= ref_date, Offer.valid_until >= ref_date)
    if category:
        query = query.filter(Offer.category == category)
    if supermarket_id:
        query = query.filter(Offer.supermarket_id == supermarket_id)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter(
            (Offer.normalized_name.ilike(pattern))
            | (Offer.raw_title.ilike(pattern))
            | (Offer.brand.ilike(pattern))
        )

    offers = query.order_by(Offer.valid_until.desc(), Offer.regular_price.asc()).limit(limit).all()

    product_ids = list({o.product_id for o in offers if o.product_id is not None})
    avg_by_product: dict[int, float] = {}
    if product_ids:
        rows = (
            db.query(Offer.product_id, func.avg(Offer.regular_price))
            .filter(Offer.product_id.in_(product_ids), Offer.review_status == "approved")
            .group_by(Offer.product_id)
            .all()
        )
        avg_by_product = {pid: float(avg_val) for pid, avg_val in rows if pid is not None and avg_val is not None}

    page_ids = [o.flyer_page_id for o in offers if o.flyer_page_id is not None]
    page_map: dict[int, FlyerPage] = {}
    if page_ids:
        page_map = {p.id: p for p in db.query(FlyerPage).filter(FlyerPage.id.in_(page_ids)).all()}

    out = [_offer_to_out(o, ref_date, avg_by_product, page_map) for o in offers]

    if sort == "lowest_price":
        out.sort(key=lambda x: min(x.regular_price, x.conditional_price or x.regular_price))
    elif sort == "lowest_unit_price":
        out.sort(key=lambda x: (x.unit_price_value is None, x.unit_price_value or 999999))
    elif sort == "best_savings":
        out.sort(key=lambda x: -(x.savings_vs_avg_pct or -999.0))

    return out


@router.get("/products", response_model=list[ProductSummaryOut])
def list_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    reference_date: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
) -> list[ProductSummaryOut]:
    ref_date = reference_date or date.today()
    query = db.query(Product)
    if category:
        query = query.filter(Product.category == category)
    if q:
        pattern = f"%{q.strip()}%"
        query = query.filter((Product.canonical_name.ilike(pattern)) | (Product.brand.ilike(pattern)))

    products = query.order_by(Product.canonical_name.asc()).limit(limit).all()
    if not products:
        return []

    prod_ids = [p.id for p in products]
    all_offers = (
        db.query(Offer)
        .options(joinedload(Offer.supermarket))
        .filter(Offer.product_id.in_(prod_ids), Offer.review_status == "approved")
        .all()
    )

    offers_by_prod: dict[int, list[Offer]] = {}
    for o in all_offers:
        if o.product_id is not None:
            offers_by_prod.setdefault(o.product_id, []).append(o)

    summaries: list[ProductSummaryOut] = []
    for p in products:
        p_offers = offers_by_prod.get(p.id, [])
        all_eff_prices = [
            min(float(o.regular_price), float(o.conditional_price))
            if o.conditional_price is not None
            else float(o.regular_price)
            for o in p_offers
        ]
        active = [o for o in p_offers if o.valid_from <= ref_date <= o.valid_until]

        best_active_price: float | None = None
        best_active_market: str | None = None
        for o in active:
            eff = (
                min(float(o.regular_price), float(o.conditional_price))
                if o.conditional_price is not None
                else float(o.regular_price)
            )
            if best_active_price is None or eff < best_active_price:
                best_active_price = round(eff, 2)
                best_active_market = o.supermarket.name

        summaries.append(
            ProductSummaryOut(
                id=p.id,
                canonical_name=p.canonical_name,
                brand=p.brand,
                category=p.category,
                display_unit=p.display_unit,
                best_current_price=best_active_price,
                best_current_supermarket=best_active_market,
                historical_avg_price=round(sum(all_eff_prices) / len(all_eff_prices), 2) if all_eff_prices else None,
                historical_min_price=round(min(all_eff_prices), 2) if all_eff_prices else None,
                offers_count=len(p_offers),
            )
        )

    return summaries


@router.get("/products/{product_id}/history", response_model=ProductHistoryOut)
def get_product_history(
    product_id: int,
    reference_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ProductHistoryOut:
    ref_date = reference_date or date.today()
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=404, detail="Produto não encontrado")

    offers = (
        db.query(Offer)
        .options(joinedload(Offer.supermarket))
        .filter(Offer.product_id == product_id, Offer.review_status == "approved")
        .order_by(Offer.valid_from.asc(), Offer.regular_price.asc())
        .all()
    )

    eff_prices = [
        min(float(o.regular_price), float(o.conditional_price))
        if o.conditional_price is not None
        else float(o.regular_price)
        for o in offers
    ]
    hist_avg = round(sum(eff_prices) / len(eff_prices), 2) if eff_prices else None
    hist_min = round(min(eff_prices), 2) if eff_prices else None
    hist_max = round(max(eff_prices), 2) if eff_prices else None

    active_offers_orm = [o for o in offers if o.valid_from <= ref_date <= o.valid_until]
    page_ids = [o.flyer_page_id for o in active_offers_orm if o.flyer_page_id is not None]
    page_map = {p.id: p for p in db.query(FlyerPage).filter(FlyerPage.id.in_(page_ids)).all()} if page_ids else {}

    avg_map = {product.id: hist_avg} if hist_avg is not None else {}
    current_offers = [_offer_to_out(o, ref_date, avg_map, page_map) for o in active_offers_orm]
    current_offers.sort(key=lambda x: min(x.regular_price, x.conditional_price or x.regular_price))

    best_current_price: float | None = None
    best_current_market: str | None = None
    if current_offers:
        top = current_offers[0]
        best_current_price = min(top.regular_price, top.conditional_price or top.regular_price)
        best_current_market = top.supermarket_name

    timeline = [
        PricePointOut(
            date=o.valid_from,
            supermarket_id=o.supermarket_id,
            supermarket_name=o.supermarket.name,
            regular_price=float(o.regular_price),
            conditional_price=float(o.conditional_price) if o.conditional_price is not None else None,
            effective_best_price=min(float(o.regular_price), float(o.conditional_price))
            if o.conditional_price is not None
            else float(o.regular_price),
            unit_price_value=float(o.unit_price_value) if o.unit_price_value is not None else None,
            unit_price_basis=o.unit_price_basis,
        )
        for o in offers
    ]

    return ProductHistoryOut(
        product=ProductSummaryOut(
            id=product.id,
            canonical_name=product.canonical_name,
            brand=product.brand,
            category=product.category,
            display_unit=product.display_unit,
            best_current_price=best_current_price,
            best_current_supermarket=best_current_market,
            historical_avg_price=hist_avg,
            historical_min_price=hist_min,
            offers_count=len(offers),
        ),
        historical_avg_price=hist_avg,
        historical_min_price=hist_min,
        historical_max_price=hist_max,
        current_offers=current_offers,
        price_timeline=timeline,
    )


@router.post("/basket/optimize", response_model=BasketOptimizeResponse)
def optimize_shopping_basket(
    payload: BasketOptimizeRequest,
    db: Session = Depends(get_db),
) -> BasketOptimizeResponse:
    if not payload.items:
        raise HTTPException(status_code=400, detail="Envie pelo menos um produto na lista.")
    return optimize_basket(db, payload)


def _maybe_crop_image(raw_bytes: bytes, media_type: str, crop: str | None) -> tuple[bytes, str]:
    if not crop:
        return raw_bytes, media_type
    try:
        parts = [int(x.strip()) for x in crop.split(",")]
        if len(parts) != 4:
            return raw_bytes, media_type
        ymin, xmin, ymax, xmax = parts
        if not (0 <= ymin < ymax <= 1000 and 0 <= xmin < xmax <= 1000):
            return raw_bytes, media_type

        from io import BytesIO

        from PIL import Image

        with Image.open(BytesIO(raw_bytes)) as img:
            w, h = img.size
            pad = 25  # 2.5% padding so prices/labels aren't clipped
            left = max(0, int((max(0, xmin - pad) / 1000.0) * w))
            top = max(0, int((max(0, ymin - pad) / 1000.0) * h))
            right = min(w, int((min(1000, xmax + pad) / 1000.0) * w))
            bottom = min(h, int((min(1000, ymax + pad) / 1000.0) * h))
            if right <= left or bottom <= top:
                return raw_bytes, media_type
            cropped = img.crop((left, top, right, bottom)).convert("RGB")
            out = BytesIO()
            cropped.save(out, format="JPEG", quality=85, optimize=True)
            return out.getvalue(), "image/jpeg"
    except Exception:
        return raw_bytes, media_type


@router.get("/flyers/images/{file_path:path}")
def get_flyer_image(
    file_path: str,
    crop: str | None = Query(default=None, description="Optional ymin,xmin,ymax,xmax (0-1000) crop"),
    db: Session = Depends(get_db),
):
    from fastapi.responses import Response

    settings = get_settings()
    base_dir = Path(settings.STORAGE_DIR).resolve()
    target = (base_dir / file_path).resolve()
    if str(target).startswith(str(base_dir)) and target.is_file():
        if not crop:
            return FileResponse(target)
        raw = target.read_bytes()
        media = "image/png" if target.suffix.lower() == ".png" else "image/jpeg"
        content, out_media = _maybe_crop_image(raw, media, crop)
        return Response(
            content=content,
            media_type=out_media,
            headers={"Cache-Control": "public, max-age=86400"},
        )

    page = db.query(FlyerPage).filter(FlyerPage.image_path == file_path).first()
    if page is not None and page.image_data:
        content, out_media = _maybe_crop_image(
            page.image_data, page.mime_type or "image/jpeg", crop
        )
        return Response(
            content=content,
            media_type=out_media,
            headers={"Cache-Control": "public, max-age=86400"},
        )
    raise HTTPException(status_code=404, detail="Imagem do tabloide não encontrada")
