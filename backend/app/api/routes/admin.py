import asyncio
import re
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import SessionLocal, get_db
from app.core.security import (
    create_access_token,
    require_admin,
    require_pipeline_key,
    verify_admin_credentials,
)
from app.models.domain import FlyerPage, Offer, PipelineRun, Product, Supermarket
from app.schemas.api import (
    AdminLoginRequest,
    AdminTokenResponse,
    PipelineRunOut,
    ReviewDecisionRequest,
    ReviewQueueItemOut,
    SupermarketCreate,
    SupermarketOut,
)
from app.services.extraction.unit_pricing import format_display_unit, to_base_quantity
from app.services.ingestion.base import IngestionImage, IngestionPost
from app.services.pipeline import FlyerPipelineService

router = APIRouter(prefix="/admin", tags=["admin"])


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "mercado"


@router.post("/login", response_model=AdminTokenResponse)
def admin_login(payload: AdminLoginRequest) -> AdminTokenResponse:
    if not verify_admin_credentials(payload.username, payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha inválidos",
        )
    token = create_access_token(payload.username)
    return AdminTokenResponse(access_token=token)


@router.get("/supermarkets", response_model=list[SupermarketOut])
def admin_list_supermarkets(
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[Supermarket]:
    return db.query(Supermarket).order_by(Supermarket.name.asc()).all()


@router.post("/supermarkets", response_model=SupermarketOut, status_code=201)
def admin_create_supermarket(
    payload: SupermarketCreate,
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Supermarket:
    slug = _slugify(payload.name)
    if db.query(Supermarket).filter(Supermarket.slug == slug).first():
        raise HTTPException(status_code=409, detail="Supermercado já cadastrado")

    market = Supermarket(
        name=payload.name.strip(),
        slug=slug,
        city=payload.city.strip(),
        instagram_handle=payload.instagram_handle,
        facebook_page=payload.facebook_page,
        website_url=payload.website_url,
        is_active=True,
    )
    db.add(market)
    db.commit()
    db.refresh(market)
    return market


@router.get("/review-queue", response_model=list[ReviewQueueItemOut])
def list_review_queue(
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[ReviewQueueItemOut]:
    offers = (
        db.query(Offer)
        .options(joinedload(Offer.supermarket))
        .filter(Offer.review_status == "pending_review")
        .order_by(Offer.created_at.desc())
        .all()
    )

    candidate_ids = list({o.candidate_product_id for o in offers if o.candidate_product_id is not None})
    candidate_map = (
        {p.id: p for p in db.query(Product).filter(Product.id.in_(candidate_ids)).all()}
        if candidate_ids
        else {}
    )

    # Fetch most recent approved offer (preferring one with a flyer page image) for each candidate product
    cand_ref_offer: dict[int, Offer] = {}
    if candidate_ids:
        ref_offers = (
            db.query(Offer)
            .options(joinedload(Offer.supermarket))
            .filter(Offer.product_id.in_(candidate_ids), Offer.review_status == "approved")
            .order_by(Offer.flyer_page_id.isnot(None).desc(), Offer.created_at.desc())
            .all()
        )
        for ro in ref_offers:
            if ro.product_id is not None and ro.product_id not in cand_ref_offer:
                cand_ref_offer[ro.product_id] = ro

    page_ids = list(
        {
            pid
            for pid in [
                *[o.flyer_page_id for o in offers],
                *[ro.flyer_page_id for ro in cand_ref_offer.values()],
            ]
            if pid is not None
        }
    )
    page_map = (
        {p.id: p for p in db.query(FlyerPage).filter(FlyerPage.id.in_(page_ids)).all()}
        if page_ids
        else {}
    )

    def _format_offer_img(page_obj: FlyerPage | None, offer_obj: Offer | None) -> str | None:
        if page_obj is None:
            return None
        base = f"/api/v1/flyers/images/{page_obj.image_path}"
        if (
            offer_obj is not None
            and offer_obj.bbox_ymin is not None
            and offer_obj.bbox_xmin is not None
            and offer_obj.bbox_ymax is not None
            and offer_obj.bbox_xmax is not None
            and 0 <= offer_obj.bbox_ymin < offer_obj.bbox_ymax <= 1000
            and 0 <= offer_obj.bbox_xmin < offer_obj.bbox_xmax <= 1000
        ):
            return f"{base}?crop={offer_obj.bbox_ymin},{offer_obj.bbox_xmin},{offer_obj.bbox_ymax},{offer_obj.bbox_xmax}"
        return base

    result: list[ReviewQueueItemOut] = []
    for o in offers:
        cand = candidate_map.get(o.candidate_product_id) if o.candidate_product_id else None
        cand_offer = cand_ref_offer.get(cand.id) if cand else None
        page = page_map.get(o.flyer_page_id) if o.flyer_page_id else None
        cand_page = page_map.get(cand_offer.flyer_page_id) if (cand_offer and cand_offer.flyer_page_id) else None
        result.append(
            ReviewQueueItemOut(
                offer_id=o.id,
                supermarket_name=o.supermarket.name,
                raw_title=o.raw_title,
                normalized_name=o.normalized_name,
                brand=o.brand,
                category=o.category,
                package_quantity=o.package_quantity,
                package_unit=o.package_unit,
                regular_price=float(o.regular_price),
                conditional_price=float(o.conditional_price) if o.conditional_price is not None else None,
                extraction_confidence=o.extraction_confidence,
                match_confidence=o.match_confidence,
                match_method=o.match_method,
                review_reason=o.review_reason,
                suggested_product_id=cand.id if cand else None,
                suggested_product_name=f"{cand.canonical_name} ({cand.display_unit})" if cand else None,
                suggested_product_raw_title=cand_offer.raw_title if cand_offer else None,
                suggested_product_supermarket_name=cand_offer.supermarket.name if cand_offer else None,
                suggested_product_price=float(cand_offer.regular_price) if cand_offer else None,
                suggested_product_image_url=_format_offer_img(cand_page, cand_offer),
                flyer_image_url=_format_offer_img(page, o),
            )
        )
    return result


@router.post("/review-queue/{offer_id}/resolve")
def resolve_review_item(
    offer_id: int,
    payload: ReviewDecisionRequest,
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, str | int | None]:
    offer = db.query(Offer).filter(Offer.id == offer_id).first()
    if offer is None:
        raise HTTPException(status_code=404, detail="Oferta não encontrada")

    if payload.action == "reject":
        offer.review_status = "rejected"
        db.commit()
        return {"status": "rejected", "offer_id": offer.id, "product_id": None}

    if payload.action == "approve_suggested":
        if not offer.candidate_product_id:
            raise HTTPException(status_code=400, detail="Oferta não possui produto sugerido")
        offer.product_id = offer.candidate_product_id
        offer.match_method = "manual"
        offer.review_status = "approved"
        offer.review_reason = None
        db.commit()
        return {"status": "approved", "offer_id": offer.id, "product_id": offer.product_id}

    if payload.action == "link_product":
        if not payload.target_product_id:
            raise HTTPException(status_code=400, detail="Informe target_product_id")
        target = db.query(Product).filter(Product.id == payload.target_product_id).first()
        if not target:
            raise HTTPException(status_code=404, detail="Produto destino não encontrado")
        offer.product_id = target.id
        offer.match_method = "manual"
        offer.review_status = "approved"
        offer.review_reason = None
        db.commit()
        return {"status": "approved", "offer_id": offer.id, "product_id": target.id}

    # create_new_product
    base_qty, base_unit = to_base_quantity(offer.package_quantity, offer.package_unit)
    new_prod = Product(
        canonical_name=(payload.canonical_name or offer.normalized_name).strip(),
        brand=payload.brand if payload.brand is not None else offer.brand,
        category=payload.category or offer.category,
        base_quantity=base_qty,
        base_unit=base_unit,
        display_unit=format_display_unit(base_qty, base_unit),
    )
    db.add(new_prod)
    db.flush()
    offer.product_id = new_prod.id
    offer.match_method = "manual"
    offer.review_status = "approved"
    offer.review_reason = None
    db.commit()
    return {"status": "approved", "offer_id": offer.id, "product_id": new_prod.id}


@router.post("/flyers/upload", response_model=PipelineRunOut)
async def upload_flyer_manual(
    supermarket_id: int = Form(...),
    caption: str | None = Form(default=None),
    files: list[UploadFile] = File(...),
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PipelineRun:
    market = db.query(Supermarket).filter(Supermarket.id == supermarket_id).first()
    if market is None:
        raise HTTPException(status_code=404, detail="Supermercado não encontrado")

    run = PipelineRun(
        trigger_type="upload",
        adapter_name="manual_upload",
        status="running",
        posts_scanned=1,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        images: list[IngestionImage] = []
        for idx, file in enumerate(files):
            raw = await file.read()
            images.append(
                IngestionImage(
                    page_number=idx + 1,
                    image_bytes=raw,
                    mime_type=file.content_type or "image/jpeg",
                )
            )
        post = IngestionPost(
            supermarket_id=market.id,
            supermarket_name=market.name,
            source_type="manual_upload",
            source_post_id=f"manual_{int(datetime.now(UTC).timestamp())}",
            caption=caption,
            posted_at=datetime.now(UTC),
            images=images,
        )
        service = FlyerPipelineService()
        processed, extracted, flagged = await service.process_post(db, market, post)
        run.flyers_processed = 1 if processed else 0
        run.offers_extracted = extracted
        run.items_flagged_review = flagged
        run.status = "completed"
    except Exception as exc:
        run.status = "failed"
        run.error_summary = str(exc)

    run.finished_at = datetime.now(UTC)
    db.commit()
    db.refresh(run)
    return run


_background_tasks: set[asyncio.Task[None]] = set()


async def _run_pipeline_background(run_id: int) -> None:
    service = FlyerPipelineService()
    with SessionLocal() as bg_db:
        try:
            await service.execute_existing_run(db=bg_db, run_id=run_id)
        except Exception as exc:
            bg_db.rollback()
            run = bg_db.query(PipelineRun).filter(PipelineRun.id == run_id).first()
            if run is not None:
                run.status = "failed"
                run.error_summary = str(exc)
                run.finished_at = datetime.now(UTC)
                bg_db.commit()


@router.post("/pipeline/run", response_model=PipelineRunOut)
async def trigger_pipeline_run(
    trigger_type: str = "cron",
    _: str = Depends(require_pipeline_key),
    db: Session = Depends(get_db),
) -> PipelineRun:
    service = FlyerPipelineService()
    run = service.create_run(db=db, trigger_type=trigger_type)
    task = asyncio.create_task(_run_pipeline_background(run.id))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)
    return run


@router.get("/pipeline/runs", response_model=list[PipelineRunOut])
def list_pipeline_runs(
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[PipelineRun]:
    return db.query(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(20).all()


@router.post("/maintenance/clear-demo")
def clear_demo_data(
    scope: str = "synthetic_history",
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """
    Removes synthetic demo data so the catalog reflects only real flyers.
    - synthetic_history: deletes flyers/offers with source_type='seed' and orphan products.
    - all_offers: clears all flyers, offers, products, and pipeline runs while keeping supermarkets.
    """
    from app.models.domain import Flyer

    if scope not in ("synthetic_history", "all_offers"):
        raise HTTPException(status_code=400, detail="Escopo inválido (use synthetic_history ou all_offers)")

    if scope == "all_offers":
        deleted_offers = db.query(Offer).delete(synchronize_session=False)
        deleted_pages = db.query(FlyerPage).delete(synchronize_session=False)
        deleted_flyers = db.query(Flyer).delete(synchronize_session=False)
        deleted_products = db.query(Product).delete(synchronize_session=False)
        db.query(PipelineRun).delete(synchronize_session=False)
        db.commit()
        return {
            "scope": scope,
            "deleted_offers": deleted_offers,
            "deleted_flyers": deleted_flyers + deleted_pages * 0,
            "deleted_products": deleted_products,
        }

    seed_flyer_ids = [
        fid for (fid,) in db.query(Flyer.id).filter(Flyer.source_type == "seed").all()
    ]
    deleted_offers = 0
    deleted_flyers = 0
    if seed_flyer_ids:
        deleted_offers = (
            db.query(Offer)
            .filter(Offer.flyer_id.in_(seed_flyer_ids))
            .delete(synchronize_session=False)
        )
        db.query(FlyerPage).filter(FlyerPage.flyer_id.in_(seed_flyer_ids)).delete(
            synchronize_session=False
        )
        deleted_flyers = (
            db.query(Flyer)
            .filter(Flyer.id.in_(seed_flyer_ids))
            .delete(synchronize_session=False)
        )

    # Clean up any products that no longer have offers
    db.flush()
    orphan_ids = [
        p.id
        for p in db.query(Product).all()
        if db.query(Offer.id).filter((Offer.product_id == p.id) | (Offer.candidate_product_id == p.id)).first() is None
    ]
    deleted_products = 0
    if orphan_ids:
        deleted_products = (
            db.query(Product)
            .filter(Product.id.in_(orphan_ids))
            .delete(synchronize_session=False)
        )

    db.commit()
    return {
        "scope": scope,
        "deleted_offers": deleted_offers,
        "deleted_flyers": deleted_flyers,
        "deleted_products": deleted_products,
    }
