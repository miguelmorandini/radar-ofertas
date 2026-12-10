"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, LogOut, Play, PlusCircle, RefreshCw, Upload, XCircle } from "lucide-react";
import {
  API_ROOT_URL,
  adminLogin,
  clearDemoData,
  createSupermarket,
  fetchPipelineRuns,
  fetchReviewQueue,
  fetchSupermarkets,
  resolveReviewItem,
  triggerPipelineRun,
  uploadFlyerManual,
} from "@/lib/api";
import { formatBRL } from "@/lib/format";
import type { PipelineRun, ReviewQueueItem, Supermarket } from "@/lib/types";

const TOKEN_KEY = "radar_ofertas_admin_jwt";

export default function AdminPage() {
  const [token, setToken] = useState<string | null>(null);
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const [queue, setQueue] = useState<ReviewQueueItem[]>([]);
  const [markets, setMarkets] = useState<Supermarket[]>([]);
  const [runs, setRuns] = useState<PipelineRun[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Manual upload state
  const [uploadMarketId, setUploadMarketId] = useState<string>("");
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [uploadCaption, setUploadCaption] = useState("");
  const [uploading, setUploading] = useState(false);

  // New market state
  const [newMarketName, setNewMarketName] = useState("");
  const [newMarketCity, setNewMarketCity] = useState("Matão - SP");
  const [newMarketIg, setNewMarketIg] = useState("");

  useEffect(() => {
    Promise.resolve().then(() => {
      const saved = sessionStorage.getItem(TOKEN_KEY);
      if (saved) setToken(saved);
    });
  }, []);

  const loadAdminData = useCallback(async (jwt: string) => {
    try {
      const [q, m, r] = await Promise.all([
        fetchReviewQueue(jwt),
        fetchSupermarkets(),
        fetchPipelineRuns(jwt),
      ]);
      setQueue(q);
      setMarkets(m);
      setRuns(r);
      if (m.length > 0 && !uploadMarketId) {
        setUploadMarketId(String(m[0].id));
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Erro ao carregar painel";
      if (msg.includes("401") || msg.toLowerCase().includes("token")) {
        sessionStorage.removeItem(TOKEN_KEY);
        setToken(null);
      } else {
        setErrorMsg(msg);
      }
    }
  }, [uploadMarketId]);

  useEffect(() => {
    if (!token) return;
    Promise.resolve().then(() => loadAdminData(token));
  }, [token, loadAdminData]);

  const hasRunningPipeline = runs.some((r) => r.status === "running");

  useEffect(() => {
    if (!token || !hasRunningPipeline) return;
    const interval = setInterval(() => {
      loadAdminData(token);
    }, 4000);
    return () => clearInterval(interval);
  }, [token, hasRunningPipeline, loadAdminData]);

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    try {
      const jwt = await adminLogin(username, password);
      sessionStorage.setItem(TOKEN_KEY, jwt);
      setToken(jwt);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Falha no login");
    }
  };

  const handleResolve = async (
    offerId: number,
    action: "approve_suggested" | "create_new_product" | "reject"
  ) => {
    if (!token) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await resolveReviewItem(token, offerId, { action });
      setStatusMsg("Item atualizado na fila de revisão.");
      await loadAdminData(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao resolver item");
    }
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !uploadMarketId || uploadFiles.length === 0) return;
    setUploading(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const run = await uploadFlyerManual(
        token,
        Number(uploadMarketId),
        uploadFiles,
        uploadCaption || undefined
      );
      setStatusMsg(
        `Tabloide processado (${run.status}): ${run.offers_extracted} ofertas extraídas, ${run.items_flagged_review} para revisão.`
      );
      setUploadFiles([]);
      setUploadCaption("");
      await loadAdminData(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro no upload");
    } finally {
      setUploading(false);
    }
  };

  const handleRunCron = async () => {
    if (!token) return;
    setErrorMsg(null);
    setStatusMsg("Iniciando coleta em segundo plano...");
    try {
      const run = await triggerPipelineRun(token);
      if (run.status === "running") {
        setStatusMsg(
          `Coleta #${run.id} rodando em segundo plano! A tabela abaixo atualiza sozinha a cada 4s.`
        );
      } else {
        const summary = `Coleta finalizada (${run.status}): ${run.flyers_processed} tabloides, ${run.offers_extracted} ofertas.`;
        if (run.status === "failed") {
          setStatusMsg(null);
          setErrorMsg(run.error_summary ? `${summary} Detalhes: ${run.error_summary}` : summary);
        } else {
          setStatusMsg(summary);
        }
      }
      await loadAdminData(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao executar pipeline");
    }
  };

  const handleCreateMarket = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !newMarketName.trim()) return;
    setErrorMsg(null);
    try {
      await createSupermarket(token, {
        name: newMarketName,
        city: newMarketCity,
        instagram_handle: newMarketIg || undefined,
      });
      setNewMarketName("");
      setNewMarketIg("");
      setStatusMsg("Supermercado cadastrado!");
      await loadAdminData(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao cadastrar mercado");
    }
  };

  const handleClearDemo = async (scope: "synthetic_history" | "all_offers") => {
    if (!token) return;
    const msg =
      scope === "synthetic_history"
        ? "Remover apenas os tabloides simulados de datas anteriores (seed), mantendo as ofertas de hoje?"
        : "Zerar TODAS as ofertas e produtos de demonstração para começar apenas com tabloides reais (os supermercados cadastrados serão mantidos)?";
    if (!window.confirm(msg)) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await clearDemoData(token, scope);
      setStatusMsg(
        `Limpeza concluída: ${res.deleted_flyers} tabloides, ${res.deleted_offers} ofertas e ${res.deleted_products} produtos removidos.`
      );
      await loadAdminData(token);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Erro ao limpar dados");
    }
  };

  if (!token) {
    return (
      <div className="container" style={{ maxWidth: "460px" }}>
        <section className="panel">
          <h1 className="hero-title" style={{ fontSize: "1.6rem" }}>
            Painel Administrativo
          </h1>
          <p className="hero-subtitle" style={{ marginBottom: "1.25rem", fontSize: "0.92rem" }}>
            Acesse para revisar produtos ambíguos, subir tabloides manualmente e acompanhar as coletas.
          </p>

          {authError && <div className="alert-banner error">{authError}</div>}

          <form onSubmit={handleLogin} style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
            <div>
              <label style={{ display: "block", fontSize: "0.84rem", fontWeight: 600, marginBottom: "0.3rem" }}>
                Usuário
              </label>
              <input
                type="text"
                className="field"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "0.84rem", fontWeight: 600, marginBottom: "0.3rem" }}>
                Senha
              </label>
              <input
                type="password"
                className="field"
                placeholder="Padrão demo: admin123"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary" style={{ marginTop: "0.25rem" }}>
              Entrar no painel
            </button>
          </form>
        </section>
      </div>
    );
  }

  return (
    <div className="container">
      <section className="hero-header">
        <div>
          <h1 className="hero-title">Curadoria & Pipeline</h1>
          <p className="hero-subtitle">
            Gerencie a fila de revisão de IA, envie tabloides manualmente ou dispare a coleta dos perfis.
          </p>
        </div>

        <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap" }}>
          <button type="button" className="btn btn-primary" onClick={handleRunCron}>
            <Play size={15} />
            <span>Rodar coleta agora</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => loadAdminData(token)}
          >
            <RefreshCw size={15} />
            <span>Atualizar</span>
          </button>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => {
              sessionStorage.removeItem(TOKEN_KEY);
              setToken(null);
            }}
          >
            <LogOut size={15} />
            <span>Sair</span>
          </button>
        </div>
      </section>

      {statusMsg && <div className="alert-banner success">{statusMsg}</div>}
      {errorMsg && <div className="alert-banner error">{errorMsg}</div>}

      {/* Review Queue */}
      <section className="panel" style={{ marginBottom: "1.25rem" }}>
        <h2 className="panel-title">Fila de revisão ({queue.length})</h2>
        {queue.length === 0 ? (
          <p style={{ margin: 0, color: "#52525b" }}>
            Nenhum item pendente de revisão. Todas as ofertas extraídas foram normalizadas!
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            {queue.map((item) => (
              <div
                key={item.offer_id}
                style={{
                  padding: "1.1rem",
                  borderRadius: "12px",
                  border: "1px solid #e5dfd3",
                  background: "#faf8f4",
                  display: "flex",
                  flexDirection: "column",
                  gap: "0.9rem",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem", alignItems: "center" }}>
                  <span className="mono-num" style={{ fontSize: "0.8rem", color: "#52525b" }}>
                    Confiança extração: {(item.extraction_confidence * 100).toFixed(0)}% · Match:{" "}
                    {(item.match_confidence * 100).toFixed(0)}%
                  </span>
                  {item.review_reason && (
                    <span style={{ fontSize: "0.82rem", color: "#9a3412", fontWeight: 600 }}>
                      Motivo: {item.review_reason}
                    </span>
                  )}
                </div>

                {/* Side-by-side visual comparison of both items */}
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
                    gap: "0.85rem",
                  }}
                >
                  {/* Item 1: New pending offer */}
                  <div
                    style={{
                      background: "#ffffff",
                      border: "1px solid #e5dfd3",
                      borderRadius: "10px",
                      padding: "0.85rem",
                      display: "flex",
                      flexDirection: "column",
                      gap: "0.5rem",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
                      <span style={{ fontSize: "0.75rem", fontWeight: 700, textTransform: "uppercase", color: "#71717a" }}>
                        Item extraído agora
                      </span>
                      <span className="market-tag">{item.supermarket_name}</span>
                    </div>
                    <div style={{ fontWeight: 700, fontSize: "0.96rem" }}>{item.raw_title}</div>
                    <div style={{ fontSize: "0.88rem" }}>
                      <strong className="mono-num">{formatBRL(item.regular_price)}</strong>
                      {item.conditional_price !== null && (
                        <> · Clube: <strong className="mono-num">{formatBRL(item.conditional_price)}</strong></>
                      )}
                    </div>
                    {item.flyer_image_url ? (
                      <a
                        href={`${API_ROOT_URL}${item.flyer_image_url}`}
                        target="_blank"
                        rel="noreferrer"
                        style={{ display: "block", marginTop: "0.25rem" }}
                        title="Clique para abrir o panfleto em tamanho real"
                      >
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img
                          src={`${API_ROOT_URL}${item.flyer_image_url}`}
                          alt={`Panfleto ${item.supermarket_name}`}
                          style={{
                            width: "100%",
                            maxHeight: "220px",
                            objectFit: "contain",
                            borderRadius: "8px",
                            background: "#f3efe6",
                            border: "1px solid #e5dfd3",
                          }}
                        />
                      </a>
                    ) : (
                      <div style={{ fontSize: "0.8rem", color: "#71717a", padding: "1rem", background: "#f3efe6", borderRadius: "8px", textAlign: "center" }}>
                        Foto do panfleto indisponível
                      </div>
                    )}
                  </div>

                  {/* Item 2: Suggested catalog match */}
                  <div
                    style={{
                      background: "#ffffff",
                      border: "1px solid #b7dec7",
                      borderRadius: "10px",
                      padding: "0.85rem",
                      display: "flex",
                      flexDirection: "column",
                      gap: "0.5rem",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.4rem" }}>
                      <span style={{ fontSize: "0.75rem", fontWeight: 700, textTransform: "uppercase", color: "#155e3b" }}>
                        Sugestão do catálogo
                      </span>
                      {item.suggested_product_supermarket_name && (
                        <span className="market-tag">{item.suggested_product_supermarket_name}</span>
                      )}
                    </div>
                    {item.suggested_product_name ? (
                      <>
                        <div style={{ fontWeight: 700, fontSize: "0.96rem", color: "#155e3b" }}>
                          {item.suggested_product_name}
                        </div>
                        <div style={{ fontSize: "0.85rem", color: "#52525b" }}>
                          {item.suggested_product_raw_title || "Sem título de referência"}
                          {item.suggested_product_price !== null && (
                            <> · <strong className="mono-num">{formatBRL(item.suggested_product_price)}</strong></>
                          )}
                        </div>
                        {item.suggested_product_image_url ? (
                          <a
                            href={`${API_ROOT_URL}${item.suggested_product_image_url}`}
                            target="_blank"
                            rel="noreferrer"
                            style={{ display: "block", marginTop: "0.25rem" }}
                            title="Clique para abrir o panfleto de referência em tamanho real"
                          >
                            {/* eslint-disable-next-line @next/next/no-img-element */}
                            <img
                              src={`${API_ROOT_URL}${item.suggested_product_image_url}`}
                              alt={`Referência ${item.suggested_product_name}`}
                              style={{
                                width: "100%",
                                maxHeight: "220px",
                                objectFit: "contain",
                                borderRadius: "8px",
                                background: "#f3efe6",
                                border: "1px solid #e5dfd3",
                              }}
                            />
                          </a>
                        ) : (
                          <div style={{ fontSize: "0.8rem", color: "#71717a", padding: "1rem", background: "#f3efe6", borderRadius: "8px", textAlign: "center" }}>
                            Foto do item de referência indisponível
                          </div>
                        )}
                      </>
                    ) : (
                      <div style={{ fontSize: "0.85rem", color: "#71717a" }}>
                        Nenhum produto parecido encontrado no catálogo (baixa confiança visual).
                      </div>
                    )}
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", flexWrap: "wrap" }}>
                  {item.flyer_image_url && (
                    <a
                      href={`${API_ROOT_URL}${item.flyer_image_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-secondary btn-sm"
                    >
                      <ExternalLink size={14} />
                      <span>Abrir foto nova</span>
                    </a>
                  )}
                  {item.suggested_product_image_url && (
                    <a
                      href={`${API_ROOT_URL}${item.suggested_product_image_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-secondary btn-sm"
                    >
                      <ExternalLink size={14} />
                      <span>Abrir foto sugerida</span>
                    </a>
                  )}
                  {item.suggested_product_id && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => handleResolve(item.offer_id, "approve_suggested")}
                    >
                      <CheckCircle2 size={14} />
                      <span>São iguais — vincular</span>
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => handleResolve(item.offer_id, "create_new_product")}
                  >
                    <PlusCircle size={14} />
                    <span>São diferentes — criar novo</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => handleResolve(item.offer_id, "reject")}
                  >
                    <XCircle size={14} />
                    <span>Rejeitar</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="two-col-grid" style={{ marginBottom: "1.25rem" }}>
        {/* Manual Flyer Upload */}
        <section className="panel">
          <h2 className="panel-title">Upload manual de tabloide (Gemini Vision)</h2>
          <form onSubmit={handleUpload} style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
            <select
              className="select-field"
              value={uploadMarketId}
              onChange={(e) => setUploadMarketId(e.target.value)}
              required
            >
              {markets.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>

            <input
              type="file"
              accept="image/*"
              multiple
              onChange={(e) => setUploadFiles(Array.from(e.target.files || []))}
              required
            />

            <input
              type="text"
              className="field"
              placeholder="Legenda opcional do post (ajuda na data de validade)"
              value={uploadCaption}
              onChange={(e) => setUploadCaption(e.target.value)}
            />

            <button type="submit" className="btn btn-primary" disabled={uploading}>
              <Upload size={15} />
              <span>{uploading ? "Extraindo com Gemini..." : "Enviar e extrair ofertas"}</span>
            </button>
          </form>
        </section>

        {/* Add Supermarket */}
        <section className="panel">
          <h2 className="panel-title">Supermercados monitorados ({markets.length})</h2>
          <form onSubmit={handleCreateMarket} style={{ display: "flex", flexDirection: "column", gap: "0.65rem", marginBottom: "1rem" }}>
            <input
              type="text"
              className="field"
              placeholder="Nome do mercado (ex: Supermercado Central)"
              value={newMarketName}
              onChange={(e) => setNewMarketName(e.target.value)}
              required
            />
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
              <input
                type="text"
                className="field"
                placeholder="Cidade"
                value={newMarketCity}
                onChange={(e) => setNewMarketCity(e.target.value)}
                required
              />
              <input
                type="text"
                className="field"
                placeholder="@instagram"
                value={newMarketIg}
                onChange={(e) => setNewMarketIg(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-secondary">
              Cadastrar supermercado
            </button>
          </form>

          <div style={{ fontSize: "0.84rem", color: "#52525b" }}>
            {markets.map((m) => (
              <div key={m.id} style={{ padding: "0.3rem 0", borderBottom: "1px solid #f3efe6" }}>
                <strong>{m.name}</strong> · {m.city} {m.instagram_handle ? `(${m.instagram_handle})` : ""}
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Pipeline Runs */}
      <section className="panel">
        <h2 className="panel-title">Histórico de execuções do pipeline</h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Gatilho</th>
                <th>Adaptador</th>
                <th>Status</th>
                <th>Posts</th>
                <th>Tabloides</th>
                <th>Ofertas</th>
                <th>Revisão</th>
                <th>Detalhes</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="mono-num">#{r.id}</td>
                  <td>{r.trigger_type}</td>
                  <td className="mono-num">{r.adapter_name}</td>
                  <td>
                    <span className="market-tag">{r.status}</span>
                  </td>
                  <td className="mono-num">{r.posts_scanned}</td>
                  <td className="mono-num">{r.flyers_processed}</td>
                  <td className="mono-num">{r.offers_extracted}</td>
                  <td className="mono-num">{r.items_flagged_review}</td>
                  <td style={{ maxWidth: "280px", fontSize: "0.8rem", color: r.error_summary ? "#b91c1c" : "#71717a" }}>
                    {r.error_summary || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Real-data cleanup */}
      <section className="panel" style={{ marginTop: "1.25rem" }}>
        <h2 className="panel-title">Modo dados reais (limpar demonstração)</h2>
        <p style={{ margin: "0 0 0.9rem", color: "#52525b", fontSize: "0.9rem" }}>
          Use estas ações para remover o histórico simulado criado na inicialização e manter no catálogo apenas tabloides reais enviados por você ou coletados via Apify/Gemini.
        </p>
        <div style={{ display: "flex", gap: "0.65rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => handleClearDemo("synthetic_history")}
          >
            Remover só datas anteriores simuladas (seed)
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ borderColor: "#fca5a5", color: "#b91c1c" }}
            onClick={() => handleClearDemo("all_offers")}
          >
            Zerar todas as ofertas de demo (manter só supermercados)
          </button>
        </div>
      </section>
    </div>
  );
}
