"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, ExternalLink, Plus, Tag } from "lucide-react";
import { PriceHistoryChart } from "@/components/PriceHistoryChart";
import { API_ROOT_URL, fetchProductHistory } from "@/lib/api";
import { CATEGORY_LABELS, formatBRL, formatFullDateBR, formatUnitPrice } from "@/lib/format";
import { useShoppingList } from "@/lib/listStore";
import type { ProductHistory } from "@/lib/types";

export default function ProductHistoryPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { addItem } = useShoppingList();
  const [data, setData] = useState<ProductHistory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetchProductHistory(Number(id));
        if (!cancelled) {
          setData(res);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Erro ao carregar histórico");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (loading) {
    return (
      <div className="container">
        <div className="empty-state">Carregando histórico de preços...</div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="container">
        <div className="alert-banner error">{error || "Produto não encontrado"}</div>
        <Link href="/" className="btn btn-secondary">
          <ArrowLeft size={16} />
          <span>Voltar às ofertas</span>
        </Link>
      </div>
    );
  }

  const { product } = data;
  const bestPrice = product.best_current_price;
  const avgDiffPct =
    bestPrice !== null && data.historical_avg_price
      ? Math.round(((data.historical_avg_price - bestPrice) / data.historical_avg_price) * 100)
      : null;

  return (
    <div className="container">
      <div style={{ marginBottom: "1rem" }}>
        <Link href="/" className="btn btn-ghost btn-sm">
          <ArrowLeft size={15} />
          <span>Voltar para ofertas</span>
        </Link>
      </div>

      <section className="hero-header">
        <div>
          <span className="market-tag" style={{ marginBottom: "0.5rem" }}>
            {CATEGORY_LABELS[product.category] ?? product.category}
          </span>
          <h1 className="hero-title">
            {product.canonical_name}
            {product.brand ? ` — ${product.brand}` : ""}
          </h1>
          <p className="hero-subtitle">
            Embalagem de referência: <strong className="mono-num">{product.display_unit}</strong> ·{" "}
            {product.offers_count} registros históricos em tabloides.
          </p>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          onClick={() =>
            addItem({
              product_id: product.id,
              canonical_name: product.brand
                ? `${product.canonical_name} (${product.brand})`
                : product.canonical_name,
              display_unit: product.display_unit,
            })
          }
        >
          <Plus size={16} />
          <span>Adicionar à minha lista</span>
        </button>
      </section>

      <section className="stats-row">
        <div className="summary-stat">
          <div className="summary-stat-label">Melhor oferta hoje</div>
          <div className="summary-stat-value mono-num">{formatBRL(bestPrice)}</div>
          <div style={{ fontSize: "0.78rem", color: "#52525b", marginTop: "0.2rem" }}>
            {product.best_current_supermarket || "Sem tabloide ativo"}
          </div>
        </div>

        <div className="summary-stat">
          <div className="summary-stat-label">Média histórica</div>
          <div className="summary-stat-value mono-num" style={{ color: "#18181b" }}>
            {formatBRL(data.historical_avg_price)}
          </div>
          {avgDiffPct !== null && (
            <div
              style={{
                fontSize: "0.78rem",
                fontWeight: 700,
                color: avgDiffPct >= 0 ? "#166534" : "#b91c1c",
                marginTop: "0.2rem",
              }}
            >
              {avgDiffPct >= 0
                ? `${avgDiffPct}% abaixo da média`
                : `${Math.abs(avgDiffPct)}% acima da média`}
            </div>
          )}
        </div>

        <div className="summary-stat">
          <div className="summary-stat-label">Menor histórico</div>
          <div className="summary-stat-value mono-num">{formatBRL(data.historical_min_price)}</div>
        </div>

        <div className="summary-stat">
          <div className="summary-stat-label">Maior histórico</div>
          <div className="summary-stat-value mono-num" style={{ color: "#71717a" }}>
            {formatBRL(data.historical_max_price)}
          </div>
        </div>
      </section>

      <section className="panel" style={{ marginBottom: "1.25rem" }}>
        <h2 className="panel-title">Evolução de preço por supermercado</h2>
        <PriceHistoryChart
          timeline={data.price_timeline}
          historicalAvg={data.historical_avg_price}
        />
      </section>

      <section className="panel">
        <h2 className="panel-title">Ofertas válidas agora</h2>
        {data.current_offers.length === 0 ? (
          <p style={{ color: "#71717a", margin: 0 }}>
            Este produto não aparece em nenhum tabloide ativo na data de hoje.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Supermercado</th>
                  <th>Título no Tabloide</th>
                  <th>Preço Normal</th>
                  <th>Clube / Combo</th>
                  <th>Por kg/L</th>
                  <th>Validade</th>
                  <th>Tabloide</th>
                </tr>
              </thead>
              <tbody>
                {data.current_offers.map((offer) => (
                  <tr key={offer.id}>
                    <td>
                      <strong>{offer.supermarket_name}</strong>
                    </td>
                    <td>{offer.raw_title}</td>
                    <td className="mono-num">
                      <strong>{formatBRL(offer.regular_price)}</strong>
                    </td>
                    <td className="mono-num">
                      {offer.conditional_price !== null ? (
                        <span className="savings-tag" style={{ background: "#ffedd5", color: "#9a3412" }}>
                          <Tag size={12} />
                          {formatBRL(offer.conditional_price)} ({offer.condition_label || "Clube"})
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="mono-num">
                      {formatUnitPrice(offer.unit_price_value, offer.unit_price_basis) || "—"}
                    </td>
                    <td className="mono-num">
                      {formatFullDateBR(offer.valid_from)} a {formatFullDateBR(offer.valid_until)}
                    </td>
                    <td>
                      {offer.flyer_image_url ? (
                        <a
                          href={`${API_ROOT_URL}${offer.flyer_image_url}`}
                          target="_blank"
                          rel="noreferrer"
                          className="btn btn-secondary btn-sm"
                        >
                          <ExternalLink size={13} />
                          <span>Ver foto</span>
                        </a>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
