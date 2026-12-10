from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CategoryLiteral = Literal[
    "acougue",
    "hortifruti",
    "mercearia",
    "frios_laticinios",
    "bebidas",
    "limpeza",
    "higiene",
    "padaria",
    "bazar",
    "pet",
    "outros",
]

PackageUnitLiteral = Literal["g", "kg", "ml", "l", "un", "dz", "m"]
ConditionTypeLiteral = Literal["club", "wholesale_min_qty", "combo"]


class ExtractedOffer(BaseModel):
    page_number: int = Field(default=1, description="1-based page index inside the flyer carousel")
    raw_title: str = Field(..., description="Exact item text printed on the flyer")
    normalized_name: str = Field(
        ...,
        description="Clean canonical product name without price or promo noise, e.g. 'Arroz Branco Tipo 1'",
    )
    brand: str | None = Field(default=None, description="Brand name if identifiable, e.g. 'Tio João', 'Pilão'")
    category: CategoryLiteral = Field(default="mercearia")

    package_quantity: float | None = Field(
        default=None,
        description="Numeric package weight/volume/count per single unit (e.g., 5 for '5kg', 350 for '350ml', 100 for 'cada 100g')",
    )
    package_unit: PackageUnitLiteral = Field(default="un")
    pack_count: int = Field(
        default=1,
        description="Number of units in a bundle/pack (e.g., 12 for 'Pack c/ 12 Unidades', 6 for 'c/ 06 Un')",
    )

    regular_price: float = Field(
        ...,
        description="Main price valid for ANY customer without club card or combo requirement. For 'DE X POR Y', use Y.",
    )
    original_price: float | None = Field(
        default=None,
        description="Crossed-out / 'DE R$ X' price when explicitly shown.",
    )
    conditional_price: float | None = Field(
        default=None,
        description="Discounted price valid ONLY with store club/app/card or multi-unit combo/pack. NEVER use installment prices like '6x 17,49'.",
    )
    condition_type: ConditionTypeLiteral | None = Field(default=None)
    condition_min_qty: int | None = Field(
        default=None,
        description="Minimum quantity for wholesale/combo (e.g. 5 for 'Na compra de 5 unidades: R$ 10,00').",
    )
    conditional_price_is_bundle_total: bool = Field(
        default=False,
        description="True when conditional_price is for the entire pack/combo (e.g. R$ 10,00 na compra de 5 un).",
    )
    regular_price_is_pack_total: bool = Field(
        default=False,
        description="True when regular_price is the total for the pack_count (e.g. R$ 35,88 for pack c/ 12 un).",
    )
    condition_label: str | None = Field(
        default=None,
        description="Original condition badge, e.g. 'No Cartão Amarelinha', 'Na compra de 5 un.'",
    )

    valid_from: date | None = Field(default=None, description="Item or section specific start date (YYYY-MM-DD) if different from flyer")
    valid_until: date | None = Field(default=None, description="Item or section specific end date (YYYY-MM-DD) if different from flyer")

    bbox_ymin: int | None = Field(default=None, description="Normalized 0-1000 top Y coordinate of this product card on the page")
    bbox_xmin: int | None = Field(default=None, description="Normalized 0-1000 left X coordinate of this product card on the page")
    bbox_ymax: int | None = Field(default=None, description="Normalized 0-1000 bottom Y coordinate of this product card on the page")
    bbox_xmax: int | None = Field(default=None, description="Normalized 0-1000 right X coordinate of this product card on the page")

    confidence: float = Field(default=0.9, description="Extraction confidence from 0.0 to 1.0")
    needs_review_reason: str | None = Field(
        default=None,
        description="Brief note if image text is blurry, ambiguous, or missing weight/price clarity",
    )

    @field_validator("regular_price")
    @classmethod
    def check_positive_price(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("regular_price must be > 0")
        return value

    @field_validator("pack_count", "page_number")
    @classmethod
    def check_min_one(cls, value: int) -> int:
        return max(1, value)


class FlyerBatchExtraction(BaseModel):
    is_flyer: bool = Field(
        ...,
        description="False if the post is purely institutional (holiday greeting, hiring, giveaway without product prices).",
    )
    supermarket_name: str | None = Field(
        default=None,
        description="Supermarket name detected on logo/footer if visible across any page of the carousel.",
    )
    flyer_valid_from: date | None = Field(default=None, description="Overall flyer start date (YYYY-MM-DD)")
    flyer_valid_until: date | None = Field(default=None, description="Overall flyer end date (YYYY-MM-DD)")
    offers: list[ExtractedOffer] = Field(default_factory=list)
