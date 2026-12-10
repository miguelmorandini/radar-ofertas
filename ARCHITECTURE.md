# Especificação Arquitetural — Radar de Ofertas

## 1. Visão Geral das Camadas
- **Ingestão (`app/services/ingestion`):** Protocolo `IngestionAdapter` desacoplado. Implementação padrão via `ApifyInstagramAdapter` + fallback de upload manual no `/admin`. Imagens são persistidas em storage próprio (`FlyerImageStorage`) porque URLs de CDN da Meta expiram.
- **Extração (`app/services/extraction`):** `GeminiFlyerExtractor` envia todas as páginas de um mesmo post/carrossel juntas usando *Structured Outputs* (`FlyerBatchExtraction`). Cálculos de preço por unidade (`R$/kg`, `R$/L`, `R$/un`) e desdobramento de packs/combos são feitos de forma determinística em Python (`unit_pricing.py`), nunca confiados à aritmética do LLM.
- **Entity Resolution (`app/services/matching`):** `ProductMatcher` exige compatibilidade estrita de unidade base (`g`, `ml`, `un`) e faixa de peso/volume (±15%), combinando *fuzzy matching* (`rapidfuzz`) e similaridade vetorial (`pgvector`). Ofertas entre 65%–85% ou baixa confiança visual vão para a fila `pending_review` no `/admin`.
- **Otimizador de Cesta (`app/services/optimizer`):** `optimize_basket` avalia apenas ofertas válidas na data de referência (`valid_from <= ref <= valid_until` e `review_status == 'approved'`), produzindo melhor mercado por item, ranking por cobertura de mercado único e melhor combinação entre 2 mercados.

## 2. Esquema do Banco de Dados
- `supermarkets`: perfis monitorados (`instagram_handle`, `facebook_page`, `website_url`).
- `flyers` & `flyer_pages`: deduplicação por `(supermarket_id, source_post_id)`, datas da capa e JSON bruto auditável.
- `products`: catálogo canônico com `base_quantity`, `base_unit` e `embedding` (`VECTOR(768)`).
- `offers`: registro temporal de cada oferta, preservando `regular_price`, `original_price`, `conditional_price`, `unit_price_value`, `valid_from/until` e status de revisão.
- `pipeline_runs`: histórico de execuções (cron, manual, upload) com contadores e erros.
