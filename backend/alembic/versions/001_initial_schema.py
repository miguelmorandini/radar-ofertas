"""Initial schema with pgvector and pg_trgm support.

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "supermarkets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("instagram_handle", sa.String(120), nullable=True),
        sa.Column("facebook_page", sa.String(200), nullable=True),
        sa.Column("website_url", sa.String(300), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "flyers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("supermarket_id", sa.Integer(), sa.ForeignKey("supermarkets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_post_id", sa.String(160), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("raw_extraction_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("supermarket_id", "source_post_id", name="uq_flyer_market_post"),
    )

    op.create_table(
        "flyer_pages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("flyer_id", sa.Integer(), sa.ForeignKey("flyers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("image_path", sa.String(500), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("canonical_name", sa.String(200), nullable=False),
        sa.Column("brand", sa.String(120), nullable=True),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("base_quantity", sa.Float(), nullable=True),
        sa.Column("base_unit", sa.String(20), nullable=False),
        sa.Column("display_unit", sa.String(40), nullable=False),
        sa.Column("embedding", Vector(768) if is_pg else sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "offers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("flyer_id", sa.Integer(), sa.ForeignKey("flyers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("flyer_page_id", sa.Integer(), sa.ForeignKey("flyer_pages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("supermarket_id", sa.Integer(), sa.ForeignKey("supermarkets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="SET NULL"), nullable=True),
        sa.Column("candidate_product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="SET NULL"), nullable=True),
        sa.Column("raw_title", sa.String(260), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("brand", sa.String(120), nullable=True),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("package_quantity", sa.Float(), nullable=True),
        sa.Column("package_unit", sa.String(20), nullable=False),
        sa.Column("pack_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("regular_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("original_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("conditional_price", sa.Numeric(10, 2), nullable=True),
        sa.Column("condition_type", sa.String(40), nullable=True),
        sa.Column("condition_min_qty", sa.Integer(), nullable=True),
        sa.Column("condition_label", sa.String(140), nullable=True),
        sa.Column("unit_price_value", sa.Numeric(10, 4), nullable=True),
        sa.Column("unit_price_basis", sa.String(16), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=False),
        sa.Column("extraction_confidence", sa.Float(), nullable=False),
        sa.Column("match_confidence", sa.Float(), nullable=False),
        sa.Column("match_method", sa.String(40), nullable=False),
        sa.Column("review_status", sa.String(30), nullable=False),
        sa.Column("review_reason", sa.String(260), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("trigger_type", sa.String(40), nullable=False),
        sa.Column("adapter_name", sa.String(60), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("posts_scanned", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("flyers_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("offers_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("items_flagged_review", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_index("ix_offers_valid_window", "offers", ["valid_from", "valid_until", "review_status"])
    op.create_index("ix_offers_product_id", "offers", ["product_id"])


def downgrade() -> None:
    op.drop_index("ix_offers_product_id", table_name="offers")
    op.drop_index("ix_offers_valid_window", table_name="offers")
    op.drop_table("pipeline_runs")
    op.drop_table("offers")
    op.drop_table("products")
    op.drop_table("flyer_pages")
    op.drop_table("flyers")
    op.drop_table("supermarkets")
