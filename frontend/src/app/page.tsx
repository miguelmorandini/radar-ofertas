"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Search, ShoppingBasket } from "lucide-react";
import { OfferCard } from "@/components/OfferCard";
import { fetchOffers, fetchSupermarkets } from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/format";
import { useShoppingList } from "@/lib/listStore";
import type { Offer, Supermarket } from "@/lib/types";

const CATEGORIES = [
  "all",
  "acougue",
  "hortifruti",
  "mercearia",
  "frios_laticinios",
  "bebidas",
  "limpeza",
  "higiene",
];

export default function HomePage() {
  const { totalCount } = useShoppingList();
  const [supermarkets, setSupermarkets] = useState<Supermarket[]>([]);
  const [offers, setOffers] = useState<Offer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [marketId, setMarketId] = useState<string>("all");
  const [sort, setSort] = useState("best_savings");
  const [onlyActive, setOnlyActive] = useState(true);

  useEffect(() => {
    fetchSupermarkets()
      .then(setSupermarkets)
      .catch(() => {
        // handled by offers call
      });
  }, []);

  useEffect(() => {
    const timer = setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await fetchOffers({
          q: query || undefined,
          category,
          supermarket_id: marketId !== "all" ? Number(marketId) : undefined,
          sort,
          only_active: onlyActive,
        });
        setOffers(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Erro ao carregar ofertas");
      } finally {
        setLoading(false);
      }
    }, 200);

    return () => clearTimeout(timer);
  }, [query, category, marketId, sort, onlyActive]);

  const goodDealsCount = offers.filter(
    (o) => o.savings_vs_avg_pct !== null && o.savings_vs_avg_pct >= 5
  ).length;

  return (
    <div className="container">
      <section className="hero-header">
        <div>
          <h1 className="hero-title">Melhores ofertas dos tabloides de Matão - SP</h1>
          <p className="hero-subtitle">
            Preços extraídos automaticamente dos panfletos semanais com comparação justa por{" "}
            <strong className="mono-num">R$/kg</strong> ou <strong className="mono-num">R$/L</strong>{" "}
            e histórico para saber se a promoção vale a pena.
          </p>
        </div>

        <div className="summary-strip">
          <div className="summary-stat">
            <div className="summary-stat-label">Ofertas exibidas</div>
            <div className="summary-stat-value mono-num">{offers.length}</div>
          </div>
          <div className="summary-stat">
            <div className="summary-stat-label">Mercados ativos</div>
            <div className="summary-stat-value mono-num">{supermarkets.length}</div>
          </div>
          <div className="summary-stat">
            <div className="summary-stat-label">Abaixo da média</div>
            <div className="summary-stat-value mono-num">{goodDealsCount}</div>
          </div>
        </div>
      </section>

      <section aria-label="Filtros de ofertas">
        <div className="filter-bar">
          <div className="input-wrap">
            <Search size={17} className="input-icon" />
            <input
              id="search-offers-input"
              type="search"
              className="field with-icon"
              placeholder="Buscar produto ou marca (ex: Arroz, Café, Heineken)..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          <select
            id="market-filter-select"
            className="select-field"
            value={marketId}
            onChange={(e) => setMarketId(e.target.value)}
            aria-label="Filtrar por supermercado"
          >
            <option value="all">Todos os supermercados</option>
            {supermarkets.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>

          <select
            id="sort-filter-select"
            className="select-field"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            aria-label="Ordenar ofertas"
          >
            <option value="best_savings">Maior desconto vs média</option>
            <option value="lowest_price">Menor preço na embalagem</option>
            <option value="lowest_unit_price">Menor preço por kg / L / un</option>
            <option value="recent">Validade mais recente</option>
          </select>

          <select
            id="validity-filter-select"
            className="select-field"
            value={onlyActive ? "active" : "all"}
            onChange={(e) => setOnlyActive(e.target.value === "active")}
            aria-label="Filtro de validade"
          >
            <option value="active">Somente ofertas válidas hoje</option>
            <option value="all">Incluir histórico de tabloides</option>
          </select>
        </div>

        <div className="category-chips" role="tablist" aria-label="Categorias">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              className={`chip ${category === cat ? "active" : ""}`}
              onClick={() => setCategory(cat)}
            >
              {CATEGORY_LABELS[cat] ?? cat}
            </button>
          ))}
        </div>
      </section>

      {totalCount > 0 && (
        <div
          className="panel"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "1rem",
            marginBottom: "1.25rem",
            background: "#eaf4ee",
            borderColor: "#b7dec7",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "0.65rem" }}>
            <ShoppingBasket size={20} color="#155e3b" />
            <span>
              Você tem <strong className="mono-num">{totalCount}</strong>{" "}
              {totalCount === 1 ? "item" : "itens"} na sua lista de compras.
            </span>
          </div>
          <Link href="/lista" className="btn btn-primary btn-sm">
            <span>Calcular onde sai mais barato</span>
            <ArrowRight size={15} />
          </Link>
        </div>
      )}

      {error && (
        <div className="alert-banner error">
          Não foi possível conectar à API ({error}). Verifique se o backend FastAPI está rodando.
        </div>
      )}

      {loading ? (
        <div className="empty-state">Carregando ofertas dos tabloides...</div>
      ) : offers.length === 0 ? (
        <div className="empty-state">
          Nenhuma oferta encontrada com esses filtros. Tente limpar a busca ou incluir tabloides anteriores.
        </div>
      ) : (
        <section className="offers-grid" aria-label="Lista de ofertas">
          {offers.map((offer) => (
            <OfferCard key={offer.id} offer={offer} />
          ))}
        </section>
      )}
    </div>
  );
}
