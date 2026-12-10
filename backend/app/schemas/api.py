from datetime import date, datetime

from pydantic import BaseModel, Field


class SupermarketOut(BaseModel):
    id: int
    name: str
    slug: str
    city: str
    instagram_handle: str | None = None
    facebook_page: str | None = None
    website_url: str | None = None
    is_active: bool

    model_config = {"from_attributes": True}


class SupermarketCreate(BaseModel):
    name: str
    city: str = "Matão - SP"
    instagram_handle: str | None = None
    facebook_page: str | None = None
    website_url: str | None = None


class OfferOut(BaseModel):
    id: int
    product_id: int | None
    supermarket_id: int
    supermarket_name: str
    supermarket_slug: str
    raw_title: str
    normalized_name: str
    brand: str | None
    category: str
    package_quantity: float | None
    package_unit: str
    pack_count: int
    regular_price: float
    original_price: float | None
    conditional_price: float | None
    condition_type: str | None
    condition_min_qty: int | None
    condition_label: str | None
    unit_price_value: float | None
    unit_price_basis: str | None
    valid_from: date
    valid_until: date
    is_active_today: bool
    historical_avg_price: float | None = None
    savings_vs_avg_pct: float | None = None
    flyer_image_url: str | None = None


class ProductSummaryOut(BaseModel):
    id: int
    canonical_name: str
    brand: str | None
    category: str
    display_unit: str
    best_current_price: float | None = None
    best_current_supermarket: str | None = None
    historical_avg_price: float | None = None
    historical_min_price: float | None = None
    offers_count: int = 0


class PricePointOut(BaseModel):
    date: date
    supermarket_id: int
    supermarket_name: str
    regular_price: float
    conditional_price: float | None
    effective_best_price: float
    unit_price_value: float | None
    unit_price_basis: str | None


class ProductHistoryOut(BaseModel):
    product: ProductSummaryOut
    historical_avg_price: float | None
    historical_min_price: float | None
    historical_max_price: float | None
    current_offers: list[OfferOut]
    price_timeline: list[PricePointOut]


# --- Shopping List / Basket Optimizer ---

class BasketItemInput(BaseModel):
    product_id: int
    quantity: int = Field(default=1, ge=1)


class BasketOptimizeRequest(BaseModel):
    items: list[BasketItemInput]
    include_club_prices: bool = True
    reference_date: date | None = None


class BasketItemBestOption(BaseModel):
    product_id: int
    product_name: str
    display_unit: str
    quantity: int
    best_supermarket_id: int | None
    best_supermarket_name: str | None
    unit_price: float | None
    line_total: float | None
    is_club_price: bool = False
    condition_label: str | None = None
    found_in_active_flyers: bool


class SupermarketCoverageOut(BaseModel):
    supermarket_id: int
    supermarket_name: str
    covered_items: int
    total_items: int
    coverage_pct: float
    total_price: float
    missing_product_names: list[str]
    item_prices: dict[int, float]


class TwoMarketSplitOut(BaseModel):
    market_a_id: int
    market_a_name: str
    market_b_id: int
    market_b_name: str
    covered_items: int
    total_items: int
    total_price: float
    savings_vs_best_single_covered: float | None = None
    assignments: list[BasketItemBestOption]


class BasketOptimizeResponse(BaseModel):
    total_items_requested: int
    best_per_item: list[BasketItemBestOption]
    cheapest_overall_sum: float
    single_market_ranking: list[SupermarketCoverageOut]
    recommended_two_market_split: TwoMarketSplitOut | None = None


# --- Admin / Auth / Review ---

class AdminLoginRequest(BaseModel):
    username: str
    password: str


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ReviewQueueItemOut(BaseModel):
    offer_id: int
    supermarket_name: str
    raw_title: str
    normalized_name: str
    brand: str | None
    category: str
    package_quantity: float | None
    package_unit: str
    regular_price: float
    conditional_price: float | None
    extraction_confidence: float
    match_confidence: float
    match_method: str
    review_reason: str | None
    suggested_product_id: int | None
    suggested_product_name: str | None
    suggested_product_raw_title: str | None = None
    suggested_product_supermarket_name: str | None = None
    suggested_product_price: float | None = None
    suggested_product_image_url: str | None = None
    flyer_image_url: str | None


class ReviewDecisionRequest(BaseModel):
    action: str = Field(..., pattern="^(approve_suggested|link_product|create_new_product|reject)$")
    target_product_id: int | None = None
    canonical_name: str | None = None
    brand: str | None = None
    category: str | None = None


class PipelineRunOut(BaseModel):
    id: int
    trigger_type: str
    adapter_name: str
    status: str
    posts_scanned: int
    flyers_processed: int
    offers_extracted: int
    items_flagged_review: int
    error_summary: str | None
    started_at: datetime
    finished_at: datetime | None

    model_config = {"from_attributes": True}
