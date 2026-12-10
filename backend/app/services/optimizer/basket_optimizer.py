from datetime import date
from itertools import combinations

from sqlalchemy.orm import Session

from app.models.domain import Offer, Product, Supermarket
from app.schemas.api import (
    BasketItemBestOption,
    BasketOptimizeRequest,
    BasketOptimizeResponse,
    SupermarketCoverageOut,
    TwoMarketSplitOut,
)


def _effective_price(offer: Offer, include_club_prices: bool) -> tuple[float, bool]:
    reg = float(offer.regular_price)
    if include_club_prices and offer.conditional_price is not None:
        cond = float(offer.conditional_price)
        if cond < reg:
            return cond, True
    return reg, False


def optimize_basket(db: Session, request: BasketOptimizeRequest) -> BasketOptimizeResponse:
    ref_date = request.reference_date or date.today()
    requested_ids = [item.product_id for item in request.items]

    products = {
        p.id: p
        for p in db.query(Product).filter(Product.id.in_(requested_ids)).all()
    }
    supermarkets = {
        s.id: s
        for s in db.query(Supermarket).filter(Supermarket.is_active.is_(True)).all()
    }

    active_offers = (
        db.query(Offer)
        .filter(
            Offer.product_id.in_(requested_ids),
            Offer.review_status == "approved",
            Offer.valid_from <= ref_date,
            Offer.valid_until >= ref_date,
        )
        .all()
    )

    # Best price per (supermarket_id, product_id)
    market_product_best: dict[tuple[int, int], tuple[float, bool, str | None]] = {}
    for offer in active_offers:
        if offer.product_id is None or offer.supermarket_id not in supermarkets:
            continue
        price, is_club = _effective_price(offer, request.include_club_prices)
        key = (offer.supermarket_id, offer.product_id)
        existing = market_product_best.get(key)
        if existing is None or price < existing[0]:
            market_product_best[key] = (price, is_club, offer.condition_label if is_club else None)

    # 1. Best market per individual item
    best_per_item: list[BasketItemBestOption] = []
    cheapest_overall_sum = 0.0

    for item in request.items:
        prod = products.get(item.product_id)
        prod_name = prod.canonical_name if prod else f"Produto #{item.product_id}"
        display_unit = prod.display_unit if prod else "un"

        best_market_id: int | None = None
        best_tuple: tuple[float, bool, str | None] | None = None

        for m_id in supermarkets:
            cand = market_product_best.get((m_id, item.product_id))
            if cand is not None and (best_tuple is None or cand[0] < best_tuple[0]):
                best_tuple = cand
                best_market_id = m_id

        if best_tuple is not None and best_market_id is not None:
            line_total = round(best_tuple[0] * item.quantity, 2)
            cheapest_overall_sum += line_total
            best_per_item.append(
                BasketItemBestOption(
                    product_id=item.product_id,
                    product_name=prod_name,
                    display_unit=display_unit,
                    quantity=item.quantity,
                    best_supermarket_id=best_market_id,
                    best_supermarket_name=supermarkets[best_market_id].name,
                    unit_price=round(best_tuple[0], 2),
                    line_total=line_total,
                    is_club_price=best_tuple[1],
                    condition_label=best_tuple[2],
                    found_in_active_flyers=True,
                )
            )
        else:
            best_per_item.append(
                BasketItemBestOption(
                    product_id=item.product_id,
                    product_name=prod_name,
                    display_unit=display_unit,
                    quantity=item.quantity,
                    best_supermarket_id=None,
                    best_supermarket_name=None,
                    unit_price=None,
                    line_total=None,
                    found_in_active_flyers=False,
                )
            )

    # 2. Single-market ranking by coverage count DESC, then total price ASC
    total_requested = len(request.items)
    single_market_ranking: list[SupermarketCoverageOut] = []

    for m_id, market in supermarkets.items():
        covered = 0
        total_price = 0.0
        missing_names: list[str] = []
        item_prices: dict[int, float] = {}

        for item in request.items:
            cand = market_product_best.get((m_id, item.product_id))
            if cand is not None:
                covered += 1
                line_total = round(cand[0] * item.quantity, 2)
                total_price += line_total
                item_prices[item.product_id] = round(cand[0], 2)
            else:
                prod = products.get(item.product_id)
                missing_names.append(prod.canonical_name if prod else f"#{item.product_id}")

        single_market_ranking.append(
            SupermarketCoverageOut(
                supermarket_id=m_id,
                supermarket_name=market.name,
                covered_items=covered,
                total_items=total_requested,
                coverage_pct=round((covered / total_requested) * 100.0, 1) if total_requested else 0.0,
                total_price=round(total_price, 2),
                missing_product_names=missing_names,
                item_prices=item_prices,
            )
        )

    single_market_ranking.sort(key=lambda s: (-s.covered_items, s.total_price))

    # 3. Recommended 2-market split (maximizes coverage, then minimizes total cost)
    recommended_split: TwoMarketSplitOut | None = None
    active_market_ids = [s.supermarket_id for s in single_market_ranking if s.covered_items > 0]

    if len(active_market_ids) >= 2:
        best_pair_score: tuple[int, float] | None = None
        best_pair: tuple[int, int] | None = None
        best_assignments: list[BasketItemBestOption] = []

        for m_a, m_b in combinations(active_market_ids, 2):
            covered = 0
            pair_total = 0.0
            assignments: list[BasketItemBestOption] = []

            for item in request.items:
                prod = products.get(item.product_id)
                prod_name = prod.canonical_name if prod else f"Produto #{item.product_id}"
                display_unit = prod.display_unit if prod else "un"

                cand_a = market_product_best.get((m_a, item.product_id))
                cand_b = market_product_best.get((m_b, item.product_id))

                chosen_id: int | None = None
                chosen_tuple: tuple[float, bool, str | None] | None = None
                if cand_a and cand_b:
                    if cand_a[0] <= cand_b[0]:
                        chosen_id, chosen_tuple = m_a, cand_a
                    else:
                        chosen_id, chosen_tuple = m_b, cand_b
                elif cand_a:
                    chosen_id, chosen_tuple = m_a, cand_a
                elif cand_b:
                    chosen_id, chosen_tuple = m_b, cand_b

                if chosen_tuple is not None and chosen_id is not None:
                    covered += 1
                    line_total = round(chosen_tuple[0] * item.quantity, 2)
                    pair_total += line_total
                    assignments.append(
                        BasketItemBestOption(
                            product_id=item.product_id,
                            product_name=prod_name,
                            display_unit=display_unit,
                            quantity=item.quantity,
                            best_supermarket_id=chosen_id,
                            best_supermarket_name=supermarkets[chosen_id].name,
                            unit_price=round(chosen_tuple[0], 2),
                            line_total=line_total,
                            is_club_price=chosen_tuple[1],
                            condition_label=chosen_tuple[2],
                            found_in_active_flyers=True,
                        )
                    )
                else:
                    assignments.append(
                        BasketItemBestOption(
                            product_id=item.product_id,
                            product_name=prod_name,
                            display_unit=display_unit,
                            quantity=item.quantity,
                            best_supermarket_id=None,
                            best_supermarket_name=None,
                            unit_price=None,
                            line_total=None,
                            found_in_active_flyers=False,
                        )
                    )

            # Higher coverage is better, lower pair_total is better
            score = (covered, -round(pair_total, 2))
            if best_pair_score is None or score > best_pair_score:
                best_pair_score = score
                best_pair = (m_a, m_b)
                best_assignments = assignments

        if best_pair is not None and best_pair_score is not None:
            pair_covered, neg_pair_total = best_pair_score
            pair_total = round(-neg_pair_total, 2)

            # Compare savings only if a single market covers the exact same covered items
            savings_vs_single: float | None = None
            top_single = single_market_ranking[0] if single_market_ranking else None
            if top_single and top_single.covered_items == pair_covered:
                savings_vs_single = round(top_single.total_price - pair_total, 2)

            recommended_split = TwoMarketSplitOut(
                market_a_id=best_pair[0],
                market_a_name=supermarkets[best_pair[0]].name,
                market_b_id=best_pair[1],
                market_b_name=supermarkets[best_pair[1]].name,
                covered_items=pair_covered,
                total_items=total_requested,
                total_price=pair_total,
                savings_vs_best_single_covered=savings_vs_single,
                assignments=best_assignments,
            )

    return BasketOptimizeResponse(
        total_items_requested=total_requested,
        best_per_item=best_per_item,
        cheapest_overall_sum=round(cheapest_overall_sum, 2),
        single_market_ranking=single_market_ranking,
        recommended_two_market_split=recommended_split,
    )
