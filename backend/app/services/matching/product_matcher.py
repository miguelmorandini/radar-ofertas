import math
import re
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.models.domain import Product
from app.schemas.extraction import ExtractedOffer
from app.services.extraction.unit_pricing import format_display_unit, to_base_quantity


def normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", ascii_only.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass(slots=True)
class MatchResult:
    product: Product | None
    candidate_product: Product | None
    confidence: float
    method: str
    review_status: str  # approved | pending_review
    review_reason: str | None = None


class ProductMatcher:
    """
    Hybrid entity resolution combining:
    1. Canonical unit & quantity compatibility (e.g. 5kg == 5000g != 1000g)
    2. Fuzzy token similarity (rapidfuzz) + brand match bonus
    3. Vector cosine similarity when embeddings are available
    4. Review queue flagging for medium-confidence or low-extraction-confidence offers
    """

    def match_or_create(
        self,
        db: Session,
        offer: ExtractedOffer,
        offer_embedding: list[float] | None = None,
    ) -> MatchResult:
        base_qty, base_unit = to_base_quantity(offer.package_quantity, offer.package_unit)
        display_unit = format_display_unit(base_qty, base_unit)

        if offer.confidence < 0.72 or offer.needs_review_reason:
            # Create or attach best candidate for human review, but do not auto-approve
            best_candidate, best_score, method = self._find_best_candidate(
                db=db,
                normalized_name=offer.normalized_name,
                brand=offer.brand,
                offer_category=offer.category,
                base_qty=base_qty,
                base_unit=base_unit,
                offer_embedding=offer_embedding,
            )
            return MatchResult(
                product=None,
                candidate_product=best_candidate,
                confidence=round(best_score, 3),
                method=method,
                review_status="pending_review",
                review_reason=offer.needs_review_reason or "Baixa confiança na extração visual",
            )

        best_candidate, best_score, method = self._find_best_candidate(
            db=db,
            normalized_name=offer.normalized_name,
            brand=offer.brand,
            offer_category=offer.category,
            base_qty=base_qty,
            base_unit=base_unit,
            offer_embedding=offer_embedding,
        )

        if best_candidate is not None and best_score >= 0.85:
            return MatchResult(
                product=best_candidate,
                candidate_product=best_candidate,
                confidence=round(best_score, 3),
                method=method,
                review_status="approved",
            )

        if best_candidate is not None and best_score >= 0.65:
            return MatchResult(
                product=None,
                candidate_product=best_candidate,
                confidence=round(best_score, 3),
                method=method,
                review_status="pending_review",
                review_reason=(
                    f"Possível equivalência com '{best_candidate.canonical_name} ({best_candidate.display_unit})' "
                    f"(score {best_score:.0%})"
                ),
            )

        # Clearly a new canonical product -> create and approve
        new_product = Product(
            canonical_name=offer.normalized_name,
            brand=offer.brand,
            category=offer.category,
            base_quantity=base_qty,
            base_unit=base_unit,
            display_unit=display_unit,
            embedding=offer_embedding,
        )
        db.add(new_product)
        db.flush()
        return MatchResult(
            product=new_product,
            candidate_product=None,
            confidence=1.0,
            method="new_product",
            review_status="approved",
        )

    def _find_best_candidate(
        self,
        *,
        db: Session,
        normalized_name: str,
        brand: str | None,
        offer_category: str,
        base_qty: float | None,
        base_unit: str,
        offer_embedding: list[float] | None,
    ) -> tuple[Product | None, float, str]:
        candidates = db.query(Product).filter(Product.base_unit == base_unit).all()
        if not candidates:
            return None, 0.0, "new_product"

        query_norm = normalize_text(f"{normalized_name} {brand or ''}")
        brand_norm = normalize_text(brand) if brand else ""

        best_product: Product | None = None
        best_score = 0.0
        best_method = "fuzzy"

        for prod in candidates:
            # Strict package size compatibility: avoid merging 400g with 500g or 1kg with 5kg
            if base_qty is not None and prod.base_quantity is not None:
                ratio = min(base_qty, prod.base_quantity) / max(base_qty, prod.base_quantity)
                if ratio < 0.85:
                    continue

            # Category compatibility: avoid matching items across distinct aisles
            if prod.category and offer_category and prod.category != offer_category:
                continue

            prod_norm = normalize_text(f"{prod.canonical_name} {prod.brand or ''}")
            if query_norm == prod_norm:
                return prod, 1.0, "exact"

            # Avoid confusing distinct meat cuts (e.g. Asa vs Filé vs Coxa vs Acém vs Costela)
            cut_tokens = {
                "asa", "coxa", "sobrecoxa", "peito", "file", "coxinha", "tulipa",
                "coracao", "moela", "acem", "paleta", "patinho", "costela", "musculo",
                "bisteca", "pernil", "lombo", "picanha", "alcatra", "fraldinha", "cupim",
            }
            q_cuts = set(query_norm.split()) & cut_tokens
            p_cuts = set(prod_norm.split()) & cut_tokens
            if q_cuts and p_cuts and not (q_cuts & p_cuts):
                continue

            fuzzy_score = fuzz.token_set_ratio(query_norm, prod_norm) / 100.0
            token_sort_score = fuzz.token_sort_ratio(query_norm, prod_norm) / 100.0
            combined_text_score = 0.35 * fuzzy_score + 0.65 * token_sort_score

            # Brand mismatch penalty when both have explicit distinct brands
            if brand_norm and prod.brand:
                prod_brand_norm = normalize_text(prod.brand)
                if prod_brand_norm != brand_norm and fuzz.ratio(brand_norm, prod_brand_norm) < 75:
                    combined_text_score *= 0.65

            score = combined_text_score
            method = "fuzzy"

            if offer_embedding and prod.embedding:
                vec_score = cosine_similarity(offer_embedding, prod.embedding)
                score = 0.55 * vec_score + 0.45 * combined_text_score
                method = "embedding"

            if score > best_score:
                best_score = score
                best_product = prod
                best_method = method

        return best_product, best_score, best_method
