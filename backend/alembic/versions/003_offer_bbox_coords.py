"""Add bounding box coordinates to offers for individual product card crops.

Revision ID: 003_offer_bbox_coords
Revises: 002_flyer_page_image_data
Create Date: 2026-12-10
"""

from alembic import op
import sqlalchemy as sa

revision = "003_offer_bbox_coords"
down_revision = "002_flyer_page_image_data"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("offers", sa.Column("bbox_ymin", sa.Integer(), nullable=True))
    op.add_column("offers", sa.Column("bbox_xmin", sa.Integer(), nullable=True))
    op.add_column("offers", sa.Column("bbox_ymax", sa.Integer(), nullable=True))
    op.add_column("offers", sa.Column("bbox_xmax", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("offers", "bbox_xmax")
    op.drop_column("offers", "bbox_ymax")
    op.drop_column("offers", "bbox_xmin")
    op.drop_column("offers", "bbox_ymin")
