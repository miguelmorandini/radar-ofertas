export interface Supermarket {
  id: number;
  name: string;
  slug: string;
  city: string;
  instagram_handle: string | null;
  facebook_page: string | null;
  website_url: string | null;
  is_active: boolean;
}

export interface Offer {
  id: number;
  product_id: number | null;
  supermarket_id: number;
  supermarket_name: string;
  supermarket_slug: string;
  raw_title: string;
  normalized_name: string;
  brand: string | null;
  category: string;
  package_quantity: number | null;
  package_unit: string;
  pack_count: number;
  regular_price: number;
  original_price: number | null;
  conditional_price: number | null;
  condition_type: string | null;
  condition_min_qty: number | null;
  condition_label: string | null;
  unit_price_value: number | null;
  unit_price_basis: string | null;
  valid_from: string;
  valid_until: string;
  is_active_today: boolean;
  historical_avg_price: number | null;
  savings_vs_avg_pct: number | null;
  flyer_image_url: string | null;
}

export interface ProductSummary {
  id: number;
  canonical_name: string;
  brand: string | null;
  category: string;
  display_unit: string;
  best_current_price: number | null;
  best_current_supermarket: string | null;
  historical_avg_price: number | null;
  historical_min_price: number | null;
  offers_count: number;
}

export interface PricePoint {
  date: string;
  supermarket_id: number;
  supermarket_name: string;
  regular_price: number;
  conditional_price: number | null;
  effective_best_price: number;
  unit_price_value: number | null;
  unit_price_basis: string | null;
}

export interface ProductHistory {
  product: ProductSummary;
  historical_avg_price: number | null;
  historical_min_price: number | null;
  historical_max_price: number | null;
  current_offers: Offer[];
  price_timeline: PricePoint[];
}

export interface BasketItemInput {
  product_id: number;
  quantity: number;
}

export interface BasketItemBestOption {
  product_id: number;
  product_name: string;
  display_unit: string;
  quantity: number;
  best_supermarket_id: number | null;
  best_supermarket_name: string | null;
  unit_price: number | null;
  line_total: number | null;
  is_club_price: boolean;
  condition_label: string | null;
  found_in_active_flyers: boolean;
}

export interface SupermarketCoverage {
  supermarket_id: number;
  supermarket_name: string;
  covered_items: number;
  total_items: number;
  coverage_pct: number;
  total_price: number;
  missing_product_names: string[];
  item_prices: Record<number, number>;
}

export interface TwoMarketSplit {
  market_a_id: number;
  market_a_name: string;
  market_b_id: number;
  market_b_name: string;
  covered_items: number;
  total_items: number;
  total_price: number;
  savings_vs_best_single_covered: number | null;
  assignments: BasketItemBestOption[];
}

export interface BasketOptimizeResponse {
  total_items_requested: number;
  best_per_item: BasketItemBestOption[];
  cheapest_overall_sum: number;
  single_market_ranking: SupermarketCoverage[];
  recommended_two_market_split: TwoMarketSplit | null;
}

export interface ReviewQueueItem {
  offer_id: number;
  supermarket_name: string;
  raw_title: string;
  normalized_name: string;
  brand: string | null;
  category: string;
  package_quantity: number | null;
  package_unit: string;
  regular_price: number;
  conditional_price: number | null;
  extraction_confidence: number;
  match_confidence: number;
  match_method: string;
  review_reason: string | null;
  suggested_product_id: number | null;
  suggested_product_name: string | null;
  suggested_product_raw_title: string | null;
  suggested_product_supermarket_name: string | null;
  suggested_product_price: number | null;
  suggested_product_image_url: string | null;
  flyer_image_url: string | null;
}

export interface PipelineRun {
  id: number;
  trigger_type: string;
  adapter_name: string;
  status: string;
  posts_scanned: number;
  flyers_processed: number;
  offers_extracted: number;
  items_flagged_review: number;
  error_summary: string | null;
  started_at: string;
  finished_at: string | null;
}
