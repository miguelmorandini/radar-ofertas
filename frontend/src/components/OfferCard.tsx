"use client";

import Link from "next/link";
import { Check, LineChart, Plus, Tag } from "lucide-react";
import { CATEGORY_LABELS, formatBRL, formatDateBR, formatUnitPrice } from "@/lib/format";
import { useShoppingList } from "@/lib/listStore";
import type { Offer } from "@/lib/types";

export function OfferCard({ offer }: { offer: Offer }) {
  const { items, addItem } = useShoppingList();
  const inList = offer.product_id
    ? items.some((i) => i.product_id === offer.product_id)
    : false;

  const unitLabel = formatUnitPrice(offer.unit_price_value, offer.unit_price_basis);
  const packSuffix = offer.pack_count > 1 ? ` · Pack c/${offer.pack_count}` : "";
  const qtyLabel =
    offer.package_quantity !== null
      ? `${offer.package_quantity} ${offer.package_unit}`
      : offer.package_unit;

  return (
    <article className="offer-card">
      <div>
        <div className="offer-card-top">
          <span className="market-tag">{offer.supermarket_name}</span>
          {offer.savings_vs_avg_pct !== null && Math.abs(offer.savings_vs_avg_pct) >= 1 && (
            <span
              className={`savings-tag mono-num ${
                offer.savings_vs_avg_pct > 0 ? "good" : "high"
              }`}
              title="Comparado à média histórica registrada"
            >
              {offer.savings_vs_avg_pct > 0
                ? `-${offer.savings_vs_avg_pct.toFixed(0)}% vs média`
                : `+${Math.abs(offer.savings_vs_avg_pct).toFixed(0)}% vs média`}
            </span>
          )}
        </div>

        <h2 className="offer-title">{offer.normalized_name}</h2>
        <div className="offer-meta">
          {offer.brand ? <strong>{offer.brand} · </strong> : null}
          <span>
            {qtyLabel}
            {packSuffix}
          </span>
          <span> · {CATEGORY_LABELS[offer.category] ?? offer.category}</span>
        </div>
      </div>

      <div className="offer-pricing">
        {offer.original_price !== null && offer.original_price > offer.regular_price && (
          <div className="price-old mono-num">De {formatBRL(offer.original_price)}</div>
        )}

        <div className="price-row">
          <span className="price-main mono-num">{formatBRL(offer.regular_price)}</span>
          {unitLabel && <span className="unit-price-pill mono-num">{unitLabel}</span>}
        </div>

        {offer.conditional_price !== null && (
          <div className="club-banner">
            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.3rem" }}>
              <Tag size={13} />
              {offer.condition_label || "Clube / Combo"}
            </span>
            <span className="mono-num">{formatBRL(offer.conditional_price)}</span>
          </div>
        )}

        <div className="offer-footer">
          <span className="validity-text mono-num">
            Até {formatDateBR(offer.valid_until)}
          </span>

          <div style={{ display: "flex", gap: "0.4rem" }}>
            {offer.product_id && (
              <Link
                href={`/produtos/${offer.product_id}`}
                className="btn btn-secondary btn-sm"
                title="Ver evolução histórica de preços"
              >
                <LineChart size={14} />
                <span>Histórico</span>
              </Link>
            )}
            {offer.product_id && (
              <button
                type="button"
                className={`btn btn-sm ${inList ? "btn-secondary" : "btn-primary"}`}
                onClick={() =>
                  addItem({
                    product_id: offer.product_id!,
                    canonical_name: offer.brand
                      ? `${offer.normalized_name} (${offer.brand})`
                      : offer.normalized_name,
                    display_unit: qtyLabel,
                  })
                }
              >
                {inList ? <Check size={14} /> : <Plus size={14} />}
                <span>{inList ? "Na lista" : "Lista"}</span>
              </button>
            )}
          </div>
        </div>
      </div>
    </article>
  );
}
