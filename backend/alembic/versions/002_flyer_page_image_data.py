"""Add persistent image_data and mime_type columns to flyer_pages.

Revision ID: 002_flyer_page_image_data
Revises: 001_initial_schema
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa

revision = "002_flyer_page_image_data"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("flyer_pages", sa.Column("image_data", sa.LargeBinary(), nullable=True))
    op.add_column(
        "flyer_pages",
        sa.Column("mime_type", sa.String(40), nullable=False, server_default="image/jpeg"),
    )


def downgrade() -> None:
    op.drop_column("flyer_pages", "mime_type")
    op.drop_column("flyer_pages", "image_data")
