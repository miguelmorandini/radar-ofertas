import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.core.database import Base


class EmbeddingType(TypeDecorator[list[float] | None]):
    """Uses pgvector VECTOR(768) on PostgreSQL and JSON on SQLite for fast local tests."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(768))
        return dialect.type_descriptor(Text())

    def process_bind_param(self, value: list[float] | None, dialect: Any) -> Any:
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        return json.dumps(value)

    def process_result_value(self, value: Any, dialect: Any) -> list[float] | None:
        if value is None:
            return None
        if isinstance(value, str):
            return json.loads(value)
        return list(value)


def utc_now() -> datetime:
    return datetime.now(UTC)


class Supermarket(Base):
    __tablename__ = "supermarkets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(120), default="Matão - SP", nullable=False)
    instagram_handle: Mapped[str | None] = mapped_column(String(120), nullable=True)
    facebook_page: Mapped[str | None] = mapped_column(String(200), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    flyers: Mapped[list["Flyer"]] = relationship(back_populates="supermarket", cascade="all, delete-orphan")
    offers: Mapped[list["Offer"]] = relationship(back_populates="supermarket", cascade="all, delete-orphan")


class Flyer(Base):
    __tablename__ = "flyers"
    __table_args__ = (
        UniqueConstraint("supermarket_id", "source_post_id", name="uq_flyer_market_post"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    supermarket_id: Mapped[int] = mapped_column(ForeignKey("supermarkets.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)  # apify_ig, manual_upload, seed
    source_post_id: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="processed", nullable=False)
    raw_extraction_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    supermarket: Mapped["Supermarket"] = relationship(back_populates="flyers")
    pages: Mapped[list["FlyerPage"]] = relationship(back_populates="flyer", cascade="all, delete-orphan")
    offers: Mapped[list["Offer"]] = relationship(back_populates="flyer", cascade="all, delete-orphan")


class FlyerPage(Base):
    __tablename__ = "flyer_pages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    flyer_id: Mapped[int] = mapped_column(ForeignKey("flyers.id", ondelete="CASCADE"), index=True)
    page_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    mime_type: Mapped[str] = mapped_column(String(40), default="image/jpeg", nullable=False)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    flyer: Mapped["Flyer"] = relationship(back_populates="pages")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    canonical_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(60), default="mercearia", nullable=False, index=True)
    base_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)  # in g, ml, or un
    base_unit: Mapped[str] = mapped_column(String(20), default="un", nullable=False)  # g, ml, un
    display_unit: Mapped[str] = mapped_column(String(40), default="un", nullable=False)  # "5 kg", "350 ml"
    embedding: Mapped[list[float] | None] = mapped_column(EmbeddingType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    offers: Mapped[list["Offer"]] = relationship(
        back_populates="product",
        foreign_keys="Offer.product_id",
    )


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    flyer_id: Mapped[int] = mapped_column(ForeignKey("flyers.id", ondelete="CASCADE"), index=True)
    flyer_page_id: Mapped[int | None] = mapped_column(ForeignKey("flyer_pages.id", ondelete="SET NULL"), nullable=True)
    supermarket_id: Mapped[int] = mapped_column(ForeignKey("supermarkets.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), index=True, nullable=True)
    candidate_product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True)

    raw_title: Mapped[str] = mapped_column(String(260), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str] = mapped_column(String(60), default="mercearia", nullable=False, index=True)

    package_quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    package_unit: Mapped[str] = mapped_column(String(20), default="un", nullable=False)
    pack_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    regular_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    conditional_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    condition_type: Mapped[str | None] = mapped_column(String(40), nullable=True)  # club, wholesale_min_qty, combo
    condition_min_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    condition_label: Mapped[str | None] = mapped_column(String(140), nullable=True)

    unit_price_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    unit_price_basis: Mapped[str | None] = mapped_column(String(16), nullable=True)  # kg, l, un, 100g

    valid_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    bbox_ymin: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_xmin: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_ymax: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bbox_xmax: Mapped[int | None] = mapped_column(Integer, nullable=True)

    extraction_confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    match_confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    match_method: Mapped[str] = mapped_column(String(40), default="exact", nullable=False)
    review_status: Mapped[str] = mapped_column(String(30), default="approved", nullable=False, index=True)
    review_reason: Mapped[str | None] = mapped_column(String(260), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    flyer: Mapped["Flyer"] = relationship(back_populates="offers")
    supermarket: Mapped["Supermarket"] = relationship(back_populates="offers")
    product: Mapped["Product | None"] = relationship(
        back_populates="offers",
        foreign_keys=[product_id],
    )


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trigger_type: Mapped[str] = mapped_column(String(40), nullable=False)  # cron, manual, upload
    adapter_name: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="running", nullable=False)
    posts_scanned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flyers_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    offers_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    items_flagged_review: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
