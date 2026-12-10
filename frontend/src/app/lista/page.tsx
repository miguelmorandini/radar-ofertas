"use client";

import { useEffect, useState } from "react";
import { Plus, Search, ShoppingBasket, Split, Trash2, Trophy } from "lucide-react";
import { fetchProducts, optimizeBasketApi } from "@/lib/api";
import { formatBRL } from "@/lib/format";
import { useShoppingList } from "@/lib/listStore";
import type { BasketOptimizeResponse, ProductSummary } from "@/lib/types";

export default function ShoppingListPage() {
  const { items, addItem, updateQuantity, removeItem, clearList } = useShoppingList();
  const [catalog, setCatalog] = useState<ProductSummary[]>([]);
  const [search, setSearch] = useState("");
  const [includeClub, setIncludeClub] = useState(true);
  const [result, setResult] = useState<BasketOptimizeResponse | null>(null);
  const [loadingOpt, setLoadingOpt] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchProducts({ q: search || undefined })
      .then(setCatalog)
      .catch(() => {
        // ignore search error
      });
  }, [search]);

  useEffect(() => {
    if (items.length === 0) {
      return;
    }
    let cancelled = false;
    Promise.resolve().then(async () => {
      if (cancelled) return;
      setLoadingOpt(true);
      setError(null);
      try {
        const res = await optimizeBasketApi(
          items.map((i) => ({ product_id: i.product_id, quantity: i.quantity })),
          includeClub
        );
        if (!cancelled) setResult(res);
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Erro ao otimizar cesta");
        }
      } finally {
        if (!cancelled) setLoadingOpt(false);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [items, includeClub]);

  const activeResult = items.length === 0 ? null : result;

  return (
    <div className="container">
      <section className="hero-header">
        <div>
          <h1 className="hero-title">Otimizador de Lista de Compras</h1>
          <p className="hero-subtitle">
            Monte sua lista e veja onde comprar cada item pelo menor preço, a cobertura dos tabloides
            em cada supermercado e a economia dividindo entre 2 mercados.
          </p>
        </div>

        <label
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "0.55rem",
            background: "#ffffff",
            padding: "0.65rem 0.95rem",
            borderRadius: "10px",
            border: "1px solid #e5dfd3",
            fontWeight: 600,
            fontSize: "0.9rem",
            cursor: "pointer",
          }}
        >
          <input
            type="checkbox"
            checked={includeClub}
            onChange={(e) => setIncludeClub(e.target.checked)}
          />
          <span>Considerar descontos de Clube / App</span>
        </label>
      </section>

      <div className="two-col-grid">
        {/* Left column: Product Picker & Current Basket */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <section className="panel">
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "0.75rem",
              }}
            >
              <h2 className="panel-title" style={{ margin: 0 }}>
                Sua lista ({items.length})
              </h2>
              {items.length > 0 && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={clearList}>
                  Limpar lista
                </button>
              )}
            </div>

            {items.length === 0 ? (
              <p style={{ color: "#71717a", margin: 0, fontSize: "0.92rem" }}>
                Adicione produtos abaixo ou clique em <strong>+ Lista</strong> na vitrine de ofertas.
              </p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
                {items.map((item) => (
                  <div
                    key={item.product_id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      gap: "0.5rem",
                      padding: "0.6rem 0.75rem",
                      background: "#faf8f4",
                      borderRadius: "8px",
                      border: "1px solid #e5dfd3",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "0.92rem" }}>
                        {item.canonical_name}
                      </div>
                      <div style={{ fontSize: "0.78rem", color: "#71717a" }}>
                        {item.display_unit}
                      </div>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "0.35rem" }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => updateQuantity(item.product_id, item.quantity - 1)}
                      >
                        -
                      </button>
                      <span
                        className="mono-num"
                        style={{ minWidth: "24px", textAlign: "center", fontWeight: 700 }}
                      >
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => updateQuantity(item.product_id, item.quantity + 1)}
                      >
                        +
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => removeItem(item.product_id)}
                        aria-label={`Remover ${item.canonical_name}`}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel">
            <h2 className="panel-title">Adicionar produtos do catálogo</h2>
            <div className="input-wrap" style={{ marginBottom: "0.85rem" }}>
              <Search size={16} className="input-icon" />
              <input
                type="search"
                className="field with-icon"
                placeholder="Pesquisar item (ex: Arroz, Café, Acém)..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "0.45rem",
                maxHeight: "340px",
                overflowY: "auto",
              }}
            >
              {catalog.map((p) => (
                <div
                  key={p.id}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: "0.5rem",
                    padding: "0.55rem 0.7rem",
                    borderRadius: "8px",
                    border: "1px solid #e5dfd3",
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                      {p.canonical_name} {p.brand ? `(${p.brand})` : ""}
                    </div>
                    <div style={{ fontSize: "0.76rem", color: "#71717a" }}>
                      {p.display_unit}
                      {p.best_current_price !== null
                        ? ` · Hoje a partir de ${formatBRL(p.best_current_price)}`
                        : " · Fora de tabloide hoje"}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      addItem({
                        product_id: p.id,
                        canonical_name: p.brand
                          ? `${p.canonical_name} (${p.brand})`
                          : p.canonical_name,
                        display_unit: p.display_unit,
                      })
                    }
                  >
                    <Plus size={14} />
                    <span>Add</span>
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>

        {/* Right column: Optimization Results */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          {error && <div className="alert-banner error">{error}</div>}

          {items.length === 0 ? (
            <div className="empty-state">
              <ShoppingBasket size={32} style={{ marginBottom: "0.5rem", opacity: 0.6 }} />
              <div>Adicione itens à esquerda para comparar os mercados automaticamente.</div>
            </div>
          ) : loadingOpt || !activeResult ? (
            <div className="empty-state">Calculando combinações de menor preço...</div>
          ) : (
            <>
              <section className="panel">
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    marginBottom: "0.85rem",
                  }}
                >
                  <h2 className="panel-title" style={{ margin: 0, display: "flex", alignItems: "center", gap: "0.45rem" }}>
                    <Trophy size={18} color="#155e3b" />
                    <span>Ranking por supermercado (compra única)</span>
                  </h2>
                  <span className="mono-num" style={{ fontSize: "0.85rem", fontWeight: 700, color: "#155e3b" }}>
                    Mínimo possível: {formatBRL(activeResult.cheapest_overall_sum)}
                  </span>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
                  {activeResult.single_market_ranking.map((m, idx) => (
                    <div
                      key={m.supermarket_id}
                      style={{
                        padding: "0.85rem 1rem",
                        borderRadius: "10px",
                        border: idx === 0 ? "1.5px solid #155e3b" : "1px solid #e5dfd3",
                        background: idx === 0 ? "#eaf4ee" : "#ffffff",
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: "0.5rem",
                        }}
                      >
                        <div>
                          <strong>
                            #{idx + 1} {m.supermarket_name}
                          </strong>
                          <div style={{ fontSize: "0.8rem", color: "#52525b" }}>
                            Cobertura:{" "}
                            <strong className="mono-num">
                              {m.covered_items} de {m.total_items} itens
                            </strong>{" "}
                            ({m.coverage_pct}%)
                          </div>
                        </div>
                        <div className="mono-num" style={{ fontSize: "1.2rem", fontWeight: 800 }}>
                          {formatBRL(m.total_price)}
                        </div>
                      </div>
                      {m.missing_product_names.length > 0 && (
                        <div style={{ marginTop: "0.45rem", fontSize: "0.78rem", color: "#71717a" }}>
                          Não anunciados no tabloide: {m.missing_product_names.join(", ")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </section>

              {activeResult.recommended_two_market_split && (
                <section className="panel">
                  <h2
                    className="panel-title"
                    style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}
                  >
                    <Split size={18} color="#9a3412" />
                    <span>
                      Divisão recomendada: {activeResult.recommended_two_market_split.market_a_name} +{" "}
                      {activeResult.recommended_two_market_split.market_b_name}
                    </span>
                  </h2>
                  <p style={{ margin: "0 0 0.85rem", color: "#52525b", fontSize: "0.9rem" }}>
                    Cobre{" "}
                    <strong className="mono-num">
                      {activeResult.recommended_two_market_split.covered_items} de{" "}
                      {activeResult.recommended_two_market_split.total_items} itens
                    </strong>{" "}
                    por{" "}
                    <strong className="mono-num">
                      {formatBRL(activeResult.recommended_two_market_split.total_price)}
                    </strong>
                    {activeResult.recommended_two_market_split.savings_vs_best_single_covered !== null &&
                      activeResult.recommended_two_market_split.savings_vs_best_single_covered > 0 && (
                        <span style={{ color: "#166534", fontWeight: 700 }}>
                          {" "}
                          (economia de{" "}
                          {formatBRL(
                            activeResult.recommended_two_market_split.savings_vs_best_single_covered
                          )}{" "}
                          vs mercado único)
                        </span>
                      )}
                  </p>

                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Produto</th>
                          <th>Qtd</th>
                          <th>Comprar em</th>
                          <th>Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeResult.recommended_two_market_split.assignments.map((a) => (
                          <tr key={a.product_id}>
                            <td>
                              <strong>{a.product_name}</strong>
                              <div style={{ fontSize: "0.76rem", color: "#71717a" }}>
                                {a.display_unit}
                              </div>
                            </td>
                            <td className="mono-num">{a.quantity}x</td>
                            <td>
                              {a.found_in_active_flyers ? (
                                <span>
                                  {a.best_supermarket_name}
                                  {a.is_club_price && (
                                    <span
                                      style={{
                                        marginLeft: "0.35rem",
                                        fontSize: "0.74rem",
                                        background: "#ffedd5",
                                        color: "#9a3412",
                                        padding: "0.1rem 0.4rem",
                                        borderRadius: "4px",
                                        fontWeight: 700,
                                      }}
                                    >
                                      Clube
                                    </span>
                                  )}
                                </span>
                              ) : (
                                <span style={{ color: "#71717a" }}>Fora de oferta</span>
                              )}
                            </td>
                            <td className="mono-num">
                              <strong>{formatBRL(a.line_total)}</strong>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
