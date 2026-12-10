import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.domain import Flyer, FlyerPage, Offer, PipelineRun, Supermarket
from app.schemas.extraction import FlyerBatchExtraction
from app.services.extraction.gemini_extractor import GeminiFlyerExtractor
from app.services.extraction.unit_pricing import normalize_offer_prices
from app.services.ingestion.apify_adapter import ApifyInstagramAdapter
from app.services.ingestion.base import IngestionAdapter, IngestionPost
from app.services.ingestion.storage import FlyerImageStorage, compress_image_for_db
from app.services.matching.product_matcher import ProductMatcher


class FlyerPipelineService:
    """Orchestrates flyer ingestion -> image storage -> Gemini Vision extraction -> matching -> DB persistence."""

    def __init__(
        self,
        extractor: GeminiFlyerExtractor | None = None,
        storage: FlyerImageStorage | None = None,
        matcher: ProductMatcher | None = None,
    ) -> None:
        self.extractor = extractor or GeminiFlyerExtractor()
        self.storage = storage or FlyerImageStorage()
        self.matcher = matcher or ProductMatcher()

    def create_run(
        self,
        db: Session,
        trigger_type: str = "manual",
        adapter_name: str = "apify_instagram",
    ) -> PipelineRun:
        run = PipelineRun(
            trigger_type=trigger_type,
            adapter_name=adapter_name,
            status="running",
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    async def execute_existing_run(
        self,
        db: Session,
        run_id: int,
        adapter: IngestionAdapter | None = None,
        posts_per_market: int = 3,
    ) -> PipelineRun:
        active_adapter = adapter or ApifyInstagramAdapter()
        run = db.query(PipelineRun).filter(PipelineRun.id == run_id).first()
        if run is None:
            raise ValueError(f"PipelineRun {run_id} não encontrado")

        errors: list[str] = []
        markets = db.query(Supermarket).filter(Supermarket.is_active.is_(True)).all()

        async def _fetch_market(market: Supermarket) -> tuple[Supermarket, list[IngestionPost] | Exception]:
            try:
                posts = await active_adapter.fetch_recent_posts(
                    supermarket_id=market.id,
                    supermarket_name=market.name,
                    instagram_handle=market.instagram_handle,
                    facebook_page=market.facebook_page,
                    website_url=market.website_url,
                    limit=posts_per_market,
                )
                return market, posts
            except Exception as exc:
                return market, exc

        fetched = await asyncio.gather(*(_fetch_market(m) for m in markets))

        for market, posts_or_err in fetched:
            if isinstance(posts_or_err, Exception):
                errors.append(f"{market.name}: {posts_or_err}")
                continue

            run.posts_scanned += len(posts_or_err)
            db.commit()

            for post in posts_or_err:
                try:
                    processed, extracted, flagged = await self.process_post(db, market, post)
                    if processed:
                        run.flyers_processed += 1
                    run.offers_extracted += extracted
                    run.items_flagged_review += flagged
                    db.commit()
                except Exception as post_exc:
                    db.rollback()
                    errors.append(f"{market.name} ({post.source_post_id}): {post_exc}")

        run.finished_at = datetime.now(UTC)
        if errors and run.flyers_processed == 0:
            run.status = "failed"
        elif errors:
            run.status = "partial"
        else:
            run.status = "completed"
        run.error_summary = "\n".join(errors) if errors else None
        db.commit()
        db.refresh(run)
        return run

    async def run_for_all_supermarkets(
        self,
        db: Session,
        trigger_type: str = "manual",
        adapter: IngestionAdapter | None = None,
        posts_per_market: int = 3,
    ) -> PipelineRun:
        active_adapter = adapter or ApifyInstagramAdapter()
        run = self.create_run(
            db=db,
            trigger_type=trigger_type,
            adapter_name=active_adapter.adapter_name,
        )
        return await self.execute_existing_run(
            db=db,
            run_id=run.id,
            adapter=active_adapter,
            posts_per_market=posts_per_market,
        )

    async def process_post(
        self,
        db: Session,
        market: Supermarket,
        post: IngestionPost,
    ) -> tuple[bool, int, int]:
        # Deduplicate already-ingested posts, but backfill missing image_data if container restarted earlier
        existing = (
            db.query(Flyer)
            .filter(
                Flyer.supermarket_id == market.id,
                Flyer.source_post_id == post.source_post_id,
            )
            .first()
        )
        if existing is not None:
            missing_pages = (
                db.query(FlyerPage)
                .filter(FlyerPage.flyer_id == existing.id, FlyerPage.image_data.is_(None))
                .all()
            )
            if missing_pages:
                img_by_page = {img.page_number: img for img in post.images}
                for mp in missing_pages:
                    src_img = img_by_page.get(mp.page_number)
                    if src_img:
                        try:
                            raw = await self.storage.download_bytes(
                                image_bytes=src_img.image_bytes,
                                image_url=src_img.image_url,
                            )
                            comp, mime = compress_image_for_db(raw)
                            mp.image_data = comp
                            mp.mime_type = mime
                        except Exception:
                            pass
                db.commit()
            return False, 0, 0

        settings = get_settings()
        saved_pages: list[tuple[int, str, bytes, str, int | None, int | None]] = []
        for img in post.images:
            rel_path, raw_bytes, width, height = await self.storage.save_image(
                supermarket_slug=market.slug,
                image_bytes=img.image_bytes,
                image_url=img.image_url,
            )
            saved_pages.append(
                (img.page_number, rel_path, raw_bytes, img.mime_type, width, height)
            )

        post_date = (post.posted_at or datetime.now(UTC)).date()
        # Run blocking Gemini Vision extraction off the asyncio event loop
        extraction: FlyerBatchExtraction = await asyncio.to_thread(
            self.extractor.extract_flyer_batch,
            [(p[0], p[2], p[3]) for p in saved_pages],
            market.name,
            post.caption,
            post_date,
        )

        flyer_valid_from = extraction.flyer_valid_from or post_date
        flyer_valid_until = extraction.flyer_valid_until or (
            flyer_valid_from + timedelta(days=settings.DEFAULT_FLYER_VALIDITY_DAYS)
        )

        flyer = Flyer(
            supermarket_id=market.id,
            source_type=post.source_type,
            source_post_id=post.source_post_id,
            source_url=post.source_url,
            caption=post.caption,
            posted_at=post.posted_at or datetime.now(UTC),
            valid_from=flyer_valid_from,
            valid_until=flyer_valid_until,
            status="processed" if extraction.is_flyer else "skipped_not_flyer",
            raw_extraction_json=extraction.model_dump(mode="json"),
        )
        db.add(flyer)
        db.flush()

        page_id_by_num: dict[int, int] = {}
        for page_num, rel_path, raw_bytes, _, width, height in saved_pages:
            comp_bytes, comp_mime = compress_image_for_db(raw_bytes)
            page_row = FlyerPage(
                flyer_id=flyer.id,
                page_number=page_num,
                image_path=rel_path,
                image_data=comp_bytes,
                mime_type=comp_mime,
                width=width,
                height=height,
            )
            db.add(page_row)
            db.flush()
            page_id_by_num[page_num] = page_row.id

        if not extraction.is_flyer:
            db.commit()
            return False, 0, 0

        # Batch embed all extracted offers for this flyer in one API call
        embed_inputs = [
            f"{item.normalized_name} {item.brand or ''} {item.package_quantity or ''} {item.package_unit}"
            for item in extraction.offers
        ]
        embeddings: list[list[float] | None]
        try:
            embeddings = await asyncio.to_thread(self.extractor.embed_texts_batch, embed_inputs)
        except Exception:
            embeddings = [None for _ in extraction.offers]

        extracted_count = 0
        flagged_count = 0
        for item, embedding in zip(extraction.offers, embeddings, strict=False):
            eff_reg, eff_cond, unit_val, unit_basis = normalize_offer_prices(
                regular_price=item.regular_price,
                conditional_price=item.conditional_price,
                package_quantity=item.package_quantity,
                package_unit=item.package_unit,
                pack_count=item.pack_count,
                condition_min_qty=item.condition_min_qty,
                regular_price_is_pack_total=item.regular_price_is_pack_total,
                conditional_price_is_bundle_total=item.conditional_price_is_bundle_total,
            )

            match = self.matcher.match_or_create(db=db, offer=item, offer_embedding=embedding)

            item_valid_from = item.valid_from or flyer_valid_from
            item_valid_until = item.valid_until or flyer_valid_until
            item_valid_until = max(item_valid_until, item_valid_from)

            offer_row = Offer(
                flyer_id=flyer.id,
                flyer_page_id=page_id_by_num.get(item.page_number) or next(iter(page_id_by_num.values()), None),
                supermarket_id=market.id,
                product_id=match.product.id if match.product else None,
                candidate_product_id=match.candidate_product.id if match.candidate_product else None,
                raw_title=item.raw_title,
                normalized_name=item.normalized_name,
                brand=item.brand,
                category=item.category,
                package_quantity=item.package_quantity,
                package_unit=item.package_unit,
                pack_count=item.pack_count,
                regular_price=eff_reg,
                original_price=item.original_price,
                conditional_price=eff_cond,
                condition_type=item.condition_type,
                condition_min_qty=item.condition_min_qty,
                condition_label=item.condition_label,
                unit_price_value=unit_val,
                unit_price_basis=unit_basis,
                valid_from=item_valid_from,
                valid_until=item_valid_until,
                bbox_ymin=item.bbox_ymin if (item.bbox_ymin is not None and 0 <= item.bbox_ymin <= 1000) else None,
                bbox_xmin=item.bbox_xmin if (item.bbox_xmin is not None and 0 <= item.bbox_xmin <= 1000) else None,
                bbox_ymax=item.bbox_ymax if (item.bbox_ymax is not None and 0 <= item.bbox_ymax <= 1000) else None,
                bbox_xmax=item.bbox_xmax if (item.bbox_xmax is not None and 0 <= item.bbox_xmax <= 1000) else None,
                extraction_confidence=item.confidence,
                match_confidence=match.confidence,
                match_method=match.method,
                review_status=match.review_status,
                review_reason=match.review_reason,
            )
            db.add(offer_row)
            extracted_count += 1
            if match.review_status == "pending_review":
                flagged_count += 1

        db.commit()
        return True, extracted_count, flagged_count
